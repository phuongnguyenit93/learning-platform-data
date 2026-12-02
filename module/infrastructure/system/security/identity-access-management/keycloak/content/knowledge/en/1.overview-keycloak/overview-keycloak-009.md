# Chọn phiên bản và đọc trạng thái tính năng được hỗ trợ

## 1. Phiên bản là một phần của cấu hình bảo mật

Câu mô tả “hệ thống dùng Keycloak” chưa đủ để tái hiện môi trường hoặc đánh giá một tính năng. Cần biết phiên bản server, bản dựng được triển khai, tính năng được bật và các thành phần tích hợp liên quan.

Một bài hướng dẫn có thể đúng với phiên bản tại thời điểm xuất bản nhưng không còn đúng với môi trường hiện tại. Tên tùy chọn, hành vi mặc định, giao diện quản trị và trạng thái tính năng đều có thể thay đổi. Mục tiêu khi chọn phiên bản là tạo ra một nền tảng đáp ứng yêu cầu, có thể kiểm chứng và có kế hoạch cập nhật.

Bài học sử dụng quy trình đọc tài liệu thay vì ấn định một phiên bản “tốt nhất” vĩnh viễn. Thông tin phát hành cần được kiểm tra lại ở thời điểm quyết định triển khai.

## 2. Phân biệt các loại phiên bản

| Loại | Điều cần ghi nhận | Lỗi hiểu nhầm thường gặp |
|---|---|---|
| Phiên bản Keycloak server | Số phiên bản phát hành và artifact cụ thể | Mọi bản trong cùng một dòng số đều có hành vi giống nhau |
| Phiên bản feature | Tên và phiên bản của tính năng nếu có versioning | `v2` của feature nghĩa là Keycloak server phiên bản 2 |
| Thư viện tích hợp phía ứng dụng | Phiên bản thư viện OIDC/SAML, adapter hoặc client phù hợp | Bắt buộc mọi thư viện có số phiên bản giống server |
| Operator hoặc công cụ triển khai | Phiên bản và điều kiện tương thích tương ứng | Đổi image server là đã hoàn tất nâng cấp toàn bộ hệ thống |
| Thành phần mở rộng hoặc theme | Bản dựng và nền tảng đã kiểm tra | Một theme hoạt động ở bản cũ sẽ tự tương thích với bản mới |

