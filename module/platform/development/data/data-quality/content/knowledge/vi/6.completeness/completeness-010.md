# Lựa chọn giữ thiếu, bổ sung hoặc loại bỏ dữ liệu có căn cứ

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **thiếu dữ liệu thật**, **không áp dụng**, **chưa được ghi nhận**, **giá trị không hợp lệ** và **chưa có bằng chứng để xác nhận**.
2. Đo mức độ thiếu theo **đối tượng, điều kiện áp dụng, nguồn, phân nhóm, thời gian và hệ thống tiêu thụ**, thay vì chỉ đếm `NULL`.
3. Đưa ra quyết định **giữ thiếu**, **bổ sung từ bằng chứng đáng tin**, **ước lượng có kiểm soát** hoặc **loại khỏi một phạm vi sử dụng** dựa trên tác động nghiệp vụ, không chỉ vì muốn tỷ lệ đầy đủ cao hơn.
4. Ghi lại **nguồn gốc giá trị bổ sung, mức độ chắc chắn, phiên bản quy tắc và trạng thái xử lý**, bảo toàn khả năng đối soát dữ liệu gốc.
5. Thực hành **SQL/PostgreSQL** để lập hồ sơ thiếu và chọn nguồn xác nhận; sử dụng **Java 17** để hiện thực chính sách ra quyết định mà không âm thầm ghi đè.
6. Thiết kế chỉ số và cơ chế giám sát pipeline để nhận biết **chất lượng gốc**, **chất lượng sau xử lý** và **độ bao phủ của dữ liệu được phép sử dụng**.

**Bối cảnh:** Module **DATA_QUALITY** đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Người học thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Trong chương **Tính đầy đủ**, vấn đề không chỉ là “cột có rỗng không?” mà còn là **khi thiếu thì xử lý theo căn cứ nào để không tạo ra dữ liệu có vẻ đầy đủ nhưng sai sự thật**.

## 1. Không phải mọi chỗ trống đều là một lỗi như nhau

Xét một hệ thống bán hàng có các dòng:

| Đơn | Phương thức nhận hàng | Trạng thái | Địa chỉ giao hàng | Có cần địa chỉ ở thời điểm này? |
| --- | --- | --- | --- | --- |
| O-101 | `SHIP` | `READY_TO_SHIP` | `NULL` | **Có**, cần xử lý trước khi phát vận đơn |
| O-102 | `PICKUP` | `PAID` | `NULL` | **Không**, khách nhận tại cửa hàng |
| O-103 | `SHIP` | `DRAFT` | `NULL` | **Chưa bắt buộc** nếu quy trình cho phép lưu nháp |
| O-104 | `SHIP` | `READY_TO_SHIP` | `"   "` | **Có**; chuỗi chỉ có khoảng trắng vẫn là thiếu theo quy tắc |
| O-105 | `SHIP` | `READY_TO_SHIP` | `"123 đường A"` | Có giá trị, nhưng **chưa chắc địa chỉ chính xác** |
| O-106 | `NULL` | `PAID` | `NULL` | **Chưa xác định** điều kiện áp dụng vì thiếu phương thức nhận hàng |

Nếu đếm `shipping_address IS NULL` trên mọi dòng, ta gộp ba tình huống khác nhau: **thiếu bắt buộc**, **không áp dụng** và **chưa đủ ngữ cảnh để kết luận**. Nếu thay mọi `NULL` bằng `"Chưa có"`, báo cáo có thể không còn ô trống nhưng việc giao hàng vẫn không thể thực hiện.

Hãy phân biệt ít nhất năm trạng thái:

| Trạng thái | Ý nghĩa | Ví dụ | Hướng xử lý thường phù hợp |
| --- | --- | --- | --- |
| `OBSERVED` | Có giá trị quan sát được | Địa chỉ đã lưu | Tiếp tục kiểm tra hợp lệ/chính xác nếu cần |
| `MISSING_REQUIRED` | Giá trị vắng mặt khi nghiệp vụ bắt buộc | Đơn sẵn sàng giao chưa có địa chỉ | Bổ sung từ bằng chứng xác nhận; nếu chưa có thì chặn/cách ly bước giao |
| `NOT_APPLICABLE` | Thuộc tính không áp dụng cho đối tượng | Đơn nhận tại cửa hàng | Giữ trống có chủ đích; không tính như lỗi |
| `NOT_YET_REQUIRED` | Chưa đến mốc phải có dữ liệu | Đơn đang là bản nháp | Giữ thiếu tạm thời; kiểm tra lại trước mốc bắt buộc |
| `UNKNOWN_APPLICABILITY` | Thiếu điều kiện để xác định bắt buộc hay không | Không biết phương thức nhận hàng | Điều tra trường điều khiển/quy tắc trước khi kết luận |

Một hệ thống có thể dùng thêm `WITHHELD` (không được chia sẻ theo chính sách), `PENDING_EXTERNAL_SOURCE` (đang chờ phản hồi nguồn) hoặc `NOT_COLLECTED_BY_DESIGN`. Các trạng thái này phải có định nghĩa riêng, không dùng `NULL` để che tất cả ngữ nghĩa.

**Điểm cốt lõi:** *Tính đầy đủ phải được đánh giá trong bối cảnh.* Địa chỉ trống của đơn pickup là thông tin đúng theo quy trình; địa chỉ trống của đơn đã chuẩn bị giao là rủi ro vận hành.

## 2. Thiếu ở mức biểu diễn, thiếu ở mức nghiệp vụ

Dữ liệu có thể biểu diễn sự thiếu dưới nhiều dạng:

- `NULL` thực sự trong cơ sở dữ liệu.
- Chuỗi rỗng `''`, chuỗi chỉ có dấu cách, tab, ký tự khoảng trắng Unicode.
- Các giá trị thay thế (*placeholder*) như `N/A`, `UNKNOWN`, `-`, `9999-12-31`, `-1`, `0`; **chỉ coi chúng là thiếu nếu hợp đồng dữ liệu quy định**.
- Thiếu phần tử trong JSON, thiếu dòng con, không có bản ghi ở bảng đích hoặc mất dữ liệu do join/filter.
- Có giá trị nhưng không thể sử dụng: sai đơn vị, sai format, không giải mã được, trỏ tới một mã tham chiếu không tồn tại.

Ví dụ, số tiền `0` có thể là giá trị **hoàn toàn hợp lệ** với một đơn miễn phí; tự động thay `0` thành `NULL` sẽ làm hỏng dữ liệu. Ngược lại, `"0000000000"` trong một trường số điện thoại có thể là giá trị giả dùng để vượt validation; vấn đề đó liên quan **độ hợp lệ/chính xác**, không nên sửa bằng cách tự tạo số điện thoại mới.

Khi khảo sát, nên lưu cả:

1. **Giá trị gốc** và kiểu dữ liệu gốc.
2. **Giá trị đã chuẩn hóa** theo phiên bản quy tắc.
3. **Cờ thiếu** với định nghĩa rõ.
4. **Ngữ cảnh** khiến trường bắt buộc, tùy chọn hay không áp dụng.

Nếu chỉ thống kê giá trị sau chuẩn hóa, các lỗi đầu vào như `"   "` hoặc `" N/A "` dễ biến mất và không còn biết connector nào sinh lỗi.

