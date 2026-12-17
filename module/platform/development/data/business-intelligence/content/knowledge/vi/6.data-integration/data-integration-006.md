# Xử lý bản ghi đến muộn, cập nhật và xóa ở hệ thống nguồn

> **Chương:** Tích hợp dữ liệu  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu, tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bản ghi **đến muộn**, sự kiện **đến sai thứ tự**, bản ghi **gửi lại**, **cập nhật** và **xóa** ở hệ thống nguồn.
- Chọn chiến lược đồng bộ phù hợp giữa tải toàn bộ (full load), tải tăng dần (incremental load), so sánh snapshot và **Change Data Capture (CDC)**.
- Thiết kế khóa định danh, phiên bản, dấu thời gian và checkpoint để xử lý có thể chạy lại mà không nhân đôi dữ liệu.
- Giữ đúng trạng thái hiện hành và lịch sử thay đổi khi nguồn sửa/xóa bản ghi; nhận diện các giới hạn của từng cơ chế lấy dữ liệu.
- Xác định những kỳ báo cáo bị ảnh hưởng, tái tính KPI và đối soát kết quả với nguồn.
- Đặt tiêu chí kiểm thử, chỉ số giám sát và quy trình xử lý sự cố để báo cáo BI đáng tin cậy.

## 2. Vì sao dữ liệu nguồn thay đổi là bài toán tích hợp quan trọng?

Bảng giao dịch trong kho dữ liệu không phải lúc nào cũng là bản sao bất biến của hệ thống nguồn. Ví dụ:

- Cửa hàng hoàn tất bán hàng ngày 04/11 nhưng mất mạng; dữ liệu chỉ gửi về sáng 05/11.
- Đơn hàng được cập nhật giá trị từ 800 xuống 750 do sửa chiết khấu.
- Một đơn nhập nhầm được xóa khỏi hệ thống vận hành.
- Dịch vụ nguồn gửi lại cùng một sự kiện khi không nhận được xác nhận thành công.
- Bản cập nhật phiên bản mới đến kho trước bản cập nhật cũ do các hàng đợi hoặc tiến trình xử lý khác nhau.

Nếu pipeline chỉ **nối thêm mọi dòng nhận được**, một bản sửa có thể được tính như đơn mới, bản gửi lại bị đếm hai lần và bản xóa vẫn tồn tại trong báo cáo. Ngược lại, nếu pipeline chỉ lấy bản ghi có `updated_at` mới hơn một mốc cố định, bản ghi đến trễ hoặc xóa vật lý có thể bị bỏ qua.

Mục tiêu của tích hợp dữ liệu là **biến luồng sự kiện hoặc các ảnh chụp trạng thái của nguồn thành dữ liệu dùng được cho BI**, bảo toàn ý nghĩa nghiệp vụ và khả năng truy vết. Một KPI đúng phải dựa trên **trạng thái dữ liệu nhất quán tại mốc báo cáo**, không dựa vào số lần hệ thống truyền thông điệp.

## 3. Năm khái niệm không được nhầm lẫn

| Tình huống | Ví dụ | Phản ứng đúng của pipeline |
|---|---|---|
| **Bản ghi mới đến muộn (late arrival)** | Đơn hoàn tất 04/11, tới kho 05/11 | Đưa vào đúng kỳ nghiệp vụ, đánh giá có cần tái tính kỳ đã công bố |
| **Cập nhật bản ghi (update)** | Đơn O102 đổi 800 → 750 | Thay phiên bản hiện hành; xác định chênh lệch −50 khi tính lại KPI |
| **Xóa nguồn (delete)** | Đơn nhập nhầm O103 bị xóa | Xử lý theo chính sách xóa, không để bản cũ tự xuất hiện lại |
| **Gửi lại (duplicate/replay)** | Cùng sự kiện O104 phiên bản 1 được chuyển hai lần | Nhận diện cùng sự kiện/phiên bản và không cộng lặp |
| **Đến sai thứ tự (out-of-order)** | Phiên bản 1 của O102 đến sau phiên bản 2 | Giữ phiên bản mới hơn theo thứ tự đáng tin của nguồn |

**Đến muộn** liên quan đến khoảng cách giữa thời gian nghiệp vụ/nguồn và thời gian kho dữ liệu tiếp nhận. **Đến sai thứ tự** liên quan đến thứ tự các thay đổi của **cùng thực thể**; một sự kiện đến muộn không nhất thiết là sự kiện cũ hơn.

### 3.1. Ba nhóm thời gian cần lưu

| Trường minh họa | Ý nghĩa | Dùng cho |
|---|---|---|
| `business_event_at` | Thời điểm nghiệp vụ được quy định cho chỉ số, ví dụ lúc hoàn tất đơn | Chọn ngày/kỳ của KPI |
| `source_changed_at` hoặc `source_commit_at` | Lúc nguồn lưu thay đổi vào hệ thống hoặc nhật ký giao dịch | Điều tra lịch sử sửa đổi; có thể hỗ trợ sắp xếp nếu nguồn bảo đảm thứ tự |
| `ingested_at` / `processed_at` | Lúc kho dữ liệu nhận / xử lý thay đổi | Giám sát độ trễ, tìm tập dữ liệu có tại một mốc công bố |

Ví dụ đơn hoàn tất ngày 04/11, nguồn sửa giá trị ngày 05/11: KPI theo **ngày hoàn tất** có thể phải tái tính **04/11**, dù lần cập nhật đến kho vào 05/11. Nếu tự động tính giao dịch theo ngày nạp dữ liệu, báo cáo sẽ chuyển sai doanh thu sang ngày hôm sau.

Múi giờ cần được quy định nhất quán. Bài này giả định **Asia/Ho_Chi_Minh** cho ngày nghiệp vụ và hiển thị; dấu thời gian đầy đủ nên lưu ở UTC hoặc dạng có múi giờ rồi chuyển đổi rõ ràng khi phân kỳ.

## 4. Chọn cơ chế đồng bộ dữ liệu từ nguồn

### 4.1. Full load: lấy toàn bộ trạng thái nguồn

Mỗi lần chạy, pipeline lấy toàn bộ tập dữ liệu đủ điều kiện rồi làm mới bảng đích.

