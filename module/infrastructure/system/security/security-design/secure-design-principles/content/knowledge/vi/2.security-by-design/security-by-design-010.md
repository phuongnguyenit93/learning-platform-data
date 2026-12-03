# Bằng chứng cho quyết định secure design

## 1. Từ “thiết kế có vẻ an toàn” đến quyết định có căn cứ

Trong **security by design**, bảo mật được xem xét ngay khi xác định yêu cầu và thiết kế kiến trúc, trước khi hệ thống được triển khai. Nhóm phát triển có thể nói: “Chúng ta đã áp dụng đặc quyền tối thiểu”, “API an toàn vì có xác thực”, hoặc “Chúng ta phòng vệ nhiều lớp”. Những phát biểu này chỉ đáng tin khi có **bằng chứng** cho thấy quyết định thiết kế giải quyết đúng rủi ro, được hiện thực hóa và có thể kiểm chứng.

**Bằng chứng cho quyết định secure design** là thông tin có thể kiểm tra, truy vết và sử dụng để giải thích:

1. **Vì sao** một quyết định bảo mật cần thiết: tài sản, tác nhân, mối đe dọa và rủi ro nào dẫn tới quyết định?
2. **Thiết kế đã chọn gì**: ranh giới tin cậy, điểm thực thi kiểm soát, giả định và phương án thay thế nào đã được cân nhắc?
3. **Điều gì phải được chứng minh**: yêu cầu bảo mật và tiêu chí chấp nhận cụ thể là gì?
4. **Dựa vào đâu để tin rằng quyết định có hiệu lực**: kết quả rà soát, kiểm thử, cấu hình thực tế và bằng chứng vận hành nào hỗ trợ kết luận?
5. **Những gì vẫn chưa chắc chắn**: rủi ro tồn dư, khoảng trống bằng chứng và điều kiện nào buộc phải đánh giá lại?

Trong module *Secure Design Principles*, cách tiếp cận này gắn trực tiếp với **least privilege** (đặc quyền tối thiểu), **secure by default** (mặc định an toàn), **defense in depth** (phòng vệ chiều sâu) và **fail securely** (xử lý lỗi theo hướng bảo vệ hệ thống). Bằng chứng cần phản ánh cả việc xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc **trước khi triển khai**.

> Một quyết định được ghi trong tài liệu là **ý định thiết kế**. Một kiểm thử đạt là **bằng chứng cho hành vi cụ thể trong phạm vi kiểm thử**. Không yếu tố riêng lẻ nào tự chứng minh hệ thống “an toàn tuyệt đối”.

## 2. Phân biệt nhận định, giả định, quyết định và bằng chứng

| Loại thông tin | Trả lời câu hỏi | Ví dụ với API hóa đơn |
|---|---|---|
| **Nhận định (claim)** | Nhóm muốn khẳng định điều gì? | “Người dùng không thể xem hóa đơn của tenant khác.” |
| **Giả định (assumption)** | Điều gì đang được xem là đúng nhưng chưa được chứng minh đầy đủ? | “Mọi đường đọc hóa đơn đều đi qua API kiểm tra quyền.” |
| **Quyết định (decision)** | Nhóm chọn kiến trúc hoặc hành vi nào? | “Kiểm tra quyền trên từng hóa đơn ở API và ràng buộc truy vấn theo tenant.” |
| **Yêu cầu (requirement)** | Hệ thống bắt buộc bảo đảm điều gì? | “Truy cập hóa đơn trái phép phải bị từ chối và không lộ nội dung.” |
| **Control** | Biện pháp nào thực thi hoặc giảm rủi ro? | Policy check, ràng buộc truy vấn, chính sách hàng dữ liệu, audit log. |
| **Bằng chứng (evidence)** | Thông tin quan sát được nào hỗ trợ kết luận? | Kết quả kiểm thử truy cập chéo tenant, rà soát mã, cấu hình triển khai và log được đối chiếu. |

**Một sơ đồ kiến trúc không tự nó chứng minh quyền truy cập được thực thi.** Nó có giá trị làm bằng chứng về **ý định và phạm vi thiết kế**: luồng dữ liệu đã được mô tả, ranh giới tin cậy đã được chỉ ra. Để chứng minh hành vi bảo mật, cần bổ sung bằng chứng tương ứng ở mã, cấu hình, kiểm thử và khi vận hành.

Tương tự, “đã bật TLS” là một thông tin về control; muốn kết luận dữ liệu nhạy cảm được bảo vệ trên đường truyền, phải làm rõ **các luồng nào** được bảo vệ và kiểm tra rằng endpoint thực tế từ chối kết nối không đáp ứng yêu cầu.

## 3. Một bộ bằng chứng tốt cần có những đặc tính nào?

Không phải mọi loại bằng chứng đều có sức nặng như nhau. Khi đánh giá, dùng những tiêu chí sau:

| Đặc tính | Câu hỏi kiểm tra | Dấu hiệu chưa đạt |
|---|---|---|
| **Liên quan** | Bằng chứng có trả lời đúng rủi ro, requirement và quyết định không? | Dùng kết quả quét thư viện để kết luận không có lỗi phân quyền đối tượng |
| **Đủ phạm vi** | Có xét các luồng chính, luồng thay thế, trạng thái lỗi và ranh giới tin cậy không? | Chỉ thử một endpoint trong khi export, batch và API nội bộ cùng đọc dữ liệu |
| **Đáng tin** | Ai hoặc công cụ nào tạo ra; điều kiện đo và nguồn dữ liệu có rõ không? | Chỉ có ảnh chụp màn hình “test passed” không gắn với phiên bản |
| **Có thể tái lập** | Người khác có thể thực hiện lại phép kiểm tra không? | Không giữ testcase, đầu vào, cấu hình hay kết quả kỳ vọng |
| **Cập nhật** | Có còn đúng với mã nguồn, hạ tầng và chính sách hiện hành không? | Dùng báo cáo cũ sau khi thay đổi luồng xác thực |
| **Truy vết** | Liên kết được threat → requirement → control → test → kết quả không? | Có nhiều báo cáo nhưng không biết chúng xác nhận yêu cầu nào |
| **Thể hiện giới hạn** | Nêu rõ điều đã kiểm tra, chưa kiểm tra, các giả định và rủi ro tồn dư không? | Kết luận “đã an toàn” chỉ từ một bài thử thành công |

**Ví dụ về độ mạnh của bằng chứng:** Một slide nói “service A không truy cập được dữ liệu service B” chỉ cho thấy chủ đích. Cấu hình hạn chế quyền giúp xác nhận cơ chế đã được đặt ra. Kết quả kiểm thử từ chính danh tính của service A thử đọc dữ liệu B và nhận lỗi phù hợp cung cấp bằng chứng mạnh hơn cho **hành vi tại thời điểm thử nghiệm**. Cuối cùng, kiểm soát cấu hình triển khai và giám sát thay đổi giúp duy trì niềm tin theo thời gian.

## 4. Tạo chuỗi truy vết từ rủi ro đến quyết định

Một quyết định secure design có căn cứ nên bắt đầu từ **tài sản và luồng dữ liệu**, thay vì bắt đầu bằng tên công nghệ. Chuỗi truy vết thực hành:

```mermaid
flowchart TD
    A["Tài sản và mục tiêu bảo vệ"] --> B["Luồng dữ liệu, ranh giới tin cậy"]
    B --> C["Mối đe dọa và rủi ro"]
    C --> D["Nguyên tắc và yêu cầu bảo mật"]
    D --> E["Quyết định kiến trúc và phương án thay thế"]
    E --> F["Control và điểm thực thi"]
    F --> G["Bằng chứng: review, test, cấu hình"]
    G --> H{"Tiêu chí chấp nhận đạt?"}
    H -- "Chưa đạt" --> E
    H -- "Đạt trong phạm vi" --> I["Ghi rủi ro tồn dư và theo dõi thay đổi"]
```

Với mỗi yêu cầu, cần ghi được ít nhất:

- **Nguồn rủi ro:** ai có thể lạm dụng gì và hậu quả là gì?
- **Điểm kiểm soát:** quyết định được thực thi ở lớp nào, trước hay sau ranh giới tin cậy nào?
- **Điều kiện chấp nhận:** hành vi nào phải thành công, hành vi nào phải bị từ chối, lỗi hệ thống được xử lý thế nào?
- **Phương pháp xác nhận:** người kiểm tra dùng testcase, cấu hình, mã nguồn hoặc phép đo nào?
- **Chủ sở hữu và thời điểm:** ai chịu trách nhiệm, phiên bản nào được đánh giá, sự kiện nào buộc phải đánh giá lại?

Một yêu cầu có thể cần nhiều control và nhiều loại bằng chứng. Ngược lại, một control như kiểm tra quyền ở API có thể hỗ trợ nhiều yêu cầu khác nhau. Vì thế, cần ma trận truy vết thay vì xem danh sách công nghệ là đủ.

## 5. Bằng chứng ở từng giai đoạn của vòng đời thiết kế

### 5.1. Trước khi viết mã: bằng chứng về tính hợp lý của quyết định

Ở giai đoạn thiết kế, thường **chưa có kết quả kiểm thử của hệ thống hoàn chỉnh**. Tuy vậy, vẫn có thể kiểm tra tính hợp lý của phương án dựa trên:

| Hiện vật | Điều nó hỗ trợ kiểm tra | Giới hạn |
|---|---|---|
| **Sơ đồ luồng dữ liệu (DFD)** với trust boundaries | Điểm nào nhận dữ liệu từ vùng ít tin cậy; dữ liệu đi qua thành phần nào | Không chứng minh mã nguồn đã tuân thủ sơ đồ |
| **Threat model** | Tài sản, tác nhân, kịch bản lạm dụng và đường tấn công có được nhận diện | Có thể bỏ sót kịch bản hoặc dựa trên giả định sai |
| **Danh sách yêu cầu bảo mật** | Đã chuyển rủi ro thành kết quả bắt buộc có thể kiểm chứng hay chưa | Chưa xác nhận triển khai đáp ứng yêu cầu |
| **ADR / bản ghi quyết định kiến trúc** | Vì sao chọn giải pháp, lựa chọn thay thế, đánh đổi và rủi ro tồn dư | Là bằng chứng về quyết định, chưa phải hiệu quả vận hành |
| **Review thiết kế có nhận xét và kết luận** | Các giả định và điểm yếu có được xem xét bởi người phù hợp | Cần theo dõi việc xử lý các vấn đề đã phát hiện |
| **Kế hoạch kiểm thử bảo mật** | Xác định phép thử nào sẽ dùng để chấp nhận thiết kế | Chưa tạo ra kết quả thực nghiệm |

Trước khi phê duyệt một thiết kế, có thể yêu cầu **bằng chứng rằng rủi ro đã được phân tích và có cách kiểm chứng**, trong khi đánh dấu rõ các kết luận còn chờ triển khai hoặc thử nghiệm.

### 5.2. Trong phát triển và kiểm thử: bằng chứng về hiện thực hóa

Khi có phiên bản chạy được, bổ sung bằng chứng ở mức triển khai:

- **Code review và kiểm tra luồng dữ liệu:** control được gọi đúng điểm; không có đường xử lý bỏ qua; không tin trực tiếp thông tin từ client khi phân quyền.
- **Kiểm thử unit/integration/end-to-end:** tình huống được phép, bị từ chối, đầu vào bất thường, lỗi thành phần phụ thuộc; test gắn với yêu cầu cụ thể.
- **Kiểm tra cấu hình thực tế:** quyền tài khoản dịch vụ, chính sách mạng, TLS, quyền trên kho lưu trữ và chế độ mặc định.
- **Kiểm thử bảo mật có mục tiêu:** kiểm tra khả năng truy cập trái phép, lạm dụng token, sửa ID tài nguyên, truy cập giao diện quản trị và các luồng nguy cơ cao.
- **Bằng chứng build và triển khai:** phiên bản mã, cấu hình và môi trường tạo ra kết quả; tránh đánh đồng kết quả ở môi trường thử nghiệm với sản xuất.

Quét mã nguồn hoặc phụ thuộc có thể phát hiện một số nhóm lỗi, nhưng không thay thế kiểm thử logic nghiệp vụ và phân quyền theo đối tượng.

### 5.3. Sau triển khai: bằng chứng về trạng thái vận hành

Các quyết định cần tiếp tục được kiểm chứng khi có thay đổi về cấu hình, quyền và luồng xử lý. Một số bằng chứng hữu ích:

- Kết quả kiểm tra chính sách hạ tầng đang áp dụng, phạm vi quyền của service account và trạng thái endpoint bị lộ.
- Audit log truy cập bị từ chối, sự kiện thay đổi quyền và cảnh báo bất thường (được thu thập mà không làm lộ bí mật).
- Kết quả kiểm thử định kỳ đối với hành vi bảo mật trọng yếu và kiểm tra sai lệch cấu hình (*drift*).
- Bản ghi sự cố, bài học sau sự cố và hành động khắc phục đã được xác minh.

**Log không xuất hiện lỗi không có nghĩa là không thể tấn công.** Log chỉ phản ánh những sự kiện đã được thiết kế để ghi lại, có thể có vấn đề về bao phủ, mất dữ liệu hoặc quy tắc cảnh báo.

## 6. Tình huống xuyên suốt: xuất tài liệu đa tenant

Giả sử một ứng dụng SaaS cho phép nhân viên của từng doanh nghiệp xuất báo cáo chứa dữ liệu nhạy cảm. Người dùng gửi yêu cầu xuất dữ liệu; API tạo công việc trên hàng đợi; worker sinh file vào object storage; người dùng nhận đường dẫn tải qua API.

### 6.1. Tài sản, tác nhân và ranh giới tin cậy

Tài sản chính là **nội dung báo cáo**, **danh tính người dùng**, **quyền truy cập** và **đường dẫn tải xuống**. Tác nhân có thể là người dùng hợp lệ muốn xem báo cáo của tenant khác, kẻ chiếm được đường dẫn tải, hoặc dịch vụ nội bộ bị cấp quyền quá rộng.

