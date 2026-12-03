# Đánh giá coverage của từng lớp

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **coverage** (phạm vi bao phủ kiểm soát) trong **defense in depth** và phân biệt nó với số lượng công cụ bảo mật đã triển khai.
- Xác định các tài sản, đường tấn công, ranh giới tin cậy và tình huống lỗi mà mỗi lớp phòng vệ cần xử lý.
- Tạo **ma trận threat–control** để nhận diện lớp nào ngăn chặn, phát hiện, giới hạn ảnh hưởng, ứng phó hoặc hỗ trợ khôi phục cho một kịch bản cụ thể.
- Đánh giá mức **hiệu lực**, **bằng chứng kiểm thử**, **khả năng bị vượt qua** và **phụ thuộc chung** giữa các lớp.
- Ưu tiên khắc phục lỗ hổng bao phủ, xác định rủi ro còn lại và viết tiêu chí xác minh trước khi đưa kiến trúc vào vận hành.

## 1. Coverage trong phòng vệ chiều sâu là gì?

**Defense in depth** là cách thiết kế nhiều biện pháp bảo vệ ở những vị trí và phạm vi khác nhau, để khi một biện pháp không ngăn được sự cố, các biện pháp còn lại vẫn có cơ hội chặn, hạn chế, phát hiện hoặc giúp khôi phục. Một hệ thống có thể triển khai lớp bảo vệ tại điểm vào mạng, ứng dụng, danh tính, dữ liệu, hạ tầng và vận hành.

**Coverage của một lớp** là mức độ mà lớp đó **thực sự áp dụng và có khả năng xử lý những kịch bản đe dọa cần bảo vệ** đối với các tài sản, đường truy cập, đối tượng và môi trường xác định. Coverage cần được đánh giá dựa trên **phạm vi áp dụng và bằng chứng hiệu quả**. Việc bật một công cụ hoặc khai báo một chính sách chưa chứng minh rằng nó hoạt động trên mọi đường tấn công quan trọng.

Ví dụ, một hệ thống có WAF, TLS, cơ chế đăng nhập, phân quyền và mã hóa lưu trữ:

- WAF có thể giảm một số kiểu yêu cầu độc hại qua đường HTTP mà nó quan sát được; WAF không tự hiểu ai là chủ sở hữu của từng tài liệu.
- TLS bảo vệ dữ liệu trên đường truyền giữa các đầu kết nối được cấu hình đúng; nó không ngăn người dùng đã đăng nhập yêu cầu dữ liệu trái quyền.
- Xác thực trả lời **người gọi là ai**; phân quyền theo đối tượng mới trả lời **người đó được làm gì với tài liệu này**.
- Mã hóa lưu trữ hỗ trợ bảo vệ dữ liệu trong những kịch bản thích hợp, nhưng không ngăn một API có quyền hợp lệ đọc rồi tiết lộ dữ liệu.
- Nhật ký và cảnh báo có thể giúp phát hiện, điều tra; chúng không ngăn một lần đọc trái phép đã hoàn tất.

Như vậy, **nhiều lớp không tự động đồng nghĩa với bao phủ tốt**. Cần hỏi: *Đe dọa nào được lớp này xử lý? Lớp được đặt ở đúng đường đi chưa? Kiểm soát áp dụng cho ai? Nếu lớp thất bại, lớp nào còn hiệu lực? Có bằng chứng nào?*

### Hai cách nhìn không nên nhầm lẫn

| Kiểm kê sự hiện diện | Đánh giá coverage thực tế |
| --- | --- |
| “Có WAF.” | WAF đứng trước **những endpoint nào**, xử lý kiểu lưu lượng nào, có đường đi vòng không, kiểm thử trường hợp nào? |
| “Đã bật IAM.” | Danh tính nào bị ràng buộc, tài nguyên và hành động nào được giới hạn, có quyền quá rộng hoặc ngoại lệ không? |
| “Có log.” | Hành vi đáng ngờ nào được ghi nhận đủ dữ liệu, phát hiện sau bao lâu, có người xử lý cảnh báo không? |
| “Có backup.” | Tài sản nào được sao lưu, phục hồi đến thời điểm nào, ai bảo vệ bản sao và đã thử phục hồi thành công chưa? |

Coverage là thuộc tính **theo kịch bản và phạm vi**, không phải một nhãn “đã có bảo mật” áp cho toàn hệ thống.

## 2. Các chiều cần xem xét khi đánh giá một lớp

Để nói một lớp đang bao phủ rủi ro, cần xác định đầy đủ các chiều sau:

| Chiều đánh giá | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Tài sản** | Biện pháp bảo vệ dữ liệu, chức năng hoặc độ sẵn sàng nào? | Nội dung tài liệu, token, quyền admin, khả năng khôi phục dữ liệu |
| **Kịch bản đe dọa** | Chống tác nhân và hành vi cụ thể nào? | Đọc chéo tenant, tải tệp độc hại, đánh cắp token, làm cạn tài nguyên |
| **Điểm vào/đường đi** | Có bắt được mọi đường dẫn đến tài sản cần bảo vệ không? | API công khai, URL ký, worker nền, API quản trị, kết nối nội bộ |
| **Ranh giới tin cậy** | Kiểm tra được thực thi lúc dữ liệu hoặc đặc quyền vượt ranh giới nào? | Client → API; API → storage; queue → worker |
| **Chủ thể và phạm vi quyền** | Áp dụng cho người dùng, service account, tenant, tài nguyên và hành động nào? | Người A chỉ đọc tệp của A, worker chỉ đọc vùng chờ quét |
| **Loại hiệu quả** | Phòng ngừa, phát hiện, giới hạn thiệt hại, ứng phó hay khôi phục? | Guard phân quyền ngăn đọc; audit phát hiện; backup giúp phục hồi |
| **Điều kiện hoạt động** | Có hiệu lực lúc quá tải, timeout, deploy mới, thay đổi cấu hình hoặc mất phụ thuộc không? | Policy service timeout vẫn không cấp quyền |
| **Bằng chứng** | Đã chứng minh bằng test, giám sát, kiểm tra cấu hình hay diễn tập nào? | Negative test đọc trái quyền, test IAM thực, diễn tập phục hồi |

Một lớp có thể bao phủ **một phần**: cơ chế kiểm tra quyền đúng ở `GET /documents/{id}` nhưng chưa được dùng ở API xem trước hoặc đường tải trực tiếp từ kho lưu trữ. Lớp đó không nên được ghi là “bao phủ toàn bộ truy cập tài liệu”.

### Phân biệt các vai trò của lớp bảo vệ

- **Prevent (ngăn chặn):** chặn hành động trước khi tác hại xảy ra, ví dụ từ chối truy cập trái quyền.
- **Detect (phát hiện):** quan sát đủ để nhận ra hành vi có khả năng gây hại, ví dụ cảnh báo tải dữ liệu bất thường.
- **Contain (giới hạn ảnh hưởng):** thu hẹp phạm vi thiệt hại, ví dụ service account chỉ đọc đối tượng thuộc phạm vi công việc.
- **Respond (ứng phó):** cô lập danh tính bị chiếm, vô hiệu hóa token, khóa cổng hoặc hạn chế một luồng gây hại.
- **Recover (khôi phục):** phục hồi dữ liệu, cấu hình và khả năng phục vụ từ trạng thái được xác minh.

Không nên gộp năm vai trò này thành một dấu tích giống nhau. Một lớp chỉ **phát hiện** có thể rất quan trọng nhưng không đủ để nói rằng đường đọc trái quyền đã được **ngăn chặn**.

## 3. Bắt đầu từ kiến trúc và đường tấn công

Giả sử hệ thống SaaS cho phép nhân viên của nhiều tổ chức tải lên, lưu và chia sẻ tài liệu. Một API công khai nhận yêu cầu, xác thực danh tính và đánh giá quyền; tài liệu được lưu trong object storage; job quét tệp đi qua queue đến worker; hệ thống quan sát thu thập log/cảnh báo.

```mermaid
flowchart LR
    U["Client / người dùng"] -->|"HTTPS"| G["Gateway / WAF"]
    G --> A["API tài liệu"]
    A -->|"Kiểm tra quyền"| P["Policy / authorization"]
    A -->|"Metadata"| D[("CSDL metadata")]
    A -->|"Đọc/ghi tệp"| S[("Object storage riêng tư")]
    A -->|"Job quét"| Q["Queue"]
    Q --> W["Worker quét tệp"]
    W --> S
    A -.-> L["Log / giám sát"]
    P -.-> L
    W -.-> L
```

Các ranh giới cần đánh dấu trên sơ đồ là **client → gateway/API**, **API → policy**, **API/worker → storage**, **queue → worker** và **các luồng vận hành**. WAF chỉ quan sát luồng đi qua gateway; nếu có endpoint nội bộ hoặc đường đọc trực tiếp đến storage, cần đánh giá biện pháp bảo vệ tại chính các đường đó.

### Xác định kịch bản trước khi đếm lớp

Nhóm thiết kế thống nhất một số kịch bản ưu tiên:

| Mã | Kịch bản đe dọa | Tài sản bị ảnh hưởng | Đường có thể khai thác |
| --- | --- | --- | --- |
| **T1** | Người dùng A đã đăng nhập đọc tài liệu của tenant B bằng ID hợp lệ | Tính bí mật tài liệu | Client → API xem/tải → storage |
| **T2** | Tệp tải lên chứa nội dung độc hại làm hỏng worker hoặc lây sang luồng phục vụ tệp | An toàn xử lý tệp, tính sẵn sàng, dữ liệu | Client → API upload → queue → worker/storage |
| **T3** | Danh tính máy của API bị chiếm và dùng để đọc nhiều tài liệu | Dữ liệu nhiều tenant | API identity → storage/CSDL hoặc các dịch vụ nội bộ |
| **T4** | Lưu lượng bất thường gây cạn tài nguyên API, policy và worker | Tính sẵn sàng dịch vụ | Client/đối tác → gateway/API/queue |
| **T5** | Một sai sót hoặc tài khoản đặc quyền xóa dữ liệu hàng loạt | Tính toàn vẹn và khả năng phục hồi | Admin/API/worker → storage và backup |

Những kịch bản này là **đơn vị để đo coverage**. Các biện pháp bảo vệ được xét theo cách chúng làm giảm khả năng hoặc hậu quả của từng kịch bản, thay vì được cộng điểm vì cùng tồn tại.

## 4. Lập danh mục lớp kiểm soát với phạm vi thật

Với mỗi lớp, cần ghi rõ **vị trí thực thi, mục tiêu, đường đi được bao phủ, ngoại lệ, owner và bằng chứng**. Ví dụ:

| Lớp | Vai trò chính | Phạm vi dự kiến | Giới hạn quan trọng |
| --- | --- | --- | --- |
| Gateway/WAF và giới hạn tốc độ | Lọc/giới hạn một số lưu lượng; phòng ngừa quá tải | Endpoint HTTP công khai qua gateway | Không tự chặn lỗi phân quyền nghiệp vụ; không thấy luồng đi vòng |
| Xác thực phiên / token | Xác minh danh tính, phiên hoặc nguồn yêu cầu | API yêu cầu đăng nhập | Danh tính hợp lệ chưa chứng minh quyền với tài liệu |
| Phân quyền cấp đối tượng tại API | Ngăn truy cập sai chủ thể/hành động/tài nguyên | Các luồng đọc, sửa, xóa, chia sẻ | Có thể bị bỏ sót ở endpoint mới, job nền hoặc URL ký |
| Chính sách IAM và mạng đến storage | Giới hạn phạm vi danh tính dịch vụ | Đường đọc/ghi nội bộ của API/worker | API được cấp quyền đọc toàn bucket vẫn có thể bị lợi dụng |
| Kiểm tra tệp và cô lập worker | Hạn chế nguy cơ từ nội dung tải lên | Tệp phải quét, trình phân tích tệp | Bỏ sót loại tệp/đường phát; quét lỗi mà vẫn phát sẽ tạo lỗ hổng |
| Log, audit và cảnh báo | Phát hiện và hỗ trợ điều tra | Hành động nhạy cảm và dấu hiệu bất thường | Không chặn ngay hành vi; phụ thuộc độ đầy đủ log và phản ứng |
| Sao lưu riêng và phục hồi đã thử nghiệm | Khôi phục sau mất/hỏng dữ liệu | Các tập dữ liệu đã đưa vào lịch backup | Không bảo vệ phần chưa sao lưu; backup có thể cùng chịu lỗi hoặc bị xóa |

**Đầu ra của bước kiểm kê** phải giúp trả lời: “Nếu lớp này ngừng hoạt động hoặc bị vượt qua, còn lớp nào bảo vệ đúng tài sản trên cùng đường tấn công?”. Đây là điều kiện để có phòng vệ chiều sâu thực chất.

## 5. Dựng ma trận coverage theo từng kịch bản

Để ma trận dễ đọc, có thể dùng ký hiệu: **P** = phòng ngừa; **D** = phát hiện; **C** = giới hạn phạm vi; **R** = khôi phục; **—** = không nhắm trực tiếp đến kịch bản; **?** = chưa có bằng chứng. Chỉ đặt ký hiệu khi đã nêu **điều kiện và bằng chứng**; ô có ký hiệu không hàm ý kiểm soát luôn hiệu quả.

Ma trận minh họa dưới đây là **kết quả đánh giá sơ bộ của hệ thống giả định**, chưa phải kết quả kiểm thử thực tế:

| Kịch bản | Gateway/WAF | Xác thực + quyền ứng dụng | IAM/storage + cô lập | Quan sát/audit | Backup/khôi phục |
| --- | --- | --- | --- | --- | --- |
| **T1** Đọc tài liệu sai tenant | — | **P** nếu kiểm tra quyền từng đối tượng ở mọi đường đọc | **C?** nếu quyền máy hạn chế theo tenant | **D** khi có sự kiện đọc và quy tắc phát hiện | — |
| **T2** Tệp độc hại | **P?** giới hạn kích thước và lưu lượng, chưa thay quét nội dung | **P** kiểm tra loại/kích thước, trạng thái chờ | **P/C** cô lập worker, giới hạn tài nguyên và quyền | **D** cảnh báo lỗi quét, bất thường worker | **R** nếu làm hỏng dữ liệu được sao lưu |
| **T3** Chiếm danh tính API | — | **P?** bảo vệ credential, không đủ nếu máy đã bị chiếm | **C** quyền máy, phân đoạn mạng/đường egress | **D** hành vi truy cập hoặc xuất dữ liệu bất thường | — |
| **T4** Làm cạn tài nguyên | **P** rate limit/quota | **P?** giới hạn request và thao tác đắt đỏ | **C** quota, cô lập job, giới hạn concurrency | **D** cảnh báo quá tải | **R?** kế hoạch phục hồi dịch vụ |
| **T5** Xóa dữ liệu hàng loạt | — | **P** phân quyền xóa/cơ chế phê duyệt phù hợp | **C** giới hạn xóa, tách danh tính và quyền | **D** audit/cảnh báo xóa bất thường | **R** backup độc lập, khôi phục đã thử |

Ma trận giúp phát hiện ba kiểu thiếu hụt thường gặp:

1. **Thiếu đường bảo vệ:** T1 có thể đi qua API xem trước, URL tải trực tiếp hoặc worker mà chưa dùng cùng kiểm tra quyền.
2. **Thiếu chức năng bảo vệ:** T3 có log/cảnh báo nhưng thiếu giới hạn quyền hoặc cơ chế phản ứng; có thể phát hiện sau khi dữ liệu đã rò rỉ.
3. **Thiếu bằng chứng:** Một biện pháp được tuyên bố “có IAM” nhưng chưa kiểm thử quyền thực tế hoặc chưa xác nhận danh tính máy không thể đọc ngoài phạm vi.

### Đừng cộng điểm từ những ô không độc lập

Một hàng có ba chữ **P** không có nghĩa đã có “ba lớp phòng thủ độc lập”. Chẳng hạn gateway, API và policy service có thể cùng phụ thuộc một dịch vụ định danh. Khi định danh lỗi và tất cả thành phần chuyển sang cho phép mặc định, cả ba lớp đều thất bại theo **một nguyên nhân chung**. Coverage phải xét sự phụ thuộc và chế độ lỗi, không chỉ số lượng ô được đánh dấu.

## 6. Kiểm tra chiều sâu bằng đường tấn công và điều kiện thất bại

Với mỗi kịch bản ưu tiên, hãy đi xuyên qua các lớp theo đường tấn công thực tế. Giả sử T1: người A đã đăng nhập, biết ID một tài liệu của B và gọi `GET /documents/{id}`.

```mermaid
flowchart TD
    U["A gọi API với ID tài liệu của B"] --> W["Gateway cho phép request hợp lệ"]
    W --> H["Xác thực: A có token hợp lệ"]
    H --> Z{"API kiểm tra quyền với chính tài liệu B?"}
    Z -->|"Có: DENY"| N["Chặn truy cập tại API"]
    Z -->|"Thiếu hoặc bị bỏ qua"| S{"Storage IAM còn giới hạn đúng tenant?"}
    S -->|"Có"| K["Storage từ chối thao tác vượt phạm vi"]
    S -->|"Không: API đọc được"| L["Rò rỉ dữ liệu; audit có thể phát hiện sau"]
```

Nhận xét coverage:

- Gateway và xác thực **không chặn T1**: đây là request hợp lệ về giao thức, đến từ người dùng có danh tính hợp lệ.
- Kiểm tra quyền cấp đối tượng là **lớp phòng ngừa chính**. Phải có ở tất cả đường truy cập: tải, xem trước, xuất, chia sẻ và luồng bất đồng bộ tương ứng.
- IAM của storage có thể là **lớp giới hạn ảnh hưởng**, nhưng hiệu lực phụ thuộc cách phân vùng object, danh tính dịch vụ và chính sách. Nếu API được đọc tất cả tenant, IAM này không độc lập chặn được T1.
- Log có thể hỗ trợ phát hiện; log không khôi phục bí mật đã bị đọc. Cần đánh giá thời gian phát hiện và phản ứng, chứ không dùng sự hiện diện của audit để coi T1 đã được ngăn chặn.

### Cách kiểm tra khả năng chịu lỗi của từng lớp

Đối với một kiểm soát quan trọng, thử trả lời các câu hỏi:

| Câu hỏi | Dấu hiệu khoảng trống |
| --- | --- |
| Nếu bỏ qua gateway vì một endpoint nội bộ mới, API còn kiểm tra quyền không? | Các API nội bộ mặc nhiên tin mọi request đến |
| Nếu policy service timeout, API làm gì? | `catch` trả `allow` hoặc bỏ qua middleware |
| Nếu worker bị chiếm, nó có quyền gì với storage và mạng? | Quyền đọc/xóa toàn kho, kết nối tới mọi dịch vụ |
| Nếu tệp quét thất bại, hệ thống phát tài liệu theo trạng thái nào? | Timeout khiến tệp trở thành `clean` |
| Nếu người vận hành xóa nhầm dữ liệu, có thể phục hồi không? | Backup cùng tài khoản/quyền xóa, chưa từng thử restore |
| Nếu log collector ngừng hoạt động, các kiểm soát ngăn chặn còn hiệu lực không? | Thiết kế chỉ dựa vào phát hiện, không có guard trên đường dữ liệu |