## 3. Cơ chế thiếu dữ liệu và rủi ro suy diễn

Trong phân tích thống kê, ba giả định thường gặp về quá trình dữ liệu bị thiếu là:

| Khái niệm | Diễn giải ngắn | Ví dụ giả định |
| --- | --- | --- |
| **MCAR** (*Missing Completely At Random*) | Xác suất thiếu không phụ thuộc cả giá trị bị thiếu lẫn các biến trong dữ liệu | Một lỗi truyền ngẫu nhiên độc lập làm mất một số phản hồi |
| **MAR** (*Missing At Random*) | Sau khi xét các biến đã quan sát, xác suất thiếu không còn phụ thuộc giá trị bị thiếu | Thiếu thu nhập khác nhau theo nhóm tuổi đã được ghi nhận |
| **MNAR** (*Missing Not At Random*) | Việc thiếu vẫn phụ thuộc chính giá trị không được quan sát hoặc yếu tố chưa được giải thích | Người có mức thu nhập rất cao ít trả lời câu hỏi thu nhập hơn |

Đây là **giả định về cơ chế thiếu**, không phải nhãn có thể xác nhận chắc chắn chỉ bằng cách nhìn tần suất `NULL`. Thực tế có thể pha trộn cơ chế: lỗi đồng bộ, chính sách quyền riêng tư, đặc tính kênh bán, sự kiện đến muộn hoặc hành vi người dùng.

**Vì sao cần quan tâm?** Nếu người có thu nhập cao ít khai báo thu nhập, lấy **trung bình của những người có câu trả lời** để điền vào toàn bộ nhóm thiếu có thể làm lệch phân phối. Nếu đơn lỗi thanh toán thường thiếu `payment_id`, loại bỏ các dòng thiếu ID rồi đo tỷ lệ thất bại sẽ tạo ra **thiên lệch chọn mẫu**.

Một điều tra hợp lý gồm:

1. Đo tỷ lệ thiếu theo nguồn, phiên bản ứng dụng, kênh, vùng, trạng thái, nhóm khách và khoảng thời gian.
2. Kiểm tra thiếu xuất hiện từ **nguồn phát**, **bước chuyển đổi**, **join**, hay **bước ghi dữ liệu**.
3. Đối chiếu thời điểm phát sinh và thời điểm sẵn sàng; một giá trị “chưa có” có thể trở thành có sau một batch hợp lệ.
4. Đánh giá mức độ liên quan giữa missingness và các biến đã quan sát, không mặc định MCAR.
5. Lưu lại những điều chưa biết và phân tích **độ nhạy** khi cần ước lượng thống kê.

Không thể dùng correlation giữa cờ thiếu với một biến khác để tự chứng minh MAR/MNAR; điều đó chỉ giúp phát hiện **nhóm có rủi ro thiếu không đồng đều**.

## 4. Ma trận quyết định: giữ thiếu, bổ sung hay loại bỏ?

| Chiến lược | Khi nào nên cân nhắc | Lợi ích | Rủi ro/điều kiện bắt buộc |
| --- | --- | --- | --- |
| **Giữ thiếu có chủ đích** | Trường không áp dụng, chưa tới hạn, người dùng chưa cung cấp, không có bằng chứng đáng tin | Trung thực với dữ liệu gốc, tránh tạo giá trị giả | Phải ghi trạng thái thiếu và bảo vệ các xử lý downstream cần trường đó |
| **Bổ sung từ nguồn có thẩm quyền** | Có bằng chứng gắn đúng thực thể, đúng thuộc tính, đúng thời điểm và quyền sử dụng | Có thể cải thiện dữ liệu vận hành bằng giá trị đã xác nhận | Nguồn tham chiếu có thể sai, cập nhật muộn hoặc không phù hợp thời điểm |
| **Suy ra bằng quy tắc nghiệp vụ được duyệt** | Giá trị là kết quả xác định của dữ liệu có thật và công thức rõ | Tự động hóa, tái hiện được | Đầu vào sai khiến kết quả suy ra sai; phải lưu rule và provenance |
| **Ước lượng thống kê (imputation)** | Phân tích nghiên cứu/ML chấp nhận giá trị ước lượng và có phương pháp đánh giá | Có thể giúp thuật toán hoặc mô hình dùng được nhiều dữ liệu | Tăng thiên lệch, làm giảm biến thiên, tạo sự chính xác giả; không thay thế bằng chứng giao dịch |
| **Loại khỏi một phép tính/luồng dùng dữ liệu** | Không đủ điều kiện để chạy tác vụ cụ thể hoặc cần cách ly | Bảo vệ quyết định có rủi ro cao | Mẫu phân tích có thể lệch; tỷ lệ trên tập còn lại không phản ánh toàn bộ đầu vào |
| **Xóa bản ghi khỏi kho lưu trữ** | Có chính sách lưu giữ, quyền xóa hoặc bằng chứng bản ghi thực sự vô giá trị; được phê duyệt | Giảm dữ liệu không cần thiết, đáp ứng chính sách | Có thể phá vỡ audit/lineage và vi phạm yêu cầu lưu giữ; không dùng chỉ để làm đẹp quality score |

Nên phân biệt **“loại khỏi phép dùng”** với **“xóa dữ liệu gốc”**. Ví dụ, cách ly một đơn chưa đủ địa chỉ khỏi hàng đợi tạo vận đơn không đồng nghĩa xóa đơn ra khỏi kho dữ liệu giao dịch. Thông thường cần giữ dữ liệu gốc và cờ trạng thái để điều tra hoặc bổ sung sau.

### Một cây quyết định minh họa

```mermaid
flowchart TD
    A["Phát hiện giá trị thiếu hoặc không dùng được"] --> B{"Trường có áp dụng tại giai đoạn này?"}
    B -->|"Không áp dụng"| C["Giữ trống: NOT_APPLICABLE"]
    B -->|"Chưa thể xác định"| D["UNKNOWN_APPLICABILITY: bổ sung ngữ cảnh"]
    B -->|"Có áp dụng"| E{"Đã đến mốc bắt buộc?"}
    E -->|"Chưa"| F["Giữ thiếu có cờ + thời hạn đánh giá lại"]
    E -->|"Rồi"| G{"Có bằng chứng đúng thực thể và thời điểm?"}
    G -->|"Có, duy nhất, đã xác nhận"| H["Bổ sung giá trị dẫn xuất + provenance"]
    G -->|"Không hoặc mâu thuẫn"| I{"Hệ thống sử dụng có chịu được thiếu?"}
    I -->|"Có"| J["Giữ thiếu + hiển thị giới hạn"]
    I -->|"Không"| K["Cách ly/chặn bước nguy hiểm + yêu cầu xác minh"]
    H --> L["Kiểm tra lại hợp lệ và chính xác"]
    J --> M["Theo dõi tỷ lệ thiếu và số tồn"]
    K --> M
```

Không chọn một nhánh duy nhất cho toàn bảng. Cùng trường `shipping_address` có thể được **để trống hợp lệ** ở đơn pickup, **giữ thiếu tạm thời** ở đơn nháp, **bổ sung bằng bằng chứng xác nhận** ở một số đơn đang chờ giao, và **cách ly khỏi bước vận chuyển** ở các đơn chưa có bằng chứng.

## 5. Chính sách giữ thiếu có căn cứ

