# Phân cấp CA, ký chéo và nhiều đường dẫn chứng chỉ

PKI (Public Key Infrastructure) sử dụng các tổ chức phát hành chứng chỉ (Certificate Authority, CA) và các quy tắc tin cậy để liên kết khóa công khai với danh tính. Trong một PKI phân cấp, CA gốc thường ủy quyền cho CA trung gian; CA trung gian có thể tiếp tục ủy quyền cho CA phát hành chứng chỉ cuối cùng. Mô hình này tạo thành một cấu trúc có thể quản trị, nhưng trong môi trường nhiều tổ chức, nhiều thế hệ thiết bị hoặc nhiều miền tin cậy, một chứng chỉ có thể dẫn đến nhiều đường dẫn xác thực khác nhau.

Hai kỹ thuật thường gặp là **phân cấp CA** và **ký chéo (cross-signing)**. Chúng giúp tổ chức quản lý phạm vi phát hành và hỗ trợ khả năng tương tác giữa các miền tin cậy. Tuy nhiên, ký chéo không tự tạo ra niềm tin cho mọi bên. Một đường dẫn chỉ được chấp nhận khi có thể xây dựng đến trust anchor mà bên xác minh đã tin cậy và toàn bộ đường dẫn đáp ứng chính sách xác thực.

Bài học này trình bày cách đọc cấu trúc CA, cách hình thành nhiều đường dẫn chứng chỉ, sự khác nhau giữa xây dựng và xác thực đường dẫn, cùng các rủi ro vận hành cần kiểm soát. Các khái niệm áp dụng độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Các thành phần trong hệ thống phân cấp CA

Một PKI thường có những thành phần sau:

- **Root CA:** CA gốc ở đỉnh một miền tin cậy. Chứng chỉ gốc thường tự ký, nhưng việc tự ký không làm cho nó tự động đáng tin. Bên xác minh phải có trust anchor được cài đặt hoặc cấu hình thông qua một kênh tin cậy.
- **Intermediate CA:** CA trung gian được một CA cấp cao hơn cấp chứng chỉ CA. Intermediate CA có thể phát hành chứng chỉ cho CA cấp dưới hoặc cho thực thể cuối, tùy phạm vi được ủy quyền.
- **Issuing CA:** CA trực tiếp phát hành chứng chỉ cho người dùng, máy chủ, thiết bị hoặc dịch vụ. Trong một hệ thống nhỏ, issuing CA có thể chính là intermediate CA.
- **End-entity certificate:** Chứng chỉ cuối, chẳng hạn chứng chỉ máy chủ, người dùng, thiết bị hoặc dịch vụ. Chủ thể này không được dùng khóa trong chứng chỉ để ký chứng chỉ CA khác, trừ khi chính sách và mục đích chứng chỉ cho phép vai trò CA.
- **Trust anchor:** Điểm tin cậy mà bên xác minh đã chấp nhận từ trước. Trust anchor thường là CA gốc, nhưng về mặt mô hình xác thực nó là đầu vào tin cậy của quá trình kiểm tra, không nhất thiết phải là một chứng chỉ nằm trong đường dẫn được truyền.

Ví dụ một cấu trúc đơn giản:

```text
Trust Anchor: Root CA
       |
       +-- Intermediate CA
                 |
                 +-- Issuing CA
                           |
                           +-- Chứng chỉ máy chủ
                           +-- Chứng chỉ người dùng
                           +-- Chứng chỉ thiết bị
```

Việc phân cấp cho phép root CA được bảo vệ nghiêm ngặt, trong khi hoạt động cấp phát thường ngày diễn ra ở CA trung gian hoặc issuing CA. Nếu một issuing CA bị xâm phạm, tổ chức có thể thu hồi hoặc thay thế CA đó trong phạm vi được quản lý mà không nhất thiết phải thay toàn bộ root CA. Phạm vi ảnh hưởng thực tế vẫn phụ thuộc vào khóa, chứng chỉ, cấu trúc ủy quyền và cách các bên dựa vào CA.

## 2. Chứng chỉ CA khác chứng chỉ thực thể cuối

Chứng chỉ của CA phải thể hiện khả năng và giới hạn của vai trò CA. Khi xác thực đường dẫn, bên kiểm tra cần xem xét các phần mở rộng và mục đích sử dụng phù hợp.