[Trang Downloads của Keycloak](https://www.keycloak.org/downloads) phân biệt server với các thành phần khác, trong đó có thành phần có lịch phát hành riêng. Vì vậy, cần đọc thông tin tương thích của từng thành phần thay vì đồng bộ số phiên bản theo cảm tính.

Ví dụ, một phiếu triển khai có thể ghi:

```text
Server release: phiên bản đã được phê duyệt
Server artifact: image được nhận diện bằng digest đã kiểm tra
Feature configuration: danh sách bật/tắt và phiên bản feature nếu áp dụng
Client integration: tên thư viện, phiên bản và ứng dụng sử dụng
Extensions/themes: bản dựng đã kiểm tra với server đích
Database/platform: phiên bản và cấu hình nằm trong phạm vi đã xác minh
```

Đây là mẫu thông tin quản lý cấu hình; các dòng mô tả phải được thay bằng giá trị thật trước khi triển khai.

## 3. Đọc đúng nguồn tài liệu

Các nguồn chính thức có mục đích khác nhau:

| Nguồn | Dùng để trả lời |
|---|---|
| [Downloads](https://www.keycloak.org/downloads) | Artifact và các kênh tải nào đang được công bố? |
| [Release Notes](https://www.keycloak.org/docs/latest/release_notes/index.html) | Bản phát hành bổ sung hoặc thay đổi khả năng gì? |
| [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) | Chuyển từ nền hiện tại sang nền đích có những thay đổi và việc phải làm nào? |
| [Enabling and disabling features](https://www.keycloak.org/server/features) | Feature có trạng thái gì, mặc định thế nào và cấu hình ra sao? |
| [Server guides](https://www.keycloak.org/guides) | Môi trường triển khai cần những điều kiện cấu hình nào? |

Đường dẫn chứa `latest` có thể trỏ tới nội dung mới khi dự án phát hành phiên bản tiếp theo. Khi kiểm tra một môi trường cụ thể, chọn đúng phiên bản qua bộ chọn tài liệu nếu có và lưu thông tin phiên bản đã đối chiếu. Không đọc tài liệu hiện hành rồi mặc định rằng mọi tùy chọn trong đó tồn tại ở server cũ.

Một thứ tự đọc thực tế là xác nhận phiên bản đang chạy, chọn phiên bản đích, đọc ghi chú phát hành rồi đọc hướng dẫn nâng cấp cho các thay đổi liên quan giữa hai mốc. Khi nhìn thấy một feature mới, tiếp tục kiểm tra trạng thái và điều kiện của chính feature đó.

Thông báo giới thiệu một tính năng không phải bằng chứng rằng tính năng đã được hỗ trợ trong mọi bản phân phối hoặc mọi cấu hình.

## 4. Các trạng thái tính năng cần hiểu

Theo [hướng dẫn feature của Keycloak](https://www.keycloak.org/server/features), có các tính năng supported, preview và deprecated; cơ chế chọn phiên bản còn đề cập experimental. Diễn giải khi lập kế hoạch:

| Nhãn | Cách đọc |
|---|---|
| Supported | Được dự án xếp vào nhóm hỗ trợ ở bản đang xét; vẫn phải kiểm tra điều kiện và giới hạn |
| Preview | Có thể thay đổi hoặc bị gỡ; không được khuyến nghị dùng production |
| Experimental | Khả năng thử nghiệm; phải tìm hướng dẫn riêng và giới hạn trước khi phụ thuộc |
| Deprecated | Đang trên lộ trình bị loại bỏ; cần kế hoạch chuyển đổi |
| Removed | Không còn khả năng đó ở bản đích theo thông báo thay đổi |

**Trạng thái hỗ trợ khác với trạng thái bật/tắt.** Một tính năng supported có thể bị tắt mặc định; bật được một tính năng không biến nó thành supported. Đây là hai thuộc tính riêng cần ghi nhận.

Từ “supported” trong tài liệu cộng đồng cũng không tự tạo một hợp đồng hỗ trợ thương mại cho tổ chức. Nếu sử dụng một bản phân phối hoặc dịch vụ có nhà cung cấp, cần đối chiếu chính sách và phạm vi hỗ trợ của chính nhà cung cấp đó.

### Ví dụ đọc một yêu cầu

Nhóm sản phẩm muốn sử dụng khả năng X. Có ba tình huống giả định:

- X tồn tại ở server đang chạy nhưng vẫn thuộc preview: cần ghi rõ giới hạn trước khi đưa thành phụ thuộc của chức năng quan trọng.
- X đã supported ở server đích nhưng tắt mặc định: cần cấu hình bật và kiểm tra hành vi thực tế.
- X đã deprecated ở server hiện tại và bị removed ở server đích: việc nâng cấp phải có phương án thay thế, không thể chỉ đổi image.

Các ký hiệu X trong ví dụ là tên minh họa, không khẳng định trạng thái của một tính năng thật.

## 5. Phiên bản feature và hành vi chọn mặc định

Keycloak cho phép một số feature có tên kèm phiên bản. Theo [tài liệu feature](https://www.keycloak.org/server/features), chỉ định `feature:v1` yêu cầu phiên bản đó khi runtime còn cung cấp; dùng tên không kèm phiên bản có thể dẫn tới lựa chọn khác sau khi đổi server.

Ví dụ ý niệm:

```text
Tên không ghim: example-feature
Tên có ghim: example-feature:v1
```

`example-feature` là placeholder, không phải tên để chạy nguyên văn. Hai cấu hình có mục tiêu khác nhau: một bên để runtime chọn phiên bản theo quy tắc của nó, một bên nêu rõ phiên bản muốn sử dụng.

Ghim feature không làm một khả năng cũ tồn tại mãi mãi. Nếu phiên bản đó bị loại bỏ trong server đích, phải thực hiện chuyển đổi. Do đó, hồ sơ nâng cấp cần so sánh cả tên feature lẫn phiên bản và trạng thái của nó.

Một ví dụ cú pháp thật được công bố trong tài liệu là:

```bash
bin/kc.sh build --features="docker:v1"
```

Trên bản phân phối Windows, dùng chương trình `bin\kc.bat` tương ứng. Chỉ áp dụng ví dụ khi server đã chọn có feature và cú pháp này; mục đích ở đây là hiểu cách biểu diễn tên có phiên bản. Đối với image được build sẵn hoặc quy trình build tối ưu, đưa lựa chọn feature vào đúng giai đoạn theo hướng dẫn của phiên bản triển khai.

Không dùng một danh sách feature lấy từ bài viết cũ mà bỏ qua những thay đổi trong server đích. Cấu hình cũng cần tránh bật hàng loạt khả năng không phục vụ yêu cầu đã xác định.

## 6. Chọn phiên bản cho một hệ thống mới

### Bước 1: Xác định yêu cầu thật

Liệt kê giao thức, nguồn người dùng, nhà cung cấp danh tính, MFA, mô hình tenant và yêu cầu sẵn sàng. Mỗi yêu cầu nên đủ cụ thể để tạo ca kiểm tra.

Ví dụ “hỗ trợ đăng nhập doanh nghiệp” quá rộng. Yêu cầu rõ hơn là: “người dùng của đối tác đăng nhập qua một nhà cung cấp SAML đã xác định, được ánh xạ tới đúng tài khoản và không vượt ranh giới tenant”.

### Bước 2: Xác định phạm vi được triển khai

Phân biệt bản phát hành chính thức với nightly, bản dựng tự tạo hoặc artifact đã thay đổi. [Trang Downloads](https://www.keycloak.org/downloads) có liên kết riêng tới bản phát hành lưu trữ và nightly; hai nguồn không nên được coi là cùng một mức cơ sở để quản lý triển khai.

Đối với production, tổ chức cần chọn artifact có nguồn gốc và quy trình kiểm chứng rõ ràng. Một bản có số phiên bản mới hơn chưa tự đáp ứng điều kiện tích hợp của hệ thống.

### Bước 3: Đối chiếu feature bắt buộc

Với mỗi khả năng, ghi phiên bản đích đã kiểm tra, trạng thái, mặc định bật/tắt, điều kiện tích hợp và cách thay thế nếu không đáp ứng. Nếu yêu cầu thiết yếu chỉ có dưới dạng thử nghiệm, đó là một quyết định kiến trúc cần giải quyết trước khi cam kết tiến độ.

### Bước 4: Kiểm tra toàn bộ tập hợp thành phần

Server chỉ là một phần. Cần kiểm tra thư viện giao thức, cấu hình proxy, cơ sở dữ liệu, nền tảng triển khai, theme và các thành phần mở rộng thật sự sử dụng. Không đưa một khả năng riêng của một framework vào giả định chung cho mọi ứng dụng.

### Bước 5: Kiểm chứng và ghi lại baseline

Chạy thử các luồng đại diện, lưu cấu hình và nhận diện artifact. Baseline phải cho phép một người khác tái hiện môi trường mà không phải đoán phiên bản hoặc trạng thái feature.

## 7. Chọn phiên bản đích khi nâng cấp

Khác với hệ thống mới, hệ thống hiện có phải giữ được dữ liệu và các hợp đồng tích hợp đang sử dụng. [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html) có các mục migration changes, breaking changes, deprecated và removed theo các bản phát hành. Cần xem các thay đổi áp dụng trên toàn khoảng nâng cấp, không chỉ phần giới thiệu tính năng của bản cuối.

Một quy trình học tập có thể gồm:

1. Ghi phiên bản nguồn, cấu hình feature và các phụ thuộc hiện tại.
2. Đọc các thay đổi liên quan đến giao thức, cấu hình, phiên, dữ liệu và giao diện đang sử dụng.
3. Chuẩn bị môi trường thử có dữ liệu đại diện được bảo vệ thích hợp.
4. Áp dụng nâng cấp theo hướng dẫn và ghi nhận các biến đổi dữ liệu.
5. Kiểm tra các luồng nghiệp vụ và danh tính quan trọng.
6. Diễn tập phục hồi theo phương án đã thiết kế.
7. Chốt artifact, lịch triển khai và tiêu chí dừng hoặc tiếp tục.

Không giả định rollback là đổi lại image cũ. Hướng dẫn nâng cấp của Keycloak nêu rằng việc hoàn tác thay đổi cơ sở dữ liệu không được hỗ trợ; khi cần quay lại nền cũ, phải có phương án khôi phục cài đặt và cơ sở dữ liệu từ bản sao lưu phù hợp. Điều này ảnh hưởng trực tiếp đến thiết kế kế hoạch triển khai. [Nguồn: Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Một bản vá cũng cần được đọc hướng dẫn tương ứng. Mức thay đổi số phiên bản không thay thế việc kiểm tra ghi chú và điều kiện tương thích.

## 8. Lập bảng khả năng để tránh suy đoán

Bảng dưới đây là mẫu phân tích; tên capability A/B/C và các giá trị đều giả định:

| Nhu cầu | Server nguồn | Server đích | Thay đổi cần kiểm chứng | Quyết định |
|---|---|---|---|---|
| Capability A | Preview, bật thủ công | Supported, cần cấu hình | Hành vi mặc định và giao diện tích hợp | Chỉ chốt sau kiểm tra luồng |
| Capability B | Phiên bản feature cũ | Phiên bản cũ đã removed | Phương án thay thế và chuyển dữ liệu | Hoàn tất chuyển đổi trước nâng cấp |
| Capability C | Không dùng | Có khả năng cung cấp | Có thật sự cần cho yêu cầu không? | Giữ ngoài phạm vi nếu chưa cần |

Không điền “có hỗ trợ” chỉ vì thấy tên tính năng trong giao diện. Bằng chứng nên gồm tài liệu đúng phiên bản, cấu hình thật và kết quả kiểm tra trong môi trường triển khai dự kiến.

Một dòng quyết định có thể ghi:

```text
Nhu cầu: ứng dụng cần đăng nhập qua nhà cung cấp danh tính đối tác
Server đích: giá trị cụ thể đã chọn
Khả năng và trạng thái: theo tài liệu đúng bản
Cấu hình: các lựa chọn thật đã áp dụng
Kiểm tra: đăng nhập mới, liên kết tài khoản, lỗi từ đối tác, đăng xuất
Kết quả: đáp ứng/chưa đáp ứng, giới hạn còn lại, người chịu trách nhiệm
```

## 9. Những sai lầm thường gặp

### Chọn tag thay đổi theo thời gian

Một tag như `latest` không phải định danh cố định để tái hiện một bản triển khai. Với quy trình cần kiểm soát, lưu số phiên bản cụ thể và nhận diện artifact đã kiểm chứng; nếu dùng image digest, ghi thêm thông tin phiên bản để con người đọc được.

### Trộn tài liệu của nhiều phiên bản

Khi một tùy chọn không được nhận, trước tiên kiểm tra phiên bản runtime và nguồn tài liệu. Tiếp tục thêm các tùy chọn từ nhiều bài hướng dẫn có thể tạo cấu hình không rõ hành vi.

### Đồng nhất feature flag với quyền người dùng

Bật một feature ở mức server không đồng nghĩa mọi client hoặc người dùng được phép sử dụng khả năng tương ứng. Sau khi bật vẫn cần cấu hình realm, client, chính sách hoặc quyền quản trị phù hợp với tính năng cụ thể.

### Gắn “deprecated” với “đã hỏng ngay”

Một khả năng deprecated có thể còn hoạt động trong bản hiện tại nhưng có kế hoạch loại bỏ. Cần quản lý lộ trình chuyển đổi thay vì vừa bỏ qua hoàn toàn, vừa vội xóa cấu hình mà chưa kiểm tra phụ thuộc.

### Coi một lần đăng nhập thành công là đủ

Luồng nâng cấp có thể làm thay đổi hành vi đăng xuất, làm mới token, liên kết tài khoản hoặc phân quyền. Danh sách kiểm tra phải xuất phát từ các chức năng mà hệ thống thực sự sử dụng.

## 10. Tự kiểm tra

- Nếu server và thư viện tích hợp có số phiên bản khác nhau, điều gì chứng minh chúng tương thích? Cần tài liệu tương thích và kết quả kiểm tra, không phải chỉ so sánh chuỗi số.
- Nếu feature X bật được nhưng thuộc preview, trạng thái của nó có thay đổi không? Không; cấu hình bật và mức hỗ trợ là hai thuộc tính khác nhau.
- Nếu cấu hình ghim `example-feature:v1`, nâng server có thể bỏ qua việc đọc migration không? Không; phiên bản feature đó vẫn có thể bị loại bỏ.
- Nếu dữ liệu đã được chuyển đổi bởi server mới, có thể luôn quay lại bằng image cũ không? Không; cần kế hoạch phục hồi phù hợp với hướng dẫn nâng cấp.

Một lựa chọn phiên bản có thể đánh giá được phải nêu rõ artifact, feature, trạng thái hỗ trợ, điều kiện tích hợp và bằng chứng đã kiểm tra cho đúng hệ thống cần triển khai.