Kiểm tra kiểu này cho thấy **lớp nào thực sự độc lập về quyết định bảo mật**, lớp nào cùng phụ thuộc vào một nguồn lỗi, và lớp nào chỉ phát hiện sau khi tác hại xảy ra.

## 7. Đánh giá mức độ coverage và chất lượng bằng chứng

Để thống nhất thảo luận, nhóm có thể dùng thang **định tính** sau cho từng cặp *(kịch bản, kiểm soát)*:

| Mức | Diễn giải | Bằng chứng cần có |
| --- | --- | --- |
| **0 — Không áp dụng** | Kiểm soát không nhằm xử lý kịch bản hoặc không có trên đường khai thác | Sơ đồ/đường đi chứng minh không áp dụng |
| **1 — Dự kiến** | Có thiết kế hoặc cấu hình được khai báo, chưa xác minh hành vi | Tài liệu thiết kế, định nghĩa chính sách, owner |
| **2 — Xác minh trong điều kiện chuẩn** | Test cho thấy kiểm soát có hiệu lực trong đường đi đã mô tả | Kết quả kiểm thử âm, kiểm tra cấu hình/hành vi đúng phạm vi |
| **3 — Xác minh trong điều kiện lỗi và thay đổi** | Đã thử tình huống timeout, bypass, thay đổi quyền và luồng thay thế phù hợp | Kết quả diễn tập lỗi, test liên thông và bằng chứng cập nhật sau thay đổi |
| **? — Chưa đủ dữ liệu** | Không xác định được phạm vi hoặc chưa có bằng chứng đáng tin | Ghi rõ câu hỏi và kế hoạch xác minh |

Đây là **quy ước nội bộ cho bài thực hành**, không phải chuẩn chấm điểm phổ quát hay xác suất ngăn chặn. Mức 3 không có nghĩa 100% an toàn. Một test chỉ chạy trên endpoint A không chứng minh coverage cho endpoint B. Bằng chứng cần ghi ngày, môi trường, phiên bản chính sách/phần mềm, người chịu trách nhiệm và giới hạn kết luận.

Ngoài độ sâu xác minh, có thể theo dõi **tỷ lệ trường hợp được kiểm chứng** khi có danh mục hữu hạn và rõ ràng:

\[
\text{Coverage kiểm chứng} = \frac{\text{Số trường hợp ưu tiên có bằng chứng kiểm tra còn hiệu lực}}{\text{Tổng số trường hợp ưu tiên trong phạm vi}} \times 100\%
\]

Ví dụ: có 20 tổ hợp *(endpoint nhạy cảm, vai trò, hành động)* đã xác định và 15 tổ hợp có kiểm thử âm còn hiệu lực; tỷ lệ coverage **theo bộ trường hợp đã liệt kê** là 75%. Con số này **không phải xác suất hệ thống chặn được 75% cuộc tấn công**: danh mục có thể còn thiếu đường đi hoặc các trường hợp có mức độ rủi ro rất khác nhau.

Vì vậy phải báo kèm **mẫu số, các trường hợp chưa kiểm tra, mức ưu tiên và giới hạn bằng chứng**. Không dùng chỉ số đẹp để che một khoảng trống nghiêm trọng như endpoint xuất dữ liệu chưa kiểm tra quyền.

## 8. Quy trình đánh giá coverage có thể áp dụng trong review kiến trúc

### Bước 1 — Chọn phạm vi và mức rủi ro

Chọn tính năng, môi trường và tài sản rõ ràng: chẳng hạn dữ liệu tài liệu theo tenant trong production, gồm đường đọc/tải/chia sẻ và worker xử lý. Xác định yêu cầu bí mật, toàn vẹn, sẵn sàng; thống nhất tác nhân và giả định. Nếu chỉ review API public, phải ghi rõ rằng đường nội bộ chưa nằm trong phạm vi để tiếp tục đánh giá.

### Bước 2 — Vẽ luồng và ranh giới tin cậy

Liệt kê điểm vào, API, job nền, storage, service account, luồng trả dữ liệu, kết nối ra ngoài, cổng quản trị và các dependency. Đánh dấu luồng được thực hiện **khi lỗi**, không chỉ happy path. Kiểm tra có đường bypass lớp đã đặt ở gateway hoặc UI không.

### Bước 3 — Lập danh mục kịch bản