| Thành phần | Ý nghĩa trong xác thực đường dẫn |
|---|---|
| Subject | Danh tính được chứng chỉ mô tả |
| Issuer | CA được ghi nhận là bên phát hành chứng chỉ |
| Subject Public Key Info | Khóa công khai và thuật toán khóa của chủ thể |
| Basic Constraints | Cho biết chứng chỉ có đại diện CA hay không; có thể chứa giới hạn độ sâu CA |
| Key Usage | Giới hạn mục đích sử dụng khóa, ví dụ `keyCertSign` đối với CA ký chứng chỉ |
| Extended Key Usage (EKU) | Giới hạn mục đích sử dụng theo loại dịch vụ, khi được áp dụng |
| Subject Key Identifier (SKI) | Giá trị định danh khóa công khai của chủ thể |
| Authority Key Identifier (AKI) | Hỗ trợ xác định khóa hoặc chứng chỉ CA phát hành |
| Name Constraints | Giới hạn không gian tên mà CA cấp dưới được phép chứng nhận |
| Certificate Policies | Thể hiện chính sách chứng chỉ áp dụng |

Một chứng chỉ có Subject mang tên “Example Issuing CA” chưa đủ để kết luận nó được phép phát hành chứng chỉ. Bên xác minh cần kiểm tra Basic Constraints, Key Usage, chữ ký, thời hạn, các ràng buộc và chính sách của đường dẫn.

CA trung gian cũng không được vượt quá phạm vi được CA cấp trên ủy quyền. Ví dụ, một CA được giới hạn phát hành trong miền tên `service.example` không nên được chấp nhận để xác nhận một tên ngoài miền đó nếu Name Constraints được áp dụng và xác thực đúng.

## 3. Đường dẫn chứng chỉ là gì?

Đường dẫn chứng chỉ (certification path hoặc certificate chain) là chuỗi chứng chỉ liên kết chứng chỉ cần xác minh với một trust anchor. Mỗi chứng chỉ CA trong chuỗi được phát hành bởi CA ở cấp cao hơn, cho đến khi đường dẫn đạt đến điểm tin cậy.

Một đường dẫn thường được mô tả từ chứng chỉ đích đi lên:

```text
Chứng chỉ đích
      |
      v
CA phát hành
      |
      v
CA trung gian
      |
      v
Trust Anchor
```

Khi mô tả theo chiều phát hành, ta thường đọc từ root xuống leaf. Khi thuật toán xác thực xử lý đường dẫn, các kiểm tra có thể được trình bày theo hướng từ trust anchor đến chứng chỉ đích. Vì vậy, cần nêu rõ chiều đang sử dụng khi trao đổi về thứ tự chứng chỉ.

**Trust anchor là đầu vào tin cậy, không chỉ là chứng chỉ tự ký cuối cùng trong một tệp.** Bên xác minh có thể tin một khóa CA và các thuộc tính liên quan vì chúng đã được phân phối, cài đặt hoặc phê duyệt trước. Việc chứng chỉ tự ký có chữ ký hợp lệ chỉ chứng minh tính nhất quán của chữ ký với khóa trong chứng chỉ; nó không chứng minh bên xác minh phải tin khóa đó.

Trong nhiều giao thức, bên gửi cung cấp chứng chỉ thực thể cuối và một số chứng chỉ CA trung gian. Chứng chỉ root thường không cần gửi vì bên nhận đã có trust anchor trong kho tin cậy. Bên nhận có trách nhiệm xây dựng và xác thực đường dẫn theo kho tin cậy và chính sách của mình.

## 4. Phân cấp CA và giới hạn ủy quyền

Phân cấp CA cho phép chia trách nhiệm:

- Root CA giữ vai trò gốc tin cậy và thường được vận hành với kiểm soát nghiêm ngặt.
- Intermediate CA tách biệt miền nghiệp vụ, khu vực, loại chứng chỉ hoặc tổ chức thành viên.
- Issuing CA xử lý cấp mới, gia hạn và thu hồi chứng chỉ cuối theo chính sách đã được phê duyệt.

Ví dụ, một tổ chức có thể dùng các CA trung gian riêng cho chứng chỉ nhân viên, chứng chỉ máy chủ và chứng chỉ thiết bị. Cách chia này giúp đặt chính sách phù hợp với từng loại chủ thể và giảm khả năng một lỗi vận hành ở một miền ảnh hưởng đến mọi miền khác.

