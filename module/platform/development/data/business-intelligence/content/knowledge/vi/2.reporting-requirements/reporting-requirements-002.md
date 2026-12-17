# Thu thập câu hỏi kinh doanh và tình huống sử dụng báo cáo

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mong muốn có báo cáo**, **câu hỏi kinh doanh** và **quyết định cần hỗ trợ**.
2. Xác định đúng người dùng, ngữ cảnh, thời điểm sử dụng và hành động sau khi xem báo cáo.
3. Phỏng vấn, quan sát quy trình và tổng hợp yêu cầu thành các tình huống sử dụng (use case) có thể xác nhận.
4. Chuyển yêu cầu thành KPI, chiều phân tích, mức hạt dữ liệu, tiêu chí nghiệm thu, quyền truy cập và nhu cầu cập nhật.
5. Phát hiện các yêu cầu mâu thuẫn, giả định chưa được kiểm chứng và ưu tiên phạm vi phát triển báo cáo.

## 1. Bắt đầu từ quyết định, không bắt đầu từ biểu đồ

Trong **Business Intelligence (BI)**, việc thu thập yêu cầu là quá trình tìm hiểu người dùng cần **ra quyết định gì**, bằng thông tin nào, trong điều kiện nào và sẽ làm gì sau khi nhận thông tin. Đây là bước đầu để xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật bằng **Excel, Power BI, Tableau hoặc Looker**.

Yêu cầu ban đầu thường được nói dưới dạng giải pháp: *“Làm cho tôi một dashboard doanh thu”*, *“Thêm một biểu đồ theo vùng”* hoặc *“Xuất tất cả dữ liệu ra Excel”*. Những câu này chưa đủ để xác định báo cáo thành công hay thất bại.

Ví dụ:

| Mức mô tả | Phát biểu | Ý nghĩa |
|---|---|---|
| Yêu cầu giao diện | “Tôi muốn dashboard đơn hàng trễ.” | Biết người dùng muốn nhìn thấy gì, nhưng chưa biết mục đích. |
| Câu hỏi kinh doanh | “Sáng nay khu vực nào còn nhiều đơn quá hạn giao chưa xử lý?” | Có đối tượng và vấn đề cần trả lời. |
| Quyết định | “Trưởng vận hành sẽ ưu tiên giao nhân sự xử lý nhóm đơn nào trước 09:00?” | Xác định người hành động và thời điểm. |
| Tiêu chí thành công | “Danh sách đơn quá hạn đúng tại thời điểm chốt; trưởng vùng tìm được đơn cần xử lý trong cuộc họp 08:30.” | Có cơ sở để nghiệm thu và theo dõi tác dụng. |

Chuỗi tư duy hữu ích là:

~~~mermaid
flowchart LR
    A["Mục tiêu / rủi ro kinh doanh"] --> B["Người ra quyết định"]
    B --> C["Câu hỏi cần trả lời"]
    C --> D["Chỉ số và lát cắt dữ liệu"]
    D --> E["Báo cáo / cảnh báo"]
    E --> F["Hành động trong quy trình"]
    F --> G["Đánh giá hiệu quả"]
~~~

Nếu chưa xác định được một hành động hoặc quyết định hợp lý sau khi xem báo cáo, cần hỏi thêm trước khi thiết kế giao diện.

## 2. Xác định những người liên quan

Một báo cáo có thể được yêu cầu bởi một người nhưng dữ liệu và quy trình lại thuộc nhiều nhóm. Vì vậy phải xác định rõ **người tài trợ**, **người sử dụng**, **người quyết định**, **chủ sở hữu chỉ số** và **người quản lý nguồn dữ liệu**. Một người có thể đảm nhiệm nhiều vai trò.