Từ tài sản và đường đi, mô tả kịch bản cụ thể bằng câu: **[tác nhân] + [điểm vào/quyền] + [hành động gây hại] + [tài sản/hậu quả]**. Có thể dùng STRIDE để gợi ý, nhưng phải bổ sung abuse case theo nghiệp vụ và lỗi vận hành. Ưu tiên các đường có tác động cao, phơi lộ lớn hoặc đặc quyền đáng kể.

### Bước 4 — Ánh xạ mỗi kiểm soát vào các kịch bản

Ghi vị trí thực thi, quyền/cấu hình áp dụng, vai trò P/D/C/R, phạm vi và ngoại lệ. Nếu không có bằng chứng, ghi `?`; nếu kiểm soát không nhắm đến kịch bản, ghi `—`. Ghi **owner** và thời điểm gần nhất đã kiểm tra.

### Bước 5 — Xác minh tác dụng và thử vượt qua lớp

Chạy kiểm thử âm với người dùng khác tenant, trường hợp không đăng nhập, sai quyền, tệp chưa quét, worker vượt phạm vi, policy timeout và đường truy cập nội bộ. Với kiểm soát phát hiện/khôi phục, diễn tập tạo sự kiện, kiểm tra cảnh báo và phục hồi thực tế.

### Bước 6 — Tìm khoảng trống và phụ thuộc chung

Xác định kịch bản chỉ có một kiểm soát phòng ngừa, hoặc nhiều biện pháp cùng thất bại khi một dependency gặp sự cố. Đánh giá phạm vi ảnh hưởng nếu danh tính máy bị chiếm. Ghi rõ đường không có phòng vệ, đường chưa kiểm tra và đường chỉ có lớp phát hiện.

### Bước 7 — Quyết định xử lý và theo dõi

Ưu tiên theo tác động, khả năng xảy ra, mức phơi lộ và sự thiếu hụt kiểm soát; không chỉ dựa vào điểm tổng. Chọn loại bỏ điểm vào, hạn chế quyền, thêm guard tại ranh giới, cô lập thành phần hoặc nâng khả năng phát hiện/khôi phục. Mỗi action phải có **owner, tiêu chí kiểm thử, hạn hoàn thành và rủi ro còn lại**. Cập nhật sau khi thiết kế hoặc phạm vi quyền thay đổi.

## 9. Ví dụ báo cáo coverage và backlog khắc phục

Sau một buổi review, nhóm phát hiện các đường đọc tài liệu của hệ thống giả định có các vấn đề sau. Đây là **dữ liệu minh họa**, không phải kết quả kiểm thử của hệ thống thật:

| Phát hiện | Bằng chứng/giới hạn | Tác động | Hành động ưu tiên | Tiêu chí hoàn thành |
| --- | --- | --- | --- | --- |
| API `GET /documents/{id}` đã kiểm tra quyền, nhưng API `GET /documents/{id}/preview` chưa có test âm | Chỉ test đường tải gốc | T1 có thể đi qua endpoint xem trước | Bổ sung guard thống nhất và test theo tenant | A không thể xem trước tệp B ở mọi trạng thái tài liệu |
| Worker và API dùng cùng service account quyền đọc/xóa trên toàn bucket | Chính sách IAM cấp quyền rộng | Một tiến trình bị chiếm ảnh hưởng toàn bộ kho | Tách danh tính, giảm quyền theo tác vụ/tài nguyên | Worker không thể xóa hoặc đọc ngoài scope; test IAM thực tế |
| Worker báo timeout nhưng tệp có thể trở thành `available` | Test lỗi chưa có | Tệp chưa kiểm tra có thể được phát | Sửa state machine, mặc định chặn | Ép quét timeout: mọi đường tải đều từ chối |
| Đã cấu hình backup nhưng chưa thử khôi phục | Chỉ có log tạo bản backup | Không chắc phục hồi khi T5 xảy ra | Diễn tập restore trong môi trường kiểm soát | Khôi phục thành công dữ liệu mẫu, xác minh toàn vẹn và thời gian phục hồi |
| Cảnh báo đọc bất thường chưa có người nhận và hành động xử lý | Có log nhưng không có đường phản ứng | T3 có thể kéo dài mà không bị ngăn/chặn kịp | Thiết lập điều kiện cảnh báo, người trực và cách cô lập token | Kiểm thử tạo cảnh báo, chuyển đến đúng owner và thực hiện quy trình cô lập |

Nhóm không nên cố “đánh dấu xanh” mọi ô bằng cách thêm nhiều công cụ giống nhau. Nếu thiếu một guard quan trọng, **sửa tại điểm thực thi quyền** thường có giá trị hơn việc thêm một bộ quét không thể hiểu logic nghiệp vụ.

### Mẫu ghi nhận cho một dòng coverage

Một bản ghi có thể diễn đạt đủ cụ thể như sau:

```yaml
# Dữ liệu minh họa dùng trong review, không phải cấu hình áp dụng trực tiếp.
scenario: T1-cross-tenant-document-read
asset: tenant-private-documents
path: client -> gateway -> document-api -> object-storage
control: object-level-authorization
role: prevent
enforcement_point: document-api
scope:
  actions: [read, preview, download]
  identity: authenticated-user
evidence:
  type: negative-integration-test
  case: user-A-cannot-read-tenant-B-document
coverage_level: 2
known_gap: verify-direct-download-path
owner: document-service-team
next_action: test-and-constrain-direct-download
```

Mẫu này buộc người review xác định **phạm vi thật** và **đường chưa được xác minh**. Dữ liệu nên được cập nhật khi endpoint, vai trò, chính sách hoặc cách phát tệp thay đổi, thay vì chỉ tồn tại trong bản đánh giá đầu tiên.

## 10. Kiểm chứng coverage bằng kiểm thử âm và lỗi chủ đích

Các bài kiểm tra phải kiểm chứng **kết quả trên tài sản** và **tác dụng phụ**, không chỉ mã phản hồi. Ví dụ, một endpoint trả `403` nhưng đã tạo URL ký cho tệp trước khi kiểm tra quyền thì vẫn có lỗi thiết kế.

| Kiểm thử | Lớp/ranh giới được xác minh | Kết quả mong đợi |
| --- | --- | --- |
| A đọc `documentId` thuộc tenant B qua API đọc, xem trước và tải | Phân quyền theo đối tượng, các đường truy cập | Không trả nội dung, không phát URL có hiệu lực, không tạo job đọc trái phép |
| Gọi API nội bộ không đi qua WAF bằng danh tính không hợp lệ | Xác thực dịch vụ và guard ở API | Không vì bỏ gateway mà bỏ kiểm tra danh tính/quyền |
| Ép policy service timeout giữa lúc kiểm tra | Fail secure ở ranh giới API → policy | Không chuyển thành `ALLOW`; không sinh tác dụng phụ nhạy cảm |
| Worker thử đọc object ngoài phạm vi và thử xóa bucket | IAM và phân tách danh tính | Bị từ chối ở tầng storage, kể cả nếu worker lỗi |
| Quét tệp timeout, file format bất thường | Quản lý trạng thái tệp và cô lập parser | Tệp không trở thành khả dụng, tài nguyên bị giới hạn |
| Tạo mẫu truy cập bất thường trong môi trường test | Phát hiện/ứng phó | Cảnh báo đúng quy tắc, tới người nhận được phân công, có thể điều tra |
| Mô phỏng mất một tập dữ liệu trong môi trường cô lập | Backup/khôi phục | Khôi phục đúng dữ liệu, kiểm chứng toàn vẹn và mục tiêu thời gian đã đặt |

Ví dụ kiểm thử âm theo hành vi:

```text
Given: Tài liệu B thuộc tenant B, người A chỉ thuộc tenant A.
When: A gọi GET /documents/{id-B}/preview.
Then: Không trả nội dung và không tạo đường tải có hiệu lực.
And: Hệ thống vẫn từ chối nếu WAF không tham gia luồng thử nghiệm.

Given: Dịch vụ đánh giá quyền không phản hồi trong deadline.
When: Người dùng yêu cầu xuất dữ liệu nhạy cảm.
Then: Không tạo bản xuất hoặc enqueue job đã được coi là được phép.
And: API ghi nhận trạng thái lỗi để khôi phục; không thực thi fallback allow.

Given: Worker xử lý tệp bị chiếm trong môi trường kiểm thử cô lập.
When: Worker thử xóa đối tượng ngoài phạm vi được cấp.
Then: Storage từ chối thao tác theo IAM.
```

Khi dùng kiểm thử lỗi (*fault injection*), cần giới hạn môi trường, dữ liệu thử và phạm vi ảnh hưởng. Đối với kịch bản có khả năng làm mất dữ liệu hoặc gián đoạn, xác minh trong môi trường kiểm soát hoặc bằng phương pháp an toàn được phê duyệt. Bài học cần rút ra không phải “có bao nhiêu test chạy qua” mà là **các quyết định bảo vệ còn đúng khi một lớp không làm việc hay không**.

## 11. Bài thực hành: review coverage trước khi phát hành tính năng chia sẻ

**Tình huống:** Nhóm sản phẩm bổ sung “chia sẻ tài liệu bằng liên kết có thời hạn” vào hệ thống SaaS ở trên. Chủ sở hữu tạo liên kết, người nhận không cần đăng nhập có thể đọc đúng tài liệu qua liên kết đó. Hệ thống đã có WAF, token đăng nhập, guard phân quyền API, IAM storage, log và backup. Liên kết được triển khai bằng URL ký do API tạo.

