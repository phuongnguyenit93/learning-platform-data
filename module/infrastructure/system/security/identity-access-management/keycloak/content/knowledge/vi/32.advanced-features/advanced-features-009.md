# Đánh giá trạng thái hỗ trợ trước khi bật tính năng tùy chọn

## 1. Mục tiêu và tình huống sử dụng

Trong một hệ thống IAM, bật một tính năng tùy chọn của Keycloak có thể thay đổi luồng đăng nhập, cấu trúc token, hành vi quản trị phiên hoặc cách các nút chia sẻ trạng thái. Vì thế, câu hỏi cần trả lời trước khi thay đổi cấu hình không chỉ là “server có khởi động được không?”, mà còn là “tính năng này có phù hợp với mức cam kết mà hệ thống cần không?”.

Giả sử nhóm vận hành nhìn thấy một tính năng giúp giảm thao tác nhập mật khẩu. Tính năng xuất hiện trong tài liệu của một bản phát hành mới và có thể được bật bằng cấu hình. Tuy nhiên, môi trường sản xuất đang chạy phiên bản cũ hơn; nhà cung cấp hỗ trợ một danh sách khác; còn thư viện phía ứng dụng chưa đáp ứng đầy đủ giao thức. Bật được tính năng trên một máy thử nghiệm chưa giải quyết các khoảng trống này.

Bài học giúp người học:

- Phân biệt trạng thái vòng đời, trạng thái cấu hình và phạm vi hỗ trợ vận hành.
- Thu thập bằng chứng theo đúng phiên bản Keycloak và bản phân phối đang dùng.
- Đánh giá phụ thuộc, tương thích, bề mặt tấn công và ảnh hưởng dữ liệu.
- Xây dựng quyết định bật, thử nghiệm có giới hạn hoặc hoãn tính năng.
- Chuẩn bị kiểm thử, triển khai, theo dõi và phương án quay lại trạng thái an toàn.

Các nguyên tắc áp dụng cho quản lý danh tính tập trung, OIDC/SAML, MFA, liên kết nhà cung cấp danh tính, quản trị phiên và triển khai đa tenant. Nội dung không phụ thuộc ngôn ngữ lập trình hoặc framework ứng dụng.

## 2. Ba câu hỏi khác nhau về một tính năng

Không dùng từ “được hỗ trợ” như một kết luận duy nhất cho mọi khía cạnh. Cần tách ba câu hỏi:

| Câu hỏi | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| Tính năng có tồn tại trong bản đang chạy không? | Bản dựng chứa năng lực và nhận diện cấu hình liên quan | Phiên bản, bản phân phối, danh sách feature và trợ giúp của bản đó |
| Tính năng đang được bật và thực sự hoạt động không? | Cấu hình có hiệu lực và hành vi đáp ứng yêu cầu | Cấu hình hiệu lực, thông tin khởi động phù hợp, kiểm thử hành vi |
| Tính năng được hỗ trợ trong phạm vi nào? | Mức ổn định, điều kiện vận hành và cam kết xử lý sự cố | Tài liệu vòng đời, giới hạn hỗ trợ, release notes, chính sách nhà cung cấp |

Ví dụ, một feature có thể có sẵn trong mã nguồn nhưng bị tắt theo mặc định. Nó cũng có thể hoạt động trong một bản dựng cộng đồng nhưng nằm ngoài cam kết hỗ trợ của bản phân phối thương mại đang được sử dụng.

Ngược lại, một năng lực ổn định có thể cần điều kiện bổ sung về cơ sở dữ liệu, giao thức, trình duyệt, proxy hoặc cách triển khai. Nhãn “ổn định” không bảo đảm mọi cấu hình kết hợp đều hợp lệ.

## 3. Hiểu đúng các trạng thái vòng đời

Tên gọi và định nghĩa cụ thể phải được đọc từ tài liệu của bản phát hành và nhà phân phối. Bảng dưới đây là cách diễn giải để đánh giá, không phải danh mục trạng thái bất biến của mọi bản Keycloak.