| Vai trò | Câu hỏi cần làm rõ | Đầu ra cần có |
|---|---|---|
| Người tài trợ / chủ sản phẩm báo cáo | Vấn đề ưu tiên nào cần giải quyết? Ranh giới phạm vi và nguồn lực là gì? | Mục tiêu, ưu tiên, người chấp thuận |
| Người ra quyết định | Khi nhìn thấy chỉ số thay đổi, anh/chị sẽ quyết định gì? | Danh sách quyết định và thời hạn hành động |
| Người xem / thao tác báo cáo | Báo cáo được mở ở đâu, lúc nào, bằng thiết bị gì? Cần lọc, xuất hay truy chi tiết? | Luồng sử dụng thực tế |
| Chủ sở hữu KPI (nghiệp vụ) | Công thức nào được công nhận? Xử lý trường hợp ngoại lệ thế nào? | Định nghĩa chỉ số có người xác nhận |
| Chủ hệ thống / dữ liệu | Nguồn dữ liệu nào có sẵn? Dữ liệu chốt lúc nào, độ tin cậy ra sao? | Khả năng đáp ứng, giới hạn nguồn |
| Quản trị quyền truy cập | Ai được xem dữ liệu theo vùng, cá nhân hoặc đơn hàng? | Quy tắc phân quyền |

**Phân biệt người xem với người hành động:** ban lãnh đạo có thể xem biểu đồ tổng; trưởng vùng cần danh sách ngoại lệ; nhân viên xử lý đơn cần mã đơn và hành động cụ thể. Một màn hình duy nhất chưa chắc đáp ứng tốt cả ba vai trò.

Khi có bất đồng, không chọn định nghĩa của người nói to nhất. Ghi rõ các cách hiểu, tác động đến số liệu và người có thẩm quyền quyết định. Ví dụ, tài chính có thể yêu cầu doanh thu **ghi nhận**, còn kinh doanh theo dõi giá trị **đơn đặt**; hai đại lượng khác nhau, cần tên và phạm vi riêng.

## 3. Kỹ thuật thu thập yêu cầu

### 3.1. Phỏng vấn bán cấu trúc

Chuẩn bị các nhóm câu hỏi nhưng để người dùng kể một tình huống thật trước khi chốt danh sách trường dữ liệu. Một cuộc phỏng vấn tốt có thể đi theo trình tự:

1. **Ngữ cảnh:** “Lần gần nhất anh/chị phải ra quyết định này là khi nào? Điều gì xảy ra?”
2. **Quyết định:** “Anh/chị có những lựa chọn nào? Điều gì khiến một lựa chọn tốt hơn?”
3. **Bằng chứng:** “Anh/chị xem số nào trước? Thường đối chiếu với kế hoạch hoặc kỳ nào?”
4. **Hành động:** “Khi thấy ngoại lệ, ai nhận việc? Qua kênh nào? Bao lâu phải xử lý?”
5. **Định nghĩa:** “Một ‘đơn trễ’ được tính từ lúc nào? Đơn hủy hoặc giao một phần xử lý ra sao?”
6. **Thực tế thao tác:** “Anh/chị đang dùng file, màn hình hay nhóm chat nào? Phải ghép dữ liệu thủ công ở bước nào?”
7. **Giới hạn:** “Dữ liệu chậm bao lâu vẫn dùng được? Ai không được xem chi tiết? Điều gì khiến báo cáo không thể dùng?”
8. **Ưu tiên:** “Nếu phiên bản đầu chỉ đáp ứng ba điều, điều nào bắt buộc có để anh/chị quyết định?”

Ưu tiên câu hỏi mở như *“Anh/chị đã xử lý lần gần nhất như thế nào?”* thay cho câu gợi ý *“Có phải anh/chị muốn một biểu đồ hình cột?”*. Hỏi sâu các từ mơ hồ như “hiệu quả”, “khách hàng mới”, “quá hạn”, “hôm nay” và yêu cầu người dùng cung cấp **một ví dụ cụ thể**.

### 3.2. Quan sát công việc và xem hiện vật

Phỏng vấn cho biết người dùng **nói rằng họ làm gì**; quan sát cho thấy họ **thực sự làm gì**. Có thể xem một quy trình họp, một tệp Excel đang dùng, mẫu báo cáo gửi qua email hoặc cách chuyển đơn bất thường cho người xử lý. Ghi lại các thao tác sao chép, đối chiếu, chỉnh công thức và các trường dữ liệu họ phải tra ở hệ thống khác. Tránh thu thập thông tin cá nhân không cần thiết cho yêu cầu.

### 3.3. Workshop đối chiếu và xác nhận

