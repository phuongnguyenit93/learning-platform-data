# Ngữ cảnh sử dụng và tác động thực tế của một phát hiện

Trong quá trình phân tích chất lượng mã liên tục, công cụ có thể tạo ra nhiều phát hiện (finding) từ commit, pull request (PR) hoặc lần chạy CI. Một phát hiện cho biết công cụ nhận diện được một mẫu mã, một quy tắc bị vi phạm hoặc một điều kiện đáng xem xét. Tuy nhiên, phát hiện của công cụ chưa tự động chứng minh rằng hệ thống đang có lỗi thực tế hoặc rủi ro nghiêm trọng.

Để quyết định cách xử lý, nhóm cần đặt phát hiện vào **ngữ cảnh sử dụng**: đoạn mã có được thực thi không, dữ liệu đến từ đâu, ai có thể kích hoạt, thành phần đang chạy trong môi trường nào và nếu vấn đề xảy ra thì ảnh hưởng tới người dùng, dữ liệu hay hoạt động kinh doanh ra sao. Việc đánh giá dựa trên ngữ cảnh giúp phân loại đúng bug, vulnerability, security hotspot và code smell; đồng thời ưu tiên công việc theo rủi ro thực tế thay vì chỉ dựa vào nhãn do công cụ gán.

## 1. Phát hiện là tín hiệu cần được xác minh

**Finding (phát hiện)** là kết quả mà công cụ hoặc quy trình kiểm tra ghi nhận tại một vị trí hay phạm vi mã. Một finding thường có rule ID, thông điệp, vị trí, loại vấn đề, mức độ và thông tin về công cụ tạo ra.

Một finding có thể dẫn đến nhiều kết luận khác nhau:

- Có lỗi hoặc lỗ hổng thật cần sửa.
- Có mẫu mã đáng ngờ nhưng điều kiện để gây ra vấn đề không xuất hiện trong hệ thống hiện tại.
- Có rủi ro cần người có chuyên môn xem xét trước khi kết luận.
- Có cảnh báo không áp dụng do công cụ thiếu ngữ cảnh hoặc phân tích chưa chính xác.
- Có vấn đề đã tồn tại từ trước, không phát sinh trong thay đổi hiện tại nhưng vẫn cần được theo dõi.

Vì vậy, cần phân biệt ba khái niệm:

- **Phát hiện của công cụ:** điều công cụ quan sát được theo rule và dữ liệu đầu vào.
- **Vấn đề đã được xác minh:** kết luận của người đánh giá sau khi kiểm tra mã, luồng thực thi và ngữ cảnh.
- **Rủi ro thực tế:** khả năng vấn đề gây ra tác động trong môi trường sử dụng cụ thể.

Ví dụ, một scanner phát hiện chuỗi được nối vào câu lệnh truy vấn. Đây là tín hiệu cần kiểm tra luồng dữ liệu. Nếu chuỗi chứa dữ liệu do người dùng kiểm soát và đi tới câu truy vấn mà không có cơ chế tham số hóa thích hợp, đây có thể là lỗ hổng. Nếu dữ liệu đã được ràng buộc bằng tham số an toàn ở một lớp khác mà scanner không hiểu được, phát hiện có thể không áp dụng. Kết luận phải dựa trên bằng chứng của đường đi dữ liệu và cách truy vấn được thực thi.

## 2. Những yếu tố ngữ cảnh cần kiểm tra

Không nên đánh giá một finding chỉ bằng cách đọc thông điệp. Người xử lý cần thu thập đủ thông tin để hiểu điều kiện phát sinh và hậu quả có thể xảy ra.

### 2.1. Đường đi thực thi và khả năng tiếp cận

Trước tiên, hãy xác định đoạn mã có thể được gọi trong cấu hình đang sử dụng hay không:

- Hàm hoặc nhánh mã có nằm trên đường đi thực thi của chức năng đang hoạt động không?
- Thành phần có được khởi tạo và đăng ký trong ứng dụng không?
- Đường đi đó có bị giới hạn bởi feature flag, cấu hình triển khai hoặc điều kiện môi trường không?
- Đoạn mã có chỉ dùng trong test, ví dụ minh họa, mã sinh tự động hoặc công cụ nội bộ không?
- Điều kiện kích hoạt có thể xảy ra trong vận hành bình thường hay chỉ trong trạng thái không thể đạt tới?

