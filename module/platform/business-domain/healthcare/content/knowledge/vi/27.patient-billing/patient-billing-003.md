# Thời điểm ghi nhận khoản phí theo trạng thái thực hiện dịch vụ

> **Trọng tâm bài học:** Xác định mốc ghi phí cho từng lần thực hiện từ sự kiện hành chính, thay vì suy ra từ lịch hẹn, trạng thái lượt khám hoặc số tiền đã nhận. **Nguyên tắc cốt lõi:** Tách vòng đời thực hiện, vòng đời dòng phí và vòng đời thanh toán; một căn cứ tính phí chỉ có một dòng gốc hiệu lực, còn mọi thay đổi phải truy được phiên bản và phê duyệt.

## Mục tiêu học tập

- **Phân biệt** hồ sơ, lịch hẹn, lượt khám, yêu cầu, lần thực hiện và phiên bản kết quả khi xác định căn cứ tính phí.
- **Lập** bảng quyết định cho ít nhất sáu trạng thái hành chính, chỉ rõ khi nào giữ dự kiến, ghi phí hoặc chuyển chờ đối chiếu.
- **Kiểm chứng** bốn loại mốc thời gian để chọn đúng phiên bản giá trong trường hợp sự kiện đến muộn hoặc sai thứ tự.
- **Tính toán** phí ròng, trách nhiệm từng bên, tiền nhận ròng và nghĩa vụ hoàn của một ca giả lập mà không cộng trùng.
- **Thiết kế** tiêu chí nghiệm thu cho bản tin gửi lại, hủy sau tạm thu, sửa kết quả và quyền xử lý ngoại lệ.

> **Phạm vi bài học:** Phân tích vận hành viện phí trong cơ sở y tế, với dữ liệu và mức phí hoàn toàn giả lập. “Ghi nhận phí” trong bài là đưa một dòng phí đủ điều kiện vào sổ theo dõi nghiệp vụ của hệ thống. Khái niệm này không thay thế quy định ghi nhận doanh thu, chứng từ thuế, hợp đồng bảo hiểm hay quy trình thu tiền thực tế. Các sự kiện hoàn tất dịch vụ là đầu vào hành chính đã được bộ phận có thẩm quyền xác nhận; bài không xác định cách thực hiện, đánh giá chuyên môn, chẩn đoán hoặc điều trị.

## 1. Vấn đề cần giải quyết

Một lượt khám có thể đồng thời chứa dịch vụ mới yêu cầu, dịch vụ đang thực hiện, dịch vụ đã có xác nhận hoàn tất và dịch vụ đã hủy. Nếu viện phí chỉ nhìn trạng thái chung “lượt khám đang mở” hoặc “đã kết thúc”, hệ thống dễ bỏ sót phí, ghi phí sớm hoặc ghi lặp.

Câu hỏi đúng cho từng dòng dịch vụ là:

- Sự kiện nghiệp vụ nào cho phép chuyển từ khoản dự kiến sang khoản phí được ghi nhận?
- Ai hoặc hệ thống nguồn nào chịu trách nhiệm xác nhận sự kiện đó?
- Điều kiện nào khiến dòng phí phải chờ rà soát?
- Khi hủy, sửa hoặc nhận sự kiện muộn, cần điều chỉnh dòng phí, dòng tiền hay cả hai?
- Bao nhiêu thuộc trách nhiệm đã xác nhận của người bệnh, bên bảo hiểm hoặc bên chi trả khác, và bao nhiêu thực sự đã được thu?

Kiến thức BA nền tảng như cách viết yêu cầu hay dựng bảng quyết định đã có trong BUSINESS_ANALYSIS. Ở đây, trọng tâm là ý nghĩa của trạng thái và bằng chứng ghi phí trong vận hành y tế.

## 2. Phân biệt đúng đối tượng trước khi chọn thời điểm

| Đối tượng | Ý nghĩa trong ca giả lập | Quan hệ với khoản phí |
|---|---|---|
| Hồ sơ người bệnh `NB-27` | Định danh chủ thể và các liên kết hồ sơ | Không tự tạo phí khi tạo hoặc cập nhật hồ sơ |
| Lịch hẹn `LH-27` | Kế hoạch đến cơ sở vào một khung thời gian | Chỉ là kế hoạch; không chứng minh dịch vụ đã hoàn tất |
| Lượt khám `LK-27` | Ngữ cảnh tiếp nhận và tập hợp nghiệp vụ của một lần đến | Gom các yêu cầu, phí và phân bổ liên quan; không thay thế trạng thái của từng dịch vụ |
| Yêu cầu/chỉ định dịch vụ `YC-A` | Dòng công việc được cho phép theo quy trình của cơ sở | Có thể tạo một khoản dự kiến; chưa mặc nhiên được ghi phí |
| Lần thực hiện `TH-A1` | Một lần thực hiện được định danh riêng dưới `YC-A` | Là căn cứ liên kết sự kiện xác nhận hành chính với dòng phí |
| Kết quả `KQ-A`, phiên bản 1, 2 | Đầu ra có quản lý phiên bản và quyền truy cập | Không phải mỗi phiên bản là một lần cung cấp dịch vụ mới |
| Dòng phí `PH-A` | Số tiền nghiệp vụ được xác định theo quy tắc | Có trạng thái, phiên bản quy tắc, liên kết nguồn và lịch sử điều chỉnh riêng |
| Khoản thu/hoàn `TT-01`, `HT-01` | Tiền nhận hoặc tiền trả lại và việc phân bổ | Không chứng minh dịch vụ hoàn tất, cũng không thay thế dòng phí |

Một hồ sơ có nhiều lịch hẹn và lượt khám. Một lượt khám có nhiều yêu cầu; một yêu cầu có thể có nhiều lần thực hiện nếu mô hình nghiệp vụ cho phép. Vì vậy, khóa chống ghi trùng không thể chỉ là “người bệnh + ngày + mã dịch vụ”.

**Ví dụ:** Người dùng đặt trùng hai lịch hẹn không có nghĩa là đã phát sinh hai khoản phí. Ngược lại, hai lần thực hiện hợp lệ được xác nhận riêng cũng không được tự động gộp chỉ vì cùng mã dịch vụ. Bộ phận vận hành phải xác định bản chất trùng trước khi xử lý tài chính.

## 3. Ba vòng đời cần quản lý độc lập

### 3.1. Vòng đời thực hiện dịch vụ

Bài sử dụng các nhãn nội bộ phục vụ mô phỏng:

1. `DU_KIEN`: dịch vụ mới được dự kiến.
2. `DA_YEU_CAU`: đã có yêu cầu hợp lệ.
3. `DANG_THUC_HIEN`: có thông báo bắt đầu theo dõi hành chính.
4. `DA_XAC_NHAN_HOAN_TAT`: nguồn được ủy quyền xác nhận hoàn tất theo hợp đồng sự kiện của hệ thống.
5. `DA_HUY`: có xác nhận hủy và phạm vi hủy.
6. `CAN_RA_SOAT`: thiếu hoặc mâu thuẫn bằng chứng hành chính.

Các nhãn này không phải hướng dẫn đánh giá chuyên môn. Hệ thống viện phí không tự suy ra hoàn tất từ nội dung kết quả, số lần mở màn hình hoặc việc đã thu đủ tiền.

### 3.2. Vòng đời dòng phí

| Trạng thái nội bộ | Ý nghĩa | Cách hiển thị tổng tiền |
|---|---|---|
| `DU_KIEN` | Có thông tin ước tính nhưng chưa đạt mốc ghi phí | Tách riêng tổng dự kiến |
| `CHO_DOI_CHIEU` | Có sự kiện nhưng thiếu giá, số lượng hoặc bằng chứng hợp lệ | Hiển thị giá trị đang rà soát nếu có; không nhập vào tổng phí đã ghi |
| `DU_DIEU_KIEN` | Các điều kiện của quy tắc đã đạt | Đưa vào hàng chờ ghi nhận; chưa coi thao tác ghi thành công |
| `DA_GHI_NHAN` | Dòng phí đã được lưu thành công cùng tham chiếu sự kiện | Cộng vào tổng phí đã ghi nhận |
| `KHONG_GHI_PHI` | Không phát sinh khoản phí theo quy tắc của ca | Có lý do; phân biệt với thiếu giá |
| `DA_DIEU_CHINH` | Có bản ghi điều chỉnh liên kết dòng gốc | Tổng lấy giá trị ròng, không xóa lịch sử |

`DU_DIEU_KIEN` và `DA_GHI_NHAN` được tách để nhận biết trường hợp đã kiểm tra xong nhưng thao tác lưu bị lỗi. Một lần thử lại phải hoàn tất đúng một lần, không sinh dòng mới.

### 3.3. Vòng đời thanh toán

Tiền có thể được nhận trước, phân bổ sau, hoàn lại một phần hoặc đang chờ xử lý. Dữ liệu tối thiểu cần tách:

- Tiền đã nhận thực tế, theo từng bên nộp và giao dịch.
- Tiền đã phân bổ cho trách nhiệm thanh toán được xác nhận.
- Tiền chưa phân bổ.
- Nghĩa vụ hoàn đã được duyệt nhưng chưa chi.
- Tiền đã hoàn thành công.
- Phần trách nhiệm của từng bên chưa được thanh toán.

Không dùng một cờ `da_thanh_toan` chung để thay tất cả các trạng thái này. Đã thu tiền trước không làm dòng phí dự kiến thành phí đã ghi nhận; đã ghi nhận phí cũng không có nghĩa là tiền đã về.

## 4. Quy tắc ghi phí minh họa và ranh giới áp dụng

Để phân tích nhất quán, toàn bộ ca trong bài dùng **quy tắc giả lập `PC-FEE-01`, phiên bản 1**:

> Một dòng phí chỉ được ghi khi có sự kiện xác nhận hoàn tất hành chính hợp lệ cho đúng lần thực hiện; có giá và đơn vị tính đã được phê duyệt theo phiên bản áp dụng; số lượng được xác nhận; không có hủy hoặc tranh chấp chưa xử lý làm vô hiệu căn cứ ghi nhận; và không tồn tại dòng ghi nhận hiệu lực cho cùng căn cứ tính phí.

Trong mô hình này, “căn cứ tính phí” gồm cơ sở phát sinh, mã lần thực hiện và mã cấu phần phí. Nếu một dịch vụ chỉ có một cấu phần thì mã cấu phần vẫn được xác định rõ. Phiên bản giá và phiên bản quy tắc là thuộc tính truy vết, không được dùng làm lý do tạo thêm một khoản phí gốc cho cùng căn cứ.

Quy tắc còn quy định:

- Chưa đạt mốc xác nhận hoàn tất thì chỉ theo dõi dự kiến, kể cả đã tạm thu.
- Không có phí hủy, phí vắng hẹn hoặc phí dở dang trong ca giả lập này. Không được tự thêm các khoản đó.
- Không tự chia phí theo tỷ lệ tiến độ. Nếu muốn hỗ trợ từng phần, cần một quy tắc khác được phê duyệt, nêu đơn vị có thể tính và giới hạn số lượng.
- Trách nhiệm từng bên được lưu theo phiên bản riêng. Khi chưa có căn cứ phân bổ được xác nhận, đánh dấu chờ phân bổ; không tự dồn phần đang tranh chấp sang người bệnh.
- Sau ghi nhận, sai sót được xử lý bằng yêu cầu điều chỉnh có phê duyệt. Không sửa đè số tiền gốc đã được dùng trong đối chiếu.

Đây là lựa chọn thiết kế để học phân tích, không phải quy định phổ quát của các cơ sở y tế. Khi khảo sát một cơ sở thật, BA cần xác nhận chính sách đã được bộ phận nghiệp vụ, tài chính và các bên liên quan phê duyệt, thay vì lấy ví dụ này làm căn cứ thu tiền.

### Bảng quyết định theo trạng thái và sự kiện