### Giới hạn độ sâu CA

Phần mở rộng Basic Constraints có thể chỉ định `pathLenConstraint`, giới hạn số CA trung gian không tự phát hành được phép xuất hiện bên dưới CA đó trong một đường dẫn hợp lệ. Giới hạn này giúp ngăn CA cấp dưới tạo thêm tầng ủy quyền vượt quá thiết kế.

Không nên chỉ dựa vào số lượng chứng chỉ trong chuỗi hiển thị để kết luận đường dẫn hợp lệ. Bên xác minh phải áp dụng đúng quy tắc đếm theo tiêu chuẩn, bao gồm cách xử lý chứng chỉ CA tự phát hành (self-issued) và các trường hợp đặc biệt.

### Phân tách theo chính sách

Một PKI có thể sử dụng Certificate Policies và Name Constraints để giới hạn loại chứng chỉ, mục đích hoặc miền tên được phép. Các ràng buộc này có thể làm cho hai đường dẫn cùng có chữ ký hợp lệ nhưng chỉ một đường dẫn được chấp nhận trong một ngữ cảnh cụ thể.

Phân cấp CA vì thế không chỉ là sơ đồ tổ chức. Nó còn là cấu trúc ủy quyền mật mã, với giới hạn được thể hiện trong chứng chỉ và chính sách xác minh.

## 5. Ký chéo (cross-signing) là gì?

Ký chéo là cách một CA phát hành chứng chỉ cho một CA khác, qua đó tạo liên kết tin cậy giữa các miền PKI. CA được ký chéo có thể được nhận diện bởi cùng Subject và cùng khóa công khai trong nhiều chứng chỉ, nhưng mỗi chứng chỉ có Issuer, chữ ký, serial number, thời hạn và có thể có các thuộc tính khác nhau.

Một trường hợp thường gặp là một CA trung gian có cùng khóa được chứng nhận bởi hai root khác nhau. Điều này có thể giúp các hệ thống đang tin Root A và các hệ thống đã chuyển sang tin Root B cùng xác thực chứng chỉ do CA trung gian đó phát hành.

```text
                 Root A (trust anchor ở miền cũ)
                    |
                    | ký chứng chỉ CA-X-A
                    v
                 CA X, khóa Kx
                    ^
                    | ký chứng chỉ CA-X-B
                    |
                 Root B (trust anchor ở miền mới)

                 CA X, khóa Kx
                    |
                    | ký
                    v
              Chứng chỉ thực thể cuối
```

Sơ đồ thể hiện hai chứng chỉ CA cho cùng chủ thể CA X và cùng khóa công khai Kx, mỗi chứng chỉ được một root khác nhau ký. Chứng chỉ thực thể cuối do khóa riêng tương ứng với Kx ký có thể liên kết với một trong các chứng chỉ CA-X phù hợp khi xây dựng đường dẫn.

Ký chéo thường được dùng trong các tình huống:

- Chuyển đổi từ root cũ sang root mới mà vẫn hỗ trợ hệ thống chưa cập nhật kho tin cậy.
- Kết nối hai miền PKI độc lập theo một thỏa thuận tin cậy.
- Hỗ trợ thiết bị hoặc ứng dụng có kho tin cậy khác nhau trong giai đoạn chuyển tiếp.
- Duy trì khả năng xác minh trong một hệ sinh thái có nhiều tổ chức và CA.

Ký chéo **không có nghĩa hai root tự động tin cậy lẫn nhau trong mọi hệ thống**. Bên xác minh vẫn cần có đường dẫn đến trust anchor mà nó đã chấp nhận và phải áp dụng các ràng buộc phù hợp.

## 6. Vì sao có nhiều đường dẫn cho cùng một chứng chỉ?

Một chứng chỉ đích có thể có nhiều chứng chỉ CA ứng viên làm bên phát hành hoặc có thể được nối qua các CA được ký chéo. Vì thế, từ cùng một chứng chỉ leaf, bên xác minh có thể xây dựng nhiều đường dẫn khác nhau.

Ví dụ, chứng chỉ CA X có hai bản chứng nhận:

- CA-X-A: Subject và khóa công khai của CA X, được Root A ký.
- CA-X-B: Subject và khóa công khai của CA X, được Root B ký.