- **Phù hợp:** bảng danh mục nhỏ, nguồn không có CDC và khối lượng có thể tải lại.
- **Ưu điểm:** ít phụ thuộc vào khả năng ghi nhận thay đổi của nguồn; dễ đối soát số dòng và tổng giá trị hiện tại.
- **Giới hạn:** tốn tài nguyên khi bảng lớn; nếu nguồn chỉ xuất dữ liệu một phần, việc ghi đè có thể làm mất dữ liệu đích.
- **Điểm kiểm soát:** tải vào bảng tạm, xác minh độ đầy đủ, sau đó hoán đổi/ghi nhận bản hoàn chỉnh theo giao dịch; không để báo cáo đọc một bản tải dở.

Full load tạo ảnh chụp trạng thái **tại thời điểm lấy dữ liệu**, nhưng không tự cung cấp lịch sử từng cập nhật nếu những trạng thái giữa hai lần tải chưa từng được chụp.

### 4.2. Incremental theo mốc cập nhật

Pipeline lấy các bản ghi có `updated_at` sau checkpoint gần nhất, rồi **upsert** vào đích.

- **Phù hợp:** nguồn cung cấp mốc cập nhật đầy đủ, đáng tin và có thể truy vấn các thay đổi theo khoảng.
- **Ưu điểm:** giảm lượng dữ liệu truyền so với full load.
- **Giới hạn:** việc **xóa vật lý** không còn để lại dòng cho truy vấn; timestamp có thể đến sai thứ tự, độ chính xác thấp hoặc được sửa ngược; một trường cập nhật thiếu nhất quán có thể khiến thay đổi bị bỏ sót.

Với incremental theo thời gian, thường cần **cửa sổ đọc chồng (lookback)** và upsert idempotent. Ví dụ lần chạy sau đọc lại vài giờ trước checkpoint; cách này giảm rủi ro trễ trong giới hạn đã quy định nhưng **không bảo đảm** bắt được mọi bản ghi trễ vô hạn. Nếu nguồn không phát ra tín hiệu xóa, chỉ thêm lookback cũng **không phát hiện được xóa vật lý**.

### 4.3. Change Data Capture (CDC)

CDC thu thập các thay đổi **insert/update/delete** từ nhật ký hoặc cơ chế thay đổi do nguồn hỗ trợ.

- **Phù hợp:** bảng lớn, cần theo dõi thay đổi thường xuyên, nguồn cung cấp luồng biến động có thứ tự và định danh tin cậy.
- **Ưu điểm:** giảm nhu cầu quét lại toàn bảng, có thể nhận biết **DELETE** và giữ thông tin thay đổi theo thứ tự nguồn.
- **Giới hạn:** phải quản trị vị trí đọc log, khả năng lưu giữ log, khởi tạo snapshot, phục hồi khi mất sự kiện, thay đổi schema và thứ tự khi chuyển qua nhiều phân vùng/consumer.

CDC không tự bảo đảm hoàn toàn đúng thứ tự **giữa mọi hệ thống**. Chỉ dựa vào thời gian nhận tại kho dữ liệu để kết luận bản ghi nào mới hơn là thiếu an toàn.

### 4.4. So sánh hai snapshot

Khi nguồn chỉ cung cấp các bản xuất định kỳ, có thể so sánh **tập khóa nguồn** và giá trị giữa hai snapshot hoàn chỉnh:

- **Khóa mới:** ứng viên INSERT.
- **Khóa tồn tại nhưng thuộc tính khác:** ứng viên UPDATE.
- **Khóa biến mất:** ứng viên DELETE **chỉ nếu** cả hai snapshot có cùng phạm vi, đều hoàn chỉnh và nguồn xác nhận việc mất khóa có nghĩa là xóa.

Nếu lần xuất thứ hai chỉ chứa đơn của một chi nhánh hoặc một khoảng ngày hẹp hơn, khóa “biến mất” không có nghĩa đã bị xóa. Phải gắn snapshot với kỳ, phân vùng, bộ lọc và trạng thái **đã lấy đủ**.

### 4.5. Ma trận lựa chọn

| Nhu cầu | Cơ chế khởi đầu hợp lý | Kiểm tra quan trọng |
|---|---|---|
| Danh mục vài nghìn dòng, cập nhật hàng ngày | Full load có snapshot hoàn chỉnh | So sánh số dòng, hash, khóa trước khi hoán đổi |
| Nguồn có `updated_at` tin cậy nhưng không có CDC | Incremental + lookback + upsert | Thứ tự cập nhật, bản ghi trễ ngoài cửa sổ, xóa vật lý |
| Nhiều giao dịch, sửa và xóa thường xuyên | CDC kèm snapshot khởi tạo | Khoảng log/offset, thứ tự phiên bản, event replay và DELETE |
| Chỉ có tệp xuất định kỳ | So sánh snapshot có phạm vi rõ | Không suy ra DELETE từ tệp thiếu hoặc xuất chưa đủ |
| Nhiều nguồn cùng nói về một giao dịch | Kết hợp đồng bộ và ánh xạ định danh nghiệp vụ | Khử trùng xuyên nguồn, tránh cộng một giao dịch hai lần |

Các cơ chế có thể phối hợp: **snapshot ban đầu** xác lập trạng thái, sau đó **CDC** tiếp tục các thay đổi kể từ một mốc log nhất quán. Mốc nối phải được xác định để không bỏ lọt hoặc tính trùng thay đổi xảy ra trong lúc tạo snapshot.

## 5. Thiết kế khóa, phiên bản và cách lưu dữ liệu

### 5.1. Khóa nghiệp vụ và định danh sự kiện

Một bản ghi ở nguồn cần khóa ổn định, ví dụ:

- `(source_system, order_id)` xác định **đơn hàng** trong phạm vi từng hệ thống.
- `event_id` hoặc `(source_system, table_name, log_position)` xác định **sự kiện thay đổi**.
- `source_version` hoặc số thứ tự CDC giúp so sánh thay đổi của **cùng đơn**.

Nếu hai hệ thống POS và ERP cùng chứa bản sao của **một đơn thực tế**, khóa ghép source_system/order_id chỉ chống trùng **trong từng nguồn**. Muốn không tính cùng đơn hai lần khi hợp nhất nguồn, phải có **quy tắc xác định nguồn chủ hoặc ánh xạ định danh xuyên hệ thống**, được chủ nghiệp vụ xác nhận.