Khi các nhóm có định nghĩa khác nhau, tổ chức buổi làm rõ với chủ sở hữu chỉ số và chủ dữ liệu. Dùng một ví dụ giao dịch cụ thể để kiểm tra từng cách tính. Kết thúc phải có **quyết định được ghi nhận**, **vấn đề còn mở**, **người chịu trách nhiệm** và **ngày cần phản hồi**.

### 3.4. Nguyên mẫu sớm

Phác thảo bảng hoặc dashboard bằng giấy, Excel hay công cụ thiết kế để người dùng thử tìm một câu trả lời. Nguyên mẫu giúp phát hiện các bộ lọc, nhãn và thứ tự ưu tiên thiếu hợp lý. **Nguyên mẫu không xác nhận độ đúng của dữ liệu**; công thức và nguồn vẫn cần kiểm tra riêng.

## 4. Ghi nhận yêu cầu ở các lớp khác nhau

Một mô tả kiểu *“Báo cáo phải nhanh và có thể lọc”* chưa thể triển khai và nghiệm thu. Nên phân tách:

| Lớp yêu cầu | Cần ghi gì? | Ví dụ rõ ràng |
|---|---|---|
| **Kinh doanh** | Mục tiêu, quyết định, người phụ trách, giá trị dự kiến | “Trưởng vùng xác định đơn quá hạn cần ưu tiên xử lý lúc 08:30 hằng ngày.” |
| **Phân tích** | KPI, công thức, phạm vi, mốc so sánh, chiều phân tích, ngoại lệ | “Đếm mã đơn duy nhất còn quá hạn tại thời điểm chốt 08:00; tách theo vùng.” |
| **Chức năng** | Trang, bảng, lọc, xem chi tiết, xuất và thao tác | “Từ tổng số đơn quá hạn, mở được danh sách mã đơn theo vùng và số giờ quá hạn.” |
| **Phi chức năng** | Cập nhật, thời gian tải, độ khả dụng, thiết bị, lịch sử | “Dữ liệu chốt 08:00, cập nhật xong trước 08:15 và hiển thị giờ chốt.” |
| **Quản trị dữ liệu** | Nguồn, đối soát, phân quyền, chủ sở hữu, lưu vết | “Trưởng vùng chỉ thấy đơn thuộc vùng được cấp quyền; tổng đếm đối soát với nguồn đơn hàng.” |

**Đừng khóa công cụ quá sớm.** Nhu cầu lọc theo vùng hoặc xem chi tiết có thể được triển khai bằng Excel, Power BI, Tableau hoặc Looker tùy hạ tầng và quyền truy cập hiện có. Hãy ghi điều người dùng cần thực hiện trước khi chọn công nghệ.

### Câu hỏi phải giải quyết khi định nghĩa KPI

- **Đối tượng đếm là gì?** Một đơn hàng, một dòng sản phẩm, một khách hàng hay một lượt giao?
- **Mức hạt dữ liệu là gì?** Một hàng trên báo cáo đại diện cho điều gì? Nếu nối nhiều bảng, có nguy cơ nhân bản đối tượng không?
- **Mốc thời gian nào?** Ngày tạo, ngày giao dự kiến, ngày hoàn tất hay ngày ghi nhận? Dùng múi giờ nào, dữ liệu cuối ngày hay ảnh chụp tại một giờ cố định?
- **Phạm vi và loại trừ?** Đơn hủy, hoàn một phần, giao lại, đơn thử nghiệm, dữ liệu lỗi được xử lý thế nào?
- **Đơn vị và hiển thị?** VNĐ hay triệu VNĐ, phần trăm hay điểm phần trăm, có làm tròn không?
- **Mục tiêu và so sánh?** Theo kế hoạch, cùng ngày tuần trước, cùng kỳ năm trước hay ngưỡng SLA?
- **Ai phê duyệt định nghĩa?** Một KPI chưa được nghiệp vụ xác nhận không nên mặc nhiên trở thành chỉ số chuẩn.

## 5. Mẫu ghi tình huống sử dụng báo cáo

**Use case** mô tả một người dùng, ở một thời điểm và điều kiện cụ thể, dùng báo cáo để đạt mục tiêu. Nên tách use case khỏi danh sách trường dữ liệu; chỉ có danh sách cột sẽ không cho biết báo cáo được sử dụng như thế nào.