**Giữ thiếu** là một quyết định chất lượng khi có lý do nghiệp vụ rõ ràng, không phải mặc nhiên “bỏ qua lỗi”.

### 5.1. Khi nào giữ thiếu là đúng?

- Thuộc tính **không áp dụng**: `refund_reason` không áp dụng cho giao dịch chưa hoàn.
- Thuộc tính chưa tới **mốc phải hoàn tất**: đơn hàng ở `DRAFT` có thể chưa cần địa chỉ.
- Thông tin được phép **không cung cấp** hoặc **không chia sẻ**: không điền dữ liệu cá nhân bằng suy đoán.
- Không có căn cứ đủ mạnh để điền: đúng hơn là ghi **chưa biết**, thay vì bịa một giá trị cụ thể.
- Một số quy tắc phân tích có thể xử lý missingness trực tiếp: dùng cờ thiếu và phương pháp thống kê được thẩm định.

### 5.2. Giữ thiếu nhưng không làm rơi trách nhiệm

Một hồ sơ thiếu cần ghi `missing_reason` và `next_action` khi có thể:

```json
{
  "record_key": "O-103",
  "field": "shipping_address",
  "missing_state": "NOT_YET_REQUIRED",
  "reason": "ORDER_IS_DRAFT",
  "required_at": "BEFORE_READY_TO_SHIP",
  "source_snapshot": "orders-20261210-1200",
  "rule_version": "shipping-address-2.0",
  "next_action": "RECHECK_ON_STATE_CHANGE"
}
```

Trong hệ thống triển khai, `required_at` có thể là mốc nghiệp vụ thay vì thời gian cụ thể; không nên tự tạo deadline bằng ngày/giờ nếu contract không quy định. Khi đơn chuyển sang `READY_TO_SHIP`, rule phải chạy lại; nếu vẫn thiếu, kết quả chuyển thành `MISSING_REQUIRED` và có thể bị cách ly.

Giữ thiếu không đồng nghĩa **độ đầy đủ đạt**. Đối với đơn đã thuộc tập cần địa chỉ, mỗi địa chỉ còn thiếu vẫn phải được ghi nhận trong tử số của chỉ số thiếu gốc/chưa được xử lý.

## 6. Bổ sung dữ liệu từ bằng chứng đáng tin cậy

**Bổ sung từ nguồn có thẩm quyền** là chiến lược mạnh khi có bằng chứng độc lập và phù hợp. Tuy nhiên, phải phân biệt:

1. **Truy xuất giá trị đã được xác nhận cho đúng đối tượng:** đơn `O-101` có một bản xác nhận địa chỉ giao hàng riêng cho chính đơn đó.
2. **Suy ra giá trị từ quy tắc xác định:** tiền hàng = tổng số lượng × đơn giá theo từng dòng, nếu đã biết quy tắc thuế/khuyến mại và dữ liệu đầu vào.
3. **Sao chép giá trị gần giống:** lấy địa chỉ mặc định của khách điền vào đơn đang thiếu. Đây **không phải bằng chứng** khách đã chọn địa chỉ đó cho đơn cụ thể.
4. **Ước lượng:** dùng mode/trung vị hoặc mô hình dự đoán. Đây là dữ liệu **suy đoán**, không phải giá trị được xác nhận.

### 6.1. Điều kiện tối thiểu để bổ sung giá trị xác nhận

- **Đúng thực thể:** cùng `order_id`, `payment_id`, hoặc khóa đủ mạnh; không ghép chỉ vì cùng tên khách.
- **Đúng thuộc tính và ngữ nghĩa:** địa chỉ nhận hàng của đơn, không phải địa chỉ gửi hóa đơn.
- **Đúng thời điểm:** bằng chứng có hiệu lực tại lúc cần dùng, và **đã có trước cutoff** nếu đang tái hiện snapshot lịch sử.
- **Độc lập và có thẩm quyền:** nguồn xác nhận được quản trị, không chỉ là bản sao của chính trường đang thiếu.
- **Không mơ hồ:** chỉ có một giá trị đủ điều kiện hoặc có quy tắc hòa giải được duyệt.
- **Được phép sử dụng:** quyền riêng tư và mục đích sử dụng cho phép xử lý.
- **Có thể truy vết:** lưu ID bằng chứng, version, cutoff, rule, người/hệ thống xác nhận.

Nếu hai nguồn đưa ra hai địa chỉ khác nhau mà chưa thể phân định, trạng thái thích hợp là **`AMBIGUOUS_EVIDENCE`**, không chọn `MAX`, bản ghi mới nhất hay một địa chỉ bất kỳ chỉ để có tỷ lệ đầy đủ cao.

### 6.2. Giữ hai lớp: raw và giá trị sử dụng

Đề xuất không ghi đè vô dấu vết:

| Trường | Ví dụ | Giải thích |
| --- | --- | --- |
| `shipping_address_raw` | `NULL` | Bản gốc đúng như nguồn gửi |
| `shipping_address_effective` | Giá trị từ bản xác nhận riêng của đơn | Giá trị dùng cho bước giao sau xác minh |
| `value_origin` | `VERIFIED_ORDER_CONFIRMATION` | Nguồn gốc và mức tin cậy |
| `evidence_id` | `ADDR-CONF-89` | Khóa chứng cứ có quyền truy cập |
| `decision_code` | `ENRICH_FROM_CONFIRMED_SOURCE` | Quy tắc ra quyết định |
| `rule_version` | `shipping-address-2.0` | Logic dùng để chọn |
| `as_of` | Mốc snapshot | Giúp tái hiện |
| `corrected_at` | Mốc áp dụng kết quả bổ sung | Phân biệt thời điểm thiếu và thời điểm có dữ liệu |

Nếu pháp lý hoặc hợp đồng cho phép sửa dữ liệu gốc, việc cập nhật vẫn cần **audit và lịch sử**. Với dữ liệu tài chính, y tế hoặc giao dịch đã quyết toán, không âm thầm “điền cho đủ” mà không qua chủ sở hữu nghiệp vụ.

## 7. Ước lượng thống kê (imputation): hữu ích nhưng không tạo ra sự thật

Imputation có thể phục vụ **phân tích hoặc huấn luyện mô hình**, nhưng không đồng nghĩa khôi phục giá trị thật.

| Phương pháp | Ví dụ | Ưu điểm | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Hằng số có nhãn** | `UNKNOWN` là một nhóm phân tích riêng | Dễ tái hiện, không giả tạo một địa chỉ thật | Nếu lưu trong trường gốc sẽ che missingness |
| **Mode** | Điền loại sản phẩm phổ biến nhất | Đơn giản với dữ liệu phân loại | Làm nhóm phổ biến càng phổ biến, méo phân phối |
| **Trung bình/trung vị** | Ước lượng một thuộc tính số | Dễ triển khai; trung vị ít bị cực trị hơn | Thu hẹp phương sai và mối liên hệ giữa các biến |
| **Theo nhóm có ngữ nghĩa** | Median `delivery_time` theo tuyến vận chuyển | Khớp bối cảnh hơn điền một giá trị chung | Nhóm nhỏ, phân loại sai, khác mùa vụ |
| **Mô hình dự đoán/multiple imputation** | Ước lượng missing values với nhiều biến hỗ trợ | Có thể phản ánh cấu trúc dữ liệu và độ bất định | Nhạy với giả định missingness và tính đúng của mô hình; cần đánh giá độ nhạy |