Mã chưa được gọi trong một lần kiểm thử không nhất thiết là mã không thể thực thi. Cần xem điểm gọi, cấu hình và luồng sử dụng; không được kết luận “dead code” chỉ vì coverage hiện tại bằng 0.

### 2.2. Nguồn dữ liệu và luồng dữ liệu

Với phát hiện liên quan tới dữ liệu, hãy xác định dữ liệu bắt đầu từ đâu và được sử dụng ở đâu:

- Dữ liệu đến từ người dùng, hệ thống bên ngoài, hàng đợi, tệp, cơ sở dữ liệu hay cấu hình nội bộ?
- Nguồn dữ liệu có đáng tin cậy không? Có thể bị người dùng hoặc một dịch vụ khác kiểm soát không?
- Dữ liệu đã được xác thực, kiểm tra kiểu, giới hạn miền giá trị hoặc chuẩn hóa chưa?
- Có cơ chế kiểm soát phù hợp tại nơi dữ liệu được sử dụng (sink) không?
- Có bước trung gian nào thay đổi hoặc làm mất hiệu lực của kiểm soát trước đó không?

Ví dụ, một chuỗi được lấy từ request và đi tới thao tác truy vấn, ghi tệp hoặc hiển thị HTML cần được xem xét theo cả nguồn, các bước biến đổi và điểm sử dụng cuối cùng. Chỉ nhìn một dòng lệnh riêng lẻ có thể dẫn tới kết luận thiếu chính xác.

### 2.3. Quyền truy cập và mức độ phơi lộ

Khả năng một người hoặc hệ thống kích hoạt vấn đề phụ thuộc vào ranh giới truy cập:

- Chức năng có được công khai qua Internet, chỉ dùng trong mạng nội bộ hay chỉ chạy trong môi trường phát triển?
- Người gọi cần đăng nhập không? Có yêu cầu vai trò hoặc quyền cụ thể không?
- Kiểm tra quyền có diễn ra ở phía máy chủ và đúng đối tượng dữ liệu không?
- Một tài khoản thông thường có thể tiếp cận thao tác vốn chỉ dành cho quản trị viên không?
- Dịch vụ có nhận dữ liệu từ tenant hoặc tổ chức khác không?

Giới hạn truy cập có thể làm giảm khả năng bị khai thác, nhưng không tự động loại bỏ lỗ hổng. Ví dụ, một endpoint nội bộ vẫn có thể bị gọi bởi tài khoản nội bộ bị xâm phạm hoặc bởi một dịch vụ có quyền quá rộng. Cần đánh giá ranh giới tin cậy thực tế và các lớp bảo vệ đang tồn tại.

### 2.4. Tài sản và tác động nghiệp vụ

Xác định điều gì có thể bị ảnh hưởng nếu vấn đề xảy ra:

- Tính bảo mật: dữ liệu có thể bị đọc hoặc tiết lộ trái phép không?
- Tính toàn vẹn: dữ liệu, số dư, trạng thái đơn hàng hoặc cấu hình có thể bị sửa sai không?
- Tính sẵn sàng: dịch vụ có thể bị gián đoạn, cạn tài nguyên hoặc không xử lý được yêu cầu không?
- Phạm vi: ảnh hưởng một người dùng, một tenant, toàn bộ khách hàng hay hệ thống nội bộ?
- Khả năng khôi phục: có backup, audit log, giao dịch bù hoặc cơ chế phục hồi không?
- Nghĩa vụ: vấn đề có liên quan tới dữ liệu cá nhân, hợp đồng, quy định hoặc thời hạn vận hành không?

Một lỗi hiển thị ở trang quản trị thử nghiệm có thể có tác động thấp hơn lỗi làm sai trạng thái thanh toán. Tuy nhiên, tác động cần dựa trên cách hệ thống thực sự được sử dụng và dữ liệu mà nó xử lý.

### 2.5. Điều kiện môi trường và biện pháp kiểm soát bù