| Trạng thái thường gặp | Cách hiểu khi đánh giá | Điều không được suy ra |
|---|---|---|
| Supported hoặc ổn định | Năng lực được xem là phù hợp để sử dụng theo phạm vi và điều kiện công bố | Tất cả kịch bản, mọi extension hoặc mọi nhà cung cấp đều hỗ trợ |
| Preview | Năng lực cho phép đánh giá sớm; giao diện, hành vi hoặc điều kiện hỗ trợ có thể còn thay đổi | Chắc chắn an toàn cho sản xuất chỉ vì đã có tài liệu |
| Experimental | Năng lực đang được khám phá hoặc phát triển, mức bảo đảm có thể thấp hơn | Có đường nâng cấp và tương thích lâu dài được cam kết |
| Deprecated | Năng lực bị khuyến nghị ngừng dùng hoặc thay thế theo lộ trình | Đã bị xóa ngay, hoặc còn được duy trì vô thời hạn |
| Removed | Năng lực đã bị loại khỏi bản phát hành liên quan | Có thể khôi phục bằng một cờ cấu hình cũ |
| Không có trong bản dựng | Bản phân phối hoặc phiên bản này không chứa năng lực cần dùng | Bật một biến môi trường bất kỳ sẽ bổ sung được nó |

Một tính năng có thể chuyển trạng thái giữa các phiên bản. Một phiên bản của feature có thể còn là preview, trong khi một phiên bản khác đã có mức ổn định khác. Không sao chép nhãn trạng thái từ bài viết cũ rồi áp dụng cho mọi môi trường.

### 3.1. Trạng thái vòng đời không phải trạng thái bật/tắt

Các kết luận sau hoàn toàn có thể đồng thời đúng:

- Feature được hỗ trợ nhưng đang bị tắt.
- Feature preview đã được bật trong môi trường thử nghiệm.
- Feature bị deprecated nhưng vẫn đang hoạt động trong sản xuất.
- Feature được bật nhưng chưa có realm hoặc client nào sử dụng.

Vì vậy, hồ sơ đánh giá phải ghi riêng vòng đời, cấu hình và mức sử dụng thực tế.

### 3.2. Chuẩn giao thức và mức hoàn thiện triển khai

Một chuẩn giao thức được công bố không tự chứng minh rằng mọi tính năng triển khai chuẩn đó trong Keycloak đều có cùng mức hỗ trợ. Cần kiểm tra hồ sơ giao thức, tùy chọn bắt buộc, giới hạn và tính tương tác với phía còn lại.

Tương tự, một nhà cung cấp danh tính quảng bá hỗ trợ một chuẩn không có nghĩa là mọi luồng, thuật toán hoặc kiểu client đều tương thích với môi trường của mình.

## 4. Chốt danh tính môi trường trước khi tra cứu

Đánh giá theo tên “Keycloak” là chưa đủ. Trước tiên, cần xác định chính xác đối tượng đang được đánh giá:

- Phiên bản đầy đủ, bao gồm bản vá.
- Bản phân phối cộng đồng, bản của nhà cung cấp hoặc bản dựng nội bộ.
- Image digest hoặc mã định danh artifact thực sự sẽ triển khai.
- Kiểu triển khai: một nút, nhiều nút, container, máy ảo hoặc môi trường do nhà cung cấp quản lý.
- Cơ sở dữ liệu, phiên bản liên quan và mô hình HA.
- Reverse proxy, ingress, đường dẫn công khai và cơ chế kết thúc TLS.
- Các extension, theme hoặc thành phần tích hợp có ảnh hưởng.
- Gói hỗ trợ hoặc phạm vi cam kết của nhà cung cấp nếu có.

Các thao tác chỉ đọc có thể giúp xác nhận phiên bản và tùy chọn được công bố bởi binary đang sử dụng. Ví dụ với bộ lệnh dạng Unix:

```bash
bin/kc.sh --version
bin/kc.sh build --help
bin/kc.sh start --help
```

Trên nền tảng khác, sử dụng trình khởi chạy và cú pháp tương ứng của bản phân phối. Lệnh trợ giúp và khả năng hiển thị thông tin thay đổi theo phiên bản; không coi đầu ra của một máy khác là bằng chứng cho artifact chuẩn bị đưa lên sản xuất.