**Không dùng ước lượng làm chứng từ giao dịch.** Ví dụ, điền `payment_amount` bằng mức trung bình của các đơn trước để cân đối sổ sách là hành động sai nếu mục tiêu là xác nhận tiền thực thu. Giá trị dự đoán của một mô hình chỉ nên được dùng khi **bài toán downstream cho phép giá trị ước lượng**, có nhãn phân biệt và phương pháp được thẩm định.

Để giảm leakage trong phân tích/ML:

1. Xác định **thời điểm dự đoán** và chỉ dùng dữ liệu đã biết tại thời điểm đó.
2. Ước lượng tham số (mean/median/mode) **trên tập huấn luyện**, áp dụng cùng tham số cho validation/test; không dùng toàn bộ dataset để rút trung bình rồi kiểm tra mô hình trên test.
3. Lưu `imputation_method`, phiên bản, biến đầu vào, nhóm tham số và cờ `was_imputed`.
4. So sánh phân phối, kết quả mô hình và fairness giữa nhóm có/không có dữ liệu; cân nhắc phân tích độ nhạy với cơ chế MNAR.
5. Báo riêng tỷ lệ missing **trước** imputation và tỷ lệ giá trị được bổ sung **bằng ước lượng**; không tính chúng là dữ liệu đã quan sát thật.

### Không nên chọn “điền hằng số” chỉ để đạt NOT NULL

Đặt `birth_date='1900-01-01'` hay `income=0` khi không biết ngày sinh/thu nhập có thể khiến kiểm tra schema thành công nhưng tạo kết luận sai ở bước phân tích. Nếu hệ thống cũ bắt buộc hằng số sentinel, phải có **data contract** và cờ phân biệt, đồng thời tránh dùng sentinel làm giá trị thật ở các phân tích downstream.

## 8. Loại khỏi tập sử dụng, cách ly hay xóa: ba hành động khác nhau

### 8.1. Loại khỏi một phép tính

Nếu tính thời gian giao hàng trung bình, dòng thiếu cả `delivered_at` và `created_at` không thể cung cấp thời lượng. Có thể loại dòng đó **chỉ khỏi phép tính thời lượng**, nhưng phải:

- Công bố số dòng bị loại và lý do.
- So sánh nhóm bị loại với nhóm còn lại để nhận biết thiên lệch.
- Giữ nguyên bản ghi trong kho nguồn và các phép kiểm tra chất lượng.
- Không dùng chỉ số sau lọc để khẳng định tất cả đơn đều được giao đúng hạn.

Ví dụ số đơn chưa giao thường thiếu `delivered_at`, nên chỉ đo trung bình thời gian của những đơn **đã giao xong** là đúng với mục tiêu “thời gian hoàn tất của các đơn đã giao”, nhưng không thay được chỉ số “tỷ lệ giao đúng hạn của mọi đơn được cam kết”.

### 8.2. Cách ly một bước nghiệp vụ nguy hiểm

Đơn `READY_TO_SHIP` thiếu địa chỉ có thể được **quarantine** khỏi hàng đợi tạo nhãn vận chuyển. Bản ghi vẫn nằm trong hệ thống với mã lý do `REQUIRED_ADDRESS_MISSING` và người phụ trách bổ sung; khi có địa chỉ được xác minh, chạy lại kiểm soát rồi mới mở khóa.

Lưu ý: **cách ly không tự chữa lỗi chất lượng gốc**. Nếu dashboard chỉ đếm đơn đã vào hàng đợi giao, tỷ lệ thiếu địa chỉ giảm có thể chỉ vì dữ liệu lỗi bị đưa sang một hàng đợi khác. Cần giữ một báo cáo trên **toàn tập đầu vào** và báo cáo riêng cho **tập đã đủ điều kiện sử dụng**.

### 8.3. Xóa một bản ghi

Xóa có thể phù hợp với chính sách giữ dữ liệu, yêu cầu hợp lệ từ chủ thể dữ liệu, hoặc bản ghi tạm không cần giữ và đã được xác minh. Tuy nhiên, **thiếu trường không phải lý do đủ để xóa giao dịch**. Việc xóa có thể làm mất lịch sử kiểm toán, phá vỡ khóa ngoại và làm sai tỷ lệ báo cáo.

Một quyết định xóa cần xác minh:

- Quy định pháp lý/hợp đồng và thời hạn lưu giữ áp dụng.
- Vai trò của bản ghi trong giao dịch đã chốt, các downstream và audit log.
- Có phê duyệt của chủ sở hữu dữ liệu hay không.
- Có bản ghi thay thế/bản chụp an toàn hoặc cơ chế tombstone/lineage cần thiết không.
- Tác động tới mẫu số và các chỉ số đã công bố; có cần tính lại và đánh dấu `REVISED` không.

Đừng dùng `DELETE WHERE important_column IS NULL` như một cách “làm sạch” mà không phân loại.

## 9. SQL/PostgreSQL: đo thiếu theo ngữ cảnh nghiệp vụ

Giả sử bảng `staging_orders` lưu một dòng cho mỗi đơn trong một snapshot:

```text
staging_orders(
    order_row_id BIGINT PRIMARY KEY,
    order_id TEXT,
    customer_id TEXT,
    source_system TEXT,
    delivery_method TEXT,
    order_status TEXT,
    shipping_address TEXT,
    order_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ,
    snapshot_id TEXT
)
```

Quy ước minh họa:

- `delivery_method` có giá trị `SHIP` hoặc `PICKUP`.
- Với đơn `SHIP`, địa chỉ **bắt buộc** khi `order_status IN ('PAID', 'READY_TO_SHIP')`.
- Đơn `SHIP` còn `DRAFT` được phép thiếu đến khi chuyển trạng thái.
- Đơn `PICKUP` không cần địa chỉ giao hàng.
- Chỉ `NULL` hoặc chuỗi chỉ dấu cách được coi là **thiếu địa chỉ**; các placeholder khác phải quy định riêng. Một địa chỉ không trống **chưa chứng minh chính xác**.

### 9.1. Phân loại trước, sau đó mới tính tỷ lệ