### 5.2. Mô hình dữ liệu tối thiểu

Một cách tổ chức dữ liệu gồm ba lớp:

| Lớp | Nội dung | Mục đích |
|---|---|---|
| **Raw/change history** | Sự kiện gốc, mã nguồn, phiên bản, thao tác I/U/D, thời gian nguồn và thời gian nhận, thông tin lô | Kiểm tra, tái xử lý, truy vết |
| **Curated current state** | Mỗi khóa nghiệp vụ có một trạng thái hiện hành hoặc tombstone với phiên bản mới nhất | Nạp báo cáo trạng thái hiện tại mà không nhân đôi |
| **History/snapshot phục vụ BI** | Phiên bản có hiệu lực, snapshot theo thời điểm báo cáo, số đối soát | Tái hiện báo cáo trước/sau thay đổi |

Ví dụ các cột cần thiết trong lịch sử thay đổi:

| Trường | Ví dụ | Chức năng |
|---|---|---|
| `source_system` | POS_A | Phạm vi khóa |
| `order_id` | O102 | Khóa bản ghi nguồn |
| `event_id` | evt-102-v2 | Nhận diện sự kiện/replay |
| `source_version` | 2 | Xác định thay đổi mới hơn cho O102 |
| `operation` | U | Insert, update hoặc delete |
| `business_date` | 04/11/2026 | Ngày nghiệp vụ dùng tính KPI |
| `source_commit_at` | 05/11 09:22 | Khi nguồn lưu thay đổi |
| `ingested_at` | 05/11 09:25 | Khi dữ liệu đủ điều kiện vào pipeline |
| `net_amount_kvnd` | 750 | Giá trị nghiệp vụ, đơn vị nghìn đồng |
| `status` | COMPLETED | Điều kiện ghi nhận KPI |
| `batch_id` | b-20261105-02 | Hỗ trợ điều tra và chạy lại |
| `is_deleted` | false | Cờ tombstone của trạng thái hiện hành |

Trong ví dụ này, **`source_version` tăng đơn điệu theo từng order_id** và mọi bản thay đổi hợp lệ mang **giá trị đầy đủ thay thế** (full row image), không phải số chênh lệch. Đây là giả định của dữ liệu học tập; hệ thống CDC thực tế có thể phát **before/after image**, cột thay đổi một phần hoặc số thứ tự log. Phải xây logic theo giao thức mà nguồn thực sự cung cấp.

### 5.3. Idempotency: chạy lại không được thay đổi kết quả

Một pipeline **idempotent** cho cùng một tập dữ liệu đầu vào sẽ cho cùng trạng thái đích dù chạy một hay nhiều lần.

Ví dụ, hệ thống nhận:

- `(O104, version=1, amount=400)` lần thứ nhất.
- Chính sự kiện đó được phát lại sau sự cố mạng.

Khi nhận lần hai, pipeline được phép ghi nhật ký “đã nhận lại”, nhưng trạng thái O104 và tổng doanh thu **không tăng thêm 400**.

Thực hiện bằng cách:

1. Dùng khóa duy nhất cho sự kiện/phiên bản và kiểm tra payload khi trùng mã.
2. Chỉ cập nhật trạng thái đích nếu phiên bản mới **mới hơn** phiên bản đã áp dụng.
3. Ghi dữ liệu và checkpoint theo cơ chế có thể khôi phục nhất quán; nếu ghi thành công mà checkpoint chưa cập nhật, lần chạy lại vẫn phải an toàn.
4. Không tự coi hai sự kiện có cùng mã phiên bản nhưng **payload khác nhau** là giống hệt: đây là xung đột cần cách ly/điều tra.

### 5.4. Cách sắp xếp thay đổi khi đến sai thứ tự

**Không mặc định “bản đến sau luôn mới hơn”.** Nếu nguồn cấp phiên bản đáng tin, điều kiện áp dụng là:

- `incoming_version > stored_version`: xét áp dụng thay đổi.
- `incoming_version = stored_version`: nếu cùng sự kiện và payload, coi là replay; nếu khác, báo xung đột.
- `incoming_version < stored_version`: lưu dấu vết, **không ghi đè** trạng thái mới bằng bản cũ.

Nếu nguồn không cấp version, có thể dùng **log sequence/offset có ngữ nghĩa thứ tự rõ ràng**, kết hợp ranh giới giao dịch hoặc source commit sequence. Dấu thời gian do nhiều máy sinh ra có thể trùng hoặc sai lệch đồng hồ, nên `updated_at` không đương nhiên là thứ tự hoàn hảo.

Với nhiều phân vùng luồng dữ liệu, nếu cùng khóa rơi vào nhiều partition, thứ tự nhận ở consumer có thể sai; cần khóa phân vùng và cơ chế xử lý phiên bản phù hợp.

## 6. Xử lý INSERT, UPDATE và DELETE

### 6.1. INSERT: thêm thực thể mới

Khi nhận bản ghi mới, xác minh khóa chưa có trạng thái với **phiên bản bằng hoặc cao hơn**. Nếu không có, thêm một thực thể mới với dữ liệu đã chuẩn hóa, ngày nghiệp vụ và nguồn.

Một sự kiện đến muộn vẫn thuộc ngày nghiệp vụ gốc theo quy tắc KPI; không chuyển sang ngày nhận chỉ để dashboard khớp số “dữ liệu mới hôm nay”.

### 6.2. UPDATE: thay trạng thái, không cộng thêm toàn bộ

Ví dụ O102 đang có doanh thu thuần 800; bản cập nhật đã xác minh đưa giá trị thành 750. Với KPI doanh thu trên trạng thái đơn hiện hành, **điều chỉnh ròng là −50**, không phải **+750**.

Các thay đổi khác cũng ảnh hưởng cách tính:

- **Thay ngày nghiệp vụ:** có thể cần giảm kỳ cũ và tăng kỳ mới.
- **Đổi trạng thái PENDING → COMPLETED:** giao dịch lần đầu đủ điều kiện KPI.
- **Đổi trạng thái COMPLETED → CANCELLED:** loại khỏi KPI vận hành nếu định nghĩa chỉ tính giao dịch COMPLETED; báo cáo tài chính có thể cần bút toán điều chỉnh riêng.
- **Đổi mã khách hàng/khu vực/sản phẩm:** có thể phải tái tính nhiều chiều phân tích và bảng tổng hợp.