Không xuất toàn bộ cấu hình hoặc biến môi trường vào ticket công khai. Đầu ra có thể chứa URL nội bộ, credential hoặc dữ liệu nhạy cảm, tùy cách triển khai và công cụ được sử dụng.

## 5. Xây dựng chuỗi bằng chứng

Một quyết định tốt cần được người khác kiểm tra lại. Thứ tự đọc nên bắt đầu từ đúng phiên bản, sau đó mới mở rộng sang nguồn khác khi cần làm rõ.

1. **Danh mục feature của bản phát hành:** Tên chính xác, phiên bản feature nếu có, trạng thái, mặc định và phụ thuộc.
2. **Hướng dẫn cấu hình và vận hành:** Cách bật/tắt, thời điểm áp dụng, giới hạn triển khai và yêu cầu bổ sung.
3. **Release notes:** Thay đổi hành vi, vấn đề đã biết, sửa lỗi và các cảnh báo liên quan.
4. **Hướng dẫn nâng cấp hoặc migration:** Dữ liệu thay đổi, khả năng quay lại, thành phần cần nâng cấp cùng.
5. **Phạm vi hỗ trợ của bản phân phối:** Các tổ hợp được hỗ trợ và các ngoại lệ trong gói dịch vụ.
6. **Tài liệu của bên tích hợp:** Client, ví, nhà cung cấp danh tính, proxy hoặc dịch vụ liên quan.
7. **Kết quả kiểm thử trên môi trường đại diện:** Bằng chứng hành vi của cấu hình cụ thể dự kiến dùng.

Issue tracker và thảo luận cộng đồng có ích để phát hiện vấn đề, nhưng một bình luận không thay thế tuyên bố hỗ trợ chính thức. Ngược lại, không bỏ qua một lỗi đã được xác nhận chỉ vì trang tổng quan vẫn ghi nhãn ổn định.

### 5.1. Đọc đúng thời điểm và phiên bản

Tài liệu “latest” có thể mô tả bản khác với môi trường sản xuất. Khi có thể, chọn tài liệu theo phiên bản và ghi ngày truy cập hoặc phiên bản tài liệu.

Nếu không tìm được tài liệu tương ứng, ghi rõ khoảng trống và tìm nguồn phù hợp từ nhà phân phối. Không tự điền trạng thái bằng suy đoán từ tên feature hoặc từ một ảnh chụp màn hình.

### 5.2. Ghi kết luận có phạm vi

Một câu như “feature này được hỗ trợ” quá rộng. Kết luận hữu ích hơn là:

> Chấp nhận sử dụng feature X phiên bản Y trong artifact Z, cho các client thuộc nhóm thử nghiệm A, theo cấu hình C và các giới hạn đã liệt kê. Chưa chấp nhận cho các tenant còn lại.

Phạm vi rõ ràng giúp tránh biến một thử nghiệm thành quy tắc dùng chung toàn hệ thống.

## 6. Feature có phiên bản và rủi ro của mặc định

Một số phiên bản Keycloak hỗ trợ cơ chế feature có phiên bản. Khi cơ chế này áp dụng, tên feature và phiên bản feature cần được xem là hai phần của cấu hình.

Các điểm cần kiểm tra:

- Feature đang có những phiên bản nào trong bản server hiện tại?
- Cấu hình chỉ ghi tên feature sẽ chọn phiên bản nào?
- Có thể chọn rõ phiên bản hay không, và cú pháp chính xác là gì?
- Bản server mới có thay đổi lựa chọn mặc định hoặc loại bỏ phiên bản cũ không?
- Dữ liệu hoặc client có tương thích giữa các phiên bản feature không?

Không giả định “không ghi phiên bản” luôn có nghĩa là cùng một hành vi sau nâng cấp. Quy tắc lựa chọn phiên bản phụ thuộc cơ chế được bản phát hành đó công bố.

Nếu chọn phiên bản cụ thể được hỗ trợ, việc này giúp thể hiện chủ đích cấu hình. Tuy nhiên, nó không bảo đảm feature đó được duy trì mãi mãi; vẫn phải theo dõi lộ trình loại bỏ và hướng dẫn nâng cấp.