```sql
-- PostgreSQL. Tính trên một snapshot bất biến đã có sẵn.
WITH scoped AS (
    SELECT
        order_row_id, order_id, source_system,
        delivery_method, order_status, shipping_address
    FROM staging_orders
    WHERE snapshot_id = 'orders-20261210-1200'
),
classified AS (
    SELECT s.*,
        CASE
            WHEN delivery_method IS NULL
              OR BTRIM(delivery_method) = ''
              OR order_status IS NULL
              OR BTRIM(order_status) = ''
                THEN 'UNKNOWN_APPLICABILITY'
            WHEN delivery_method = 'PICKUP'
                THEN 'NOT_APPLICABLE'
            WHEN delivery_method = 'SHIP'
              AND order_status = 'DRAFT'
                THEN 'NOT_YET_REQUIRED'
            WHEN delivery_method = 'SHIP'
              AND order_status IN ('PAID', 'READY_TO_SHIP')
              AND (shipping_address IS NULL
                OR BTRIM(shipping_address) = '')
                THEN 'MISSING_REQUIRED'
            WHEN delivery_method = 'SHIP'
              AND order_status IN ('PAID', 'READY_TO_SHIP')
                THEN 'OBSERVED'
            ELSE 'UNKNOWN_APPLICABILITY'
        END AS completeness_state
    FROM scoped AS s
),
aggregated AS (
    SELECT
        source_system,
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE completeness_state = 'MISSING_REQUIRED'
        ) AS missing_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'OBSERVED'
        ) AS observed_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'NOT_APPLICABLE'
        ) AS not_applicable,
        COUNT(*) FILTER (
            WHERE completeness_state = 'NOT_YET_REQUIRED'
        ) AS not_yet_required,
        COUNT(*) FILTER (
            WHERE completeness_state = 'UNKNOWN_APPLICABILITY'
        ) AS unknown_applicability
    FROM classified
    GROUP BY source_system
)
SELECT *,
       ROUND(
           100.0 * missing_required
           / NULLIF(missing_required + observed_required, 0),
           2
       ) AS missing_pct_on_required_orders
FROM aggregated
ORDER BY source_system;
```

**Cách đọc:** `missing_pct_on_required_orders` tính trên các đơn **đã xác định quy tắc áp dụng và tới thời hạn**. Nó loại `PICKUP`, `DRAFT` và nhóm chưa rõ điều kiện ra khỏi mẫu số, nhưng báo riêng tất cả số lượng đó. Nếu không có đơn nào thuộc tập bắt buộc, kết quả tỷ lệ là `NULL`, **không** tự hiểu là 0% thiếu.

Nếu `delivery_method='DROP_SHIP'` hoặc trạng thái khác xuất hiện, truy vấn minh họa đưa vào `UNKNOWN_APPLICABILITY`. Hệ thống thật nên tách kiểm tra **domain validity** để nhận biết “mã lạ” với “chưa biết thông tin”; không tự tuyên bố không áp dụng.

Khi làm theo cửa sổ sự kiện thay vì snapshot ID, cần thêm `order_at >= start AND order_at < end`, giới hạn `available_at <= as_of` và cơ chế lưu lịch sử nếu dữ liệu bị update. Chỉ lọc trên trạng thái hiện tại để đo dữ liệu lịch sử có thể gây sai lệch.

### 9.2. Kiểm tra dấu hiệu thiếu lặp lại theo nguồn

```sql
WITH profiled AS (
    SELECT
        source_system,
        order_status,
        CASE
            WHEN shipping_address IS NULL THEN 'NULL_VALUE'
            WHEN BTRIM(shipping_address) = '' THEN 'BLANK_TEXT'
            WHEN UPPER(BTRIM(shipping_address)) IN (
                'N/A', 'UNKNOWN'
            ) THEN 'PLACEHOLDER_REVIEW'
            ELSE 'NONBLANK_TEXT'
        END AS address_shape
    FROM staging_orders
    WHERE snapshot_id = 'orders-20261210-1200'
)
SELECT
    source_system, order_status, address_shape,
    COUNT(*) AS row_count
FROM profiled
GROUP BY source_system, order_status, address_shape
ORDER BY source_system, order_status, row_count DESC;
```

Truy vấn này **chỉ lập hồ sơ biểu diễn**, chưa phân loại mọi placeholder thành thiếu. Ví dụ `'UNKNOWN'` có thể được phép trong một số luồng, hoặc không được phép trong luồng khác. Từ profiling mới xác định rõ mapping hợp lệ và phiên bản quy tắc theo nguồn.

## 10. SQL: bổ sung từ xác nhận đúng đơn, không tự sao chép dữ liệu khách hàng

Giả sử có bảng chứa **bằng chứng xác nhận địa chỉ riêng cho từng đơn**:

```text
order_address_confirmations(
    reference_id TEXT PRIMARY KEY,
    order_id TEXT,
    confirmed_address TEXT,
    confirmed_at TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ,
    approval_status TEXT
)
```

Giả định `approval_status='APPROVED'` nghĩa là chứng cứ đã được xác thực theo quy trình được duyệt và được phép sử dụng cho giao hàng. Cần xác nhận rằng `order_id` là định danh toàn cục; nếu chỉ duy nhất trong từng nguồn, hãy dùng thêm `source_system` ở cả hai bảng. Không được dùng `customer_default_address` thay cho `order_address_confirmation` nếu chưa có bằng chứng khách chọn địa chỉ đó cho đơn cụ thể.

Mục tiêu là tạo **giá trị effective trong bản kết quả** nhưng vẫn giữ `shipping_address` gốc:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
source_orders AS (
    SELECT o.*
    FROM staging_orders AS o
    WHERE o.snapshot_id = 'orders-20261210-1200'
),
confirmed AS (
    SELECT
        o.order_row_id,
        o.order_id,
        o.shipping_address AS shipping_address_raw,
        COUNT(c.reference_id) AS confirmed_count,
        MAX(c.reference_id) AS candidate_reference_id,
        MAX(c.confirmed_address) AS candidate_address
    FROM source_orders AS o
    CROSS JOIN params AS p
    LEFT JOIN order_address_confirmations AS c
      ON c.order_id = o.order_id
     AND c.approval_status = 'APPROVED'
     AND c.confirmed_at <= p.as_of
     AND c.recorded_at <= p.as_of
     AND c.confirmed_address IS NOT NULL
     AND BTRIM(c.confirmed_address) <> ''
    GROUP BY o.order_row_id, o.order_id, o.shipping_address
)
SELECT
    order_row_id,
    order_id,
    shipping_address_raw,
    CASE
        WHEN shipping_address_raw IS NOT NULL
         AND BTRIM(shipping_address_raw) <> ''
            THEN shipping_address_raw
        WHEN confirmed_count = 1
            THEN candidate_address
        ELSE NULL
    END AS shipping_address_effective,
    CASE
        WHEN shipping_address_raw IS NOT NULL
         AND BTRIM(shipping_address_raw) <> ''
            THEN 'KEEP_OBSERVED'
        WHEN confirmed_count = 1
            THEN 'ENRICH_FROM_VERIFIED_ORDER_CONFIRMATION'
        WHEN confirmed_count > 1
            THEN 'AMBIGUOUS_EVIDENCE'
        ELSE 'KEEP_MISSING_NO_TRUSTED_EVIDENCE'
    END AS decision_code,
    CASE WHEN confirmed_count = 1
        THEN candidate_reference_id END AS evidence_id,
    confirmed_count