Ngữ cảnh triển khai có thể thay đổi đánh giá:

- Phiên bản thư viện, runtime hoặc hệ điều hành có liên quan đến điều kiện phát hiện không?
- Cấu hình production có khác môi trường CI hoặc staging không?
- Feature flag, network policy, quyền service account hoặc giới hạn tài nguyên có làm thay đổi khả năng xảy ra không?
- Có biện pháp kiểm soát bù như xác thực bổ sung, giới hạn quyền, sandbox, rate limit, validation ở tầng khác hoặc giám sát phát hiện bất thường không?
- Biện pháp kiểm soát đó có thực sự áp dụng cho mọi đường đi liên quan và có được kiểm thử không?

Không nên dựa vào một biện pháp kiểm soát chỉ được mô tả trong tài liệu nhưng không có bằng chứng cấu hình hoặc kiểm thử. Nếu dùng biện pháp bù để chấp nhận rủi ro, cần ghi rõ phạm vi và người chịu trách nhiệm duy trì.

## 3. Phân biệt các nhóm phát hiện

Các nền tảng có thể dùng tên gọi hoặc workflow khác nhau. Bảng dưới đây mô tả cách phân loại khái quát thường gặp trong đánh giá chất lượng mã.

| Nhóm | Ý nghĩa | Câu hỏi xác minh | Hướng xử lý thường gặp |
|---|---|---|---|
| **Bug (lỗi)** | Hành vi của chương trình có thể sai so với yêu cầu hoặc hợp đồng | Có đầu vào/trạng thái hợp lệ nào khiến kết quả sai không? | Tái hiện, sửa logic và thêm kiểm thử hồi quy |
| **Vulnerability (lỗ hổng bảo mật)** | Điểm yếu có thể bị khai thác để ảnh hưởng tới bảo mật hoặc ranh giới tin cậy | Có đường đi khả thi từ tác nhân/nguồn không tin cậy tới thao tác nguy hiểm không? | Đánh giá mức phơi lộ, khắc phục, kiểm thử bảo mật và xác minh lại |
| **Security hotspot (điểm cần xem xét bảo mật)** | Mẫu mã nhạy cảm cần con người đánh giá; chưa mặc định là lỗ hổng | Cách dùng trong ngữ cảnh này có an toàn và có kiểm soát không? | Review theo checklist bảo mật, ghi kết luận và bằng chứng |
| **Code smell (mùi mã)** | Dấu hiệu thiết kế hoặc cách viết có thể làm mã khó hiểu, khó sửa hoặc dễ phát sinh lỗi | Cấu trúc có làm tăng chi phí thay đổi, lặp logic hoặc che giấu trách nhiệm không? | Cải tiến có mục tiêu, tái cấu trúc và bổ sung test khi cần |
| **Vi phạm chuẩn mã/định dạng** | Mã không theo quy ước hoặc cấu hình trình bày của dự án | Rule có áp dụng cho tệp này và có ngoại lệ hợp lệ không? | Chạy formatter, sửa quy ước hoặc quản lý ngoại lệ |

### Bug và code smell

Bug liên quan tới hành vi sai có thể xác định bằng yêu cầu, hợp đồng hoặc kết quả mong đợi. Code smell là dấu hiệu về cấu trúc; nó không nhất thiết làm chương trình sai ngay lúc chạy. Một phương thức quá dài có thể vẫn cho kết quả đúng nhưng khó thay đổi và khó kiểm thử. Ngược lại, một bug có thể nằm trong một biểu thức rất ngắn.

Code smell thường được ưu tiên theo ảnh hưởng dài hạn, tần suất thay đổi, mức độ khó hiểu và khả năng tạo lỗi về sau. Không phải mọi smell đều cần refactor ngay trong PR hiện tại; có thể ghi nhận và lên kế hoạch nếu thay đổi tức thời tạo rủi ro lớn hơn lợi ích.

### Vulnerability và security hotspot