| Trường ghi nhận | Nội dung cần điền |
|---|---|
| Mã, tên, phiên bản | Mã duy nhất, mô tả ngắn và ngày cập nhật yêu cầu |
| Người dùng chính và người chấp thuận | Vai trò, phạm vi dữ liệu được xem |
| Mục tiêu / quyết định | Người dùng muốn giải quyết vấn đề gì, bằng hành động nào |
| Kích hoạt và tần suất | Sự kiện hoặc lịch khiến người dùng mở báo cáo |
| Câu hỏi kinh doanh | Viết như câu hỏi có thể trả lời bằng dữ liệu |
| KPI và định nghĩa | Công thức, điều kiện tính, đơn vị, kỳ, người sở hữu |
| Chiều phân tích / bộ lọc | Khu vực, sản phẩm, trạng thái, nhóm thời gian... |
| Luồng sử dụng chính | Mở báo cáo → nhận diện ngoại lệ → lọc → xem chi tiết → hành động |
| Ngoại lệ và đường đi thay thế | Dữ liệu thiếu, cập nhật thất bại, không có quyền, không có kết quả |
| Nguồn và mức hạt | Hệ thống, trường đầu vào, khóa, cập nhật và giới hạn biết trước |
| Nghiệm thu | Ví dụ số liệu có đáp án, hành vi cần kiểm tra, ai ký xác nhận |
| Ưu tiên và phụ thuộc | Bắt buộc/để sau, dữ liệu hoặc quyết định còn chờ |

Một cách rút gọn để thảo luận với người dùng là:

> **Khi** [tình huống xảy ra], **tôi là** [vai trò] **muốn biết** [câu hỏi / KPI theo phạm vi] **để** [đưa ra quyết định / thực hiện hành động], **trước** [thời hạn].

Câu này giúp bộc lộ ngữ cảnh, nhưng **chưa thay thế** từ điển KPI, sơ đồ dữ liệu và tiêu chí nghiệm thu.

## 6. Ví dụ xuyên suốt: thu thập yêu cầu báo cáo đơn giao quá hạn

Giả sử một công ty phân phối có ba vùng **Miền Bắc, Miền Trung, Miền Nam**. Đây là **tình huống giả định để học**, không phải dữ liệu doanh nghiệp thực tế.

### 6.1. Yêu cầu ban đầu và kết quả phỏng vấn

Yêu cầu ban đầu từ trưởng vận hành: *“Tôi cần dashboard đơn giao trễ mỗi ngày.”*

Sau khi hỏi về cuộc họp và quan sát cách làm hiện tại, nhóm BI ghi nhận:

- Trưởng vùng họp lúc **08:30** mỗi ngày và cần phân công nhân sự kiểm tra các đơn **đã qua hạn giao nhưng chưa hoàn tất**.
- Số liệu cần là **ảnh chụp tình trạng lúc 08:00**, theo múi giờ **Asia/Ho_Chi_Minh (UTC+07:00)**. Mục tiêu cập nhật xong trước **08:15** để có thời gian xem trước cuộc họp.
- Trưởng vùng muốn xem **số đơn đang quá hạn**, **số đơn quá hạn trên 24 giờ**, phân bố theo vùng, rồi mở danh sách mã đơn cần xử lý.
- Đơn đã giao trước hoặc đúng thời điểm chốt không nằm trong danh sách tồn quá hạn; đơn đã hủy trước hoặc đúng thời điểm chốt cũng không thuộc danh sách. **Đơn giao xong nhưng từng giao muộn** là câu hỏi lịch sử khác, không gộp vào KPI tồn quá hạn hiện tại.
- Mỗi trưởng vùng chỉ được xem danh sách đơn của vùng mình phụ trách; ban điều hành được xem tổng toàn công ty theo phân quyền đã phê duyệt.

### 6.2. Đặc tả một use case đã làm rõ