Nếu nguồn phát update chỉ chứa **các trường đã đổi**, pipeline phải hợp nhất với bản trước theo hợp đồng dữ liệu; **không tự thay các trường không được gửi bằng NULL**.

### 6.3. DELETE: phân biệt ý nghĩa nghiệp vụ và kỹ thuật

| Dạng xóa | Dấu hiệu có thể nhận | Hướng xử lý |
|---|---|---|
| **Soft delete** | Nguồn giữ dòng với `is_deleted=true`, `deleted_at` hoặc trạng thái tương đương | Đồng bộ thay đổi cờ; tách khỏi số liệu hiện hành theo định nghĩa KPI |
| **Hard delete** | Nguồn xóa vật lý, chỉ CDC/log hoặc so sánh snapshot đáng tin mới thấy | Nhận sự kiện DELETE hoặc phát hiện khóa mất trong snapshot hoàn chỉnh |
| **Tombstone** | Bản ghi tối thiểu còn khóa + phiên bản + dấu xóa | Ngăn sự kiện cũ đến sau “hồi sinh” bản ghi đã xóa |
| **Hủy/hoàn trả nghiệp vụ** | Đơn bị hủy hoặc có giao dịch hoàn trả, thường vẫn còn lịch sử | Theo chính sách nghiệp vụ/KPI; không mặc định đây là xóa kỹ thuật |

**Không xóa ngay dấu vết phiên bản cao nhất** nếu sự kiện cũ có thể đến sau. Ví dụ O103 đã nhận DELETE phiên bản 2; nếu xóa sạch khóa và phiên bản trong current state, bản INSERT phiên bản 1 gửi trễ có thể tạo lại O103. Một **tombstone lưu phiên bản 2** giúp bỏ qua thay đổi cũ.

Tuy nhiên, **chính sách lưu lịch sử phải tuân thủ nghĩa vụ bảo vệ dữ liệu**. Khi có yêu cầu xóa dữ liệu cá nhân hợp lệ, không mặc định rằng việc giữ payload cũ trong raw hoặc backup luôn được phép; tổ chức cần cơ chế xóa/ẩn danh thích hợp theo quy định và chính sách lưu trữ. Một tombstone kỹ thuật có thể giữ định danh tối thiểu khi được phép, nhưng không thay thế quy trình quyền riêng tư.

**Lưu ý nghiệp vụ:** Ví dụ trong bài giả định O103 là giao dịch nhập nhầm được nguồn xóa và phải loại khỏi **báo cáo vận hành về các đơn hợp lệ hiện hành**. Với doanh thu kế toán hay báo cáo tuân thủ, không được tự động xóa dấu vết giao dịch đã hạch toán; thường cần chứng từ và bút toán điều chỉnh theo quy tắc kế toán.

## 7. Luồng xử lý an toàn từ nguồn đến bảng BI

~~~mermaid
flowchart TD
    A[Nguồn: snapshot, incremental hoặc CDC] --> B[Tiếp nhận dữ liệu và metadata]
    B --> C[Kiểm tra schema, khóa và kiểu dữ liệu]
    C --> D{Bản ghi hợp lệ?}
    D -- Không --> X[Cách ly, ghi lỗi và cảnh báo]
    D -- Có --> E[Kiểm tra replay và thứ tự phiên bản]
    E --> F{Phiên bản mới hơn?}
    F -- Không --> G[Giữ trạng thái hiện hành, lưu dấu vết]
    F -- Có --> H{Thao tác nguồn?}
    H -- INSERT/UPDATE --> I[Upsert trạng thái mới]
    H -- DELETE --> J[Đánh dấu tombstone]
    I --> K[Xác định ngày/kỳ và chiều phân tích bị ảnh hưởng]
    J --> K
    K --> L[Tái tính tổng hợp và đối soát]
    L --> M[Lưu checkpoint và trạng thái đồng bộ]
    M --> N[Công bố dữ liệu cho BI]
~~~

Trong triển khai, cần bảo đảm việc **áp dụng thay đổi và tiến checkpoint** không dẫn tới mất dữ liệu nếu tiến trình dừng giữa chừng. Tùy nền tảng, điều này có thể dùng giao dịch cơ sở dữ liệu, lưu checkpoint cùng bảng trạng thái, cơ chế outbox hoặc xử lý lại idempotent. Sơ đồ trên minh họa luồng logic, không ngụ ý mọi hệ thống đều hỗ trợ một giao dịch xuyên nguồn–đích.

### 7.1. Nguyên tắc checkpoint

Checkpoint là **vị trí dữ liệu nguồn đã xử lý thành công**, chẳng hạn source log position, offset hoặc một cửa sổ timestamp đã hoàn tất.

- Không cập nhật checkpoint **trước** khi bản ghi đích được ghi bền vững, nếu không có thể bỏ mất dữ liệu khi tiến trình lỗi.
- Nếu dùng timestamp làm mốc, cần quy tắc **biên bao gồm/loại trừ**, lookback và khóa khử trùng; hai bản ghi có cùng timestamp không được làm mất nhau.
- Nếu snapshot hoặc CDC có nhiều partition, checkpoint cần theo từng partition/nguồn để không nhầm “một nơi xong” thành “mọi nơi xong”.
- Khi hết hạn lưu log trước khi pipeline theo kịp, cần thủ tục **khôi phục từ snapshot + đồng bộ bù**, không giả vờ luồng vẫn liên tục.

### 7.2. Tái tính dữ liệu thay đổi theo cách nào?

Hai cách thường dùng:

1. **Tái tính kỳ/partition bị ảnh hưởng:** xác định ngày kinh doanh hoặc khóa phân vùng, chạy lại tổng hợp từ bảng fact đã chuẩn hóa. Dễ kiểm toán, phù hợp khi chi phí tính lại chấp nhận được.
2. **Cộng chênh lệch có kiểm soát:** dùng before/after để ghi `new_value − old_value` và cập nhật số tổng. Cần biết cả chiều và ngày trước/sau, xử lý xóa, giao dịch điều chỉnh nhiều lần và đảm bảo không áp dụng chênh lệch lặp.