Vulnerability là điểm yếu bảo mật đã có cơ sở cho thấy một điều kiện khai thác hoặc tác động bảo mật có thể xảy ra. Security hotspot là vị trí nhạy cảm mà công cụ muốn con người xem xét. Ví dụ, việc dùng một API mã hóa hoặc xử lý dữ liệu nhạy cảm có thể là hotspot; chỉ khi xác minh cách dùng, cấu hình và luồng dữ liệu mới có thể kết luận có lỗ hổng hay không.

Không nên tự động đổi mọi hotspot thành vulnerability, cũng không nên đóng hotspot chỉ vì chưa tìm thấy khai thác ngay lập tức. Cần ghi rõ đã kiểm tra điều gì, dựa trên bằng chứng nào và kết luận thuộc trường hợp an toàn, cần sửa hay cần thêm thông tin.

## 4. Mức độ nghiêm trọng, rủi ro và mức ưu tiên

Ba khái niệm này liên quan nhưng không đồng nhất:

- **Severity (mức độ nghiêm trọng):** mức ảnh hưởng kỹ thuật mà rule hoặc hệ thống phân loại gán cho một loại vấn đề khi nó xảy ra.
- **Risk (rủi ro):** đánh giá khả năng vấn đề xảy ra hoặc bị khai thác kết hợp với tác động trong ngữ cảnh cụ thể.
- **Priority (mức ưu tiên):** thứ tự cần xử lý, xét thêm thời hạn, phạm vi ảnh hưởng, khả năng khắc phục, nghĩa vụ và nguồn lực.

Một finding có severity cao vẫn cần xác minh khả năng tiếp cận và điều kiện xảy ra. Một finding có severity trung bình nhưng nằm trên đường xử lý thanh toán hoặc dữ liệu nhạy cảm có thể cần ưu tiên cao. Ngược lại, một cảnh báo nghiêm trọng trong mã mẫu không được triển khai có thể có rủi ro vận hành thấp hơn, nhưng cần bằng chứng rằng mã thực sự không được đưa vào sản phẩm.

Có thể đánh giá rủi ro theo ma trận định tính:

| Khả năng xảy ra / tác động | Tác động thấp | Tác động trung bình | Tác động cao |
|---|---|---|---|
| Thấp | Theo dõi | Lên kế hoạch xử lý | Đánh giá kiểm soát và lên lịch sớm |
| Trung bình | Theo dõi hoặc sửa khi phù hợp | Ưu tiên xử lý | Ưu tiên cao |
| Cao | Xử lý theo chính sách | Ưu tiên cao | Xử lý khẩn cấp theo quy trình sự cố |

Ma trận chỉ là công cụ hỗ trợ trao đổi, không phải phép tính chính xác. Nhóm cần tuân theo chính sách phân loại rủi ro của tổ chức và tham vấn chuyên gia bảo mật hoặc chủ sở hữu nghiệp vụ khi tác động lớn.

## 5. Ví dụ đánh giá một phát hiện theo ngữ cảnh

### Ví dụ A: dữ liệu đầu vào đi tới câu truy vấn

Một scanner báo phát hiện tại nơi chuỗi được ghép vào câu truy vấn. Người xử lý không nên chỉ đọc thông điệp rồi kết luận. Cần lần theo dữ liệu từ nguồn tới nơi truy vấn được thực thi:

1. Xác định nguồn dữ liệu: giá trị đến từ request, message, tệp hay cấu hình tin cậy?
2. Kiểm tra các bước biến đổi và validation: có giới hạn miền giá trị hoặc allowlist phù hợp không?
3. Kiểm tra sink: thư viện truy vấn có hỗ trợ tham số hóa và tham số có được truyền tách biệt khỏi cấu trúc câu lệnh không?
4. Kiểm tra đường đi: giá trị có thể đến thao tác truy vấn trong môi trường production không?
5. Đánh giá quyền và tài sản: truy vấn chạy với quyền nào, có thể đọc hoặc thay đổi loại dữ liệu gì?
6. Kết luận: nếu dữ liệu không tin cậy có thể thay đổi cấu trúc truy vấn, phân loại là vulnerability và sửa bằng cơ chế truy vấn an toàn. Nếu công cụ không nhận ra lớp tham số hóa đang được dùng, ghi lại đường đi và bằng chứng để reviewer xác minh trước khi đánh dấu không áp dụng.