### 6.1. Tránh bật cả nhóm chỉ để dùng một năng lực

Một cấu hình bật rộng một nhóm tính năng đang phát triển có thể kích hoạt nhiều năng lực hơn dự kiến. Khi nâng cấp, thành viên của nhóm cũng có thể thay đổi.

Ưu tiên xác định đúng năng lực cần dùng, đúng phiên bản nếu áp dụng và toàn bộ phụ thuộc cần thiết. Sau đó so sánh tập feature thực tế trước và sau thay đổi.

Nếu tài liệu yêu cầu bật phụ thuộc, ghi rõ từng phụ thuộc và ảnh hưởng của chúng. Không xem phụ thuộc là chi tiết triển khai có thể bỏ qua trong đánh giá bảo mật.

## 7. Hiểu thời điểm áp dụng cấu hình

Một số cấu hình feature thuộc giai đoạn dựng server. Với cách triển khai sử dụng bản dựng đã tối ưu, thay đổi biến môi trường tại lúc khởi động có thể không tạo ra trạng thái mong đợi nếu artifact chưa được dựng tương ứng.

Cần phân biệt:

| Loại thay đổi | Câu hỏi phải trả lời |
|---|---|
| Cấu hình ở giai đoạn build | Có phải tạo artifact mới không? Giá trị đã được ghi vào bản dựng nào? |
| Cấu hình lúc chạy | Có cần khởi động lại không? Mỗi nút nhận cùng giá trị bằng cách nào? |
| Cấu hình realm/client | Thay đổi được lưu ở đâu? Ai có quyền sửa? Ảnh hưởng đến những ứng dụng nào? |
| Thay đổi extension hoặc provider | Có cần đóng gói và kiểm chứng artifact mới không? Tương thích với bản server nào? |

Các tên cấu hình như `features` và `features-disabled` xuất hiện trong cơ chế quản lý feature của Keycloak. Khi áp dụng, phải lấy tên feature, giá trị và cú pháp từ bản đang sử dụng. Không dùng tên minh họa trong tài liệu nội bộ làm giá trị cho production.

Đường đi triển khai nên rõ ràng:

```text
Nguồn cấu hình được kiểm soát
        ↓
Dựng artifact với tập feature đã phê duyệt
        ↓
Kiểm thử chính artifact đó
        ↓
Triển khai bằng mã định danh bất biến
        ↓
Xác nhận trạng thái và hành vi sau triển khai
```

Đừng chỉ xác nhận file cấu hình chứa dòng mong muốn. Cần xác nhận bản dựng, quá trình khởi động và hành vi đều khớp với thay đổi được phê duyệt.

Trong cụm nhiều nút, không để một số nút có feature và một số nút không có nếu tổ hợp đó chưa được công bố là hợp lệ. Sự không đồng nhất có thể chỉ bộc lộ khi đăng nhập chuyển nút hoặc khi xử lý một loại yêu cầu hiếm.

## 8. Đánh giá tác động theo đường đi danh tính

Một feature tùy chọn có thể tác động đến nhiều bước hơn vị trí xuất hiện trong giao diện quản trị.

```mermaid
flowchart LR
    U[Người dùng hoặc service] --> I[Đăng nhập và xác thực]
    I --> F[Liên kết danh tính và ánh xạ]
    F --> P[Quyết định quyền]
    P --> T[Token hoặc assertion]
    T --> A[Ứng dụng và API]
    I --> S[Phiên và đăng xuất]
    S --> A
    C[Cấu hình feature] --> I
    C --> F
    C --> P
    C --> T
    C --> S
```

### 8.1. Đăng nhập và xác thực

Tính năng có thay đổi phương thức xác thực, yêu cầu MFA, mức bảo đảm hoặc cách phục hồi tài khoản không? Cần kiểm tra cả trường hợp thành công, thất bại và người dùng chưa đủ điều kiện.

Một phương thức mới không nên tạo đường vòng bỏ qua kiểm soát đang bắt buộc. Các luồng đăng nhập khác nhau phải được xem xét trong cùng chính sách: đăng nhập trực tiếp, liên kết nhà cung cấp danh tính, reset tài khoản và các trường hợp step-up nếu có.