```mermaid
flowchart LR
    U["Client / trình duyệt"] -->|"Yêu cầu xuất, token"| API["API công khai"]
    API -->|"Tác vụ đã ràng buộc ngữ cảnh"| Q["Hàng đợi"]
    Q --> W["Worker xuất dữ liệu"]
    W --> DB[("Cơ sở dữ liệu")]
    W --> OBJ[("Object storage riêng tư")]
    U -->|"Yêu cầu tải"| API
    API -->|"Kiểm tra quyền hiện tại"| OBJ
```

Ranh giới đáng chú ý:

1. **Client → API:** client có thể thay `reportId`, `tenantId` và tham số yêu cầu. API phải xác minh danh tính và quyền trên tài nguyên thực tế.
2. **API → queue → worker:** dữ liệu tác vụ không mặc nhiên đáng tin chỉ vì nằm trong hàng đợi. Worker phải kiểm tra tính hợp lệ của ngữ cảnh và chỉ sử dụng quyền cần thiết.
3. **Worker → dữ liệu và storage:** worker phải giới hạn tập dữ liệu theo tenant và không tạo file công khai ngoài ý muốn.
4. **Client → đường tải:** tài nguyên đã xuất phải được kiểm soát quyền tải; đường dẫn chia sẻ hoặc token tải có nguy cơ rò rỉ.

Những điểm này cho thấy vì sao **xác thực đầu vào API chưa đủ** để khẳng định toàn bộ quy trình xuất báo cáo an toàn.

### 6.2. Ma trận rủi ro – quyết định – bằng chứng

Các mã dưới đây chỉ dùng minh họa; đây **không phải kết quả đã được kiểm thử** trên một hệ thống thật.

| Mã rủi ro | Threat / rủi ro | Nguyên tắc | Quyết định thiết kế | Bằng chứng cần có để chấp nhận |
|---|---|---|---|---|
| T1 | Đổi `reportId` để xuất báo cáo của tenant khác | Least privilege, complete mediation | Kiểm tra quyền trên từng báo cáo trước khi tạo job; worker lấy dữ liệu với phạm vi tenant đã xác minh | Threat model, mapping requirement, thử xuất chéo tenant qua mọi endpoint |
| T2 | Worker nhận tác vụ bị sửa hoặc mang ngữ cảnh tenant giả | Secure by default, defense in depth | Xác thực nguồn/định dạng tác vụ, đối chiếu ngữ cảnh tin cậy, quyền của worker chỉ đủ dùng | Rà soát trust boundary, test tác vụ giả mạo/sai tenant, kiểm tra IAM |
| T3 | Object storage cho phép tải file khi chưa được phân quyền | Minimize attack surface, least privilege | Storage riêng tư; tải qua điểm kiểm tra quyền và/hoặc cấp URL ngắn hạn có phạm vi | Kiểm tra policy của bucket, thử truy cập ẩn danh, thử tải khác tenant |
| T4 | Dịch vụ quyết định quyền timeout nhưng API vẫn cho xuất | Fail securely | Từ chối thao tác khi không có quyết định cho phép hợp lệ | Test giả lập timeout/lỗi; xác nhận không sinh job hoặc lộ dữ liệu |
| T5 | Lớp bảo vệ bên ngoài bị bỏ qua | Defense in depth | Kiểm tra quyền ở API và giới hạn quyền dữ liệu của worker/storage | Thử tuyến truy cập thay thế, kiểm tra quyền service account và network policy |
| T6 | Không phát hiện hoặc truy vết được yêu cầu xuất trái phép | Accountability, defense in depth | Ghi audit có cấu trúc cho yêu cầu xuất/tải và trường hợp bị từ chối; hạn chế dữ liệu nhạy cảm trong log | Rà soát sự kiện audit, kiểm tra khả năng đối chiếu theo testcase và bảo vệ quyền xem log |

Đối với đường dẫn tải ký sẵn (*presigned URL*), URL thường hoạt động như một **bearer capability**: ai có được URL hợp lệ có thể sử dụng trong thời hạn và phạm vi cho phép. Việc rút ngắn thời hạn, giới hạn quyền và kiểm soát nơi URL xuất hiện làm giảm rủi ro, nhưng **không tự bảo đảm thu hồi ngay một URL đã phát hành**. Thiết kế phải ghi rõ mô hình thu hồi và yêu cầu kiểm tra quyền lại nếu nghiệp vụ cần thu hồi tức thời.

### 6.3. Viết yêu cầu và tiêu chí chấp nhận trước khi chọn công nghệ