Điểm quan trọng là chứng minh mối liên hệ giữa nguồn dữ liệu, các bước kiểm soát và thao tác cuối. Việc một chuỗi có nguồn gốc từ request không đủ để kết luận nếu chưa hiểu cách nó được sử dụng.

### Ví dụ B: phương thức có nhiều nhánh

Một analyzer báo code smell vì phương thức xử lý đơn hàng có nhiều nhánh điều kiện. Người review cần xem:

- Các nhánh có đại diện cho những trạng thái nghiệp vụ riêng biệt không?
- Có logic trùng lặp hoặc điều kiện lồng nhau khó hiểu không?
- Một thay đổi nhỏ có buộc phải sửa nhiều nhánh ở các vị trí khác nhau không?
- Test có bao phủ các trạng thái quan trọng và chuyển tiếp bị cấm không?
- Phương thức có đang trộn xác thực, tính toán, lưu dữ liệu và gửi thông báo không?

Nếu các trách nhiệm độc lập và thay đổi thường xuyên, có thể tách theo chức năng có ý nghĩa và giữ kiểm thử hồi quy. Nếu các nhánh thể hiện quy tắc nghiệp vụ chặt chẽ, việc tách quá mức có thể làm luồng xử lý khó theo dõi hơn. Đây thường là code smell cần đánh giá thiết kế, không tự động là bug.

### Ví dụ C: hotspot liên quan tới dữ liệu nhạy cảm

Một công cụ đánh dấu vị trí ghi log dữ liệu người dùng là security hotspot. Người review cần kiểm tra:

- Dữ liệu được ghi có chứa thông tin định danh, token, bí mật xác thực hoặc nội dung riêng tư không?
- Log có được chuyển tới hệ thống tập trung và ai có quyền đọc?
- Có chính sách che/mask hoặc lọc dữ liệu trước khi ghi không?
- Log được lưu bao lâu và có thể bị đưa vào artifact hoặc môi trường chia sẻ không?
- Có thể ghi mã tương quan hoặc metadata thay cho giá trị nhạy cảm không?

Nếu dữ liệu nhạy cảm được ghi rõ và người không có quyền có thể truy cập, cần sửa cách ghi log và xem xét phạm vi dữ liệu đã lưu. Nếu chỉ ghi mã tương quan không nhạy cảm, có thể kết luận cách dùng phù hợp sau khi xác minh cấu hình và quyền truy cập. Kết luận cần được ghi lại thay vì chỉ đóng cảnh báo mà không có giải thích.

## 6. Quy trình triage và xử lý phát hiện

**Triage** là quá trình phân loại, đánh giá và quyết định hành động đối với các finding. Một quy trình nhất quán giúp phát hiện không bị bỏ quên và tránh việc các nhóm đóng cảnh báo theo cảm tính.

```mermaid
flowchart TD
    A[Nhận finding từ analyzer/test/review] --> B[Kiểm tra revision, rule và vị trí]
    B --> C[Thu thập ngữ cảnh thực thi và dữ liệu]
    C --> D[Phân loại bug / vulnerability / hotspot / smell]
    D --> E[Đánh giá khả năng xảy ra và tác động]
    E --> F{Kết luận}
    F -- Lỗi hoặc lỗ hổng thật --> G[Giao owner và lập phương án sửa]
    F -- Hotspot cần xem xét --> H[Review bảo mật và ghi bằng chứng]
    F -- Không áp dụng --> I[Ghi lý do và bằng chứng ngoại lệ]
    F -- Chưa đủ dữ liệu --> J[Yêu cầu thêm thông tin hoặc kiểm tra]
    G --> K[Sửa và chạy kiểm tra lại]
    H --> L[Đóng kết luận hoặc tạo việc khắc phục]
    I --> M[Reviewer/owner xác minh]
    J --> C
    K --> N[Cập nhật trạng thái và theo dõi]
    L --> N
    M --> N
```

Các bước cụ thể:

1. **Xác định đúng đối tượng:** xác nhận project, branch, commit, đường dẫn, rule ID và phiên bản công cụ. Không dùng báo cáo cũ để kết luận về revision mới.
2. **Tái hiện hoặc truy vết:** chạy kiểm tra liên quan, xem đường đi thực thi, dữ liệu đầu vào, cấu hình và nơi sử dụng.
3. **Phân loại:** xác định đây là bug, vulnerability, hotspot, code smell, vi phạm chuẩn mã hay lỗi môi trường.
4. **Đánh giá rủi ro:** ghi điều kiện xảy ra, tài sản bị ảnh hưởng, mức phơi lộ, biện pháp kiểm soát và hậu quả có thể có.
5. **Chọn hành động:** sửa ngay, tạo việc cải tiến, review bảo mật, yêu cầu thêm bằng chứng hoặc ghi nhận ngoại lệ có kiểm soát.
6. **Giao trách nhiệm:** chỉ định người xử lý và người xác minh; với vấn đề ảnh hưởng nhiều thành phần, cần có chủ sở hữu mã tham gia.
7. **Xác minh sau xử lý:** chạy lại test, analyzer hoặc kiểm tra cấu hình trên revision mới; xác nhận phát hiện đã biến mất hoặc rủi ro đã được kiểm soát.
8. **Lưu kết luận:** cập nhật trạng thái, lý do, bằng chứng, người quyết định và liên kết tới PR hoặc issue.

## 7. Ghi nhận bằng chứng và lý do đóng phát hiện

Một kết luận có thể được xem lại sau nhiều tháng, khi người xử lý ban đầu không còn ở nhóm. Vì vậy, hồ sơ cần đủ thông tin để người khác hiểu quyết định.

Nên ghi nhận tối thiểu:

| Trường | Nội dung cần lưu |
|---|---|
| Finding ID và rule ID | Định danh phát hiện và quy tắc nguồn |
| Project, branch, commit | Phạm vi và revision đã đánh giá |
| Category | Bug, vulnerability, hotspot, smell hoặc loại khác |
| Context | Đường đi thực thi, nguồn dữ liệu, quyền, môi trường và tài sản liên quan |
| Impact | Hậu quả có thể xảy ra và phạm vi ảnh hưởng |
| Likelihood/conditions | Điều kiện cần có để vấn đề xuất hiện hoặc bị khai thác |
| Controls | Biện pháp bảo vệ đã xác minh và phạm vi áp dụng |
| Decision | Sửa, theo dõi, chấp nhận rủi ro, không áp dụng hoặc cần thêm điều tra |
| Owner/reviewer | Người xử lý, người xác minh và người phê duyệt ngoại lệ |
| Evidence | Log đã loại bỏ dữ liệu nhạy cảm, test, cấu hình, đường dẫn mã hoặc liên kết PR |
| Review date | Ngày xem xét lại nếu chấp nhận rủi ro hoặc miễn trừ có thời hạn |

Ví dụ mẫu ghi nhận mang tính minh họa:

```yaml
finding_review:
  finding_id: FND-2048
  category: security_hotspot
  revision: 4f7a2c1
  context_checked:
    - data_logged: correlation_id_only
    - access: restricted_operations_team
    - retention: approved_log_policy
  decision: reviewed_as_safe
  rationale: "No credentials or personal data are written by this call."
  evidence:
    - "PR-482 review"
    - "logging configuration check"
  reviewer: platform-security-reviewer
  reviewed_at: 2026-12-13
```

Đây là ví dụ cấu trúc để minh họa loại thông tin cần lưu, không phải schema bắt buộc của mọi nền tảng. Không đưa token, mật khẩu, dữ liệu cá nhân thật hoặc chi tiết khai thác nhạy cảm vào mô tả finding. Dùng dữ liệu đã che hoặc mã tham chiếu tới nơi lưu bằng chứng có kiểm soát.

### Khi nào được đóng là không áp dụng?

Chỉ nên kết luận không áp dụng khi đã xác minh lý do cụ thể, chẳng hạn:

- Đường đi dữ liệu không thể tới sink được cảnh báo do có kiểm soát đã được chứng minh.
- Rule không phù hợp với ngôn ngữ hoặc cấu trúc của đoạn mã.
- Tệp thuộc mã sinh tự động hoặc mã bên thứ ba được loại trừ theo chính sách đã thống nhất.
- Phát hiện trùng với một finding khác đã được quản lý theo cùng nguyên nhân và có liên kết rõ.

