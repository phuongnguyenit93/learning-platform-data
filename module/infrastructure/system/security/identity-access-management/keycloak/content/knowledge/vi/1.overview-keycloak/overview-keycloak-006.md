# Trường hợp nên và không nên tự vận hành Keycloak

## 1. Tách hai quyết định trước khi chọn kiến trúc

Một tổ chức có thể cần Keycloak để hợp nhất đăng nhập, kết nối nguồn danh tính và cấp thông tin truy cập cho nhiều ứng dụng. Tuy nhiên, **chọn Keycloak** và **tự chịu trách nhiệm vận hành Keycloak** là hai quyết định riêng.

Tự vận hành nghĩa là tổ chức chịu trách nhiệm giữ dịch vụ danh tính hoạt động và an toàn: triển khai, cấu hình, quản lý dữ liệu, cập nhật, giám sát, phục hồi và xử lý sự cố. Có thể thuê hạ tầng đám mây hoặc cơ sở dữ liệu được quản lý mà vẫn tự vận hành Keycloak; thuê máy chủ chưa chuyển trách nhiệm IAM cho bên khác.

Ngược lại, một nhà cung cấp có thể vận hành nền tảng giúp tổ chức theo một hợp đồng dịch vụ. Tổ chức vẫn phải quản trị client, người dùng, chính sách và cách ứng dụng kiểm tra quyền trong phần trách nhiệm của mình. Cần đọc phạm vi dịch vụ thực tế thay vì suy luận từ nhãn “managed”.

Bài học dùng các tiêu chí kỹ thuật và tổ chức để quyết định. Các tình huống là ví dụ giả định; không có một ngưỡng số người dùng áp dụng cho mọi hệ thống.

## 2. Tự vận hành bao gồm những việc gì?

Đăng nhập thành công trên máy thử nghiệm chỉ chứng minh một đường đi cơ bản. Một hệ thống dùng thật phải xử lý cả tải, thay đổi cấu hình, lỗi hạ tầng và các tình huống khôi phục.