Chứng chỉ leaf do CA X ký có thể được xác minh theo một trong hai đường dẫn:

```text
Đường dẫn 1:
Leaf
  -> CA-X-A
  -> Root A (trust anchor)

Đường dẫn 2:
Leaf
  -> CA-X-B
  -> Root B (trust anchor)
```

Nếu kho tin cậy của thiết bị chỉ có Root A, đường dẫn 1 có thể là đường dẫn phù hợp. Nếu kho tin cậy chỉ có Root B, đường dẫn 2 có thể được xây dựng. Nếu có cả hai root, trình xây dựng đường dẫn có thể có nhiều ứng viên và cần chọn đường dẫn đáp ứng chính sách.

Ngoài ký chéo, nhiều đường dẫn còn có thể phát sinh từ:

- Nhiều CA cùng có khả năng phát hành chứng chỉ cho một chủ thể theo chính sách.
- CA được chứng nhận bởi nhiều cấp trên.
- Bridge CA kết nối nhiều miền PKI.
- Chứng chỉ CA được thay thế hoặc gia hạn với nhiều phiên bản còn được phân phối.
- Kho chứng chỉ cục bộ có các chứng chỉ trung gian hoặc trust anchor khác nhau.
- Các đường dẫn thay thế tồn tại trong giai đoạn chuyển đổi CA.

Không nên suy ra rằng hai đường dẫn là tương đương chỉ vì chúng cùng kết thúc ở một danh tính leaf. Chúng có thể kết thúc ở trust anchor khác nhau, chịu chính sách khác nhau, có thời hạn khác nhau hoặc đi qua các CA với giới hạn ủy quyền khác nhau.

## 7. Xây dựng đường dẫn và xác thực đường dẫn là hai công việc khác nhau

Đây là một phân biệt quan trọng.

**Xây dựng đường dẫn (path building)** là quá trình tìm chuỗi chứng chỉ ứng viên từ chứng chỉ đích đến một trust anchor. Hệ thống có thể sử dụng các chứng chỉ được gửi cùng yêu cầu, kho chứng chỉ cục bộ, kho trust anchor hoặc nguồn phân phối chứng chỉ được chính sách cho phép.

**Xác thực đường dẫn (path validation)** là quá trình kiểm tra đường dẫn đã chọn có hợp lệ theo tiêu chuẩn và chính sách hay không. Một đường dẫn được xây dựng thành công vẫn có thể bị từ chối khi kiểm tra chữ ký, thời hạn, mục đích sử dụng, ràng buộc CA hoặc trạng thái thu hồi.

| Công việc | Câu hỏi chính | Ví dụ lỗi |
|---|---|---|
| Path building | Có tìm được chuỗi liên kết từ leaf đến trust anchor không? | Thiếu chứng chỉ trung gian, không tìm thấy issuer phù hợp |
| Path validation | Chuỗi đã tìm có đáp ứng các quy tắc và chính sách không? | Chữ ký sai, CA không được phép ký, chứng chỉ hết hạn, sai mục đích |

Việc tìm chứng chỉ ứng viên thường dựa trên Subject/Issuer và các định danh khóa như SKI/AKI. Những trường này hỗ trợ tìm kiếm, nhưng không thay thế kiểm tra chữ ký và các quy tắc xác thực. Không nên tin một chứng chỉ chỉ vì tên Subject trùng với Issuer của chứng chỉ phía dưới.

Một hệ thống có thể thử nhiều đường dẫn ứng viên. Khi một đường dẫn không hợp lệ, nó có thể tiếp tục tìm đường dẫn khác nếu chính sách và implementation cho phép. Tuy nhiên, không có một quy tắc chung rằng hệ thống luôn chọn đường dẫn ngắn nhất, mới nhất hoặc có ít chứng chỉ nhất. Hành vi xây dựng đường dẫn phụ thuộc implementation, cấu hình và chính sách.

## 8. Những kiểm tra chính khi xác thực một đường dẫn

Các tiêu chuẩn như RFC 5280 mô tả quy tắc xác thực đường dẫn chứng chỉ X.509. Tùy giao thức và chính sách, các kiểm tra có thể bao gồm:

1. **Trust anchor:** đường dẫn phải kết thúc tại trust anchor được bên xác minh chấp nhận.
2. **Chữ ký:** chữ ký trên mỗi chứng chỉ phải hợp lệ theo khóa công khai của CA phát hành và thuật toán được chấp nhận.
3. **Issuer và subject:** quan hệ phát hành phải phù hợp; các định danh khóa có thể hỗ trợ xác định issuer ứng viên.
4. **Thời hạn:** chứng chỉ phải có hiệu lực tại thời điểm xác minh, theo quy tắc về thời gian và độ lệch đồng hồ của hệ thống.
5. **Basic Constraints:** chứng chỉ CA phải được phép đóng vai trò CA.
6. **Key Usage:** CA ký chứng chỉ phải có quyền `keyCertSign` khi yêu cầu áp dụng.
7. **Path length:** không được vượt giới hạn độ sâu CA.
8. **Name Constraints:** tên trong chứng chỉ phía dưới phải nằm trong phạm vi CA được phép chứng nhận.
9. **Certificate Policies:** các chính sách phải phù hợp với yêu cầu của ứng dụng hoặc miền tin cậy.
10. **Extended Key Usage và mục đích sử dụng:** chứng chỉ đích phải phù hợp với mục đích xác thực đang thực hiện.
11. **Critical extensions:** phần mở rộng quan trọng phải được xử lý đúng; bên xác minh không hiểu một critical extension không được phép bỏ qua nó.
12. **Thuật toán và tham số:** thuật toán chữ ký, khóa và tham số phải được chính sách hiện hành chấp nhận.

Một chứng chỉ có thể có chữ ký đúng nhưng vẫn không được phép sử dụng trong một ngữ cảnh. Ví dụ, CA có thể bị giới hạn trong một miền tên; chứng chỉ leaf có tên ngoài miền đó sẽ không đạt xác thực đường dẫn dù chữ ký của CA hợp lệ.

### Thu hồi chứng chỉ

Kiểm tra thu hồi là một phần quan trọng của quyết định tin cậy. Tùy chính sách, bên xác minh có thể dùng Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP) hoặc cơ chế trạng thái khác. Cần xác định rõ:

- Những chứng chỉ nào phải kiểm tra trạng thái thu hồi.
- Nguồn trạng thái nào được tin cậy.
- Cách xử lý khi không thể truy cập nguồn thu hồi.
- Thời hạn chấp nhận dữ liệu trạng thái cũ.
- Hành vi khi trạng thái là revoked, unknown hoặc không xác định.

Không nên mặc định mọi hệ thống đều phải có cùng chính sách khi không truy cập được CRL/OCSP. Một số hệ thống có thể fail closed; một số có thể áp dụng cơ chế dự phòng có giới hạn theo rủi ro. Quyết định cần được nêu rõ và kiểm thử.

## 9. Ví dụ chuyển đổi root CA bằng ký chéo

Giả sử một tổ chức đang dùng Root A. Nhiều thiết bị cũ đã cài Root A làm trust anchor. Tổ chức muốn chuyển sang Root B với khóa mới và chính sách mới.

Nếu thay root đột ngột, thiết bị chưa cập nhật kho tin cậy có thể từ chối chứng chỉ mới. Một kế hoạch chuyển tiếp có thể gồm:

1. Tạo Root B và thiết lập quy trình bảo vệ khóa root.
2. Phê duyệt Root B và phân phối trust anchor mới đến các hệ thống có khả năng cập nhật.
3. Tạo liên kết ký chéo phù hợp giữa miền tin cậy cũ và mới, nếu đánh giá rủi ro và chính sách cho phép.
4. Cấp hoặc chuyển chứng chỉ CA trung gian theo kế hoạch.
5. Kiểm thử đường dẫn đến Root A và Root B trên các nhóm thiết bị có kho tin cậy khác nhau.
6. Theo dõi tỷ lệ xác thực thành công, lỗi xây dựng đường dẫn, lỗi chính sách và lỗi thu hồi.
7. Ngừng phát hành hoặc loại bỏ dần đường dẫn cũ theo mốc thời gian được phê duyệt.
8. Thu hồi hoặc hết hiệu lực các chứng chỉ chuyển tiếp khi không còn cần thiết.