| Trạng thái/sự kiện đầu vào | Điều kiện bổ sung | Quyết định về phí trong ca | Quyết định về tiền |
|---|---|---|---|
| Tạo lịch hẹn hoặc tiếp nhận | Chưa có xác nhận hoàn tất | Không ghi phí thực hiện; có thể lập dự kiến | Nếu nhận tiền trước, theo dõi riêng |
| Yêu cầu hợp lệ | Đã xác định mã dịch vụ | Lập/cập nhật dự kiến | Không tự đánh dấu đã thu |
| Bắt đầu thực hiện | Chưa đạt mốc theo quy tắc | Giữ dự kiến | Không tự phân bổ hết tạm thu |
| Xác nhận hoàn tất | Đủ bằng chứng, giá, số lượng, không xung đột | Ghi nhận đúng một lần | Chỉ phân bổ theo trách nhiệm đã được xác nhận |
| Xác nhận hoàn tất nhưng thiếu giá | Không có phiên bản giá hợp lệ | Chờ đối chiếu; không coi thiếu giá là giá 0 | Không dùng tiền tạm thu để che thiếu dữ liệu |
| Hủy trước mốc ghi phí | Hủy hợp lệ, không có hoàn tất mâu thuẫn | Đóng dự kiến, phí thực hiện bằng 0 | Xét tiền chưa phân bổ và luồng hoàn theo phê duyệt |
| Hủy yêu cầu sau khi đã ghi phí | Chưa xác định ảnh hưởng đến căn cứ gốc | Mở hồ sơ rà soát, chưa tự xóa phí | Chưa tự chi hoàn |
| Duyệt đảo phí do căn cứ gốc sai | Có dòng gốc, lý do, số tiền và người duyệt | Ghi dòng điều chỉnh liên kết dòng gốc | Nếu dẫn tới dư tiền, lập nghĩa vụ hoàn riêng |
| Sửa kết quả, có phiên bản mới | Không có thay đổi căn cứ phí được phê duyệt | Không tự tạo thêm hoặc giảm phí | Không tự thu/hoàn thêm |
| Nhận lại sự kiện đã xử lý | Cùng định danh sự kiện hoặc cùng căn cứ đã ghi | Trả kết quả đã xử lý; không cộng thêm | Không lặp phân bổ tiền |
| Kết thúc lượt khám | Còn dòng chờ đối chiếu | Đưa vào danh sách ngoại lệ | Không ép “đã thanh toán đủ” để đóng màn hình |

Hủy yêu cầu thực hiện, hủy dòng chứng từ và đảo khoản phí là ba hành động khác nhau. Chẳng hạn, việc đổi trạng thái lịch hẹn thành hủy không đủ quyền xóa dòng phí của một lần thực hiện khác đã có căn cứ hợp lệ.

## 5. Bốn mốc thời gian không nên nhập làm một

| Mốc | Ví dụ giả lập | Mục đích |
|---|---|---|
| `effective_at` | Thời điểm sự kiện hoàn tất có hiệu lực theo nguồn được ủy quyền | Xác định trình tự nghiệp vụ và tra chính sách phù hợp |
| `received_at` | Thời điểm hệ thống viện phí nhận sự kiện | Theo dõi chậm truyền, sự kiện đến muộn |
| `posted_at` | Thời điểm lưu thành công dòng phí hoặc điều chỉnh | Theo dõi thao tác ghi nhận thực tế |
| Khoảng hiệu lực quy tắc/giá | Phiên bản 1 có hiệu lực trong khoảng đã phê duyệt | Giải thích vì sao dùng một mức phí cụ thể |

Trong `PC-FEE-01`, phiên bản giá được tra theo `effective_at` của xác nhận hoàn tất, không theo lúc máy nhận bản tin. Cần lưu cả phiên bản đã chọn. Đây là giả định của ca; không mặc định mọi cơ sở đều chọn cùng mốc.

**Sự kiện đến muộn:** Xác nhận có hiệu lực ở ngày D nhưng được nhận ở D+1. Hệ thống lưu đủ hai ngày, không đổi ngày xảy ra thành D+1 để làm đẹp báo cáo. Nếu phạm vi đối chiếu của D đã khóa, tạo ngoại lệ cho người được phân quyền; không tự lùi ngày ghi hoặc mở lại kỳ. Cách phản ánh trên sổ tài chính bên ngoài thuộc chính sách riêng, ngoài phạm vi bài.

**Sự kiện đến sai thứ tự:** Bản tin hoàn tất đến sau bản tin hủy. Không dùng quy tắc “bản tin đến sau thắng”. Phải đối chiếu phiên bản nguồn, mốc hiệu lực, liên kết sự kiện bị thay thế và quyền xác nhận. Nếu chưa phân giải được, giữ `CHO_DOI_CHIEU`, chưa tạo phí mới hoặc chi hoàn chỉ vì thứ tự nhận.

Một bảng phí nên cho phép xem “phát sinh có hiệu lực trong ngày”, “thực tế ghi nhận trong ngày” và “ngoại lệ đang chờ”. Cả ba có thể khác nhau hợp lệ, nhưng phải giải thích được bằng các dòng dữ liệu cụ thể.

## 6. Luồng xử lý sự kiện và điểm kiểm soát

```mermaid
flowchart TD
    A["Nhận sự kiện hành chính"] --> B{"Nguồn, quyền và tham chiếu hợp lệ?"}
    B -- Không --> H["Giữ ngoại lệ để đối chiếu"]
    B -- Có --> C{"Đã xử lý cùng sự kiện hoặc căn cứ phí?"}
    C -- Có --> R["Trả tham chiếu đã có, không cộng lặp"]
    C -- Không --> D{"Đạt mốc ghi phí theo quy tắc?"}
    D -- Chưa --> P["Theo dõi dự kiến hoặc xử lý hủy"]
    D -- Có --> E{"Đủ giá, lượng và không xung đột?"}
    E -- Không --> H
    E -- Có --> F["Ghi dòng phí và dấu vết xử lý cùng giao dịch dữ liệu"]
    F --> G["Đối chiếu phân bổ trách nhiệm và tiền riêng"]
    H --> I["Người có thẩm quyền xử lý ngoại lệ"]
```

### 6.1. Trước khi ghi

1. Kiểm tra sự kiện thuộc đúng cơ sở, hồ sơ, lượt khám, yêu cầu và lần thực hiện.
2. Xác nhận nguồn gửi được phép xác nhận loại sự kiện đó. Tài khoản thu ngân không được tạo sự kiện hoàn tất để mở khóa thu tiền.
3. Kiểm tra bản tin trùng và căn cứ tính phí đã có. Hai mã sự kiện khác nhau vẫn có thể cùng phản ánh một lần hoàn tất.
4. Đọc trạng thái hiệu lực từ nguồn và các ngoại lệ đang mở, thay vì chỉ đọc nhãn tổng hợp trên giao diện.
5. Chọn quy tắc, giá, đơn vị và số lượng hợp lệ. Giá 0 được phê duyệt phải có mã lý do; dữ liệu giá bị thiếu phải có trạng thái chờ.
6. Lưu phí với liên kết sự kiện và kết quả xử lý có tính nguyên tử: hoặc cả hai thành công, hoặc không bên nào được coi là hoàn tất.

### 6.2. Sau khi ghi

- Kiểm tra tổng phí của dòng và phần trách nhiệm các bên có khớp theo cùng phiên bản phân bổ.
- Chỉ phân bổ khoản tiền đang sẵn có và đúng phạm vi được phép sử dụng.
- Nếu trách nhiệm bảo hiểm đã xác nhận là 180.000 nhưng mới nhận 80.000, vẫn thể hiện 100.000 còn chờ thanh toán, không đổi thành trách nhiệm của người bệnh.
- Gửi dòng thiếu căn cứ, thiếu phân bổ hoặc chênh lệch vào danh sách công việc có người phụ trách.
- Nếu gửi tiếp sang hệ thống khác thất bại sau khi đã ghi thành công, lần gửi lại phải giữ mã dòng gốc. Không phát sinh thêm phí vì lỗi truyền.