Nếu một đơn đổi từ **04/11 sang 05/11**, không chỉ thêm vào 05/11: phải giảm số kỳ 04/11 và cộng vào 05/11. Với KPI **đếm đơn duy nhất**, **tỷ lệ**, **trung vị** hoặc **snapshot**, quy tắc tái tính có thể khác phép cộng thuần túy.

## 8. Ví dụ đầy đủ: bản ghi trễ, sửa, xóa và gửi lại

### 8.1. Quy định dữ liệu và KPI

Một doanh nghiệp bán hàng dùng nguồn **POS_A**. Bài toán là báo cáo **số đơn và doanh thu thuần của các đơn COMPLETED còn hợp lệ** cho **ngày hoàn tất 04/11/2026** theo múi giờ **Asia/Ho_Chi_Minh**.

Giả định cho ví dụ:

- Một `order_id` đại diện cho một đơn độc lập; các đơn trong bảng đều có `business_date = 04/11/2026` và trạng thái `COMPLETED` khi còn hiệu lực.
- Giá trị `net_amount_kvnd` là **doanh thu thuần toàn đơn**, đơn vị **nghìn đồng**; bản UPDATE chứa giá trị thay thế đầy đủ.
- `source_version` tăng theo **từng order_id** và phản ánh đúng thứ tự thay đổi tại nguồn.
- Sự kiện `D` là xóa một đơn nhập nhầm khỏi **tập giao dịch vận hành hợp lệ**; kho giữ tombstone với khóa và phiên bản.
- Dữ liệu giả lập không có thuế, hoàn hàng, đổi tiền tệ hay giao dịch được đồng bộ trùng từ nguồn khác.
- **T0:** 05/11/2026 lúc 09:00; **T1:** 05/11/2026 lúc 10:00. Chỉ dùng những sự kiện đã nhận và kiểm tra trước hoặc đúng cut-off.

| Sự kiện nhận | order_id | Phiên bản | Thao tác | Giá trị sau thay đổi (nghìn đồng) | Nguồn ghi thay đổi | Kho nhận | Ghi chú |
|---|---|---:|---|---:|---|---|---|
| E01 | O101 | 1 | I | 1.000 | 04/11 15:00 | 05/11 08:05 | Đơn hợp lệ |
| E02 | O102 | 1 | I | 800 | 04/11 17:00 | 05/11 08:10 | Giá trị ban đầu |
| E03 | O103 | 1 | I | 600 | 04/11 18:00 | 05/11 08:15 | Đơn sẽ bị xóa |
| E04 | O104 | 1 | I | 400 | 04/11 23:55 | 05/11 09:20 | Đơn đến muộn so với T0 |
| E05 | O102 | 2 | U | 750 | 05/11 09:22 | 05/11 09:25 | Thay 800 bằng 750 |
| E06 | O103 | 2 | D | — | 05/11 09:24 | 05/11 09:30 | Xóa đơn nhập nhầm |
| E07 | O104 | 1 | I | 400 | 04/11 23:55 | 05/11 09:35 | Gửi lại đúng E04 |
| E08 | O102 | 1 | I | 800 | 04/11 17:00 | 05/11 09:40 | Bản cũ gửi lại sau phiên bản 2 |

Các ngày giờ trong bảng đều theo giờ Việt Nam. **Thời điểm nguồn ghi thay đổi** của E05/E06 nằm trong 05/11, nhưng **ngày hoàn tất nghiệp vụ gốc** vẫn là 04/11. Trường thao tác I/U/D chỉ mô tả thay đổi dữ liệu nguồn; nó không thay thế cho trạng thái nghiệp vụ.

### 8.2. Trạng thái tại T0

Trước hoặc đúng **09:00 ngày 05/11**, kho đã nhận E01, E02, E03, chưa nhận E04 đến E08.

| Đơn đang hợp lệ tại T0 | Doanh thu thuần (nghìn đồng) |
|---|---:|
| O101 | 1.000 |
| O102 v1 | 800 |
| O103 v1 | 600 |
| **Tổng T0** | **2.400** |

**Số đơn T0 = 3.** Đây là số liệu **as-of 09:00**, chưa chắc là kết quả cuối cùng của ngày nghiệp vụ 04/11.

### 8.3. Trạng thái tại T1

Đến **10:00 ngày 05/11**, pipeline phải xử lý như sau:

- **E04 / O104:** thêm đơn đến muộn, doanh thu tăng **400**.
- **E05 / O102 v2:** thay số **800** thành **750**, chênh lệch **−50**.
- **E06 / O103 v2:** đánh dấu xóa và loại khỏi KPI đơn hợp lệ, chênh lệch **−600**.
- **E07 / O104 v1:** lặp đúng sự kiện, thay đổi **0**.
- **E08 / O102 v1:** cũ hơn v2, thay đổi **0**.

| Đơn trong trạng thái cuối tại T1 | Phiên bản giữ | Trạng thái | Doanh thu được tính (nghìn đồng) |
|---|---:|---|---:|
| O101 | 1 | Còn hiệu lực | 1.000 |
| O102 | 2 | Còn hiệu lực | 750 |
| O103 | 2 | Đã xóa (tombstone) | 0 |
| O104 | 1 | Còn hiệu lực | 400 |
| **Tổng T1** | | **3 đơn hợp lệ** | **2.150** |

Đối soát:

**2.400 + 400 − 50 − 600 + 0 + 0 = 2.150 nghìn đồng.**

Số đơn **không đổi (3)** vì thêm O104 (+1) và loại O103 (−1). Nếu lấy tổng của cả tám dòng sự kiện, báo cáo sẽ sai vì **đếm các phiên bản cập nhật và sự kiện gửi lại như đơn mới**.

### 8.4. Khi nguồn xóa và bản cũ vẫn đang trên đường truyền

O103 có **DELETE phiên bản 2**. Giả sử lúc 10:10 một bản **INSERT phiên bản 1** của O103 mới đến từ hàng đợi chậm. Nếu kho lưu tombstone v2, nó biết rằng v1 cũ hơn và **không hồi sinh O103**.

Nếu pipeline đã xóa vật lý O103 **không giữ dấu phiên bản**, bản v1 tới sau có thể bị hiểu là đơn mới. Đây là lý do tombstone, log hoặc dấu phiên bản tối thiểu cần được lưu trong thời hạn được chính sách cho phép.

### 8.5. Bài học từ số liệu