Ký chéo có thể giúp hệ thống cũ xác minh một CA thuộc miền mới thông qua Root A, trong khi hệ thống mới xác minh theo Root B. Nhưng kế hoạch phải xử lý sự khác nhau về thuật toán, thời hạn, giới hạn CA, chính sách và năng lực xây dựng đường dẫn của từng nhóm thiết bị.

Không nên giữ ký chéo vô thời hạn chỉ vì một số client cũ chưa được nâng cấp. Mỗi liên kết tin cậy bổ sung mở rộng phạm vi các CA có thể ảnh hưởng đến quyết định tin cậy. Tổ chức cần xác định chủ sở hữu, mục đích, thời hạn và điều kiện kết thúc của từng liên kết.

## 10. Vì sao các thiết bị có thể đưa ra kết quả khác nhau?

Cùng một chứng chỉ leaf có thể được một thiết bị chấp nhận và thiết bị khác từ chối. Nguyên nhân không nhất thiết là chứng chỉ leaf khác nhau.

| Khác biệt giữa các bên xác minh | Ảnh hưởng có thể xảy ra |
|---|---|
| Trust store khác nhau | Một bên có Root A, bên kia chỉ có Root B |
| Chứng chỉ trung gian sẵn có khác nhau | Một bên xây dựng được đường dẫn, bên kia thiếu issuer |
| Thuật toán được phép khác nhau | Một bên từ chối thuật toán hoặc kích thước khóa cũ |
| Chính sách chứng chỉ khác nhau | Đường dẫn không thỏa policy OID hoặc Name Constraints |
| Đồng hồ hoặc thời điểm xác minh khác nhau | Một chứng chỉ đã hết hạn hoặc chưa có hiệu lực ở một bên |
| Cơ chế thu hồi khác nhau | Một bên lấy được trạng thái mới, bên kia không truy cập được nguồn |
| Khả năng xây dựng đường dẫn khác nhau | Một bên tìm được đường dẫn thay thế, bên kia dừng ở ứng viên đầu tiên |
| Cấu hình mục đích sử dụng khác nhau | Chứng chỉ hợp lệ cho một mục đích nhưng không hợp lệ cho mục đích khác |

Vì vậy, điều tra lỗi chứng chỉ cần thu thập thông tin về trust anchor, đường dẫn thực tế đã chọn, chứng chỉ trung gian, thời điểm xác minh, chính sách và trạng thái thu hồi. Chỉ xem chứng chỉ leaf thường không đủ để giải thích khác biệt.

## 11. Các rủi ro khi có nhiều đường dẫn chứng chỉ

Nhiều đường dẫn mang lại khả năng tương thích nhưng cũng làm tăng độ phức tạp.

### 11.1. Tin cậy ngoài dự kiến

Một CA được ký chéo có thể tạo đường dẫn đến một trust anchor mà người vận hành không dự định dùng cho ứng dụng đó. Nếu ứng dụng chấp nhận mọi trust anchor trong kho hệ thống, phạm vi tin cậy có thể rộng hơn yêu cầu nghiệp vụ.

Cần xác định trust store và trust anchor theo mục đích. Một ứng dụng nội bộ có thể cần miền tin cậy hẹp hơn kho tin cậy chung của thiết bị.

### 11.2. Đường dẫn cũ và thuật toán yếu

Một CA có thể có nhiều chứng chỉ: một đường dẫn dùng thuật toán cũ, đường dẫn khác dùng thuật toán mới. Nếu hệ thống chọn đường dẫn cũ, xác thực có thể thất bại theo chính sách hiện tại hoặc làm giảm mức bảo đảm.

Cần kiểm thử đường dẫn thay thế và loại bỏ dần chứng chỉ hoặc trust anchor không còn được chấp nhận.

### 11.3. Nhầm lẫn giữa chứng chỉ và trust anchor

Một chứng chỉ CA được ký bởi CA khác không tự trở thành trust anchor. Việc đưa một chứng chỉ vào kho chứng chỉ để hỗ trợ xây dựng đường dẫn cũng không nên tự động làm nó thành điểm tin cậy. Cấu hình trust anchor cần được quản lý riêng và phê duyệt rõ ràng.

### 11.4. Thu hồi và trạng thái không đồng nhất

Một đường dẫn có thể chứa CA trung gian hoặc chứng chỉ cross-signed đã bị thu hồi, trong khi một đường dẫn khác vẫn còn hiệu lực. Nếu hệ thống không kiểm tra đúng từng đường dẫn và trạng thái liên quan, kết quả có thể không nhất quán.