| Thành phần | Đặc tả mẫu |
|---|---|
| ID | UC-OPS-01 |
| Tên | Rà soát đơn chưa hoàn tất đã quá hạn giao |
| Người dùng chính | Trưởng vận hành vùng |
| Kích hoạt | 08:30 hằng ngày, sau kỳ chốt dữ liệu 08:00 |
| Quyết định | Vùng và mã đơn nào cần giao người xử lý trước |
| KPI chính | Số đơn đang quá hạn tại 08:00; số đơn trong nhóm đó quá hạn trên 24 giờ |
| Chiều / thao tác | Theo vùng; danh sách mã đơn, hạn giao, thời gian quá hạn; lọc vùng và xem chi tiết |
| Đầu ra hành động | Danh sách đơn được giao người phụ trách trong quy trình vận hành |
| Điều kiện dữ liệu | Một mã đơn chỉ được đếm một lần; loại đơn đã giao hoặc hủy trước/đúng giờ chốt |
| Cập nhật | Chốt lúc 08:00 theo giờ Việt Nam; dữ liệu sẵn sàng trước 08:15; hiển thị thời điểm chốt và cập nhật |
| Quản trị | Trưởng vận hành xác nhận nghiệp vụ; nhóm dữ liệu xác nhận nguồn; người quản trị xác nhận quyền xem |

**Định nghĩa nghiệp vụ tại thời điểm chốt T:**

~~~text
Một đơn được tính là ĐANG QUÁ HẠN khi đồng thời:
  hạn_giao < T
  VÀ (thời_điểm_giao_thành_công trống HOẶC > T)
  VÀ (thời_điểm_hủy trống HOẶC > T)

Số đơn đang quá hạn = đếm SỐ MÃ ĐƠN DUY NHẤT thỏa tất cả điều kiện.

Số đơn quá hạn trên 24 giờ = đếm các đơn đang quá hạn
  có T - hạn_giao > 24 giờ.
~~~

Nếu một đơn có nhiều bản ghi cập nhật trạng thái, phải xác định trạng thái **tính đến T** rồi mới đếm mã đơn duy nhất. Đơn có hạn giao bị thiếu hoặc sai định dạng cần xuất hiện ở chỉ số **lỗi chất lượng dữ liệu**, không được lặng lẽ xem là đúng hạn.

### 6.3. Dữ liệu mẫu để xác nhận cách hiểu

Dưới đây là bảy đơn giả định. Tất cả thời điểm đều theo giờ Việt Nam; **T = 08:00 ngày 10/11/2026**. Dấu “—” nghĩa là chưa có thời điểm ghi nhận sự kiện tương ứng.

| Mã đơn | Vùng | Hạn giao | Giao thành công | Hủy |
|---|---|---|---|---|
| DH101 | Miền Nam | 09/11 18:00 | — | — |
| DH102 | Miền Nam | 08/11 08:00 | — | — |
| DH103 | Miền Bắc | 10/11 07:00 | 10/11 07:30 | — |
| DH104 | Miền Bắc | 11/11 09:00 | — | — |
| DH105 | Miền Trung | 09/11 12:00 | — | 09/11 10:00 |
| DH106 | Miền Nam | 09/11 06:00 | — | — |
| DH107 | Miền Bắc | 09/11 20:00 | — | — |

**Kết quả mong đợi tại T:**

| Kết quả | Giá trị | Diễn giải |
|---|---:|---|
| Số đơn đang quá hạn toàn công ty | **4** | DH101, DH102, DH106, DH107 |
| Số đơn quá hạn trên 24 giờ | **2** | DH102 (48 giờ) và DH106 (26 giờ) |
| Miền Nam | **3** | DH101, DH102, DH106 |
| Miền Bắc | **1** | DH107 |
| Miền Trung | **0** | DH105 đã hủy trước T |

DH103 đã giao lúc 07:30 nên **không còn tồn quá hạn** ở thời điểm T, mặc dù giao sau hạn 07:00; nếu muốn theo dõi **tỷ lệ giao trễ trong kỳ**, cần một KPI khác với tập mẫu và mẫu số được định nghĩa riêng. DH104 chưa đến hạn nên cũng không được tính.

### 6.4. Nối yêu cầu tới nguồn dữ liệu