### 6.3. Điều chỉnh thay cho xóa dấu vết

Yêu cầu điều chỉnh cần nêu dòng gốc, sự kiện làm thay đổi căn cứ, số tiền tăng/giảm đề nghị, ảnh hưởng đến phân bổ, trạng thái chứng từ liên quan và lý do. Người phê duyệt xem cả tác động sau điều chỉnh trước khi cho áp dụng.

Điều chỉnh phí và hoàn tiền là hai bước có tham chiếu lẫn nhau nhưng độc lập về kết quả. Một yêu cầu hoàn đang chờ không được trình bày thành “đã hoàn”. Một giao dịch hoàn lỗi có thể được thử lại với cùng mã nghĩa vụ hoàn, nhưng không tạo nghĩa vụ mới cho mỗi lần thử.

Nếu chứng từ đã được phát hành, việc sửa/điều chỉnh chứng từ phải theo quy trình được phê duyệt của cơ sở. Ví dụ học tập không quyết định cách xử lý chứng từ pháp lý thực tế.

## 7. Dữ liệu tối thiểu và quyền truy cập

### 7.1. Các trường cần truy vết

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Định danh | Mã dòng phí; mã cơ sở; mã hồ sơ tham chiếu; lượt khám; yêu cầu; lần thực hiện; cấu phần phí |
| Sự kiện | Mã sự kiện; hệ thống nguồn; phiên bản nguồn; loại sự kiện; sự kiện gốc nếu có sửa/thay thế |
| Thời gian | Mốc hiệu lực, mốc nhận, mốc ghi nhận; múi giờ hoặc độ lệch được chuẩn hóa |
| Căn cứ tính | Quy tắc và phiên bản; giá và phiên bản; số lượng; đơn vị; tiền tệ; lý do giá 0 nếu có |
| Trách nhiệm | Phiên bản phân bổ; bên chịu; số tiền xác nhận; phần chờ phân bổ và lý do |
| Điều chỉnh | Dòng gốc; số tiền điều chỉnh; lý do; người đề nghị/duyệt; mốc phê duyệt |
| Thanh toán | Khoản thu/hoàn; bên nộp/nhận; phân bổ; trạng thái thành công hoặc đang chờ |

Không cần sao chép nội dung kết quả chuyên môn vào sổ phí. Trong bài, liên kết `KQ-A` và phiên bản đủ để minh họa truy vết; quyền đọc nội dung kết quả được kiểm tra độc lập.

### 7.2. Phân quyền theo việc cần làm

| Vai trò | Quyền cần có trong ca | Quyền không được suy ra |
|---|---|---|
| Tiếp nhận | Đọc lịch hẹn, lượt khám và trạng thái hành chính trong phạm vi phụ trách | Không sửa căn cứ hoàn tất hoặc tự đảo phí |
| Đơn vị xác nhận hành chính | Phát sự kiện đúng loại, đúng lần thực hiện trong phạm vi được ủy quyền | Không tự sửa phiên bản giá hoặc tự duyệt hoàn |
| Nhân sự viện phí | Đọc căn cứ phí tối thiểu, rà soát dòng chờ, đề nghị điều chỉnh | Không được sửa kết quả để hợp thức hóa phí |
| Thu ngân | Ghi giao dịch tiền và phân bổ đã được cho phép | Không tự xác nhận dịch vụ hoàn tất |
| Người duyệt điều chỉnh/hoàn | Kiểm tra hồ sơ đề nghị và duyệt trong hạn mức được giao | Không xóa lịch sử dòng gốc hoặc tự duyệt khi quy tắc yêu cầu tách người |
| Người đối chiếu/kiểm tra | Xem lịch sử phí, phân bổ và giao dịch trong phạm vi cần thiết | Không mặc nhiên có quyền xem toàn bộ hồ sơ chuyên môn |
| Bên chi trả | Nhận phần dữ liệu phục vụ nghĩa vụ của mình theo phạm vi đã được phép | Không xem các lượt khám và giao dịch ngoài phạm vi đó |

Sau khi gộp hai hồ sơ trùng, quyền truy cập phải được tính lại theo định danh đã phê duyệt. Gộp hồ sơ không tự mở rộng quyền xem toàn bộ lịch sử cho mọi người dùng đã có quyền trên một trong hai hồ sơ cũ.

## 8. Sản phẩm mẫu: tạm thu trước, ghi phí sau, hủy và hoàn

### 8.1. Dữ kiện và chính sách của ca

Mọi mã và số tiền sau đều giả lập, đơn vị VND. Không tính thuế, phụ phí, giảm giá, lãi hoặc khoản khác. Chỉ có hai yêu cầu trong lượt `LK-27` của hồ sơ `NB-27`:

| Yêu cầu | Lần thực hiện | Dịch vụ trừu tượng | Mức phí giả lập | Phân bổ đã xác nhận nếu đủ điều kiện ghi phí |
|---|---|---|---:|---|
| `YC-A` | `TH-A1` | `DV-A` | 300.000 | Người bệnh 120.000; bảo hiểm giả lập `BH-X` 180.000 |
| `YC-B` | `TH-B1` | `DV-B` | 200.000 | Người bệnh 200.000 |

Áp dụng `PC-FEE-01` phiên bản 1, số lượng mỗi dòng bằng 1. Bảng phân bổ đã được phê duyệt riêng cho tình huống; không suy ra tỷ lệ chi trả thực tế của bất kỳ chương trình bảo hiểm nào. Người bệnh nộp trước 500.000. Ca cho phép dùng tiền này cho phần trách nhiệm đã xác nhận của người bệnh, không tự chuyển sang trả thay bảo hiểm.

Các mốc `T0` đến `T6` thể hiện trình tự minh họa, không mô tả thời gian thực hiện chuyên môn.

Mọi xác nhận hoàn tất, hủy, phân bổ và thu/hoàn dưới đây là **đầu vào giả lập đóng**: bài chỉ kiểm tra mã, quyền nguồn và quan hệ tham chiếu, không mở hoặc đánh giá nội dung chuyên môn. Các bản ghi tiền là dữ liệu kiểm thử có sẵn; không thực hiện thu, chi hay phát hành chứng từ thật.

### 8.2. Diễn biến và tác động