### 11.5. Phụ thuộc nguồn chứng chỉ bên ngoài

Một số hệ thống có thể sử dụng thông tin AIA để tìm chứng chỉ issuer còn thiếu. Việc tải issuer qua mạng có thể thất bại do DNS, proxy, kết nối hoặc chính sách mạng. Không nên giả định mọi bên xác minh đều tự động tải được chứng chỉ trung gian. Các chứng chỉ cần thiết nên được phân phối theo cách phù hợp với giao thức và môi trường.

## 12. Quy tắc vận hành và quản lý thay đổi PKI

Để kiểm soát nhiều đường dẫn, tổ chức cần quản lý cả cấu trúc CA và cách các bên xác minh sử dụng nó.

**Quản lý CA và trust anchor**

- Duy trì danh mục root CA, intermediate CA và issuing CA được phê duyệt.
- Ghi rõ chủ sở hữu, phạm vi, mục đích và miền tên của mỗi CA.
- Quản lý phân phối, thay thế và gỡ bỏ trust anchor qua kênh được kiểm soát.
- Bảo vệ khóa root và kiểm soát nghiêm ngặt hoạt động ký CA.
- Định kỳ rà soát các chứng chỉ cross-signed và đường dẫn thay thế.

**Quản lý phát hành**

- Dùng cấu trúc Basic Constraints, Key Usage, Name Constraints và Certificate Policies phù hợp.
- Tách CA theo mục đích hoặc miền rủi ro khi cần.
- Theo dõi thời hạn và kế hoạch gia hạn chứng chỉ CA.
- Tránh phát hành nhiều chứng chỉ tương đương nếu không có mục đích và kế hoạch chuyển tiếp rõ ràng.

**Quản lý chuyển đổi**

- Lập danh sách các hệ thống phụ thuộc vào từng trust anchor.
- Kiểm thử trên các nhóm thiết bị, phiên bản phần mềm và miền tin cậy khác nhau.
- Phân phối chứng chỉ trung gian hoặc trust anchor trước khi thay đổi đường dẫn phát hành.
- Theo dõi lỗi xác thực sau mỗi đợt thay đổi.
- Xác định thời điểm kết thúc ký chéo và cách xử lý chứng chỉ còn lưu hành.

**Ứng phó sự cố**

Nếu khóa CA bị nghi xâm phạm, cần đánh giá mọi đường dẫn có thể đi qua CA đó. Chỉ thu hồi một chứng chỉ leaf có thể không đủ. Có thể cần ngừng phát hành, thu hồi chứng chỉ CA, thay trust anchor, phát hành lại chứng chỉ cuối và phối hợp cập nhật kho tin cậy. Phạm vi hành động phụ thuộc vai trò CA và cách các hệ thống đã tin cậy nó.

## 13. Kiểm thử phân cấp CA và nhiều đường dẫn

Kiểm thử nên bao gồm cả path building và path validation. Một ma trận hữu ích:

| Trường hợp | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chuỗi phân cấp hợp lệ | Leaf, intermediate và trust anchor đúng | Xây dựng và xác thực thành công |
| Thiếu intermediate | Không cung cấp chứng chỉ CA cần thiết và không có nguồn thay thế | Không xây dựng được đường dẫn |
| Intermediate không phải CA | Basic Constraints không cho phép CA | Đường dẫn bị từ chối |
| Sai Key Usage | CA không có quyền ký chứng chỉ | Đường dẫn bị từ chối |
| Vượt pathLenConstraint | Có quá nhiều CA trung gian so với giới hạn | Đường dẫn bị từ chối |
| Sai Name Constraints | Tên leaf nằm ngoài phạm vi được phép | Đường dẫn bị từ chối |
| Sai mục đích sử dụng | EKU hoặc chính sách không phù hợp với ứng dụng | Chứng chỉ không được chấp nhận cho mục đích đó |
| Chứng chỉ hết hạn | Một chứng chỉ trong đường dẫn hết hạn tại thời điểm kiểm tra | Đường dẫn bị từ chối |
| Chữ ký không hợp lệ | Chứng chỉ bị sửa hoặc không khớp khóa issuer | Đường dẫn bị từ chối |
| Hai đường dẫn cross-signed | Có đường dẫn qua Root A và Root B | Chấp nhận đường dẫn phù hợp với trust anchor và chính sách |
| Chỉ có một trust anchor | Client chỉ tin Root A hoặc chỉ tin Root B | Kết quả phù hợp với đường dẫn đến anchor đó |
| Thu hồi intermediate | Trạng thái chứng chỉ CA là revoked | Xử lý theo chính sách thu hồi; không coi đường dẫn đó là hợp lệ |
| Nguồn AIA không khả dụng | Thiếu issuer cục bộ và không tải được issuer | Xử lý theo chính sách; không giả định có thể tự xây dựng đường dẫn |
| Thuật toán không còn được chấp nhận | Đường dẫn chỉ có ứng viên dùng thuật toán bị cấm | Từ chối hoặc tìm đường dẫn thay thế được phép |