FROM confirmed
ORDER BY order_row_id;
```

**Vì sao `COUNT(c.reference_id)` quan trọng?** Nếu có hai xác nhận hợp lệ cho cùng đơn, không được lấy `MAX(confirmed_address)` làm giá trị đúng. Các hàm `MAX` trong CTE chỉ cung cấp giá trị để dùng **khi đúng một ứng viên**. Trường hợp nhiều ứng viên phải được đánh dấu `AMBIGUOUS_EVIDENCE` và điều tra quy tắc phiên bản/thu hồi xác nhận.

Truy vấn này **chưa phải chính sách giao hàng hoàn chỉnh** vì:

- Cần thêm điều kiện chỉ bổ sung cho các đơn **được phép cần địa chỉ**. Ví dụ ở đây ưu tiên giữ giá trị đã quan sát, nhưng pipeline thật phải kiểm tra `delivery_method` và `order_status` trước khi sử dụng `effective`.
- Một xác nhận được ghi trước cutoff có thể **không còn hiệu lực cho thời điểm giao hàng**; dữ liệu thật cần thêm thời gian hiệu lực/thu hồi hoặc policy xác nhận cuối cùng theo nghiệp vụ.
- Trường hợp `shipping_address_raw` không trống nhưng sai cũng không được tự ghi đè dựa trên nguồn thứ hai: đó là một bài toán **nhất quán/chính xác**, cần quy tắc xử lý bất đồng riêng.
- `order_row_id` phải duy nhất trong snapshot và kết quả cần lưu `rule_version`, `snapshot_id`, `as_of` cùng bằng chứng để tái hiện.
- Giá trị địa chỉ là **dữ liệu cá nhân**; không log nguyên văn trong bảng kết quả lỗi hoặc dashboard. Kết quả có thể lưu ở vùng dữ liệu được phân quyền.

### Nguyên tắc an toàn khi chạy UPDATE

Trong bài thực hành ưu tiên `SELECT` tạo **dữ liệu dẫn xuất**. Nếu cần ghi lại vào bảng vận hành, phải có kiểm soát phê duyệt, ràng buộc khóa, cơ chế idempotent, lưu vết before/after và kiểm tra xung đột đồng thời. Không chạy câu `UPDATE ... SET shipping_address = COALESCE(shipping_address, default_address)` trên toàn bảng khi chưa xác minh ngữ nghĩa, chủ thể và thời gian của `default_address`.

## 11. Java 17+: mô hình hóa quyết định có căn cứ

Một chương trình kiểm soát có thể trả về **hành động** và **lý do** tách khỏi giá trị effective. Ví dụ Java 17+ bên dưới chỉ dùng **bằng chứng địa chỉ của đúng đơn** đã duyệt trước cutoff; nếu có nhiều bằng chứng hợp lệ sẽ yêu cầu xác minh thay vì chọn ngẫu nhiên.

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class MissingAddressPolicy {
    enum Action {
        NOT_APPLICABLE, KEEP_PENDING,
        KEEP_OBSERVED, ENRICH_VERIFIED,
        QUARANTINE, REVIEW_CONTEXT, REVIEW_CONFLICT
    }

    record Order(
        String orderId,
        String deliveryMethod,
        String status,
        String rawAddress
    ) {}

    record AddressEvidence(
        String evidenceId,
        String orderId,
        String address,
        Instant confirmedAt,
        Instant recordedAt,
        boolean approved
    ) {}

    record Decision(
        Action action,
        String reasonCode,
        String evidenceId
    ) {}

    static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static Decision decide(
        Order order,
        List<AddressEvidence> evidences,
        Instant asOf
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(evidences);
        Objects.requireNonNull(asOf);

        if (missing(order.deliveryMethod()) || missing(order.status())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNKNOWN_APPLICABILITY", null
            );
        }
        if ("PICKUP".equals(order.deliveryMethod())) {
            return new Decision(
                Action.NOT_APPLICABLE, "NO_DELIVERY_ADDRESS_NEEDED", null
            );
        }
        if (!"SHIP".equals(order.deliveryMethod())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNKNOWN_DELIVERY_METHOD", null
            );
        }
        if ("DRAFT".equals(order.status())) {
            return new Decision(
                Action.KEEP_PENDING, "NOT_YET_REQUIRED", null
            );
        }
        if (!"PAID".equals(order.status())
                && !"READY_TO_SHIP".equals(order.status())) {
            return new Decision(
                Action.REVIEW_CONTEXT, "UNMAPPED_ORDER_STATUS", null
            );
        }
        if (!missing(order.rawAddress())) {
            return new Decision(
                Action.KEEP_OBSERVED, "RAW_ADDRESS_PRESENT", null
            );
        }

        List<AddressEvidence> accepted = evidences.stream()
            .filter(Objects::nonNull)
            .filter(e -> e.approved()
                && Objects.equals(e.orderId(), order.orderId())
                && !missing(e.address())
                && e.confirmedAt() != null
                && e.recordedAt() != null
                && !e.confirmedAt().isAfter(asOf)
                && !e.recordedAt().isAfter(asOf))
            .sorted(Comparator.comparing(AddressEvidence::evidenceId))
            .toList();

        if (accepted.size() == 1) {
            return new Decision(
                Action.ENRICH_VERIFIED,
                "VERIFIED_ORDER_CONFIRMATION",
                accepted.get(0).evidenceId()
            );
        }
        if (accepted.size() > 1) {
            return new Decision(
                Action.REVIEW_CONFLICT, "AMBIGUOUS_EVIDENCE", null
            );
        }
        return new Decision(
            Action.QUARANTINE, "REQUIRED_ADDRESS_MISSING", null
        );
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", "SHIP", "READY_TO_SHIP", null);
        Instant asOf = Instant.parse("2026-12-10T05:00:00Z");
        Decision decision = decide(order, List.of(), asOf);
        System.out.println(decision.action()); // QUARANTINE
        System.out.println(decision.reasonCode());
    }
}
```

Trong ví dụ, một giá trị địa chỉ nonblank chỉ trả `KEEP_OBSERVED`; **không chứng minh địa chỉ chính xác, giao được hàng hoặc người mua đã xác nhận**. Việc trả `ENRICH_VERIFIED` cũng **không tự cập nhật địa chỉ**: thành phần được cấp quyền vận hành cần truy xuất bằng chứng bằng `evidenceId`, xác nhận điều kiện áp dụng và ghi kết quả có audit. Cấu trúc `Decision` cố ý **không mang địa chỉ gốc** để tránh lộ dữ liệu trong log.

Để thực hiện với khối lượng lớn, không nên quét toàn bộ danh sách `evidences` cho mỗi đơn. Hãy truy vấn nguồn theo khóa, sử dụng index/cache theo ID và version, hoặc xử lý bằng join được kiểm soát. Trong hệ thống có thời gian hiệu lực hoặc bản xác nhận bị thu hồi, bộ lọc ứng viên phải bổ sung trạng thái hiệu lực và quy tắc chọn phiên bản đúng thời điểm.

## 12. Theo dõi chất lượng gốc, chất lượng sau xử lý và mức độ được sử dụng

Sau xử lý thiếu, hãy giữ **ba họ chỉ số** khác nhau:

| Chỉ số | Tử số / mẫu số | Câu hỏi |
| --- | --- | --- |
| **Raw required-missing rate** | Số dòng bắt buộc thiếu trong snapshot gốc / số dòng thuộc tập bắt buộc | Nguồn gửi đến đầy đủ đến đâu? |
| **Verified enrichment rate** | Số dòng được bổ sung từ bằng chứng hợp lệ / số dòng thiếu bắt buộc gốc | Chúng ta khôi phục được bao nhiêu dựa trên chứng cứ? |
| **Residual missing rate** | Số dòng còn thiếu sau bổ sung / **cùng số dòng thuộc tập bắt buộc gốc** | Sau xử lý, còn tồn đọng bao nhiêu trong tập ban đầu? |
| **Unverified imputation share** | Số giá trị ước lượng / số giá trị được đưa vào phép phân tích | Bao nhiêu dữ liệu không phải quan sát/xác nhận trực tiếp? |
| **Operational eligibility rate** | Số dòng được phép đi tiếp / số dòng cần xử lý của bước nghiệp vụ | Tác vụ downstream nhận được bao nhiêu dữ liệu? |
| **Quarantine backlog** | Số trường hợp lỗi đang chờ xử lý, phân theo tuổi và mức ảnh hưởng | Hàng đợi tồn đọng tăng hay giảm? |
| **Exclusion rate** | Số dòng bị loại khỏi một phân tích / tổng dòng của tập mục tiêu ban đầu | Kết quả phân tích đã bỏ ngoài bao nhiêu dữ liệu? |