Hãy thực hiện năm nhiệm vụ:

1. **Đánh dấu luồng và ranh giới mới:** người tạo liên kết → API tạo URL; người nhận → URL ký → storage. Xác định lớp nào không nằm trên đường tải trực tiếp.
2. **Viết ít nhất bốn kịch bản:** người không có quyền tạo URL cho tài liệu khác; URL rò rỉ; URL tồn tại sau khi quyền bị thu hồi; URL cấp quyền rộng hơn chỉ đọc hoặc sống quá lâu.
3. **Lập ma trận coverage** cho các lớp hiện có, ghi P/D/C/R hoặc `?`, và nêu ít nhất một khoảng trống về phòng ngừa.
4. **Đề xuất biện pháp cải thiện:** giới hạn đối tượng/thao tác/thời hạn, xác minh quyền trước khi cấp URL, tránh log URL nhạy cảm, cân nhắc cơ chế thu hồi, giới hạn quyền ký và IAM.
5. **Đưa ra ba kiểm thử âm**, gồm không được tạo URL ngoài quyền, không tải được sau hết hạn, và một kiểm thử kiểm tra kỳ vọng thu hồi quyền theo chính sách thiết kế.

**Gợi ý phân tích:** Khi trình duyệt tải trực tiếp từ storage, WAF và guard API có thể **không tham gia lần tải cụ thể**. Kiểm tra quyền lúc **cấp URL** trở thành điểm quan trọng, còn storage phải kiểm tra chữ ký và phạm vi theo cơ chế đã chọn. URL ký là một dạng quyền tạm thời do người nắm giữ liên kết sử dụng trong thời hạn hiệu lực; **thu hồi quyền của chủ sở hữu hoặc người nhận không nhất thiết làm URL đã phát mất hiệu lực ngay**. Nếu có yêu cầu thu hồi tức thì, thiết kế phải có cơ chế bổ sung phù hợp, không chỉ dựa vào thời hạn dài của URL. Việc thêm WAF thứ hai không giải quyết khoảng trống này nếu nó không nằm trên đường tải trực tiếp.

## 12. Checklist đánh giá coverage trước triển khai

- [ ] Đã xác định các tài sản và kịch bản đe dọa ưu tiên, bao gồm cả sai quyền, chiếm danh tính, lỗi xử lý dữ liệu và mất khả năng phục hồi.
- [ ] Có sơ đồ đủ các đường công khai, nội bộ, bất đồng bộ, quản trị và đường phát tài nguyên trực tiếp; ranh giới tin cậy được đánh dấu.
- [ ] Mỗi lớp được gắn với điểm thực thi, loại tác dụng (ngăn chặn/phát hiện/giới hạn/ứng phó/khôi phục), phạm vi và ngoại lệ rõ ràng.
- [ ] Ma trận coverage xem xét **từng kịch bản trên từng đường đi**, không suy diễn chỉ từ sự hiện diện của công cụ.
- [ ] Các tình huống một lớp không hoạt động (timeout, bypass, cấu hình sai, chiếm danh tính, cache cũ) đã được phân tích.
- [ ] Không nhầm một lớp phát hiện hoặc backup với lớp ngăn chặn truy cập trái phép.
- [ ] Đã xem phụ thuộc chung và nguy cơ nhiều lớp cùng thất bại vì một lỗi chính sách/danh tính/cấu hình.
- [ ] Quyền dịch vụ, IAM và phân vùng dữ liệu đã được kiểm tra bằng quyền thực tế để giới hạn phạm vi ảnh hưởng.
- [ ] Những ô coverage quan trọng có bằng chứng kiểm thử và ngày/môi trường/owner; điểm chưa chứng minh được đánh dấu `?`.
- [ ] Kịch bản còn thiếu kiểm soát có hành động khắc phục, tiêu chí hoàn thành, người phụ trách và rủi ro còn lại được ghi nhận.
- [ ] Ma trận và kiểm thử được cập nhật khi API, luồng dữ liệu, vai trò, dịch vụ, policy hoặc hạ tầng thay đổi.

## Kết luận

**Đánh giá coverage của từng lớp** là nối các biện pháp phòng vệ với **kịch bản đe dọa cụ thể, đúng ranh giới tin cậy và bằng chứng vận hành**. Defense in depth có giá trị khi các lớp thực hiện vai trò bổ trợ, hạn chế thiệt hại và vẫn bảo vệ được tài sản nếu một lớp gặp lỗi. Ma trận threat–control, kiểm thử các đường truy cập thay thế, đánh giá phụ thuộc chung và kế hoạch khắc phục giúp đội kỹ thuật quyết định kiến trúc có căn cứ trước khi triển khai, đồng thời duy trì nguyên tắc mặc định an toàn, đặc quyền tối thiểu và xử lý lỗi theo hướng bảo vệ hệ thống.