- **Doanh thu giảm từ 2.400 xuống 2.150** không tự động là dấu hiệu doanh nghiệp bán ít hơn trong sáng 05/11: đó là **bản cập nhật cho cùng ngày nghiệp vụ 04/11**.
- Một dashboard định kỳ nên hiển thị **ngày nghiệp vụ, mốc dữ liệu và thời điểm refresh**; kỳ đã công bố trước đó có thể cần tái tính và ghi nhận chênh lệch.
- T0 và T1 đều có thể tái hiện nếu hệ thống lưu được lịch sử sự kiện và cut-off; bảng current state đơn thuần chỉ cho biết con số mới nhất.

## 9. Tái hiện trạng thái bằng SQL minh họa

Giả định bảng `order_cdc_history` lưu **từng sự kiện đã qua kiểm tra** với các trường:

`source_system`, `order_id`, `source_version`, `operation`, `business_date`, `status`, `net_amount_kvnd`, `ingested_at`.

Ví dụ dùng cú pháp **PostgreSQL**, trên dữ liệu mục 8. Một bộ kiểm tra trước đó đã xác nhận **cùng khóa + phiên bản chỉ có một payload hợp lệ**; những lần gửi lại đúng nội dung có thể tồn tại trong raw nhưng không tạo giá trị khác nhau.

~~~sql
WITH latest_known AS (
    SELECT
        source_system,
        order_id,
        source_version,
        operation,
        business_date,
        status,
        net_amount_kvnd,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY source_version DESC, ingested_at DESC
        ) AS rn
    FROM order_cdc_history
    WHERE ingested_at <= TIMESTAMPTZ '2026-11-05 10:00:00+07'
)
SELECT
    COUNT(*) AS valid_order_count,
    COALESCE(SUM(net_amount_kvnd), 0) AS revenue_kvnd
FROM latest_known
WHERE rn = 1
  AND operation <> 'D'
  AND status = 'COMPLETED'
  AND business_date >= DATE '2026-11-04'
  AND business_date <  DATE '2026-11-05';
~~~

Kết quả kỳ vọng ở T1 là **`valid_order_count = 3`** và **`revenue_kvnd = 2150`**. Thay cut-off thành `2026-11-05 09:00:00+07` cho kết quả T0: **3** đơn, **2400** nghìn đồng.

**Giới hạn cần lưu ý trước khi đưa SQL vào sản xuất:**

1. `ROW_NUMBER` chọn phiên bản cao nhất **trong các sự kiện đã có trước cut-off**; nếu nguồn có **version trùng nhưng payload khác nhau**, cần cách ly và giải quyết xung đột trước khi truy vấn.
2. Nếu bảng chỉ chứa current state và đã ghi đè/xóa lịch sử, truy vấn **không thể** tái hiện T0. Cần lịch sử hoặc snapshot thời điểm.
3. Nếu thông điệp nguồn là **partial update**, phải ghép các trường với ảnh trước đó trước khi tạo bản ghi trạng thái hoàn chỉnh.
4. Nếu một bản ghi thay đổi ngày nghiệp vụ hoặc nguồn chủ, cần đảm bảo lịch sử chứa giá trị phiên bản đúng cho mỗi cut-off; với nhiều nguồn liên kết, khóa định danh phải được thiết kế lại phù hợp.
5. Dữ liệu CDC có thể được nạp nhưng chưa đủ điều kiện công bố; khi đó cut-off phải dùng mốc **đã xử lý hợp lệ hoặc snapshot được xuất bản**, không dùng giờ nhận raw như thể mọi kiểm tra đã hoàn tất.
6. Truy vấn minh họa giả định một dòng là **một đơn toàn phần**. Nếu nguồn là **dòng đơn hàng**, cần xác định hạt dữ liệu và cách đếm mã đơn duy nhất riêng.

### 9.1. Upsert trạng thái hiện hành theo quy tắc phiên bản

Một thuật toán cập nhật có thể diễn đạt bằng mã giả:

~~~text
for each validated event e:
    key = (e.source_system, e.order_id)
    current = current_state.get(key)

    if current exists and e.source_version < current.source_version:
        record_stale_event(e)
        continue

    if current exists and e.source_version == current.source_version:
        if same_payload_or_same_event(e, current):
            record_replay(e)
        else:
            quarantine_conflicting_version(e)
        continue

    if e.operation == "D":
        current_state.upsert(
            key, source_version=e.source_version, is_deleted=true,
            business_date=e.business_date, net_amount=null
        )
    else:
        current_state.upsert(
            key, source_version=e.source_version, is_deleted=false,
            business_date=e.business_date, net_amount=e.net_amount_kvnd,
            status=e.status
        )

    mark_impacted_periods_for_recalculation(key, previous=current, new=event)
commit_state_and_progress_consistently()
~~~

Đây là **mã giả mô tả nguyên lý**, không phải đoạn chương trình chạy ngay. Trong hệ thống thực tế, các bước kiểm tra phiên bản và ghi trạng thái phải an toàn trước cạnh tranh đồng thời; nếu hai worker xử lý cùng khóa song song mà không có khóa hoặc điều kiện cập nhật nguyên tử, phiên bản cũ vẫn có thể ghi đè phiên bản mới.

## 10. Vận hành cập nhật báo cáo với các công cụ BI

Các công cụ hiển thị không nên tự giải quyết mọi khác biệt của luồng CDC theo những cách riêng, vì dễ tạo KPI không khớp nhau.

| Công cụ | Vai trò phù hợp sau tích hợp | Kiểm soát cần có |
|---|---|---|
| **Excel** | Đối soát các bản xuất theo cut-off, bảng chênh lệch trước/sau, báo cáo nhỏ từ bảng current state đã chuẩn hóa | Không cộng các dòng raw CDC như giao dịch độc lập; giữ ngày dữ liệu và phiên bản xuất |
| **Power BI** | Xây semantic model và measure từ bảng fact/dimension đã xử lý update/delete; báo cáo theo kỳ | Theo dõi thời điểm refresh, partition làm mới lại, tính nhất quán khi nguồn sửa dữ liệu lịch sử |
| **Tableau** | Khám phá khác biệt dữ liệu giữa các lần công bố, xây dashboard từ nguồn chuẩn hóa | Kiểm tra extract/live có nhận được bản sửa/xóa, tránh giữ trạng thái cũ sau làm mới |
| **Looker** | Định nghĩa KPI dùng chung trong LookML trên kho dữ liệu đã đảm bảo ngữ nghĩa trạng thái và lịch sử | Quản trị quan hệ, phép đo và chính sách lọc bản ghi bị xóa/thay đổi theo cut-off |