| Thông tin báo cáo | Trường nghiệp vụ dự kiến | Nguồn cần xác minh | Rủi ro cần hỏi |
|---|---|---|---|
| Đơn duy nhất | Mã đơn | Hệ thống quản lý đơn hàng (OMS) | Có đơn tách chuyến hoặc thay mã không? |
| Vùng phụ trách | Vùng của đơn tại thời điểm T | OMS / bảng phân công vùng | Vùng có thay đổi sau khi tạo đơn không? |
| Hạn giao | Thời điểm giao cam kết | OMS | Có thay đổi hạn theo thỏa thuận? Lưu lịch sử không? |
| Giao thành công | Thời điểm giao thực tế | Hệ thống vận chuyển / giao nhận | Sự kiện có đến muộn, trùng hoặc sửa ngược thời gian không? |
| Hủy đơn | Thời điểm hủy có hiệu lực | OMS | Trạng thái hủy và hoàn tác được ghi thế nào? |
| Thời điểm chốt | T = 08:00 hằng ngày | Lịch chụp dữ liệu / hệ thống BI | Có tái dựng được trạng thái tại T khi dữ liệu đến muộn không? |

Ví dụ này **chưa chứng minh hệ thống thật có đủ trường**. Trong dự án, nhóm BI phải kiểm tra mẫu dữ liệu, khóa liên kết, lịch sử sự kiện và khả năng tái dựng trạng thái tại thời điểm T. Nếu nguồn chỉ giữ trạng thái hiện tại, việc chạy lại báo cáo lịch sử có thể cho kết quả khác; cần nêu rõ giới hạn hoặc thiết kế cơ chế lưu ảnh chụp.

### 6.5. Tiêu chí nghiệm thu có thể kiểm thử

Viết yêu cầu có hành vi và kết quả kỳ vọng, thay cho câu mơ hồ *“hiển thị đúng số liệu”*.

1. **Số lượng:** Cho dữ liệu bảy đơn ở mục 6.3 và thời điểm T, tổng đơn đang quá hạn phải bằng **4**, số đơn quá hạn trên 24 giờ bằng **2**.
2. **Ngoại lệ:** DH103, DH104, DH105 không xuất hiện trong danh sách đơn đang quá hạn; DH102 chỉ được đếm một lần kể cả khi có nhiều bản ghi trạng thái.
3. **Lọc:** Khi chọn Miền Nam, tổng phải bằng **3** và danh sách chỉ gồm DH101, DH102, DH106; chọn Miền Trung phải bằng **0**.
4. **Cập nhật:** Báo cáo phải hiển thị giờ chốt 08:00 và trạng thái làm mới. Nếu không đạt mục tiêu sẵn sàng trước 08:15, người dùng phải thấy cảnh báo dữ liệu cũ và không nhầm số cũ là số sáng nay.
5. **Quyền:** Trưởng vùng chỉ thấy chi tiết vùng được cấp quyền; khi xuất dữ liệu cũng phải tuân thủ quy tắc đó.
6. **Truy vết:** Số tổng phải đối soát được với danh sách mã đơn sau áp dụng cùng quy tắc thời điểm, loại trừ và đếm duy nhất.

Lưu ý: **08:15 là mục tiêu vận hành trong yêu cầu mẫu**, không phải cam kết hệ thống đang đáp ứng. Khả năng đạt mục tiêu này phải được chủ dữ liệu và kỹ thuật xác minh.

## 7. Biến ghi chú phỏng vấn thành backlog rõ ràng

Sau khi thu thập, nên chuyển thông tin thành các đơn vị công việc có thể bàn giao. Ví dụ:

| ID | Hạng mục | Giá trị cho quyết định | Mức ưu tiên đề xuất | Điều kiện trước khi làm |
|---|---|---|---|---|
| R-01 | Chuẩn hóa KPI “đang quá hạn tại T” | Tránh mỗi nhóm đếm khác nhau | **Bắt buộc** | Chủ vận hành chốt quy tắc hủy, giao và hạn |
| R-02 | Tổng theo vùng và danh sách mã đơn | Trưởng vùng phân công xử lý | **Bắt buộc** | Có khóa mã đơn và vùng đáng tin |
| R-03 | Dữ liệu sẵn sàng trước họp, cảnh báo khi cũ | Tránh hành động từ dữ liệu lỗi thời | **Bắt buộc** | Xác nhận thời gian dữ liệu nguồn đến |
| R-04 | Phân quyền vùng và kiểm soát xuất | Chia sẻ đúng người | **Bắt buộc** | Có bảng quyền được phê duyệt |
| R-05 | Xu hướng quá hạn theo tuần | Đánh giá cải thiện dài hơn | **Nên có** | Có lịch sử trạng thái hoặc ảnh chụp |
| R-06 | Dự báo khu vực dễ quá hạn | Chủ động điều phối | **Để sau** | Đủ dữ liệu lịch sử và năng lực kiểm định |