Khi dữ liệu được bổ sung, cần kiểm tra lại **độ hợp lệ, nhất quán và tính chính xác** theo yêu cầu, không coi điền xong là tự động đạt cả sáu khía cạnh. Đồng thời, phân tách kết quả **đã xác minh**, **đã suy ra từ quy tắc** và **đã ước lượng** để người dùng biết mức tin cậy.

### Ví dụ minh họa về mẫu số

Giả sử batch có **1.200 đơn**:

- **800** đơn `SHIP` đã tới trạng thái cần địa chỉ, trong đó **80** đơn thiếu địa chỉ.
- **400** đơn `PICKUP`; trong nhóm này có **250** địa chỉ trống nhưng **không áp dụng**, không được tính vào lỗi thiếu địa chỉ giao hàng.
- Trong 80 đơn bắt buộc còn thiếu, có **20** đơn được bổ sung bằng bản xác nhận địa chỉ **riêng cho đơn và đủ điều kiện**.
- Còn lại **60** đơn thiếu: **40** đơn `READY_TO_SHIP` được cách ly khỏi bước tạo vận đơn, **20** đơn `PAID` được giữ thiếu để chờ người mua bổ sung, theo chính sách giả định.

Khi đó:

\[
\text{Raw missing rate}=\frac{80}{800}=10\%.
\]

\[
\text{Verified enrichment rate}=\frac{20}{80}=25\%.
\]

\[
\text{Residual missing rate}=\frac{60}{800}=7,5\%.
\]

**Cách ly 40 đơn không làm tỷ lệ thiếu gốc giảm.** Nếu chỉ xem 760 đơn còn trong một luồng vận hành sau khi cách ly và đã enrich, tỷ lệ thiếu còn `20/760 \approx 2,63\%`, nhưng đó là **mẫu số khác** nên không được đem so trực tiếp với 10% gốc như bằng chứng đã khắc phục toàn bộ lỗi. Báo cáo phải thể hiện cả 40 đơn bị cách ly và 20 đơn chờ bổ sung.

Các nhóm trong ví dụ được quy ước **không chồng lấn**; với dữ liệu thực, một đơn có thể xuất hiện trong nhiều lần chạy hoặc chuyển trạng thái giữa các snapshot. Chỉ số phải chốt `run_id`/`snapshot_id` và khóa đơn duy nhất trước khi cộng.

## 13. Vận hành xử lý thiếu trong pipeline

Một luồng thực hành có thể:

```mermaid
flowchart TD
    A["Snapshot/batch đầu vào + profiling"] --> B["Kiểm tra bắt buộc theo ngữ cảnh"]
    B --> C["Ghi missing_state và evidence"]
    C --> D{"Chính sách xử lý"}
    D -->|"Không áp dụng/chưa đến hạn"| E["Giữ thiếu, có cờ và thời điểm xem lại"]
    D -->|"Có nguồn xác nhận"| F["Bổ sung dẫn xuất, giữ raw và provenance"]
    D -->|"Thiếu bắt buộc, nguy cơ cao"| G["Quarantine/chặn bước nghiệp vụ"]
    D -->|"Phân tích cho phép ước lượng"| H["Imputation tách biệt + đánh dấu"]
    F --> I["Kiểm tra lại tính hợp lệ/chính xác"]
    E --> J["Metrics và dashboard"]
    G --> J
    H --> J
    I --> J
    J --> K["Sửa nguồn, backfill, đánh giá lại"]
```

Các yêu cầu vận hành quan trọng:

1. **Quy tắc có version và chủ sở hữu:** ai phê duyệt việc coi địa chỉ bắt buộc, nguồn nào được dùng bổ sung, khi nào cách ly.
2. **Dấu vết và idempotency:** retry một job không được tạo thêm bản sửa hoặc nhân số lượng lỗi; lưu khóa `(snapshot_id, record_key, rule_version, decision_version)` phù hợp.
3. **Đánh giá lại có kiểm soát:** khi bằng chứng tới muộn, sửa trên phiên bản mới và cập nhật downstream; không thay đổi số đã chốt mà không để lại lịch sử.
4. **Quản trị dữ liệu nhạy cảm:** không nhúng địa chỉ, số điện thoại, thu nhập hay dữ liệu cá nhân thô vào log lỗi; quản lý bằng chứng trong kho có phân quyền.
5. **Cảnh báo theo mức rủi ro:** thiếu địa chỉ một đơn đang chờ tạo vận đơn quan trọng hơn thiếu mô tả tùy chọn; ngưỡng phải gắn với SLA và hậu quả nghiệp vụ.
6. **Không làm mất tập lỗi:** dù loại khỏi một phép tính hay hàng đợi vận hành, vẫn có báo cáo trên tập đầu vào và backlog lỗi chưa xử lý.

### Các trạng thái xử lý cần tách khỏi kết quả chất lượng

Một bản ghi có thể có `quality_outcome=FAIL` nhưng `remediation_state=WAITING_FOR_CUSTOMER`. Khi bổ sung thành công, một lần đánh giá mới có thể tạo `quality_outcome=PASS` và `remediation_state=RESOLVED`. Không cần xóa kết quả `FAIL` cũ; nó mô tả đúng tình trạng tại snapshot cũ và giúp đo thời gian phát hiện/khắc phục.

Ngược lại, nếu việc bổ sung bằng chứng không đủ chắc chắn, outcome có thể là `INDETERMINATE` và remediation `NEEDS_REVIEW`. Không đồng nhất “đã chạy xử lý” với “đã đủ dữ liệu và chính xác”.

## 14. Các bẫy hay gặp