### 8.2. Token, assertion và client

Tính năng có thay đổi claim, thuật toán, audience, thời hạn hoặc cách client nhận thông tin không? Một thay đổi nhỏ ở server có thể làm client từ chối token hoặc chấp nhận thông tin theo cách quá rộng.

Kiểm tra cả các ứng dụng dùng OIDC và SAML nếu chúng nằm trong phạm vi bị ảnh hưởng. Không suy ra rằng kiểm thử một client đại diện cho tất cả kiểu client.

### 8.3. Phiên và đăng xuất

Đánh giá các mốc: tạo phiên, làm mới, hết hạn, thu hồi và đăng xuất. Nếu feature thay đổi nơi lưu phiên hoặc cách đồng bộ phiên, cần thử tình huống nhiều nút, nút bị lỗi và phiên tồn tại từ trước khi thay đổi.

### 8.4. Phân quyền và đa tenant

Feature có thêm vai trò quản trị, endpoint hoặc quyền truy cập cấu hình không? Một năng lực dành cho một nhóm người dùng có vô tình áp dụng cho mọi realm hoặc tenant không?

Trong hệ thống dùng chung một server, ranh giới bật feature ở cấp server có thể rộng hơn ranh giới áp dụng nghiệp vụ ở cấp realm/client. Chỉ bật cấu hình cho một realm không có nghĩa là mọi ảnh hưởng toàn cục đều được giới hạn tại realm đó.

### 8.5. Quản trị dữ liệu

Kiểm tra feature có thêm bảng, thay đổi schema, lưu credential hoặc phát sinh dữ liệu cá nhân mới không. Cần xác định thời gian lưu, sao lưu, xóa dữ liệu và khả năng khôi phục.

Tắt cờ cấu hình thường không đồng nghĩa tự động xóa dữ liệu đã tạo. Dữ liệu mới cũng có thể khiến bản server cũ không đọc được cơ sở dữ liệu sau nâng cấp.

## 9. Tương thích cần được kiểm tra theo tổ hợp

Không đánh giá feature riêng lẻ khi hệ thống thực tế phụ thuộc nhiều thành phần.

| Thành phần | Ví dụ câu hỏi tương thích |
|---|---|
| Client OIDC/SAML | Có xử lý đúng phản hồi, claim và lỗi mới không? |
| Nhà cung cấp danh tính | Có hỗ trợ đúng luồng và hồ sơ giao thức được dùng không? |
| Trình duyệt hoặc thiết bị | Tính năng có yêu cầu API, chính sách cookie hoặc năng lực thiết bị đặc biệt không? |
| Proxy và ingress | Header, URL công khai, redirect và kết nối được xử lý đúng không? |
| Cơ sở dữ liệu | Schema, migration, transaction và giới hạn hỗ trợ có phù hợp không? |
| Cụm Keycloak | Có hỗ trợ cách nâng cấp, đồng bộ hoặc trộn phiên bản dự kiến không? |
| Extension và theme | Có dùng giao diện bị thay đổi hoặc giả định hành vi cũ không? |
| Hệ thống giám sát | Có nhận được tín hiệu mới và phân loại lỗi đúng không? |

Có thể biểu diễn ma trận kiểm thử theo các tổ hợp thật sự cần dùng, thay vì thử mọi khả năng lý thuyết. Ưu tiên tổ hợp có nhiều người dùng, tổ hợp liên quan quyền cao và tổ hợp có yêu cầu bảo đảm đặc biệt.

Không sử dụng một kết quả thử nghiệm đơn nút để kết luận tính năng phù hợp với cụm sẵn sàng cao. Lỗi đồng bộ, phiên hoặc cache thường cần tình huống chuyển nút và khôi phục mới bộc lộ.

## 10. Kế hoạch kiểm thử trước khi bật

Mục tiêu kiểm thử là xác nhận yêu cầu nghiệp vụ và các ràng buộc bảo mật, không chỉ kiểm tra một cờ đã xuất hiện.

### 10.1. Luồng mong đợi