Có thể dùng **Must / Should / Could / Won't for now** (MoSCoW) hoặc một cách ưu tiên tương đương. Tính quan trọng không chỉ dựa trên việc người dùng yêu cầu nhiều lần; hãy cân nhắc **tác động quyết định**, **số người dùng**, **rủi ro sai**, **chi phí triển khai** và **phụ thuộc dữ liệu**. Một mục được ưu tiên cao nhưng nguồn dữ liệu chưa tồn tại phải được ghi là **đang bị chặn**, không âm thầm coi như đã sẵn sàng.

Quy tắc xử lý thay đổi:

1. Ghi đề xuất thay đổi, người yêu cầu, lý do và ví dụ đầu vào/đầu ra.
2. Đánh giá tác động tới định nghĩa KPI, mô hình dữ liệu, quyền xem, lịch cập nhật và các báo cáo đang dùng.
3. Xin xác nhận từ người sở hữu yêu cầu và các chủ sở hữu chỉ số liên quan.
4. Cập nhật phiên bản đặc tả và tiêu chí nghiệm thu; thông báo cho người dùng bị ảnh hưởng.

## 8. Kiểm tra tính đầy đủ trước khi bàn giao thiết kế

Trước khi dựng báo cáo trong Excel, Power BI, Tableau hay Looker, nên kiểm tra:

- **Quyết định:** có người chịu trách nhiệm, thời điểm và hành động sau khi xem báo cáo.
- **Ngữ cảnh:** đã xem cách người dùng hiện đang giải quyết vấn đề và những trường hợp ngoại lệ.
- **Định nghĩa:** mỗi KPI có công thức, đơn vị, mức hạt, phạm vi, thời gian và chủ sở hữu.
- **Dữ liệu:** đã nêu nguồn dự kiến, khóa nối, giới hạn dữ liệu, độ trễ và cách đối soát.
- **Giao diện:** đã có luồng tìm thông tin, bộ lọc, xem chi tiết và yêu cầu xuất nếu cần.
- **Vận hành:** có lịch cập nhật, tín hiệu dữ liệu cũ hoặc lỗi, trách nhiệm hỗ trợ.
- **Bảo mật:** có đối tượng được xem và quy tắc truy cập tới chi tiết nhạy cảm.
- **Nghiệm thu:** có ví dụ đầu vào và kết quả mong đợi, người xác nhận và danh sách vấn đề chưa chốt.

### Các lỗi thu thập yêu cầu thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Hỏi “muốn biểu đồ gì?” trước khi hỏi “quyết định gì?” | Báo cáo đẹp nhưng không được dùng | Bắt đầu từ tình huống gần nhất và hành động sau báo cáo |
| Chỉ lấy yêu cầu từ cấp quản lý | Bỏ sót thao tác, bộ lọc và ngoại lệ của người vận hành | Phỏng vấn cả người ra quyết định lẫn người xử lý trực tiếp |
| Dùng từ “doanh thu”, “đơn trễ”, “khách mới” mà không định nghĩa | Các nhóm tính ra số khác nhau | Lập từ điển KPI có ví dụ biên và chủ sở hữu |
| Không hỏi thời điểm chốt và dữ liệu đến muộn | Báo cáo sáng nay thay đổi khi mở lại | Xác định snapshot, lịch làm mới và chính sách sửa số |
| Bỏ qua quyền truy cập và xuất dữ liệu | Lộ chi tiết không cần thiết | Ghi yêu cầu bảo mật ngay trong use case |
| Chỉ viết “số liệu phải đúng” để nghiệm thu | Không có phép thử khách quan | Gắn dữ liệu mẫu với kết quả mong đợi và quy tắc loại trừ |
| Không ghi vấn đề đang chờ | Nhóm phát triển tự giả định sai | Quản lý danh sách quyết định còn mở và người chịu trách nhiệm |