### Kiểm thử đường dẫn thay thế

Một tình huống cần kiểm thử riêng:

1. Chuẩn bị leaf được CA X ký.
2. Cung cấp hai chứng chỉ CA-X khác nhau về Issuer nhưng cùng Subject và khóa công khai.
3. Cấu hình một client tin Root A và client khác tin Root B.
4. Xác nhận mỗi client xây dựng được đường dẫn phù hợp.
5. Cấu hình client có cả hai trust anchor và quan sát đường dẫn được chọn.
6. Làm cho một đường dẫn không còn hợp lệ, ví dụ hết hạn hoặc không thỏa chính sách, rồi kiểm tra hệ thống có tìm được đường dẫn thay thế phù hợp hay không.
7. Xác nhận không có đường dẫn hợp lệ thì hệ thống từ chối, không bỏ qua lỗi để chấp nhận leaf.

Cần ghi nhận đường dẫn thực tế được chọn, trust anchor, lỗi validation và chính sách áp dụng. Kết quả chỉ nói “certificate valid” không đủ để phân tích hành vi nhiều đường dẫn.

## 14. Khung quyết định khi thiết kế mô hình tin cậy

Trước khi triển khai phân cấp CA hoặc ký chéo, hãy trả lời:

1. Những tổ chức hoặc hệ thống nào cần tin cậy lẫn nhau?
2. Trust anchor nào được phép cho từng ứng dụng và mục đích?
3. CA nào được quyền phát hành chứng chỉ cho từng loại chủ thể?
4. Giới hạn Basic Constraints, Key Usage, Name Constraints và Certificate Policies là gì?
5. Có cần ký chéo không, và nhu cầu tương tác nào biện minh cho nó?
6. Những đường dẫn thay thế nào có thể được xây dựng từ chứng chỉ đang phát hành?
7. Hệ thống xử lý thế nào khi thiếu intermediate, AIA không truy cập được hoặc một đường dẫn bị thu hồi?
8. Làm thế nào để phân phối, thay thế và gỡ bỏ trust anchor?
9. Làm thế nào để phát hiện client đang chọn đường dẫn cũ hoặc thuật toán không còn được chấp nhận?
10. Ai chịu trách nhiệm kết thúc giai đoạn ký chéo và thu hồi các liên kết không còn cần thiết?

Câu trả lời cần được ghi trong chính sách PKI, tài liệu kiến trúc và quy trình vận hành. Không nên để quyết định trust anchor hoặc đường dẫn hợp lệ phụ thuộc vào một cấu hình mặc định mà không có chủ sở hữu.

## Kết luận

Phân cấp CA xác định cách ủy quyền phát hành chứng chỉ từ root đến các CA trung gian và thực thể cuối. Ký chéo tạo liên kết giữa các miền PKI, nhờ đó cùng một danh tính CA có thể xuất hiện trong nhiều chứng chỉ và dẫn đến nhiều đường dẫn xác thực.

Bên xác minh cần phân biệt việc **xây dựng** một đường dẫn với việc **xác thực** đường dẫn đó. Chỉ một đường dẫn kết thúc ở trust anchor được chấp nhận và vượt qua các kiểm tra về chữ ký, thời hạn, ràng buộc CA, mục đích, chính sách và trạng thái thu hồi mới có thể được dùng làm cơ sở tin cậy. Quản lý rõ trust anchor, đường dẫn thay thế và vòng đời ký chéo giúp PKI tương tác được mà vẫn giữ phạm vi tin cậy có thể kiểm soát.