Không nên đóng chỉ vì “không tái hiện được” khi chưa biết cách tái hiện, vì lỗi chỉ xuất hiện trong một môi trường hoặc điều kiện hiếm gặp. Trong trường hợp thiếu dữ liệu, hãy giữ trạng thái cần điều tra hoặc yêu cầu thêm thông tin theo workflow của nền tảng.

## 8. Ưu tiên xử lý và ngoại lệ

Khi có nhiều finding, nhóm cần cân nhắc đồng thời:

- Mức độ ảnh hưởng tới bảo mật, dữ liệu và dịch vụ.
- Khả năng tiếp cận và điều kiện kích hoạt.
- Mức độ phơi lộ của endpoint hoặc thành phần.
- Số người dùng, tenant hoặc hệ thống phụ thuộc có thể bị ảnh hưởng.
- Khả năng khắc phục, nguy cơ tạo lỗi hồi quy và cách giảm thiểu tạm thời.
- Thời hạn hợp đồng, yêu cầu tuân thủ và quy trình quản lý sự cố.

Các lỗ hổng có khả năng bị khai thác và ảnh hưởng lớn cần được xử lý theo quy trình bảo mật của tổ chức. Bug ảnh hưởng tới dữ liệu hoặc giao dịch quan trọng thường cần ưu tiên cao. Code smell có thể được lên kế hoạch theo khu vực thay đổi thường xuyên, chi phí bảo trì và rủi ro tạo lỗi mới. Không nên để một lỗi định dạng nhỏ có cùng mức ưu tiên với vấn đề có thể làm lộ dữ liệu nhạy cảm.

Nếu chưa thể sửa ngay, cần ghi nhận quyết định chấp nhận rủi ro hoặc biện pháp giảm thiểu tạm thời. Ngoại lệ cần có người phê duyệt đúng thẩm quyền, phạm vi rõ, lý do, người chịu trách nhiệm và thời điểm xem xét lại. Với vulnerability nghiêm trọng, việc chấp nhận rủi ro phải tuân thủ quy trình bảo mật và quản trị sự cố của tổ chức; một ghi chú trong PR không thay thế phê duyệt chính thức.

## 9. Tích hợp đánh giá ngữ cảnh vào commit, PR và CI

Trong quy trình liên tục, công cụ có thể tự động thu thập tín hiệu nhưng kết luận cuối cùng đối với các phát hiện cần ngữ cảnh phải có người chịu trách nhiệm.

- **Khi commit:** chạy kiểm tra nhanh và cung cấp phản hồi sớm cho tác giả. Finding cần gắn với commit cụ thể.
- **Khi mở/cập nhật PR:** hiển thị phát hiện mới, vị trí, rule, severity và liên kết tới bằng chứng. Reviewer xác định vấn đề có liên quan tới diff và yêu cầu bổ sung ngữ cảnh khi cần.
- **Trong CI:** chạy analyzer, test và các kiểm tra bảo mật; tổng hợp trạng thái và đánh giá quality gate theo điều kiện đã cấu hình.
- **Trước khi hợp nhất:** xác nhận finding chặn merge đã được xử lý hoặc có quyết định ngoại lệ đúng thẩm quyền; các hotspot bắt buộc review đã có kết luận.
- **Sau khi hợp nhất:** theo dõi finding tồn đọng, lỗi tái xuất hiện và các vấn đề phát sinh trong môi trường thực tế để cải tiến rule hoặc kiểm thử.

Quality gate có thể chặn finding mới thuộc nhóm rủi ro cao, nhưng cần xác định rõ loại finding nào được đánh giá tự động và loại nào cần review thủ công. Một hotspot chưa được xem xét có thể khiến PR cần chờ review; không nên tự động coi tất cả hotspot là vulnerability. Tương tự, một code smell có thể chỉ tạo cảnh báo hoặc yêu cầu review tùy chính sách dự án.

### Vai trò trong quá trình triage