- Người dùng hoặc client đủ điều kiện sử dụng tính năng thành công.
- Những đối tượng ngoài phạm vi tiếp tục theo chính sách được thiết kế.
- Token, assertion, phiên và dữ liệu đầu ra có đúng nội dung cần thiết.
- Cơ chế phục hồi hoặc phương thức thay thế đáp ứng yêu cầu nghiệp vụ.

### 10.2. Luồng bị từ chối

- Yêu cầu thiếu điều kiện bắt buộc bị từ chối.
- Thông tin sai, hết hạn, bị thu hồi hoặc không thuộc tenant phù hợp không được chấp nhận.
- Người dùng không có quyền không sửa được cấu hình hoặc dữ liệu liên quan.
- Các luồng thay thế không cho phép bỏ qua mức xác thực được yêu cầu.

### 10.3. Gián đoạn và tải

- Dịch vụ phụ thuộc chậm, lỗi hoặc mất kết nối.
- Một nút bị dừng trong lúc thực hiện giao dịch.
- Yêu cầu được gửi lại, phiên hết hạn hoặc người dùng quay lại màn hình cũ.
- Lưu lượng tăng và dữ liệu tích lũy gần với vận hành thực tế.

### 10.4. Nâng cấp và quay lại

- Artifact mới được triển khai từ đúng nguồn cấu hình đã kiểm thử.
- Phiên và dữ liệu cũ được xử lý theo chính sách mong đợi.
- Bản sao lưu có thể khôi phục theo quy trình đã định.
- Kịch bản dừng sử dụng tính năng không làm người dùng mất mọi đường đăng nhập hợp lệ.

Một kiểm thử thất bại cần làm thay đổi quyết định hoặc cấu hình. Không hạ tiêu chí chỉ để khớp với kết quả hiện tại mà không đánh giá lại yêu cầu.

## 11. Tắt tính năng và rollback là hai việc khác nhau

Nhiều nhóm coi “đổi cờ về false” là phương án rollback đầy đủ. Điều này chỉ đúng khi đã xác nhận thay đổi không để lại trạng thái hoặc dữ liệu cần xử lý thêm.

Cần đặt câu hỏi:

1. Khi tắt feature, dữ liệu mới được giữ, bị bỏ qua hay cần chuyển đổi?
2. Người dùng đã đăng ký phương thức mới còn đăng nhập được bằng cách nào?
3. Token và phiên đã cấp có còn tồn tại sau khi tắt không?
4. Schema có thay đổi không? Bản cũ có hỗ trợ cơ sở dữ liệu sau thay đổi không?
5. Cấu hình realm hoặc client mới có làm bản cũ không hoạt động đúng không?
6. Các thành phần ngoài Keycloak có cần quay lại đồng thời không?

Không chạy bản server cũ trên cơ sở dữ liệu đã được nâng cấp chỉ vì image cũ còn sẵn. Khả năng quay lui phải dựa trên hướng dẫn migration và phương án phục hồi đã được xác nhận.

Một kế hoạch quay lại có thể bao gồm dừng lưu lượng mới, giữ tính nhất quán dữ liệu, phục hồi snapshot phù hợp, triển khai artifact tương ứng và kiểm tra lại đường đăng nhập. Mất dữ liệu phát sinh trong khoảng thời gian phục hồi phải được đánh giá trước khi triển khai.

## 12. Quyết định bật, thử nghiệm hay hoãn

Có thể sử dụng bảng sau để tổ chức quyết định:

| Điều kiện | Hướng quyết định thường phù hợp |
|---|---|
| Trạng thái và phạm vi hỗ trợ đáp ứng yêu cầu; kiểm thử đạt; có đường phục hồi | Chấp nhận triển khai trong phạm vi đã xác định |
| Feature còn preview nhưng có nhu cầu đánh giá và môi trường được cô lập | Thử nghiệm có giới hạn, có chủ sở hữu và thời hạn đánh giá |
| Thiếu bằng chứng về hỗ trợ hoặc tổ hợp triển khai | Hoãn đưa vào đường đi quan trọng; bổ sung bằng chứng |
| Có lỗi ảnh hưởng tính toàn vẹn xác thực hoặc cấp quyền | Chưa triển khai cho đến khi có biện pháp đáp ứng yêu cầu |
| Feature đã deprecated và có phương án thay thế | Lập kế hoạch chuyển đổi, tránh mở rộng sử dụng không cần thiết |
| Không có đường khôi phục phù hợp với yêu cầu dịch vụ | Điều chỉnh thiết kế triển khai trước khi bật |