| Mốc | Sự kiện | Tổng phí đã ghi nhận | Diễn giải nghiệp vụ |
|---|---|---:|---|
| `T0` | Nhận trước 500.000, cả hai yêu cầu chưa hoàn tất | 0 | Tiền nhận 500.000; chưa phân bổ 500.000; dự kiến 500.000 |
| `T1` | Nhận xác nhận hành chính hợp lệ cho `TH-A1`, sự kiện `EV-A1` | 300.000 | Ghi `PH-A` một lần; xác nhận người bệnh 120.000, `BH-X` 180.000; phân bổ 120.000 từ tiền nhận trước |
| `T2` | Duyệt hủy `YC-B` trước mốc ghi phí; không có xung đột hoàn tất | 300.000 | Đóng dự kiến 200.000 của B; không tạo phí B; 380.000 tiền chưa phân bổ được chuyển thành nghĩa vụ hoàn đã duyệt |
| `T3` | Nhận lại `EV-A1` và một bản tin khác cùng căn cứ `TH-A1` | 300.000 | Không thêm phí, không lặp phân bổ 120.000 |
| `T4` | `KQ-A` có phiên bản 2 liên kết phiên bản 1; không đổi căn cứ phí | 300.000 | Giữ liên kết phiên bản kết quả; không thu thêm vì có phiên bản mới |
| `T5` | Giao dịch hoàn 380.000 thành công | 300.000 | Đã hoàn 380.000; nghĩa vụ hoàn còn 0; tiền người bệnh giữ lại ròng 120.000 |
| `T6` | Nhận 80.000 từ `BH-X` và phân bổ đúng `PH-A` | 300.000 | Phần bảo hiểm chưa thanh toán còn 100.000 |

Tại `T2`, 380.000 đã được duyệt hoàn nhưng chưa chi. Phải chuyển số dư từ “chưa phân bổ” sang “nghĩa vụ hoàn”, không vừa giữ ở cả hai nhóm để cộng trùng số tiền có thể sử dụng. Trong bộ dữ liệu giả lập này, nhãn “giao dịch thực tế” chỉ là xác nhận mô phỏng rằng bản ghi hoàn đã thành công tại `T5`, không phải một giao dịch tiền thật.

### 8.3. Kết quả đối chiếu cuối ca

**Phí và trách nhiệm:**

- Phí A: `1 × 300.000 = 300.000`.
- Phí B: `0`, vì hủy trước mốc ghi phí theo quy tắc giả lập.
- Tổng phí ròng: `300.000`.
- Tổng trách nhiệm đã xác nhận: `120.000 + 180.000 = 300.000`.

**Tiền và số còn chờ:**

- Người bệnh: nhận 500.000, hoàn 380.000, giữ lại ròng `120.000`, bằng phần trách nhiệm của họ.
- Bảo hiểm: trách nhiệm 180.000, nhận 80.000, còn chờ `100.000`.
- Tổng tiền nhận ròng: `500.000 + 80.000 − 380.000 = 200.000`.
- Đối chiếu cuối ca: `200.000 đã nhận ròng + 100.000 chưa thanh toán = 300.000 phí ròng`.
- Tiền chưa phân bổ bằng 0; nghĩa vụ hoàn chưa chi bằng 0. Hai số 0 này là điều kiện để dùng phép đối chiếu cuối ca trên, không được áp dụng nguyên xi ở `T0` hoặc `T2`.

Hệ thống không được báo “đã thanh toán đủ” chỉ vì ban đầu đã nhận 500.000. Phần bảo hiểm 100.000 vẫn còn chờ, dù người bệnh đã hoàn tất phần trách nhiệm của mình.

### 8.4. Tiêu chí nghiệm thu trực tiếp từ ca

1. Trước `EV-A1`, tổng phí đã ghi nhận bằng 0 dù tiền đã nhận bằng 500.000.
2. Sau khi ghi `EV-A1`, truy ngược được từ `PH-A` tới `TH-A1`, `YC-A`, `LK-27`, hồ sơ và phiên bản giá/quy tắc.
3. Gửi lại cùng sự kiện hoặc gửi mã sự kiện mới cùng căn cứ không tạo phí thứ hai.
4. Hủy B không xóa A và không tự giảm khoản 180.000 bảo hiểm chịu cho A.
5. Hoàn được duyệt và hoàn thành công hiển thị khác nhau; tại `T2` chưa được báo đã hoàn tiền.
6. Phiên bản kết quả 2 không tạo lần thực hiện hoặc dòng phí mới.
7. Cuối ca, tổng phí ròng bằng 300.000, tiền nhận ròng bằng 200.000 và số bảo hiểm chưa thanh toán bằng 100.000.
8. Thu ngân không thể đổi `TH-B1` thành hoàn tất để làm số dư trên giao diện về 0.

### 8.5. Vì sao chọn thiết kế này và cách đi hết nhánh ngoại lệ

1. **Khóa theo căn cứ thực hiện, không theo lần nhận bản tin:** `EV-A1` và bản tin mã khác ở `T3` đều dẫn về `TH-A1` cùng cấu phần. Vì vậy chỉ có `PH-A`; chống trùng sự kiện đơn thuần chưa đủ.
2. **Tách ba vòng đời:** 500.000 tại `T0` không chứng minh đã phát sinh phí; 380.000 tại `T2` không chứng minh đã hoàn thành công. Nhờ đó màn hình không gắn sai nhãn đã ghi phí hoặc đã hoàn tiền.
3. **Tách trách nhiệm khỏi tiền đã nhận:** Bảo hiểm chịu 180.000 nhưng chỉ có 80.000 dữ liệu nhận thành công. Giữ 100.000 chờ ở đúng bên giúp đối chiếu được tổng 300.000 mà không chuyển trách nhiệm tùy tiện.
4. **Giữ định danh và phiên bản:** Sửa `KQ-A` thành phiên bản 2 không đổi `TH-A1`. Cách này bảo toàn liên kết kết quả mà không tạo thêm khoản phí do số lần sửa tài liệu.

**Nhánh ngoại lệ độc lập của ca:** Nếu tại `T1` chưa có phiên bản giá hợp lệ, giữ A ở `CHO_DOI_CHIEU`, chưa có dòng phí ghi nhận và chưa phân bổ 120.000. Người phụ trách nhận ngoại lệ, bổ sung tham chiếu giá đã được duyệt từ đầu vào giả lập rồi cho xử lý lại cùng căn cứ. Chỉ khi đủ điều kiện mới ghi `PH-A` một lần và tiếp tục các mốc còn lại; kết quả cuối ca trở lại đúng mục 8.3. Nếu chưa được giải quyết thì ca chưa đạt điều kiện nghiệm thu, không được tự dùng giá 0 để hoàn tất.