| Yêu cầu | Tiêu chí kiểm chứng | Bằng chứng dự kiến |
|---|---|---|
| **R1 — Cách ly dữ liệu tenant:** không thể lấy nội dung báo cáo ngoài phạm vi quyền của người gọi | Người dùng A không xuất/tải được báo cáo B, kể cả khi biết ID job hoặc object | Test âm tính chéo tenant trên API, job, tải file |
| **R2 — Mặc định từ chối:** thiếu hoặc lỗi dữ liệu xác minh quyền không sinh ra quyền mới | Token không hợp lệ, quyền không xác định, policy timeout đều bị từ chối | Kiểm thử lỗi phụ thuộc; xác nhận không tạo job và không trả dữ liệu |
| **R3 — Giảm bề mặt tấn công:** file xuất không được công khai ngoài kênh đã cho phép | Truy cập ẩn danh hoặc truy cập storage trực tiếp không có quyền phải thất bại | Kiểm tra cấu hình storage và test truy cập trực tiếp |
| **R4 — Đặc quyền tối thiểu:** worker chỉ đọc dữ liệu cần xuất và chỉ ghi phạm vi storage được phân quyền | Danh tính worker không thể đọc tập dữ liệu hoặc ghi bucket ngoài phạm vi | Kiểm tra IAM/chính sách dữ liệu và thử hành vi vượt quyền |
| **R5 — Lưu vết:** yêu cầu xuất, từ chối và tải nhạy cảm có sự kiện audit phù hợp | Truy vết được chủ thể, hành động, tài nguyên, kết quả mà không lưu token/nội dung báo cáo | Đối chiếu sự kiện audit theo testcase, rà soát nội dung log |

Một kiến trúc có thể đáp ứng R1 bằng nhiều cơ chế: kiểm tra quyền ở API, chính sách phân quyền ở dữ liệu, hoặc kết hợp cả hai. Quyết định nên nêu **vì sao chọn tổ hợp này** theo mối đe dọa, chi phí, độ phức tạp, khả năng vận hành và tác động khi thành phần hỏng.

### 6.4. Ví dụ bộ kiểm thử cho hành vi được cho phép và bị từ chối

```gherkin
Feature: Phân quyền xuất và tải báo cáo theo tenant

Scenario: Xuất báo cáo được phép
  Given người dùng A thuộc tenant A và có quyền xuất báo cáo X
  When A yêu cầu xuất báo cáo X
  Then API chấp nhận tạo công việc với ngữ cảnh quyền hợp lệ
  And worker chỉ đọc dữ liệu thuộc phạm vi được phép

Scenario: Từ chối xuất chéo tenant
  Given người dùng A không có quyền trên báo cáo Y của tenant B
  When A gửi yêu cầu xuất báo cáo Y dù biết ID hợp lệ
  Then API từ chối yêu cầu mà không trả dữ liệu của Y
  And không tạo công việc xuất báo cáo Y cho A

Scenario: Xử lý lỗi kiểm tra quyền
  Given dịch vụ kiểm tra quyền không trả lời trong thời hạn
  When A yêu cầu xuất một báo cáo nhạy cảm
  Then API không tự động cho phép yêu cầu
  And không cấp liên kết tải hoặc sinh file cho yêu cầu này

Scenario: Không tải được file của người khác
  Given báo cáo Y đã được xuất cho người dùng thuộc tenant B
  When A thử tải Y qua ID job hoặc đường API tải
  Then hệ thống từ chối và không trả về nội dung file
```

Các kịch bản trên trở thành **bằng chứng** chỉ sau khi được thực thi trên phiên bản và môi trường xác định, có kết quả quan sát được. Ngoài đường tải qua API, phải kiểm tra kênh storage trực tiếp nếu kiến trúc có kênh đó.

### 6.5. Bằng chứng nào đủ mạnh để chấp nhận thiết kế này?

| Mốc | Bằng chứng cần sẵn sàng | Có thể kết luận điều gì? |
|---|---|---|
| **Trước phát triển** | DFD, threat model T1–T6, R1–R5, ADR lựa chọn kiểm soát, kế hoạch kiểm thử | Phương án có lý do và cách xác minh cụ thể; rủi ro đã được nhận diện ở phạm vi được phân tích |
| **Trước hợp nhất mã** | Review quyền theo đối tượng, testcase tenant A/B, thử lỗi policy, kiểm tra đường xuất/tải | Phiên bản được thử đáp ứng các kịch bản đã bao phủ trong môi trường kiểm thử |
| **Trước triển khai** | Cấu hình IAM/storage/network thực tế theo gói triển khai, kết quả kiểm tra môi trường mục tiêu, đánh giá rủi ro tồn dư | Có căn cứ để quyết định triển khai trong phạm vi và điều kiện đã đánh giá |
| **Sau triển khai** | Kiểm tra sai lệch quyền/cấu hình, audit, kết quả kiểm thử định kỳ và phản ứng với thay đổi | Các giả định và control trọng yếu tiếp tục được giám sát; không đồng nghĩa miễn nhiễm với lỗi mới |

Nếu chưa thể chạy thử trong hạ tầng đích, cần ghi **bằng chứng còn thiếu** và điều kiện phải đáp ứng trước khi bật tính năng cho dữ liệu thật, thay vì dùng tài liệu thiết kế để thay thế kết quả thực nghiệm.