## 9. Bài thực hành

Một trưởng kinh doanh nói: *“Tôi muốn báo cáo khách hàng mới theo tháng và biểu đồ so sánh các kênh.”* Hiện chưa có định nghĩa “khách hàng mới”; hệ thống có thông tin đăng ký và đơn hàng, nhưng thời điểm hai sự kiện này có thể khác nhau.

**Yêu cầu người học:**

1. Viết **ít nhất sáu câu hỏi phỏng vấn** để xác định mục đích quyết định, cách định nghĩa “mới”, thời điểm báo cáo, người dùng và hành động mong đợi.
2. Đề xuất **một câu use case** theo cấu trúc “Khi ... tôi là ... muốn ... để ... trước ...”.
3. Nêu **hai cách định nghĩa “khách hàng mới”** có thể dẫn đến số liệu khác nhau; chỉ ra ai cần chốt cách hiểu.
4. Viết **ba tiêu chí nghiệm thu có thể kiểm thử**. Có thể tự đặt dữ liệu nhỏ và kết quả mong đợi nhưng phải ghi rõ giả định, không coi đó là dữ liệu thực.
5. Xác định một yêu cầu có thể đưa vào phiên bản đầu và một yêu cầu nên để sau nếu dữ liệu lịch sử chưa đáng tin.

### Gợi ý tự đối chiếu

Một bộ câu hỏi tốt có thể làm rõ: trưởng kinh doanh sẽ phân bổ ngân sách kênh nào, dùng dữ liệu từ lúc nào đến lúc nào, “mới” nghĩa là lần đăng ký đầu hay lần mua đầu, một khách có nhiều tài khoản xử lý thế nào, kênh lấy tại lần tiếp xúc hay lần đặt hàng, và ai chịu trách nhiệm kiểm tra kết quả sau quyết định.

Hai định nghĩa mẫu: **khách đăng ký lần đầu trong tháng** và **khách phát sinh đơn mua đầu tiên trong tháng**. Người đăng ký tháng 9 nhưng mua đầu tháng 10 được tính khác nhau giữa hai định nghĩa. Chủ sở hữu KPI kinh doanh cần lựa chọn hoặc đặt tên rõ cho cả hai, phối hợp nhóm dữ liệu kiểm tra khả năng đo.

Use case mẫu: *“Khi họp phân bổ ngân sách vào ngày làm việc đầu tháng, tôi là trưởng kinh doanh muốn biết số khách mua lần đầu của tháng trước theo kênh để xem xét phân bổ hoạt động thu hút khách trong tháng tới.”*

Tiêu chí nghiệm thu mẫu: mỗi khách chỉ đếm một lần trong kỳ theo khóa đã thống nhất; khách đăng ký kỳ trước nhưng mua lần đầu kỳ này được đưa vào kỳ mua đầu nếu chọn định nghĩa theo giao dịch; tổng theo kênh phải đối soát với tổng khách mới nếu mỗi khách chỉ gán đúng một kênh. Các tiêu chí này vẫn cần bổ sung quy tắc thời gian, đơn hủy và kênh không xác định trước khi triển khai.

Phiên bản đầu có thể ưu tiên **từ điển KPI, báo cáo tổng theo tháng và đối soát số đếm**. Phân tích hành trình đa điểm chạm hoặc dự báo khách mới có thể để sau vì cần dữ liệu lịch sử và quy tắc quy đổi kênh chặt chẽ hơn.

## Tóm lược kiến thức

Thu thập yêu cầu báo cáo trong BI là quá trình **chuyển nhu cầu mơ hồ thành tình huống ra quyết định có thể quan sát, triển khai và kiểm thử**. Đầu ra quan trọng không phải danh sách biểu đồ mà là bộ yêu cầu được xác nhận: người dùng, câu hỏi kinh doanh, quyết định, KPI có định nghĩa, nguồn và mức hạt dữ liệu, thời điểm cập nhật, quyền xem, luồng sử dụng, ngoại lệ và tiêu chí nghiệm thu. Khi những yếu tố này đã rõ, nhóm BI mới có nền tảng để thiết kế mô hình dữ liệu, dashboard và quy trình cập nhật báo cáo phục vụ đúng nhu cầu kinh doanh.