## 9. Các nhánh ngoại lệ cần đưa vào đặc tả

### 9.1. Hủy đến sau khi đã có phí

Giả sử một yêu cầu hủy xuất hiện sau `T1`. Không thể suy ra phí A bằng 0 chỉ từ nhãn “hủy”. Có thể đó là hủy phần công việc còn lại, thao tác nhầm hoặc xung đột giữa nguồn gửi.

Dòng phí hiện có giữ lịch sử và được gắn hồ sơ rà soát. Chặn các thay đổi tài chính mới của dòng theo cơ chế kiểm soát đã định. Nếu người có thẩm quyền xác nhận căn cứ gốc sai và duyệt đảo toàn bộ, hệ thống tạo điều chỉnh giảm 300.000 liên kết `PH-A`, đồng thời đảo phân bổ trách nhiệm tương ứng. Tiền đã thu, tiền phải hoàn hoặc tiền bên chi trả đã gửi được đối chiếu riêng. Không tạo giảm phí chỉ để khớp một số tiền đã hoàn nhầm.

### 9.2. Một phần hoàn tất hoặc số lượng thay đổi

`PC-FEE-01` không có quy tắc tính phí phần hoàn tất. Khi nguồn gửi một trạng thái “một phần”, hệ thống đưa vào ngoại lệ, không nhân tùy ý với 50% hoặc tự ghi đủ 100%.

Nếu nghiệp vụ cần hỗ trợ, phải xác định trước đơn vị tính, lượng xác nhận cộng dồn, giới hạn của yêu cầu và quan hệ giữa các sự kiện sửa lượng. Một bản tin thay lượng 2 bằng lượng 1 không được diễn giải thành “cộng thêm 1”. Bài chỉ mô tả yêu cầu dữ liệu, không xác định điều kiện chuyên môn để công nhận một đơn vị dịch vụ.

### 9.3. Gộp hồ sơ trùng

Giả sử `NB-OLD` và `NB-27` được xác nhận là hồ sơ trùng. Quy trình cần người có quyền xem xét và phê duyệt trước khi gộp. Sau đó:

- Giữ ánh xạ định danh cũ/mới, lý do và người duyệt.
- Không xóa mã `PH-A`, giao dịch nhận tiền hoặc các tham chiếu nguồn cũ.
- Đưa cả hai tập dòng phí vào đối chiếu theo căn cứ thực hiện, không chỉ theo tên người bệnh.
- Không coi gộp hồ sơ là một sự kiện tạo phí hoặc hoàn tiền.
- Nếu phát hiện hai dòng cùng căn cứ, xử lý một dòng qua luồng điều chỉnh được duyệt; không xóa hàng loạt vì cùng mã dịch vụ.

### 9.4. Sửa kết quả có lưu vết

Lưu phiên bản 2, quan hệ thay thế/điều chỉnh phiên bản 1 và nhật ký truy cập phù hợp. Dòng phí có thể tham chiếu tới đối tượng kết quả ổn định và phiên bản đã dùng làm bằng chứng nếu cần.

Bản tin sửa kết quả không được tự đổi `posted_at`, tạo một lần thực hiện mới hoặc phát sinh thu thêm. Nếu việc sửa đi kèm thay đổi căn cứ hành chính có thể ảnh hưởng phí, phải mở hồ sơ điều chỉnh riêng, có căn cứ và phê duyệt. Hệ thống viện phí không đọc nội dung chuyên môn để tự quyết định tác động tài chính.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Kiểm soát nên yêu cầu |
|---|---|---|
| Ghi phí khi tạo lịch hẹn | Lịch trùng hoặc vắng hẹn làm tăng tổng sai | Chỉ lập dự kiến; mốc ghi phí gắn sự kiện hợp lệ theo chính sách |
| Dùng tiền đã nhận làm bằng chứng hoàn tất | Tạm thu bị trình bày thành phí thực hiện | Tách trạng thái tiền khỏi trạng thái thực hiện và phí |
| Kết thúc lượt là ghi tất cả phí | Dòng bị hủy hoặc đang chờ cũng bị cộng | Đánh giá từng căn cứ tính phí; đóng lượt không thay mốc của từng dòng |
| Nhận bản tin cuối cùng là chấp nhận | Sự kiện muộn có thể ghi đè trạng thái đúng | Kiểm tra phiên bản, hiệu lực, nguồn và quan hệ thay thế |
| Chống trùng bằng mã sự kiện duy nhất | Nguồn gửi lại với mã mới vẫn sinh trùng | Có cả chống trùng sự kiện và kiểm soát căn cứ tính phí |
| Thay phiên bản giá bằng cách tạo thêm dòng gốc | Cùng lần thực hiện bị tính hai lần | Giữ khóa căn cứ ổn định; thay đổi sau ghi nhận qua điều chỉnh |
| Mặc định thiếu giá thành 0 | Bỏ sót phí nhưng không hiện ngoại lệ | Phân biệt giá 0 được duyệt với dữ liệu giá chưa có |
| Hủy yêu cầu là xóa phí và hoàn ngay | Mất lịch sử, có thể hoàn sai tiền | Tách hủy công việc, điều chỉnh phí và thực hiện hoàn |
| Sửa kết quả là dịch vụ mới | Tính lặp theo số phiên bản | Giữ định danh lần thực hiện; kiểm tra thay đổi căn cứ riêng |
| Bảo hiểm chưa trả thì chuyển hết sang người bệnh | Sai trách nhiệm, khó đối chiếu | Giữ phân bổ được xác nhận và số chờ thanh toán theo từng bên |

## Bài thực hành

### Bài 1. Nhận muộn và gửi lại

Dịch vụ trừu tượng `DV-C` có lượng 1. Sự kiện hoàn tất có hiệu lực ở ngày D, nhận ở D+1. Phiên bản giá phù hợp ngày D là 150.000, phiên bản bắt đầu ở D+1 là 170.000. Áp dụng cùng cách chọn giá của `PC-FEE-01`; các điều kiện khác đều hợp lệ và phạm vi đối chiếu chưa khóa. Sau đó nguồn gửi lại với mã sự kiện khác nhưng cùng căn cứ tính phí.

Hãy xác định giá dùng, số dòng phí gốc hiệu lực và những mốc thời gian phải giữ.

### Bài 2. Đã duyệt hoàn nhưng giao dịch lỗi

Một dịch vụ bị hủy trước mốc ghi phí, không có phí khác. Đã nhận trước 220.000, nghĩa vụ hoàn toàn bộ đã được duyệt. Lần chi hoàn đầu tiên thất bại, chưa có tiền trả thành công.