## 7. Ghi lại quyết định bằng Architecture Decision Record (ADR)

ADR là bản ghi ngắn giúp người khác hiểu **bối cảnh, lựa chọn, lý do, đánh đổi và hậu quả** của quyết định kiến trúc. Với secure design, ADR nên bổ sung liên kết tới threat, requirement, control và kết quả kiểm chứng. Một mẫu phù hợp:

```markdown
# ADR-SEC-XX: [Tên quyết định]

Trạng thái: Proposed / Accepted / Superseded
Chủ sở hữu: [nhóm chịu trách nhiệm]
Ngày và phiên bản: [ngày, commit/build, môi trường nếu áp dụng]

## Bối cảnh và rủi ro
- Tài sản, luồng dữ liệu, ranh giới tin cậy:
- Threat ID, giả định quan trọng, hậu quả nếu bị khai thác:

## Yêu cầu bảo mật
- Requirement ID và tiêu chí chấp nhận:

## Quyết định
- Phương án đã chọn và các điểm thực thi control:
- Hành vi mặc định và hành vi khi lỗi:

## Phương án thay thế và đánh đổi
- Phương án A/B, lý do chấp nhận hoặc loại bỏ:
- Ảnh hưởng đến chi phí, độ phức tạp, hiệu năng, vận hành:

## Bằng chứng và mức độ xác nhận
- Tài liệu threat model / sơ đồ:
- Test ID, kết quả, phiên bản, môi trường, liên kết hiện vật:
- Cấu hình/chính sách thực tế đã kiểm tra:
- Mục chưa có bằng chứng và kế hoạch kiểm tra:

## Rủi ro tồn dư và điều kiện rà soát lại
- Rủi ro còn lại, người chấp nhận và thời hạn nếu áp dụng:
- Sự kiện kích hoạt review lại (quyền, luồng, hạ tầng, dữ liệu):
```

**Ví dụ mục quyết định đã điền (minh họa):**

> **Quyết định:** Tất cả thao tác tạo job xuất tài liệu phải đi qua API xác thực và phân quyền trên tài nguyên; worker chạy bằng danh tính chỉ đọc các dữ liệu được phép và chỉ ghi vào storage riêng tư. Không tạo job nếu thiếu ngữ cảnh xác minh quyền.
>
> **Lý do:** Giảm nguy cơ truy cập chéo tenant qua `reportId` hoặc job bị giả mạo; giới hạn hậu quả khi một lớp bị vượt qua.
>
> **Đánh đổi:** Tăng số lần kiểm tra quyền và độ phức tạp vận hành; cần kiểm thử lỗi phụ thuộc và tính nhất quán của ngữ cảnh bất đồng bộ.
>
> **Bằng chứng thiết kế:** DFD được review, threat T1–T6, requirement R1–R5, sơ đồ IAM dự kiến.
>
> **Bằng chứng còn chờ:** Kết quả thử chéo tenant, thử policy timeout, xác minh cấu hình storage và quyền danh tính worker trong môi trường mục tiêu.
>
> **Rủi ro tồn dư:** Quyền có thể thay đổi sau khi job được tạo; cần quy định rõ thời điểm kiểm tra lại và cách thu hồi quyền tải.

Điểm cuối cùng rất quan trọng: **quyền ở thời điểm tạo job không nhất thiết còn đúng ở thời điểm tải file**. Bản ghi quyết định cần nói rõ chiến lược kiểm tra lại quyền, tuổi thọ file, thời hạn URL và cách xử lý khi người dùng bị thu hồi quyền giữa chừng.

## 8. Đánh giá bằng chứng trong buổi security architecture review

Người review nên tách các câu hỏi thành ba nhóm: **đã xác định đúng vấn đề chưa**, **quyết định có bảo vệ được không**, và **có đủ bằng chứng để tin vào kết luận không**.

### 8.1. Nhóm câu hỏi về mô hình đe dọa và ranh giới tin cậy

- Những dữ liệu hoặc quyền nào tạo hậu quả nghiêm trọng nếu bị lộ hoặc bị lạm dụng?
- Đường vào từ Internet, đối tác, dịch vụ nội bộ, queue, object storage và giao diện quản trị đã được thể hiện chưa?
- Có thành phần nào đang tin trực tiếp `userId`, `tenantId`, vai trò hoặc token do nguồn ít tin cậy cung cấp không?
- Đã xét cả luồng thất bại, xử lý bất đồng bộ, luồng tác vụ nền và đường truy cập ngoài API chính chưa?
- Các giả định quan trọng đã có người xác nhận hoặc kế hoạch thử nghiệm chưa?

### 8.2. Nhóm câu hỏi về chất lượng quyết định