Ví dụ, nếu pipeline dùng **incremental refresh theo ngày mới** nhưng nguồn sửa một đơn thuộc **ngày cũ**, chỉ làm mới partition hôm nay có thể không cập nhật tổng doanh thu ngày cũ. Cần chính sách **phát hiện partition bị ảnh hưởng và làm mới lại**, hoặc thiết kế dữ liệu cho phép cập nhật đúng bảng đích theo khóa.

Nếu dashboard phải tái hiện số tại thời điểm kỳ trước đã công bố, nguồn BI nên cung cấp **release_version/as_of** hoặc bảng snapshot lịch sử phù hợp. Một bảng current state sẽ không trả lời được “ban lãnh đạo đã nhìn thấy gì lúc 09:00 hôm qua?”.

## 11. Giám sát và đối soát chất lượng đồng bộ

Một pipeline đạt kỹ thuật nhưng chưa đạt kỳ vọng kinh doanh nếu thiếu dữ liệu âm thầm hoặc KPI không khớp. Nên đo ít nhất:

| Chỉ số/kiểm tra | Cách hiểu | Phản ứng khi bất thường |
|---|---|---|
| **Source-to-target lag** | Khoảng cách từ thay đổi nguồn đến lúc trạng thái đó sẵn sàng trên BI | Kiểm tra nguồn, hàng đợi, pipeline và lịch công bố |
| **Backlog/offset lag** | Số sự kiện còn chờ hoặc khoảng cách đến checkpoint nguồn | Tăng giám sát, điều tra tắc nghẽn, nguy cơ hết hạn log |
| **Duplicate/replay count** | Số sự kiện bị nhận lại nhưng không thay trạng thái | Kiểm tra retry tăng bất thường; đảm bảo KPI không tăng |
| **Stale/out-of-order count** | Số sự kiện cũ hơn phiên bản đang áp dụng | Kiểm tra thứ tự, cấu hình phân vùng và hợp đồng nguồn |
| **Delete ratio** | Tỷ lệ bản ghi nguồn bị xóa/đánh dấu xóa | Cảnh báo nếu tăng đột biến, xác minh không phải lỗi đồng bộ |
| **Schema/validation errors** | Sự kiện thiếu khóa, sai kiểu, xung đột phiên bản | Cách ly, tránh tiến checkpoint bỏ qua dữ liệu cần xử lý |
| **Reconciliation difference** | Chênh lệch số đơn và doanh thu giữa nguồn với trạng thái đích cùng cut-off/phạm vi | Điều tra bản ghi thiếu, trùng, đổi kỳ, chênh lệch trạng thái |
| **Affected periods** | Số ngày/kỳ đã đóng bị cập nhật | Kiểm soát phát hành lại và thông báo thay đổi KPI |
| **Snapshot completeness** | Có đủ phạm vi, partition và số bản ghi nguồn không | Không suy ra DELETE khi ảnh chụp chưa hoàn chỉnh |

**Đối soát phải cùng mốc và định nghĩa**: cùng nguồn, phạm vi khóa, trạng thái nghiệp vụ, múi giờ, thời điểm cắt dữ liệu và quy tắc loại bản xóa. Một báo cáo nguồn được chạy lúc 11:00 không nhất thiết khớp snapshot đích được chốt lúc 09:00; trước khi kết luận lỗi, cần xác nhận **as-of** của hai bên.

### 11.1. Quy trình khi phát hiện sự cố đồng bộ

1. Xác định phạm vi: hệ thống nguồn, loại bản ghi, kỳ nghiệp vụ và những dashboard chịu ảnh hưởng.
2. Kiểm tra checkpoint, backlog, chất lượng log/snapshot và xem đã nhận được đầy đủ sự kiện chưa.
3. So sánh lịch sử thay đổi theo khóa: bản cuối tại nguồn, bản cuối đã áp dụng, tombstone, sự kiện bị cách ly, replay.
4. Khắc phục rồi **chạy bù idempotent** trong phạm vi cần thiết; kiểm soát thứ tự và tránh tạo trùng.
5. Tái tính kỳ bị ảnh hưởng, đối soát tổng, ghi chênh lệch so với báo cáo đã công bố.
6. Nếu kỳ đã khóa, theo quy trình duyệt/phát hành điều chỉnh thay vì âm thầm cập nhật số chính thức.
7. Ghi nguyên nhân, cách phòng ngừa và bằng chứng kiểm tra sau xử lý.

Cần có người chịu trách nhiệm ở cả **nguồn nghiệp vụ** và **đường ống dữ liệu**; chỉ kỹ sư tích hợp thường không đủ thẩm quyền quyết định liệu một DELETE có nghĩa là hủy doanh thu kế toán hay chỉ xóa bản nhập sai.

## 12. Bộ tiêu chí kiểm thử thực hành

| Mã | Điều kiện thử | Kết quả kỳ vọng |
|---|---|---|
| **TC-01** | Nhận mới O104 v1 sau mốc T0 | O104 xuất hiện trong báo cáo ngày nghiệp vụ 04/11 khi tái tính T1 |
| **TC-02** | Nhận O102 v2 giá trị 750 sau O102 v1 giá trị 800 | Trạng thái O102 là 750; không cộng thêm 750 |
| **TC-03** | Nhận DELETE O103 v2 | O103 không còn trong KPI vận hành hiện hành; giữ dấu phiên bản chống hồi sinh |
| **TC-04** | Nhận lại sự kiện O104 v1 y hệt | Tổng doanh thu và số đơn không đổi |
| **TC-05** | Nhận O102 v1 sau O102 v2 | O102 vẫn có phiên bản 2, giá trị 750 |
| **TC-06** | Nhận hai payload khác nhau cùng khóa/phiên bản | Cách ly xung đột, không chọn ngẫu nhiên |
| **TC-07** | Nhận lại O103 v1 sau DELETE v2 | O103 không tự xuất hiện lại |
| **TC-08** | Dừng tiến trình sau khi ghi đích nhưng trước checkpoint | Chạy lại an toàn, không nhân đôi hoặc mất thay đổi |
| **TC-09** | Source update đổi business_date từ 04/11 sang 05/11 | Tái tính cả ngày 04/11 và 05/11 |
| **TC-10** | Snapshot mới thiếu một phần dữ liệu nguồn | Không suy ra hàng loạt DELETE khi snapshot chưa đủ |
| **TC-11** | Nguồn xóa vật lý nhưng chỉ có truy vấn `updated_at` | Báo hạn chế cơ chế; không tuyên bố đã đồng bộ xóa nếu không có log/đối soát |
| **TC-12** | Tính KPI ở T0 và T1 trên lịch sử thay đổi mục 8 | T0: 3 đơn, 2.400; T1: 3 đơn, 2.150 nghìn đồng |