Không dùng điểm số trung bình để làm mờ một điều kiện bắt buộc. Ví dụ, lợi ích trải nghiệm không bù được việc chưa xác định ai có thể cấp quyền quản trị hoặc không thể khôi phục dịch vụ trong giới hạn đã cam kết.

Preview không có nghĩa là bị cấm trong mọi trường hợp. Nó đòi hỏi quyết định phù hợp với bối cảnh, mức rủi ro, trách nhiệm và khả năng chấp nhận thay đổi. Tương tự, nhãn supported không miễn trừ kiểm thử và vận hành.

## 13. Hồ sơ đánh giá mẫu

Mẫu dưới đây là tài liệu nội bộ để ghi quyết định, không phải file cấu hình của Keycloak. Các giá trị trong dấu ngoặc phải được thay bằng bằng chứng thực tế.

```yaml
assessment:
  feature_name: "<tên feature chính xác>"
  feature_version: "<phiên bản nếu áp dụng>"
  server_version: "<phiên bản đầy đủ>"
  distribution: "<bản phân phối>"
  artifact_digest: "<mã định danh artifact>"
  lifecycle_status: "<theo tài liệu của bản được chọn>"
  enabled_by_default: "<đã xác nhận hoặc không áp dụng>"
  vendor_support_scope: "<phạm vi và giới hạn>"
  intended_use: "<bài toán cần giải quyết>"
  affected_realms: ["<realm nằm trong phạm vi>"]
  affected_clients: ["<client nằm trong phạm vi>"]
  dependencies: ["<phụ thuộc đã xác nhận>"]
  evidence:
    - "<tài liệu phiên bản và mục liên quan>"
    - "<release notes hoặc hướng dẫn migration>"
    - "<kết quả kiểm thử của artifact>"
  data_effects: "<thay đổi dữ liệu và thời gian lưu>"
  recovery_plan: "<quy trình phục hồi đã kiểm chứng>"
  decision: "<enable / limited-evaluation / defer>"
  owner: "<nhóm chịu trách nhiệm>"
  review_trigger: "<nâng cấp, thay đổi trạng thái hoặc thời điểm cụ thể>"
```

Mục `lifecycle_status` ghi điều nhà cung cấp công bố; mục `decision` ghi quyết định của tổ chức. Không thay nhãn vòng đời bằng ý kiến cá nhân như “có vẻ ổn”.

Sau khi có quyết định, cấu hình thực tế, manifest triển khai và artifact phải tham chiếu được về cùng một hồ sơ. Nếu môi trường được sửa thủ công sau đó, bằng chứng đánh giá ban đầu có thể không còn mô tả đúng hệ thống.

## 14. Triển khai có giới hạn và theo dõi sau khi bật

Đối với tính năng có ảnh hưởng lớn, triển khai theo từng phạm vi giúp phát hiện lỗi trước khi tác động rộng. Phạm vi có thể là môi trường kiểm thử, nhóm người dùng nội bộ hoặc nhóm client được chọn, nếu kiến trúc và tính năng cho phép giới hạn như vậy.

Không giả định mọi feature đều có thể bật cho một phần nút hoặc một phần realm. Với cấu hình cấp server, cần thiết kế sự giới hạn trên tập triển khai phù hợp và xác nhận điều kiện hỗ trợ trước.

Sau khi bật, theo dõi những chỉ số phản ánh mục đích và rủi ro:

- Tỷ lệ đăng nhập thành công và lỗi theo luồng, client hoặc phạm vi cần thiết.
- Thời gian hoàn tất xác thực và số lần người dùng phải thử lại.
- Lỗi làm mới token, đăng xuất và khôi phục tài khoản.
- Thay đổi bất thường trong việc cấp quyền hoặc phát hành token.
- Độ trễ, lỗi dịch vụ phụ thuộc và tài nguyên của cụm.
- Ticket hỗ trợ hoặc phản hồi cho thấy người dùng bị mắc kẹt.