- Quyết định có thực thi **least privilege** bằng giới hạn cụ thể cho người dùng và service account không?
- Hành vi **default deny** có nhất quán khi thiếu cấu hình, thiếu quyền hoặc policy service lỗi không?
- Có **defense in depth** ở các lớp bảo vệ độc lập phù hợp, thay vì lặp lại cùng một điểm kiểm tra dễ bị bỏ qua không?
- Có giao diện, cổng, endpoint debug, quyền mạng hoặc tài khoản rộng hơn mức cần thiết không?
- Đã so sánh phương án thay thế và ghi lý do lựa chọn, chi phí và rủi ro tồn dư chưa?

### 8.3. Nhóm câu hỏi về bằng chứng

- Mỗi requirement có testcase hoặc phương pháp xác minh được đặt tên không?
- Có đủ test âm tính: không quyền, sai tenant, đầu vào giả mạo, timeout, trạng thái không xác định?
- Có bằng chứng **control đang áp dụng** trong cấu hình triển khai mục tiêu, ngoài việc code có nhánh kiểm tra không?
- Kết quả có gắn với phiên bản, cấu hình, thời điểm, môi trường và nguồn tạo không?
- Kết luận review có nêu phần chưa được thử, người chịu trách nhiệm và thời điểm xem xét lại không?

Một buổi review tốt tạo ra **các quyết định có thể hành động**: chấp nhận trong phạm vi có bằng chứng; yêu cầu bổ sung test; sửa kiến trúc; hoặc chấp nhận rủi ro tồn dư theo quy trình có thẩm quyền. Không nên biến kết quả review thành một nhãn “an toàn” không có điều kiện.

## 9. Những sai lầm khi dùng bằng chứng

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| “Đã cài WAF nên API an toàn” | WAF không tự sửa được lỗi phân quyền trong nghiệp vụ | Gắn control với threat và test quyền trên từng tài nguyên |
| “Có sơ đồ, đã chứng minh bảo mật” | Sơ đồ phản ánh chủ đích; triển khai có thể khác | So sánh sơ đồ với cấu hình/mã và kiểm thử luồng thực |
| “Pipeline xanh nên mọi rủi ro đã xử lý” | Bộ test có thể bỏ sót trường hợp tấn công | Đối chiếu test với danh mục threat, requirement, và test âm tính |
| “Có MFA nên quyền quản trị đã đúng” | MFA xác minh người dùng mạnh hơn nhưng không giới hạn phạm vi quyền | Kiểm tra vai trò, hành động được phép, vòng đời cấp/thu hồi quyền |
| “Không có cảnh báo nên không có tấn công” | Log hoặc rule phát hiện có thể không bao phủ tình huống | Rà soát nguồn sự kiện, thử cảnh báo và kiểm tra khoảng trống |
| “Bằng chứng từ bản phát hành trước vẫn đủ” | Mã, IAM, luồng và threat model có thể đã đổi | Gắn kết quả với phiên bản, đặt trigger revalidation |
| “Một người phê duyệt là đã xử lý hết rủi ro” | Phê duyệt cần dựa trên phạm vi, bằng chứng và quyền hạn phù hợp | Lưu kết luận, rủi ro tồn dư, người chịu trách nhiệm và hạn rà soát |

## 10. Mẫu ma trận truy vết gọn để dùng ngay

Đây là **mẫu minh họa**, các cột kết quả phải được điền từ việc kiểm chứng thực tế.

| Threat | Requirement | Quyết định / control | Bằng chứng thiết kế | Bằng chứng triển khai | Kết quả / khoảng trống |
|---|---|---|---|---|---|
| T1: đọc chéo tenant | R1: chỉ xuất/tải đúng phạm vi | Kiểm tra quyền theo object, lọc tenant | DFD, ADR, review authorization | Test A→B ở API/job/download | Chưa chạy: cần kết quả test |
| T2: tác vụ giả mạo | R1, R4 | Queue có kiểm soát nguồn; IAM worker tối thiểu | Threat model, bảng quyền service | Test job sai ngữ cảnh, test vượt IAM | Chưa chạy: cần test và cấu hình |
| T3: lộ file | R3: storage riêng tư | Chính sách deny public, điểm kiểm tra tải | Sơ đồ luồng tải và quyết định URL | Kiểm tra bucket policy, test ẩn danh | Chưa chạy: cần xác minh môi trường |
| T4: policy timeout | R2: lỗi phải từ chối | Fail securely tại API, không tạo job | ADR về fallback | Fault injection, đối chiếu queue | Chưa chạy: cần test timeout |
| T5: bỏ qua lớp bảo vệ ngoài | R1, R3, R4 | Kiểm tra quyền nhiều lớp, hạn chế IAM và đường truy cập storage | Sơ đồ trust boundary và quyết định defense in depth | Thử đường truy cập thay thế, kiểm tra IAM | Chưa chạy: cần test truy cập trực tiếp |
| T6: mất khả năng truy vết | R5: audit đúng sự kiện | Audit có cấu trúc và giới hạn dữ liệu | Danh mục sự kiện và chính sách dữ liệu | Test audit/log, kiểm tra quyền đọc log | Chưa chạy: cần đối chiếu sự kiện |