- **Lập trình viên:** hiểu mục tiêu thay đổi, truy vết mã, tái hiện lỗi và đề xuất sửa chữa.
- **Reviewer:** kiểm tra bằng chứng, tính đúng đắn của kết luận và tác động tới PR.
- **Chủ sở hữu mã:** cung cấp ngữ cảnh kiến trúc, dữ liệu và cách vận hành của thành phần.
- **Người quản lý quy tắc:** giải thích rule, xem xét cảnh báo lặp lại hoặc dương tính giả và điều chỉnh profile khi có bằng chứng.
- **Chuyên gia bảo mật hoặc chủ sở hữu nghiệp vụ:** tham gia khi finding ảnh hưởng tới ranh giới tin cậy, dữ liệu nhạy cảm hoặc rủi ro nghiệp vụ lớn.

## 10. Theo dõi chất lượng của hoạt động phân loại

Nhóm có thể theo dõi các chỉ số sau để biết quy trình triage có hiệu quả không:

- Thời gian từ lúc finding xuất hiện tới khi được xác minh và đóng.
- Tuổi của finding tồn đọng, phân theo category và severity.
- Tỷ lệ finding được xác nhận là lỗi thật, không áp dụng hoặc cần thêm điều tra.
- Tỷ lệ finding tái xuất hiện sau khi đã sửa.
- Tỷ lệ hotspot đã được review và thời gian chờ kết luận.
- Số ngoại lệ đang còn hiệu lực và số ngoại lệ quá hạn xem xét.
- Tỷ lệ lỗi hoặc sự cố thực tế liên quan tới các nhóm phát hiện mà quy trình chưa nhận diện.

Các chỉ số này giúp tìm điểm nghẽn trong rule, quy trình review hoặc phân công owner. Không nên dùng tỷ lệ đóng finding hoặc thời gian đóng riêng lẻ để xếp hạng cá nhân. Điều đó có thể khuyến khích đóng cảnh báo vội vàng, tạo ngoại lệ quá rộng hoặc giảm chất lượng bằng chứng.

## 11. Checklist đánh giá ngữ cảnh và tác động

- [ ] Finding gắn với đúng project, commit, branch/PR, rule ID và vị trí mã.
- [ ] Đã kiểm tra đường đi thực thi và điều kiện kích hoạt trong môi trường liên quan.
- [ ] Đã xác định nguồn dữ liệu, mức độ tin cậy và điểm sử dụng cuối cùng nếu có luồng dữ liệu.
- [ ] Đã kiểm tra quyền truy cập, mức phơi lộ và ranh giới tin cậy.
- [ ] Đã xác định tài sản, dữ liệu và hoạt động nghiệp vụ có thể bị ảnh hưởng.
- [ ] Đã xác minh các biện pháp kiểm soát bù và phạm vi chúng thực sự áp dụng.
- [ ] Finding được phân loại phù hợp: bug, vulnerability, security hotspot, code smell hoặc loại khác.
- [ ] Severity, risk và priority được đánh giá riêng, có lý do.
- [ ] Có owner, reviewer, hành động tiếp theo và thời hạn xử lý phù hợp.
- [ ] Kết luận đóng hoặc ngoại lệ có bằng chứng, người phê duyệt và ngày xem xét lại khi cần.
- [ ] Kiểm tra lại trên revision mới và cập nhật trạng thái trong CI/PR.

## Kết luận

Một finding chỉ trở thành căn cứ cho quyết định chất lượng khi được đặt vào ngữ cảnh sử dụng và kiểm tra tác động thực tế. Nhóm cần hiểu đường đi thực thi, nguồn dữ liệu, quyền truy cập, môi trường, tài sản và biện pháp bảo vệ; sau đó phân biệt bug, vulnerability, security hotspot và code smell. Severity do công cụ cung cấp, risk phản ánh điều kiện và tác động trong môi trường cụ thể, còn priority quyết định thứ tự xử lý. Khi quá trình triage lưu lại bằng chứng, người chịu trách nhiệm và kết quả xác minh trong commit, PR và CI, nhóm có thể phân loại cảnh báo nhất quán, ưu tiên đúng vấn đề và cải tiến chất lượng mã dựa trên dữ liệu đáng tin cậy.