Hãy xác định phí ròng, tiền nhận ròng, số phải hoàn chưa chi và cách nhận biết lần thử tiếp theo không tạo nghĩa vụ hoàn thứ hai.

### Bài 3. Trách nhiệm khác số tiền đã thu

Dòng phí đủ điều kiện là 400.000. Phân bổ đã xác nhận: người bệnh 160.000, bên chi trả giả lập 240.000. Người bệnh đã thanh toán đúng 160.000, bên chi trả mới thanh toán 90.000. Không có tạm thu dư hoặc hoàn tiền.

Hãy tính phần chưa thanh toán của từng bên và kiểm tra tổng đối chiếu. Có được tự chuyển số còn thiếu sang người bệnh không?

### Bài 4. Đặc tả chống trùng và phân quyền sau thay đổi hồ sơ

Trong ca độc lập `LK-D`, `TH-D1` có lượng 1, giá đã duyệt 260.000; mọi điều kiện của `PC-FEE-01` đều đủ trừ khi sự kiện nêu rõ khác đi. Phân bổ đã xác nhận là người bệnh 100.000, bảo hiểm giả lập 160.000; chưa có khoản thu hoặc hoàn nào. Nhận lần lượt:

| Đầu vào | Dữ kiện đóng của bài |
|---|---|
| `EV-D0` | Khai báo hoàn tất từ tài khoản thu ngân không có quyền xác nhận |
| `EV-D1` | Xác nhận hoàn tất từ nguồn được ủy quyền; tham chiếu và giá hợp lệ; giải quyết ngoại lệ nguồn của `EV-D0` |
| `EV-D2` | Mã bản tin mới nhưng cùng căn cứ tính phí với `EV-D1` |
| `EV-D3` | Thông báo `KQ-D` có phiên bản 2; không đổi căn cứ phí |
| `EV-D4` | Ánh xạ hồ sơ cũ/mới đã được người có quyền duyệt gộp; không thay đổi lần thực hiện |

Lập bảng kết quả sau từng đầu vào gồm số dòng gốc hiệu lực, tổng phí, hành động cần lưu vết. Tính phần chưa thanh toán của từng bên tại cuối ca. Viết ba tiêu chí Given–When–Then cho nguồn sai quyền, gửi lại cùng căn cứ và gộp hồ sơ; nêu hai hành động thu ngân không được làm. Không suy diễn nội dung chuyên môn từ mã kết quả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Nhận muộn và gửi lại:** Dùng 150.000 theo giả định chọn giá của ca vì `effective_at` nằm ở D, không theo ngày nhận D+1. Có đúng một dòng phí gốc hiệu lực. Giữ mốc hiệu lực ngày D, mốc nhận D+1, mốc ghi thành công và khoảng hiệu lực của phiên bản giá/quy tắc đã chọn. Bản tin mã mới cùng căn cứ không làm phát sinh thêm phí; vẫn lưu dấu vết bản tin đã được nhận và kết quả xử lý trùng.
2. **Hoàn bị lỗi:** Phí ròng 0; tiền nhận ròng 220.000; nghĩa vụ hoàn chưa chi 220.000; tiền chưa phân bổ có thể dùng bằng 0 vì đã dành cho nghĩa vụ hoàn. Lần thử tiếp theo tham chiếu cùng nghĩa vụ hoàn và lưu giao dịch thử riêng; chỉ giảm số phải hoàn khi có xác nhận mô phỏng chi thành công. Không cộng nghĩa vụ thành 440.000, vì lỗi giao dịch không tạo thêm quyền được hoàn.
3. **Trách nhiệm và tiền:** Người bệnh còn 0; bên chi trả còn `240.000 − 90.000 = 150.000`. Tiền đã nhận `160.000 + 90.000 = 250.000`; `250.000 + 150.000 = 400.000`. Không tự chuyển trách nhiệm chỉ vì bên chi trả thanh toán chậm: phiên bản phân bổ đã xác nhận vẫn giữ nguyên và số chờ phải nằm ở đúng bên.
4. **Chống trùng và phân quyền:** Kết quả mong đợi dưới đây không phụ thuộc tên hồ sơ hiển thị, vì căn cứ vẫn là cùng `TH-D1` và cấu phần phí.

   | Sau đầu vào | Dòng gốc hiệu lực | Tổng phí | Dấu vết bắt buộc |
   |---|---:|---:|---|
   | `EV-D0` | 0 | 0 | Ngoại lệ nguồn sai quyền; chưa có mốc ghi phí thành công |
   | `EV-D1` | 1 | 260.000 | Dòng phí liên kết `TH-D1`, giá/quy tắc, nguồn xác nhận; đóng ngoại lệ bằng tham chiếu xử lý |
   | `EV-D2` | 1 | 260.000 | Ghi nhận bản tin trùng căn cứ và trả tham chiếu dòng đã có |
   | `EV-D3` | 1 | 260.000 | Giữ liên kết `KQ-D` phiên bản 1 và 2, không tạo lần thực hiện mới |
   | `EV-D4` | 1 | 260.000 | Lưu ánh xạ định danh, phê duyệt gộp và kiểm tra lại quyền truy cập |

   Chưa có tiền nhận nên người bệnh còn 100.000 và bảo hiểm còn 160.000; tổng chờ 260.000 bằng phí ròng. Ba tiêu chí mẫu: **Given** nguồn không có quyền xác nhận, **When** nhận `EV-D0`, **Then** giữ ngoại lệ và không ghi phí; **Given** `EV-D1` đã ghi thành công, **When** nhận `EV-D2`, **Then** trả cùng dòng phí, không cộng 260.000 lần nữa; **Given** ánh xạ gộp đã duyệt, **When** nhận `EV-D4`, **Then** giữ định danh phí/lần thực hiện và lịch sử nguồn, không tự tạo hoặc xóa phí. Thu ngân không được tự xác nhận hoàn tất và không được tự phê duyệt gộp hồ sơ; các quyền này không phát sinh từ quyền ghi dữ liệu tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một lượt khám có thể đồng thời có phí đã ghi nhận và khoản đang dự kiến?