Đặt tiêu chí dừng hoặc quay lại trước khi triển khai. Tiêu chí nên dựa trên yêu cầu dịch vụ và dữ liệu nền của hệ thống, thay vì chọn một con số tùy ý.

Khi mọi chỉ số phù hợp, có thể mở rộng theo phạm vi đã được quyết định. Nếu phát hiện lỗi, ghi rõ cấu hình và artifact liên quan để phân biệt lỗi của feature, lỗi tích hợp và sai cấu hình.

## 15. Đánh giá lại khi nâng cấp

Một quyết định bật feature không có hiệu lực vô hạn. Các sự kiện sau cần kích hoạt đánh giá lại:

- Nâng phiên bản server hoặc đổi bản phân phối.
- Feature chuyển trạng thái vòng đời hoặc đổi phiên bản mặc định.
- Có thông báo bảo mật, lỗi nghiêm trọng hoặc thay đổi giới hạn hỗ trợ.
- Thay cơ sở dữ liệu, proxy, phương thức triển khai hoặc mô hình HA.
- Nâng cấp client, nhà cung cấp danh tính hoặc thành phần tích hợp.
- Mở rộng sang tenant hoặc loại người dùng có yêu cầu khác.
- Thay đổi quy định dữ liệu, mức bảo đảm xác thực hoặc yêu cầu nghiệp vụ.

Trước mỗi lần nâng cấp, so sánh ít nhất ba thứ: feature mong muốn, feature được cấu hình và feature có hiệu lực trong artifact mới. Những mặc định thay đổi phải được xem là một phần của thay đổi triển khai, kể cả khi file cấu hình không có diff.

## 16. Bài tập áp dụng

Một tổ chức vận hành Keycloak cho cổng nhân viên và cổng đối tác trên cụm nhiều nút. Nhóm sản phẩm muốn bật một tính năng đăng nhập mới vì kết quả demo tốt. Bài hướng dẫn demo dùng tài liệu mới nhất, trong khi môi trường sản xuất chậm hơn một nhánh phát hành. Tính năng mới có thể yêu cầu người dùng đăng ký dữ liệu xác thực bổ sung.

Hãy lập một hồ sơ đánh giá với các nội dung:

1. Những thông tin nào cần chốt về bản server và bản phân phối?
2. Cần tìm bằng chứng gì để kết luận trạng thái hỗ trợ trên đúng bản đang chạy?
3. Tính năng được bật ở build, runtime hay realm/client? Điều này ảnh hưởng triển khai thế nào?
4. Nhóm người dùng nào được thử trước, và cách giới hạn đó có được tính năng hỗ trợ không?
5. Người dùng đã đăng ký dữ liệu mới đăng nhập ra sao nếu cần tắt tính năng?
6. Kiểm thử nào chứng minh không bỏ qua MFA và không ảnh hưởng đăng nhập liên kết?
7. Làm sao xác nhận tất cả nút có cấu hình phù hợp?
8. Sự kiện nào sẽ yêu cầu đánh giá lại quyết định?

Kết quả tốt không nhất thiết là bật ngay. Kết quả tốt là một quyết định có đủ bằng chứng, phạm vi áp dụng rõ ràng và khả năng vận hành phù hợp với yêu cầu thực tế.

## 17. Nguyên tắc ghi nhớ

Một tính năng tùy chọn chỉ nên được đưa vào đường đi IAM quan trọng khi đã hiểu đúng trạng thái của nó trên artifact cụ thể, phạm vi hỗ trợ, phụ thuộc, ảnh hưởng bảo mật và vòng đời dữ liệu.

Hãy giữ chuỗi liên kết từ yêu cầu nghiệp vụ đến bằng chứng hỗ trợ, cấu hình, kiểm thử, artifact triển khai và kế hoạch phục hồi. Chuỗi này giúp nhóm vận hành sử dụng các năng lực nâng cao của Keycloak một cách có chủ đích và đánh giá lại được khi hệ thống thay đổi.