Với mỗi ca, cần lưu **dữ liệu trước/sau, mốc nguồn và đích, phiên bản, cut-off, kết quả kỳ vọng/thực tế, log và trạng thái PASS/FAIL**. Các phép kiểm số liệu nên chạy trên dữ liệu đã được xác nhận ngữ nghĩa nghiệp vụ, không chỉ đếm số thông điệp CDC.

## 13. Bài tập vận dụng

Giả sử bộ phận BI tổng hợp **doanh thu thuần của các đơn hợp lệ hiện hành** trong ngày **08/11/2026**, múi giờ **Asia/Ho_Chi_Minh**. Mỗi mã đơn đại diện cho một đơn, đơn vị doanh thu là **nghìn đồng**. Nguồn cấp phiên bản tăng theo từng mã đơn; UPDATE mang giá trị thay thế; DELETE loại bản ghi khỏi báo cáo vận hành và cần giữ tombstone. Mọi sự kiện đều thuộc ngày nghiệp vụ 08/11.

**Tại 09:00 ngày 09/11**, kho đã có:

| Mã đơn | Phiên bản | Trạng thái | Doanh thu thuần |
|---|---:|---|---:|
| P01 | 1 | Còn hiệu lực | 900 |
| P02 | 1 | Còn hiệu lực | 600 |
| P03 | 1 | Còn hiệu lực | 200 |

Từ **09:00 đến 10:00**, kho nhận theo thứ tự sau:

| Sự kiện | Mã đơn | Phiên bản | Thao tác | Giá trị mới | Ghi chú |
|---|---|---:|---|---:|---|
| A | P04 | 1 | I | 500 | Đơn mới đến trễ |
| B | P02 | 2 | U | 550 | Điều chỉnh giá trị đơn |
| C | P03 | 2 | D | — | Đơn nhập nhầm bị xóa |
| D | P02 | 1 | I | 600 | Bản cũ gửi lại |
| E | P04 | 1 | I | 500 | Sự kiện A được gửi lại |

**Yêu cầu:**

1. Tính số đơn và doanh thu lúc 09:00; tính lại lúc 10:00; trình bày từng thành phần chênh lệch.
2. Cho biết pipeline nên làm gì với sự kiện D và E; vì sao không thể dùng quy tắc “bản nhận cuối là bản đúng”?
3. Nếu sau 10:00 lại nhận P03 phiên bản 1, chuyện gì xảy ra nếu bảng current state đã xóa sạch P03 mà không giữ tombstone?
4. Nêu một cách phát hiện xóa vật lý khi nguồn chỉ xuất snapshot đầy đủ, và điều kiện để việc “khóa biến mất” được xem là DELETE.
5. Một báo cáo Excel đã xuất lúc 09:00 và một dashboard Power BI mới làm tươi lúc 10:00 hiển thị hai tổng khác nhau. Nêu các trường metadata tối thiểu giúp giải thích chênh lệch.
6. Viết hai kiểm thử phục hồi sau sự cố để chứng minh pipeline có thể chạy lại và không làm thay đổi KPI sai.

### Gợi ý tự đối chiếu

- **Lúc 09:00:** 3 đơn; doanh thu **900 + 600 + 200 = 1.700** nghìn đồng.
- **Lúc 10:00:** P01 900, P02 v2 550, P04 v1 500; P03 đã xóa. **3 đơn**, tổng **1.950** nghìn đồng. Chênh lệch **+500 − 50 − 200 = +250**; sự kiện D và E góp **0**.
- D là P02 v1 đến sau P02 v2, phải bỏ qua như bản cũ; E là replay của A, không cộng thêm.
- Nếu không giữ tombstone P03 v2, P03 v1 có thể bị nhận lại như INSERT và hồi sinh sai. Cần giữ dấu phiên bản hoặc cơ chế lịch sử tương đương trong phạm vi chính sách lưu trữ.
- So sánh snapshot chỉ phát hiện xóa khi **hai bản đầy đủ, cùng phạm vi, có khóa ổn định**; một bản xuất thiếu dữ liệu không đủ để kết luận xóa.
- Hai báo cáo cần ghi **ngày nghiệp vụ/kỳ, as-of/cut-off, thời điểm refresh, trạng thái dữ liệu và phiên bản phát hành** để lý giải khác biệt.
- Kiểm thử phù hợp gồm phát lại cùng batch không làm tăng số liệu; dừng sau ghi đích trước checkpoint rồi khởi động lại mà vẫn cho đúng tổng **1.950**.

## 14. Ghi nhớ

Tích hợp dữ liệu BI phải phản ánh **trạng thái nghiệp vụ đúng của từng thực thể**, dù nguồn gửi bản ghi muộn, sửa, xóa hay phát lại. Hãy quản lý **khóa nghiệp vụ, thứ tự phiên bản, tombstone, lịch sử, checkpoint và kỳ bị ảnh hưởng** ngay tại tầng dữ liệu dùng chung. Dùng full load, incremental, CDC hay snapshot theo khả năng thực tế của nguồn; không suy ra DELETE từ một bản xuất chưa đầy đủ và không tin rằng thời điểm nhận mới nhất luôn là phiên bản đúng nhất. Nhờ xử lý idempotent, đối soát có cut-off và công bố nguồn dữ liệu đã chuẩn hóa, báo cáo trên Excel, Power BI, Tableau hoặc Looker mới duy trì được số liệu nhất quán và có thể giải thích khi phát sinh thay đổi.