| Bẫy | Hậu quả | Biện pháp tránh |
| --- | --- | --- |
| Dùng `COUNT(column)` rồi coi là tổng dòng | `NULL` biến mất khỏi mẫu số | Dùng `COUNT(*)` và `COUNT(*) FILTER` theo phạm vi rõ |
| Đếm `NULL` trên mọi đối tượng | Đơn không áp dụng cũng bị báo thiếu | Xác định điều kiện bắt buộc trước |
| Thay `NULL` bằng `0` hoặc ngày giả | Tăng tỷ lệ not-null nhưng gây sai nghiệp vụ | Giữ thiếu hoặc dùng sentinel có contract và cờ |
| Điền địa chỉ mặc định từ hồ sơ khách | Có thể gửi hàng sai nơi khách chọn | Chỉ dùng xác nhận đúng đơn/đúng thời điểm |
| Điền mean/mode để “sửa” giao dịch | Biến ước lượng thành số liệu tài chính giả | Chỉ impute khi bài toán cho phép, gắn provenance |
| Xóa mọi dòng thiếu | Mất lịch sử và làm lệch mẫu phân tích | Cách ly hoặc loại theo phép dùng; không xóa vô căn cứ |
| Báo “chất lượng tăng” sau khi lọc dòng lỗi | Tỷ lệ đẹp lên do đổi mẫu số | Công bố tỷ lệ gốc, after-treatment và exclusion riêng |
| Dùng nguồn hiện tại cho snapshot cũ | Rò rỉ thông tin tương lai, không tái hiện được | Dùng bằng chứng/phiên bản hợp lệ as-of |
| Không đo nguồn tham chiếu bị thiếu/chồng lấn | Ghép sai hoặc lấy một giá trị bất kỳ | Trạng thái `NO_REFERENCE`/`AMBIGUOUS_EVIDENCE` |
| Ghi đè giá trị raw | Không chứng minh được sửa gì và vì sao | Raw + effective + evidence + version |
| Không kiểm tra sau khi bổ sung | Giá trị có mặt nhưng sai/không hợp lệ | Chạy lại kiểm tra hợp lệ, chính xác, nhất quán |
| Không giám sát sự kiện tới muộn | Ban đầu thiếu, sau đó có nhưng báo cáo không đổi | Lưu cutoff, phiên bản và cơ chế re-evaluate |
| Phân tích chỉ trên dòng complete case mà không ghi coverage | Đánh giá sai nhóm khách/đơn thiếu nhiều | Báo exclusion rate và phân tích thiên lệch |

## 15. Bài tập tình huống

Một công ty thương mại điện tử có dữ liệu đơn hàng theo snapshot cuối ngày. Bạn phụ trách xây dựng chính sách chất lượng cho `shipping_address`, `coupon_code` và `payment_amount_vnd`.

Thông tin ban đầu:

- `shipping_address` trống ở một số đơn giao tận nơi và nhiều đơn nhận tại cửa hàng.
- `coupon_code` trống trong đa số đơn không dùng mã giảm giá.
- `payment_amount_vnd` trống ở một số đơn chưa thanh toán và một số đơn đã báo `PAID`.
- Hệ thống khách hàng có `default_address`, nhưng một đơn có thể được giao cho người khác.
- Hệ thống thanh toán có các sự kiện thanh toán đã được xác nhận/đối soát, nhưng dữ liệu có thể đến muộn.

**Câu hỏi thực hành:**

1. Xây dựng bảng `required_when` cho từng thuộc tính theo trạng thái đơn và loại giao dịch. Chỉ rõ khi nào `NULL` là **không áp dụng**, **chưa đến hạn**, **thiếu bắt buộc** hoặc **chưa thể xác minh**.
2. Có nên lấy `default_address` để điền `shipping_address` của đơn `READY_TO_SHIP`? Nếu không, cần bằng chứng nào để dùng một giá trị cụ thể?
3. `coupon_code` trống có nên điền `"NONE"` không? Nêu trường hợp làm như vậy chỉ là **nhãn phân tích** và cách giữ giá trị gốc.
4. `payment_amount_vnd` ở đơn `PAID` thiếu nhưng các đơn tương tự có trung vị 200.000 VND. Có được điền 200.000 VND làm số tiền thực thu không? Đề xuất nguồn đối chiếu phù hợp.
5. Nếu một batch có 800 đơn giao đã tới mốc cần địa chỉ, 80 đơn thiếu; 20 đơn được bổ sung bằng bằng chứng đúng đơn, 40 đơn cách ly và 20 đơn tiếp tục chờ, hãy tính **raw missing rate**, **verified enrichment rate**, **residual missing rate** và giải thích vì sao cách ly không làm dữ liệu đầu vào bớt thiếu.
6. Thiết kế một kết quả kiểm tra tối thiểu gồm `rule_id`, `rule_version`, `record_key`, `missing_state`, `decision_code`, `evidence_id`, `as_of` và `remediation_state`; xác định nơi lưu địa chỉ nhạy cảm.
7. Giả sử dữ liệu thiếu `payment_id` tập trung ở các giao dịch thất bại. Việc xóa toàn bộ dòng thiếu ID trước khi đo tỷ lệ thất bại gây thiên lệch như thế nào? Bạn sẽ báo coverage và phân tích độ nhạy ra sao?

**Gợi ý tự kiểm:** Không tự điền địa chỉ mặc định cho đơn nếu chưa có bằng chứng khách chọn địa chỉ đó. `coupon_code` trống có thể biểu diễn “không áp dụng” ở đơn không dùng mã; nếu tạo nhãn `NONE`, dùng trường dẫn xuất và giữ raw. Tiền thực thu phải dựa trên các sự kiện thanh toán có thẩm quyền và cùng cutoff, không phải median. Với câu 5: lần lượt **10%**, **25%** và **7,5%**, còn 40 đơn cách ly vẫn thuộc tập thiếu của snapshot gốc.

## Checklist ra quyết định có căn cứ

- [ ] Xác định grain, cửa sổ, snapshot và **điều kiện bắt buộc** theo nghiệp vụ.
- [ ] Phân biệt `NULL`, blank, placeholder, missing row, không áp dụng và thiếu ngữ cảnh.
- [ ] Khảo sát tỷ lệ thiếu theo nguồn, kênh, thời gian, nhóm quan trọng và tác động.
- [ ] Kiểm tra giả định missingness; không tự nhận MCAR/MAR/MNAR là đã được chứng minh.
- [ ] Đánh giá lựa chọn giữ thiếu, xác minh/bổ sung, imputation, cách ly và loại khỏi tập dùng.
- [ ] Không tạo giá trị giả để vượt `NOT NULL` hoặc làm đẹp dashboard.
- [ ] Với bổ sung, bảo đảm đúng thực thể, ngữ nghĩa, thời điểm, nguồn, quyền dùng và tính duy nhất của bằng chứng.
- [ ] Giữ `raw` và `effective`, provenance, `rule_version`, `as_of` và lịch sử thay đổi.
- [ ] Imputation chỉ dùng ở bài toán cho phép, có cờ và đánh giá thiên lệch/leakage.
- [ ] Cách ly hoặc loại khỏi phép dùng **không đồng nghĩa xóa nguồn** hay sửa chất lượng gốc.
- [ ] Báo các chỉ số raw, residual, verified enrichment, imputed share, exclusion và quarantine backlog riêng.
- [ ] Kiểm tra lại các chiều hợp lệ/chính xác/nhất quán sau khi xử lý.
- [ ] Có owner, SLA, cảnh báo và quy trình backfill/retry có truy vết.

## Ghi nhớ

**Giữ thiếu**, **bổ sung** và **loại bỏ** đều có thể là lựa chọn đúng, nhưng chỉ khi phù hợp **mục đích sử dụng, mức độ bắt buộc, bằng chứng và tác động nghiệp vụ**. Giá trị `NULL` đôi khi trung thực hơn một con số hoặc chuỗi được điền theo suy đoán. Bổ sung có căn cứ phải giữ được **nguồn xác nhận, thời điểm, phiên bản và lịch sử**; loại khỏi phân tích hay cách ly phải giữ **mẫu số đầu vào và số trường hợp tồn đọng**. Trong **DATA_QUALITY**, mục tiêu là dữ liệu đáng tin cho quyết định, không phải chỉ làm tỷ lệ ô không trống tăng lên.