Khi dùng trong công việc, đặt ID ổn định cho từng threat, requirement, control và testcase. Lưu đường dẫn tới bằng chứng thực và bản phát hành liên quan; không đặt trạng thái **PASS** nếu chưa có kết quả. Nếu một yêu cầu không có bằng chứng, ghi rõ **chưa kiểm chứng** để có thể đánh giá rủi ro chính xác.

## 11. Khi nào phải cập nhật bằng chứng?

Bằng chứng chỉ có giá trị trong **phạm vi các giả định và điều kiện đã đánh giá**. Cần kiểm tra lại khi:

- Thêm endpoint, chức năng export, webhook, batch job hoặc đường truy cập dữ liệu mới.
- Thay đổi danh tính dịch vụ, nhóm quyền, cơ chế xác thực/phân quyền, chính sách IAM hoặc mô hình tenant.
- Đổi kiến trúc mạng, API gateway, nơi lưu trữ, queue, secret manager hay nhà cung cấp dịch vụ.
- Thay đổi loại dữ liệu, độ nhạy cảm, đối tượng sử dụng hoặc nghĩa vụ tuân thủ.
- Có phát hiện lỗ hổng, sự cố, kiểm thử thất bại hoặc giả định cũ không còn đúng.

Mỗi lần đánh giá lại, không nhất thiết lặp toàn bộ quy trình. Hãy xác định **những threat, requirement và control bị ảnh hưởng**, sau đó thực hiện lại phép kiểm tra tương ứng; bổ sung bằng chứng khi thay đổi tạo ranh giới tin cậy hoặc kịch bản tấn công mới.

## 12. Bài tập thực hành ngắn

Một hệ thống quản trị có endpoint `POST /users/{id}/grant-role`. Hệ thống dùng SSO và có WAF, nhưng bất kỳ người dùng đã đăng nhập nào cũng có thể gọi endpoint cấp vai trò. Trả lời:

1. Nhận định “đã có SSO và WAF nên tính năng cấp quyền an toàn” còn thiếu bằng chứng gì?
2. Nguyên tắc secure design nào bị vi phạm? Ranh giới tin cậy nằm ở đâu?
3. Hãy viết một requirement có thể kiểm thử và đề xuất control hỗ trợ.
4. Nêu ít nhất ba testcase và một bằng chứng cần lấy từ cấu hình hoặc vận hành.

**Gợi ý đáp án:**

- SSO chứng minh danh tính theo cơ chế đã triển khai, WAF bảo vệ một số nhóm lưu lượng; cả hai không chứng minh **quyền cấp vai trò** đã được kiểm soát.
- Nguyên tắc liên quan gồm **least privilege**, **complete mediation** và **secure by default**. Ranh giới tin cậy quan trọng là khi yêu cầu từ người dùng đi vào API có khả năng thay đổi quyền.
- Requirement mẫu: “Chỉ người quản trị có thẩm quyền được cấp các vai trò nằm trong phạm vi cho phép; mọi yêu cầu khác phải bị từ chối và lưu audit phù hợp.” Control có thể là kiểm tra quyền theo hành động và đối tượng ở máy chủ, giới hạn ai được cấp vai trò nhạy cảm và xác minh quyền ở từng lần gọi.
- Test: người thường bị từ chối; quản trị viên chỉ cấp được vai trò thuộc phạm vi; không thể tự cấp đặc quyền vượt quá quyền hiện có; khi policy service lỗi phải bị từ chối. Bằng chứng bổ sung: rà soát chính sách IAM/role mapping triển khai và đối chiếu sự kiện audit của thao tác cấp quyền.

## 13. Kết luận cho thực hành thiết kế

Để bảo vệ một quyết định secure design, hãy lập **chuỗi lập luận và bằng chứng có thể truy vết**:

**Tài sản → ranh giới tin cậy → mối đe dọa → yêu cầu bảo mật → nguyên tắc và quyết định kiến trúc → control → phép kiểm chứng → kết quả và rủi ro tồn dư.**

Trước khi triển khai, bằng chứng giúp xác nhận quyết định có lý do, phạm vi và kế hoạch kiểm thử rõ ràng. Khi có mã nguồn, cấu hình và môi trường vận hành, bằng chứng thực nghiệm cho thấy mức độ đáp ứng yêu cầu trong phạm vi đã thử. Khi kiến trúc thay đổi, việc truy vết và đánh giá lại giữ cho các quyết định **least privilege**, **secure by default**, **defense in depth** và **fail securely** có giá trị trong hệ thống thực tế.