2. `DU_DIEU_KIEN` khác `DA_GHI_NHAN` ở điểm nào khi thao tác lưu bị lỗi?
3. Hai bản tin có mã sự kiện khác nhau có luôn là hai căn cứ ghi phí khác nhau không? Vì sao?
4. Nếu xác nhận hoàn tất đến sau xác nhận hủy, vì sao không dùng bản tin nhận sau làm trạng thái cuối?
5. Giá 0 được duyệt và thiếu giá cần hiển thị, xử lý khác nhau thế nào?
6. Phiên bản kết quả mới hoặc gộp hồ sơ đã duyệt có tự cho phép thay đổi phí và mở rộng quyền xem hồ sơ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Trạng thái nằm ở từng căn cứ thực hiện.** Một lượt gom nhiều yêu cầu với tiến độ hành chính khác nhau; trạng thái chung của lượt không thay thế điều kiện ghi phí từng dòng.
2. **Đủ điều kiện chưa đồng nghĩa lưu thành công.** Nếu thao tác lưu lỗi, chưa được cộng vào tổng đã ghi hoặc đặt `posted_at` thành công. Thử lại phải giữ cùng căn cứ, để một lần thực hiện không sinh hai dòng gốc hiệu lực.
3. **Không.** Nguồn có thể gửi lại cùng xác nhận với mã bản tin mới. Cần kiểm tra cả định danh sự kiện lẫn căn cứ gồm cơ sở, lần thực hiện và cấu phần phí; không dùng thay đổi phiên bản giá để vượt kiểm soát trùng.
4. **Thứ tự nhận không chứng minh thứ tự hiệu lực.** Phải xem nguồn, phiên bản, mốc hiệu lực và quan hệ thay thế; còn mâu thuẫn thì chờ đối chiếu, không tự ghi phí hoặc hoàn tiền.
5. **Giá 0 có căn cứ vẫn là dữ liệu xác định; thiếu giá là dữ liệu chưa đủ.** Giá 0 phải có phiên bản và lý do được duyệt, đồng thời vẫn qua các điều kiện còn lại. Thiếu giá phải chờ đối chiếu, không được mặc định 0 để che ngoại lệ.
6. **Không.** Phiên bản kết quả và ánh xạ hồ sơ phục vụ truy vết, không tự thay đổi căn cứ phí. Thay đổi phí cần luồng điều chỉnh có phê duyệt; quyền đọc được kiểm tra lại theo phạm vi công việc, không kế thừa toàn bộ quyền của hai hồ sơ một cách mặc định.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hồ sơ, lịch hẹn, lượt khám, yêu cầu, lần thực hiện, kết quả và dòng phí bằng mã liên kết riêng.
- [ ] Mỗi trạng thái trong bảng quyết định có đầu vào, điều kiện ghi phí và cách xử lý thiếu căn cứ cụ thể.
- [ ] Nguồn xác nhận hoàn tất, hủy và sửa được kiểm tra quyền; không suy ra điều kiện chuyên môn từ nội dung kết quả.
- [ ] Giữ đủ mốc hiệu lực, nhận, ghi thành công và khoảng hiệu lực phiên bản giá/quy tắc; kiểm thử bản tin đến muộn và sai thứ tự.
- [ ] Gửi lại cùng mã sự kiện hoặc đổi mã nhưng giữ cùng căn cứ đều không tạo dòng phí gốc thứ hai hay lặp phân bổ tiền.
- [ ] Dòng phí và dấu vết xử lý cùng được ghi thành công hoặc cùng không hoàn tất; thử lại sau lỗi lưu không cộng trùng.
- [ ] Giá 0 có phê duyệt được tách khỏi thiếu giá; trường hợp thiếu giá xuất hiện trong danh sách chờ đối chiếu.
- [ ] Ca mẫu đạt phí ròng 300.000, tiền nhận ròng 200.000 và bảo hiểm còn chờ 100.000; không dùng công thức cuối ca khi còn tiền chờ phân bổ/hoàn.
- [ ] Tại `T2` chỉ có nghĩa vụ hoàn 380.000; tại `T5` mới có xác nhận mô phỏng hoàn thành, không giữ cùng số tiền ở hai nhóm khả dụng.
- [ ] Phí, trách nhiệm từng bên và tiền nhận được đối chiếu riêng; không chuyển nợ bảo hiểm sang người bệnh khi chưa có phân bổ mới được duyệt.
- [ ] Hủy sau ghi phí, sửa kết quả và gộp hồ sơ đều giữ dòng gốc, phiên bản, phê duyệt và giới hạn truy cập; không tự tạo phí hay xóa lịch sử.
- [ ] Bốn bài thực hành và sáu câu tự kiểm tra có đáp án khớp trong khối ẩn; mọi mã, xác nhận và mức phí đều là giả lập, không có bước thu/chi thật.

## Tổng kết

Thời điểm ghi phí cần được đặc tả cho từng căn cứ thực hiện, dựa trên sự kiện hành chính có thẩm quyền và phiên bản quy tắc rõ ràng. Tiếp nhận, lập yêu cầu, hoàn tất, lập chứng từ và thu tiền là những mốc khác nhau. Thiết kế tốt phải giữ được sự khác nhau đó ngay cả khi có lịch hẹn trùng, hồ sơ cần gộp, hủy sau tạm thu, bản tin đến muộn hoặc kết quả được sửa phiên bản.

Một dòng phí có thể giải thích được khi người đối chiếu trả lời được: **phát sinh từ đâu, đạt điều kiện khi nào, theo phiên bản nào, ai xác nhận, từng bên chịu bao nhiêu, đã thu/hoàn bao nhiêu và còn việc gì đang chờ**.

## Tài liệu tham khảo

Các nhãn tiếng Việt, khóa căn cứ tính phí, quy tắc `PC-FEE-01` và toàn bộ tình huống số học là mô hình minh họa của bài, không phải ánh xạ bắt buộc từ FHIR. Tài liệu FHIR không quyết định thời điểm ghi nhận doanh thu, giá dịch vụ thực tế, điều kiện bảo hiểm hoặc tính hợp pháp của chứng từ tại một cơ sở cụ thể.

1. [HL7 FHIR R4: ChargeItem — Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html)
   Tra cứu dữ liệu hành chính phục vụ lập phí/phân bổ và ranh giới với giao dịch tài chính; sự phân biệt này hỗ trợ tách căn cứ phát sinh phí khỏi dòng tiền trong bài.
2. [HL7 FHIR R4: ChargeItemStatus](https://hl7.org/fhir/R4/valueset-chargeitem-status.html)
   Tra cứu các trạng thái `planned`, `billable`, `not-billable`, `aborted`, `billed`, `entered-in-error`, `unknown`. Sẵn sàng lập phí và đã lập phí khác nhau; `billed` không phải nhãn xác nhận đã nhận tiền.
3. [HL7 FHIR R4: Invoice — Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/invoice.html)
   Tra cứu cách tập hợp dòng phí, số lượng và giá để lập dữ liệu chứng từ thanh toán; phân biệt đối tượng này với sự kiện xác nhận thực hiện. Chỉ tham chiếu mô hình dữ liệu, không hướng dẫn phát hành chứng từ thực tế.