[Hướng dẫn cấu hình production của Keycloak](https://www.keycloak.org/server/configuration-production) đề cập các thành phần như hostname, TLS, reverse proxy, cơ sở dữ liệu, cấu hình production và health check. Đây là cơ sở để thấy rằng triển khai production gồm nhiều trách nhiệm ngoài việc khởi chạy tiến trình.

| Mảng trách nhiệm | Câu hỏi cần trả lời | Bằng chứng vận hành hữu ích |
|---|---|---|
| Hạ tầng và kết nối | Ai quản lý DNS, TLS, proxy, lưu lượng và cơ sở dữ liệu? | Kiến trúc, cấu hình có kiểm soát và người chịu trách nhiệm |
| Cấu hình danh tính | Ai kiểm soát redirect URI, quyền client, MFA và tài khoản quản trị? | Quy trình thay đổi và lịch sử phê duyệt |
| Cập nhật | Khi có bản sửa lỗi cần áp dụng, ai đánh giá và triển khai? | Lịch bảo trì, môi trường thử và kế hoạch khôi phục |
| Giám sát | Làm sao biết người dùng không đăng nhập được trước khi họ báo lỗi? | Kiểm tra luồng đăng nhập, cảnh báo và lịch trực |
| Dữ liệu | Mất dữ liệu hoặc cấu hình thì khôi phục từ đâu? | Bản sao lưu được bảo vệ và kết quả diễn tập phục hồi |
| Hỗ trợ người dùng | Ai xử lý mất yếu tố xác thực, khóa tài khoản hay sai liên kết danh tính? | Quy trình xác minh và hỗ trợ có truy vết |
| Tích hợp ứng dụng | Ai bảo đảm client và API kiểm tra giao thức đúng? | Danh mục ứng dụng và ca kiểm tra tích hợp |

Việc chọn nhiều replica không giải quyết toàn bộ bảng này. [Tổng quan high availability của Keycloak](https://www.keycloak.org/high-availability/introduction) nêu rõ tính sẵn sàng còn phụ thuộc cơ sở dữ liệu, mạng, cân bằng tải, hạ tầng và quy trình failover.

## 3. Những trường hợp tự vận hành có cơ sở hợp lý

### 3.1. Có ràng buộc kiểm soát hạ tầng và dữ liệu cụ thể

Một tổ chức có thể cần triển khai trong mạng nội bộ, giới hạn kết nối ra ngoài hoặc kiểm soát vị trí lưu trữ dữ liệu danh tính. Khi đó, tự vận hành có thể đáp ứng kiến trúc được yêu cầu.

Cần chuyển yêu cầu tổng quát thành ràng buộc kiểm chứng được:

- Thành phần nào được phép kết nối Internet?
- Dữ liệu danh tính, bản sao lưu, nhật ký và khóa được lưu ở đâu?
- Ai được truy cập dữ liệu và theo quy trình nào?
- Có cần hoạt động khi mất kết nối với một dịch vụ bên ngoài không?

Tự đặt máy chủ trong một mạng riêng chưa đủ để chứng minh đáp ứng các ràng buộc đó. Ví dụ, luồng đăng nhập có thể vẫn phụ thuộc nhà cung cấp danh tính bên ngoài hoặc dịch vụ email ở nơi khác. Kết luận phải dựa trên toàn bộ đường đi của dữ liệu và xác thực.

### 3.2. Có nhiều hệ thống cùng dùng nền tảng danh tính chung

Một tổ chức có nhiều ứng dụng có thể muốn quản trị nhất quán realm, client, role, group, chính sách xác thực và phiên. Nếu đã có đội nền tảng chịu trách nhiệm rõ ràng, Keycloak tự vận hành có thể trở thành một dịch vụ nội bộ dùng chung.

Lợi ích tăng khi có cách tích hợp được chuẩn hóa: mẫu đăng ký client, quy tắc đặt scope, hướng dẫn kiểm tra token, môi trường thử và quy trình tiếp nhận ứng dụng mới. Nếu mỗi nhóm tích hợp khác nhau mà không có chủ sở hữu, việc tập trung máy chủ vẫn chưa tạo ra vận hành thống nhất.

### 3.3. Cần kiểm soát lịch thay đổi và khả năng tích hợp

Một số hệ thống cần điều phối thời điểm thay đổi với nhiều ứng dụng hoặc đối tác. Tự vận hành cho phép tổ chức kiểm soát quá trình thử nghiệm và triển khai trong phạm vi mà mình quản lý.

Đổi lại, khả năng chủ động cũng đi kèm nghĩa vụ chủ động cập nhật. Việc trì hoãn vô thời hạn một phiên bản vì sợ ảnh hưởng ứng dụng sẽ tạo nợ vận hành. Mọi tùy biến hoặc thành phần mở rộng cần có chủ sở hữu, kiểm tra tương thích và kế hoạch duy trì.

### 3.4. Đã có năng lực vận hành dịch vụ quan trọng

Đội ngũ có kinh nghiệm với cơ sở dữ liệu, secret, giám sát, xử lý sự cố và tự động hóa có thể tận dụng các nền tảng đang có. Tuy vậy, kinh nghiệm vận hành web thông thường không thay thế kiến thức về vòng đời phiên, khóa ký, giao thức và liên kết danh tính.

Một dấu hiệu tích cực là có thể trả lời rõ: người nào nhận cảnh báo lúc ngoài giờ, người thay thế là ai và họ đã thực hành khôi phục môi trường nào. Việc chỉ có một kỹ sư biết toàn bộ cấu hình là một điểm yếu về khả năng duy trì.

## 4. Những trường hợp chưa nên tự vận hành

### 4.1. Không có chủ sở hữu và năng lực phản ứng sự cố

Một sản phẩm cần hoạt động liên tục nhưng chỉ có một nhóm phát triển nhỏ, không có người trực hoặc quy trình phục hồi, thường chưa có nền tảng phù hợp để tự vận hành IAM quan trọng.

Ví dụ: ứng dụng bán hàng không thể đăng nhập trong ngày cao điểm, nhưng người duy nhất hiểu hệ thống danh tính đang nghỉ phép. Vấn đề cần giải quyết là khả năng hỗ trợ và phục hồi, không phải thêm một container giống hệt.

Trong hoàn cảnh này có thể đánh giá dịch vụ được vận hành bởi bên khác hoặc sử dụng nền tảng danh tính sẵn có của tổ chức. Vẫn cần kiểm tra trách nhiệm thực tế, khả năng tích hợp và giới hạn của phương án đó.

### 4.2. Lý do chính chỉ là “phần mềm miễn phí”

Chi phí giấy phép và chi phí sở hữu là hai đại lượng khác nhau. Một phép tính có thể dùng cho cả tự vận hành lẫn thuê dịch vụ là:

```text
Chi phí sở hữu theo kỳ
= hạ tầng + công sức vận hành + cập nhật và thử nghiệm
+ sao lưu và phục hồi + hỗ trợ người dùng
+ chi phí chuyển đổi + tổn thất kỳ vọng do sự cố
```

Không cần gán một con số chính xác giả tạo cho tổn thất sự cố. Có thể mô tả bằng khoảng và kịch bản: đăng nhập dừng một giờ trong giờ thấp điểm ảnh hưởng khác với một giờ ngay trước hạn nộp hồ sơ của khách hàng.

Số tài khoản lớn cũng không tự động chứng minh tự vận hành rẻ hơn. Cần xét số lượt đăng nhập, mức hoạt động đồng thời, yêu cầu sẵn sàng, nguồn lực có sẵn và điều kiện hợp đồng của phương án thay thế.

### 4.3. Nhu cầu đơn giản và nguồn danh tính sẵn có đã đáp ứng

Nếu một ứng dụng nội bộ có thể dùng trực tiếp hệ thống danh tính mà tổ chức đã vận hành tốt, thêm Keycloak ở giữa cần có mục đích rõ ràng. Một tầng broker có thể hữu ích khi cần hợp nhất nhiều nguồn hoặc ổn định giao thức cho nhiều ứng dụng, nhưng cũng tạo thêm cấu hình và thành phần có thể lỗi.

Câu hỏi nên là: “Keycloak giải quyết yêu cầu nào đang chưa được đáp ứng?” Nếu chỉ có mong muốn triển khai một công cụ mới, chưa đủ căn cứ để thêm thành phần vào đường đăng nhập.

### 4.4. Cần cam kết cao nhưng chưa đầu tư kiến trúc tương ứng

Yêu cầu chịu được mất một vùng hạ tầng, phục hồi nhanh hoặc không mất thay đổi quan trọng phải đi cùng thiết kế dữ liệu, kết nối, cân bằng tải và vận hành. Không nên cam kết từ số lượng node đơn thuần.

Theo [hướng dẫn HA của Keycloak](https://www.keycloak.org/high-availability/introduction), có các mô hình single-cluster và multi-cluster với điều kiện triển khai riêng. Mô hình phức tạp hơn cần được đánh giá theo nhu cầu sẵn sàng và khả năng vận hành, thay vì coi đó là lựa chọn mặc định.

### 4.5. Cần tùy biến sâu nhưng không có người duy trì

Một yêu cầu đặc thù có thể dẫn tới thêm bộ mở rộng, sửa giao diện đăng nhập hoặc thay đổi quy trình. Càng phụ thuộc tùy biến, tổ chức càng cần theo dõi thay đổi của nền tảng và kiểm tra lại khi nâng cấp.

Nếu kế hoạch dự án chỉ đủ để “làm cho chạy” mà không có ngân sách duy trì, lựa chọn tự vận hành kèm nhiều tùy biến dễ tạo ra một hệ thống khó nâng cấp. Cần thử trước khả năng đáp ứng bằng cấu hình và giao thức chuẩn, rồi mới đánh giá phần mở rộng thật sự cần thiết.

## 5. So sánh các mô hình trách nhiệm

| Tiêu chí | Tự vận hành Keycloak | Dịch vụ Keycloak được vận hành giúp | Dịch vụ IAM khác hoặc IdP sẵn có |
|---|---|---|---|
| Trách nhiệm hạ tầng | Chủ yếu do tổ chức đảm nhiệm | Theo hợp đồng, cần xác minh phạm vi | Theo mô hình dịch vụ đang có |
| Cập nhật nền tảng | Tổ chức lập kế hoạch và thực hiện | Có thể do nhà cung cấp thực hiện | Theo chính sách nhà cung cấp hoặc đội nội bộ |
| Tùy biến | Có quyền kiểm soát nhưng phải tự duy trì | Phụ thuộc phạm vi được hỗ trợ | Phụ thuộc khả năng và giao diện tích hợp |
| Khả năng tích hợp | Cần kiểm chứng trên phiên bản đã chọn | Cần kiểm chứng cả giới hạn dịch vụ | Cần kiểm chứng giao thức, claim và vòng đời tài khoản |
| Chi phí | Hạ tầng, nhân lực và vận hành | Phí dịch vụ cộng phần tổ chức còn sở hữu | Phí hoặc chi phí nội bộ theo phương án |
| Kế hoạch rời nền tảng | Tổ chức thiết kế và diễn tập | Cần điều khoản xuất dữ liệu và bàn giao | Cần đánh giá dữ liệu, mật khẩu, MFA và phụ thuộc ứng dụng |

Bảng là khung phân tích trách nhiệm, không khẳng định mọi nhà cung cấp có cùng tính năng. Một hợp đồng “managed” có thể chỉ bao gồm vận hành máy chủ, trong khi việc thay đổi realm hoặc khôi phục cấu hình sai vẫn thuộc khách hàng.

Khả năng xuất cấu hình cũng chưa tương đương khả năng chuyển toàn bộ danh tính sang sản phẩm khác. Cần kiểm chứng tính di chuyển của mật khẩu, thông tin liên kết tài khoản, yếu tố xác thực và ngữ nghĩa quyền. Việc ứng dụng dùng OIDC hay SAML giúp chuẩn hóa tích hợp nhưng không tự loại bỏ mọi chi phí chuyển đổi.

## 6. Quy trình quyết định có thể kiểm chứng

```mermaid
flowchart TD
    A[Xác định yêu cầu IAM và nguồn danh tính] --> B[Kiểm tra nền tảng sẵn có đáp ứng đến đâu]
    B --> C[Xác định ràng buộc hạ tầng và dữ liệu]
    C --> D[So sánh mô hình trách nhiệm và chi phí]
    D --> E[Thử nghiệm tích hợp và phục hồi]
    E --> F{Có chủ sở hữu và đáp ứng yêu cầu?}
    F -->|Có| G[Phê duyệt triển khai với bằng chứng]
    F -->|Chưa| H[Điều chỉnh phạm vi hoặc mô hình vận hành]
    H --> D
```

Một thử nghiệm hữu ích cần đi xa hơn việc mở được màn hình đăng nhập:

1. Tích hợp ít nhất một ứng dụng và một API đại diện.
2. Xác minh đăng nhập, đăng xuất, thay đổi quyền và khóa tài khoản theo yêu cầu.
3. Thử nguồn danh tính hoặc yếu tố xác thực quan trọng đối với hệ thống.
4. Đo hành vi khi một thành phần lỗi và khi tài nguyên bị giới hạn.
5. Phục hồi dữ liệu, cấu hình và các secret cần thiết trong môi trường riêng.
6. Thực hành thay đổi phiên bản theo hướng dẫn tương ứng với phiên bản đã chọn.
7. Ghi lại phần việc còn thủ công và người chịu trách nhiệm cho từng phần.

Không dùng thử nghiệm để đưa ra một cam kết vượt quá điều đã kiểm chứng. Nếu mới thử lỗi một tiến trình, chưa thể kết luận đã chịu được sự cố toàn vùng hoặc lỗi dữ liệu.

## 7. Ba tình huống lựa chọn

### Tình huống A: Nền tảng nội bộ có đội vận hành chuyên trách

Tổ chức có nhiều ứng dụng, nguồn người dùng tập trung, hạ tầng riêng và quy trình trực sự cố đã hoạt động. Một nhóm nền tảng nhận trách nhiệm dịch vụ danh tính, có môi trường thử và đã diễn tập phục hồi.

**Kết luận có điều kiện:** tự vận hành Keycloak là phương án có cơ sở để đánh giá sâu. Bước tiếp theo là kiểm chứng tích hợp, tải, phục hồi và quy trình thay đổi theo yêu cầu thực tế.

### Tình huống B: Sản phẩm mới với nhóm rất nhỏ

Nhóm cần ra mắt nhanh, không có người nhận sự cố ngoài giờ và chưa từng khôi phục cơ sở dữ liệu. Đăng nhập là điều kiện để khách hàng sử dụng sản phẩm.

**Kết luận có điều kiện:** chưa nên đặt dịch vụ danh tính quan trọng vào mô hình tự vận hành hiện tại. Có thể đánh giá nền tảng được vận hành giúp hoặc thu hẹp giai đoạn đầu, đồng thời xác định phần trách nhiệm nhóm vẫn phải đảm nhận.

### Tình huống C: Hệ thống bị giới hạn kết nối bên ngoài

Các ứng dụng phải chạy trong một mạng riêng và cần duy trì đăng nhập khi không thể kết nối ra ngoài. Tổ chức có thể bố trí nhân lực và hạ tầng, nhưng chưa xác minh toàn bộ phụ thuộc của luồng xác thực.

**Kết luận có điều kiện:** tự vận hành có thể phù hợp, song phải kiểm tra cả email, thư mục người dùng, nhà cung cấp danh tính, thời gian hệ thống và các quy trình hỗ trợ. Điều kiện mạng của một thành phần không đại diện cho toàn bộ luồng.

## 8. Hồ sơ quyết định nên giữ lại

Một quyết định có ích cho lần đánh giá sau cần ghi được:

- Những yêu cầu IAM cụ thể và phương án đã xem xét.
- Lý do chọn mô hình vận hành dựa trên ràng buộc thực tế.
- Chủ sở hữu, người thay thế và trách nhiệm còn thuộc ứng dụng.
- Mục tiêu sẵn sàng, thời gian phục hồi và mức mất dữ liệu chấp nhận được.
- Kết quả thử nghiệm, giới hạn chưa kiểm chứng và kế hoạch hoàn thiện.
- Chi phí dự kiến theo kỳ và thời điểm đánh giá lại.
- Kế hoạch chuyển đổi nếu giả định ban đầu không còn đúng.

Quyết định có thể thay đổi khi số ứng dụng, yêu cầu dữ liệu hoặc năng lực đội ngũ thay đổi. Dấu hiệu lựa chọn tốt là có sự tương xứng giữa yêu cầu, quyền kiểm soát mong muốn và khả năng thực hiện trách nhiệm vận hành.