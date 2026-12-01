# Xoay chứng thư SAML và khoảng chuyển tiếp

Xoay chứng thư SAML là thay đổi quan hệ tin cậy giữa các bên phát hành và xác minh thông điệp. Thay một tệp chứng thư trong Keycloak chưa đủ: ứng dụng hoặc IdP đối tác còn phải nhận được khóa công khai mới, nạp đúng cấu hình và tiếp tục xử lý các thông điệp hợp lệ được tạo trước thời điểm chuyển đổi.

Một lần xoay có kế hoạch cần tách hai thời điểm: khi bắt đầu phát hành bằng khóa mới và khi ngừng chấp nhận khóa cũ. Khoảng giữa hai thời điểm đó được thiết kế theo khả năng của sản phẩm, lịch cập nhật metadata, nhiều nút triển khai và vòng đời thông điệp. Nó không phải một con số cố định áp dụng cho mọi hệ thống.

Bài học này tập trung vào Keycloak trong vai trò SAML IdP hoặc broker, đồng thời phân biệt xoay khóa ký với xoay khóa mã hóa.

## 1. Trước hết, xác định đang xoay loại khóa nào

| Loại khóa/chứng thư | Bên sử dụng khóa riêng | Bên sử dụng khóa công khai | Rủi ro chính khi chuyển quá sớm |
|---|---|---|---|
| Khóa ký của Keycloak IdP | Keycloak ký response/assertion hoặc thông điệp liên quan | SP xác minh | SP chưa biết khóa mới nên từ chối đăng nhập |
| Khóa ký của ứng dụng SP | SP ký request/thông điệp liên quan | Keycloak xác minh | Keycloak chưa tin khóa mới nên từ chối request |
| Khóa ký của IdP ngoài | IdP ngoài ký kết quả cho broker | Keycloak xác minh | Broker không chấp nhận đăng nhập nguồn ngoài |
| Khóa giải mã của SP | SP giải mã assertion | Keycloak mã hóa cho SP | SP không còn khóa riêng phù hợp để đọc nội dung |
| Khóa giải mã của Keycloak broker | Keycloak giải mã dữ liệu từ IdP ngoài | IdP ngoài mã hóa cho Keycloak | Keycloak không giải mã được kết quả nguồn ngoài |
| Chứng thư HTTPS | Đầu kết nối TLS | Bên kết nối HTTPS | Lỗi kết nối TLS, khác với kiểm tra chữ ký SAML |

Chứng thư SAML có thể được đóng gói dưới dạng X.509 nhưng không nhất thiết là chứng thư TLS. Hai loại có mục đích, kho cấu hình, bên tin cậy và lịch thay đổi khác nhau.

Không gửi khóa riêng cho đối tác để họ “cập nhật chứng thư”. Đối tác xác minh chữ ký hoặc mã hóa cho hệ thống chỉ cần thông tin công khai tương ứng.

## 2. Gia hạn chứng thư và đổi cặp khóa không hoàn toàn giống nhau

Có thể gặp hai tình huống:

1. Chứng thư mới chứa cùng khóa công khai cũ.
2. Chứng thư mới chứa khóa công khai của một cặp khóa mới.

Trường hợp thứ hai thay vật liệu khóa. Trường hợp thứ nhất chủ yếu thay lớp chứng thư, nhưng vẫn có thể làm tích hợp lỗi nếu bên nhận pin toàn bộ chứng thư hoặc fingerprint của chứng thư thay vì chỉ đối chiếu khóa công khai theo cơ chế riêng.

Cần phân biệt:

- Fingerprint của chứng thư.
- Định danh hoặc fingerprint của khóa công khai.
- Issuer/entity ID SAML được ràng buộc với khóa.
- Nhãn key/provider nội bộ mà sản phẩm sử dụng.

Không coi cùng tên file, cùng tên alias hoặc cùng subject trong chứng thư là bằng chứng rằng khóa không đổi.

Trong vận hành, hãy ghi rõ loại thay đổi và cách bên nhận thiết lập tin cậy, thay vì dùng chung một mô tả “cập nhật certificate”.

## 3. Bốn mốc thời gian khác nhau

| Mốc/giới hạn | Ý nghĩa | Không được suy ra |
|---|---|---|
| Thời hạn chứng thư X.509 | Khoảng hiệu lực của chứng thư theo cấu trúc và chính sách xác minh áp dụng | Không phải thời hạn assertion hoặc phiên ứng dụng |
| Hiệu lực assertion | NotBefore/NotOnOrAfter và các điều kiện liên quan | Không tự kết thúc phiên đã được SP tạo |
| Thời hạn/cache metadata | Khả năng metadata còn được dùng và khi nào bên nhận cập nhật | Không bảo đảm mọi sản phẩm tự tải hoặc nạp khóa mới |
| Vòng đời phiên/token ứng dụng | Khả năng tiếp tục truy cập sau đăng nhập | Không trùng mặc nhiên với thời gian giữ khóa xác minh assertion |

Các sản phẩm SAML có thể kiểm tra thời hạn hoặc chuỗi chứng thư khác nhau tùy mô hình tin cậy. Trong mô hình pin khóa từ metadata, hành vi không nhất thiết giống trình duyệt khi kiểm tra chứng thư HTTPS. Cần có chính sách rõ và thử nghiệm trước, không chờ đến ngày hết hạn mới quan sát.

Ngược lại, việc một sản phẩm vẫn xác minh được chữ ký bằng khóa cũ không phải lý do bỏ qua lịch quản lý chứng thư của tổ chức.

## 4. Mô hình chuyển tiếp cho khóa ký

Với xoay khóa ký có kế hoạch, mục tiêu là:

```text
Trước chuyển đổi:
  Bên phát hành ký bằng OLD.
  Bên nhận đã tin OLD.

Chuẩn bị chuyển đổi:
  Bên phát hành vẫn ký bằng OLD.
  Bên nhận được cấu hình tin NEW, và vẫn tin OLD.

Sau kích hoạt:
  Bên phát hành ký mới bằng NEW.
  Bên nhận xác minh được cả NEW và các thông điệp OLD còn hợp lệ.

Kết thúc:
  Không còn thông điệp OLD cần được chấp nhận theo chính sách.
  Bên nhận loại OLD khỏi tập khóa tin cậy.
```

```mermaid
flowchart LR
    A[OLD ký, OLD được tin] --> B[Phân phối NEW, tiếp tục ký OLD]
    B --> C[Xác nhận bên nhận tin NEW và OLD]
    C --> D[Chuyển phát hành sang NEW]
    D --> E[Theo dõi khoảng chuyển tiếp]
    E --> F[Loại OLD khỏi tin cậy theo điều kiện]
```

Điểm quyết định là **phân phối và xác nhận trước khi kích hoạt**. Đưa chứng thư mới lên metadata rồi lập tức chuyển khóa có thể làm các SP dùng bản cache cũ bị lỗi.

Không mặc định mọi sản phẩm cho phép đồng thời hai khóa. Khả năng nhiều khóa phải được xác minh ở từng phía và cho đúng chức năng: xác minh chữ ký, chọn khóa ký hay giải mã.

## 5. Tính khoảng chuyển tiếp theo điều kiện thực tế

Cần tách khoảng chuẩn bị và khoảng giữ tin cậy cũ.

### 5.1. Khoảng chuẩn bị trước khi ký bằng NEW

Phải tính đến:

- Thời điểm công bố metadata/khóa mới.
- Chu kỳ bên nhận tải metadata hoặc lịch cập nhật thủ công.
- Cache tại sản phẩm, proxy hoặc lớp phân phối có liên quan.
- Thời gian triển khai đến tất cả các nút/phiên bản ứng dụng.
- Thời gian xác minh bằng một giao dịch sử dụng khóa mới trong môi trường phù hợp.

Không dùng “đã gửi email” hoặc “URL metadata đã có chứng thư” làm bằng chứng rằng mọi bên nhận đã nạp khóa mới. Cần xác nhận từ mỗi bên chịu ảnh hưởng hoặc bằng quan sát kiểm thử thích hợp.

### 5.2. Khoảng giữ OLD sau khi ngừng ký bằng OLD

Một cách biểu diễn điều kiện tối thiểu về thông điệp:

```text
Thời điểm có thể loại OLD khỏi xác minh
  phải sau thời điểm thông điệp OLD cuối cùng còn được phép chấp nhận,
  có tính đến thời hạn giao thức, độ lệch đồng hồ được phép,
  độ trễ truyền/xử lý và biên vận hành phù hợp.
```

Có thể dùng mô hình lập kế hoạch đơn giản:

```text
T_retire > T_last_old_issue + L_message + D_allowance + M_margin
```

Trong đó:

- `T_last_old_issue` là thời điểm cuối thực sự còn phát hành bằng OLD trên mọi nút và mọi luồng liên quan.
- `L_message` là thời hạn hợp lệ tối đa cần xét của thông điệp cũ theo cấu hình/profile.
- `D_allowance` bao gồm các giới hạn thời gian bổ sung cần xét như clock skew hoặc độ trễ phù hợp với triển khai.
- `M_margin` là biên vận hành đã thống nhất.

Đây là mô hình lập kế hoạch, không thay thế việc kiểm tra điều kiện hiệu lực của từng message. Cần tránh cộng trùng một độ trễ nếu nó đã được bao phủ bởi giới hạn thời gian khác trong thiết kế cụ thể.

### 5.3. Không dùng thời gian phiên ứng dụng để tính máy móc

Một SP đã chấp nhận assertion thường tạo phiên ứng dụng riêng. Phiên đó không nhất thiết cần xác minh lại assertion cũ ở mọi request. Vì vậy, phiên ứng dụng kéo dài nhiều giờ không tự có nghĩa phải giữ khóa công khai cũ đúng bằng nhiều giờ đó.

Tuy nhiên, logout và những thông điệp SAML khác cũng có thể có chữ ký. Phải kiểm kê mọi luồng còn dùng OLD, không chỉ response đăng nhập.

## 6. Ví dụ lịch chuyển đổi có điều kiện

Giả sử hai SP đều hỗ trợ nhiều khóa và đã được xác nhận hành vi cập nhật:

| Mốc minh họa | Bên phát hành | Bên nhận | Điều kiện đi tiếp |
|---|---|---|---|
| Giai đoạn chuẩn bị | Vẫn ký OLD; công bố NEW đúng mục đích | Nạp NEW, giữ OLD | Từng SP xác nhận đã nạp và kiểm thử phù hợp |
| Thời điểm chuyển T0 | Bắt đầu ký NEW | Chấp nhận NEW và OLD còn hợp lệ | Giao dịch mới thành công ở cả hai SP |
| Sau T0 | Theo dõi không còn nút ký OLD | Theo dõi lỗi và thông điệp cũ | Biết được mốc phát hành OLD cuối cùng |
| Khi đủ điều kiện | Chỉ dùng NEW | Loại OLD khỏi xác minh | Hết nhu cầu chấp nhận OLD theo chính sách |

Không có bước nào mặc định phải cách nhau đúng một ngày. Nếu một SP chỉ cập nhật thủ công và chưa hoàn tất, điều kiện chuyển đổi chưa được đáp ứng dù kế hoạch thời gian ban đầu đã đến hạn.

Trong trường hợp xoay do lộ khóa, lịch trên không còn đủ: tiếp tục tin OLD cũng tiếp tục chấp nhận chữ ký mà bên có khóa bị lộ có thể tạo.

## 7. Keycloak làm IdP: kiểm tra realm keys và tác động liên quan

Khi Keycloak phát hành SAML cho các SP, cần kiểm tra cơ chế khóa đang dùng trong realm và cấu hình của từng client.

Một số điểm phải xác nhận:

1. Khóa nào đang được chọn để ký mới cho thuật toán liên quan.
2. Khóa mới đã được đưa vào kho/provider đúng cách chưa.
3. Trạng thái hoạt động, ưu tiên và khả năng sử dụng của key provider có dẫn đến lựa chọn khóa như dự kiến không.
4. Metadata thực tế có công bố các khóa mà SP cần trong khoảng chuyển tiếp không.
5. Tất cả các nút Keycloak và đường truy cập công khai đã phản ánh cấu hình mới chưa.

Các khái niệm như khóa đang dùng ký, khóa còn được giữ để xác minh và khóa đã bị vô hiệu hóa có ý nghĩa khác nhau. Tên trường hoặc hành vi cụ thể phụ thuộc phiên bản/provider; không chỉ nhìn việc một khóa “còn trong danh sách” rồi kết luận mọi chức năng đều còn dùng được.

Đặc biệt, không giả định rằng giữ khóa ở trạng thái không dùng ký mới đồng nghĩa metadata SAML sẽ xuất đúng tập chứng thư mà mọi SP yêu cầu. Hãy tải và kiểm tra metadata thực tế, đồng thời kiểm thử khả năng chọn khóa của đối tác.

### Phạm vi ảnh hưởng có thể rộng hơn một SAML client

Nếu nhiều client sử dụng cùng vật liệu khóa ở cấp realm, đổi khóa có thể ảnh hưởng đến nhiều ứng dụng. Tùy cấu hình, các giao thức khác như OIDC cũng có thể sử dụng khóa liên quan của realm.

Cần kiểm kê trước thay đổi. Không thực hiện xoay khóa cấp realm dưới giả định chỉ một SP đang bị ảnh hưởng vì yêu cầu ban đầu đến từ SP đó.

Giữ issuer, entity ID, endpoint và mapper ổn định trong lần xoay nếu không có yêu cầu thay đổi chúng. Gộp nhiều thay đổi không liên quan làm khó xác định nguyên nhân khi có lỗi.

## 8. Keycloak xác minh khóa từ đối tác

### 8.1. SP đổi khóa ký request

Khi ứng dụng SP đổi khóa ký AuthnRequest hoặc thông điệp khác, Keycloak phải có khóa công khai mới trong cấu hình tin cậy của client theo cơ chế hỗ trợ.

Cần thống nhất:

- SP bắt đầu ký bằng NEW khi nào.
- Keycloak có hỗ trợ cùng lúc OLD và NEW theo cấu hình đang dùng không.
- Khóa được nhập thủ công hay lấy từ metadata theo cơ chế nào.
- Cách kiểm thử request ký NEW trước khi mở rộng.

### 8.2. IdP ngoài đổi khóa ký cho broker

Khi Keycloak làm SP với nguồn SAML ngoài, Identity Provider configuration cần phản ánh khóa xác minh mới của nguồn đó.

Không suy rằng nhập metadata qua URL ban đầu đồng nghĩa Keycloak tự nạp mọi thay đổi về sau đúng thời điểm. Phải xác nhận chế độ sử dụng metadata, cache và cơ chế cập nhật của phiên bản triển khai.

Nếu metadata có nhiều khóa, cần biết Keycloak và đối tác chọn khóa theo mục đích như thế nào. Một chứng thư dùng mã hóa không tự trở thành khóa ký được phép.

### 8.3. Khi một phía chỉ cho cấu hình một khóa

Không thể tạo khoảng chấp nhận song song chỉ bằng tài liệu nếu sản phẩm không hỗ trợ. Các lựa chọn cần đánh giá có thể gồm:

- Cửa sổ chuyển đổi được phối hợp chặt chẽ với tác động dịch vụ đã biết.
- Khả năng nâng cấp hoặc cấu hình được sản phẩm hỗ trợ để nhận nhiều khóa.
- Một phương án chuyển tiếp khác do nhà cung cấp hỗ trợ và được kiểm chứng.

Không tắt xác minh chữ ký để tạo “thời gian chuyển tiếp”. Cũng không tự tạo một kết nối thay thế rồi bỏ qua hệ quả liên kết tài khoản, issuer và phân quyền.

## 9. Xoay khóa mã hóa có thứ tự khác

Với assertion được mã hóa, bên gửi dùng khóa công khai của bên nhận. Bên nhận giữ khóa riêng để giải mã.

Ví dụ Keycloak mã hóa assertion cho SP:

```text
SP chuẩn bị khóa giải mã NEW.
SP công bố khóa công khai mã hóa NEW.
Keycloak cập nhật và bắt đầu mã hóa cho NEW.
SP vẫn giữ khả năng giải mã OLD trong khoảng cần thiết.
Khi không còn dữ liệu được gửi hợp lệ cho OLD, SP mới ngừng dùng OLD.
```

Nếu SP xóa khóa riêng OLD trước khi mọi bên gửi chuyển sang NEW, các response còn được mã hóa cho OLD có thể không đọc được dù chữ ký hoàn toàn hợp lệ.

Cần xác nhận:

- Bên nhận có thể giữ nhiều khóa riêng giải mã cùng lúc không.
- Bên gửi chọn chứng thư mã hóa nào khi metadata có nhiều khóa.
- Độ trễ cập nhật khiến bên gửi còn dùng OLD bao lâu.
- Dữ liệu đã được tạo nhưng đang trên đường truyền hoặc xử lý có thời hạn nào.

Giữ một khóa trong hệ thống chưa chắc sản phẩm tự thử khóa đó để giải mã; phải kiểm chứng cơ chế lựa chọn thực tế.

Với Keycloak làm broker nhận encrypted assertion, vai trò tương tự thuộc phía Keycloak. IdP ngoài phải cập nhật khóa công khai mã hóa của Keycloak, còn Keycloak cần khả năng giải mã trong khoảng chuyển tiếp được hỗ trợ.

## 10. Nhiều nút, cache và cập nhật không đồng thời

Một lần xoay có thể trông thành công ở một giao dịch nhưng vẫn lỗi ngẫu nhiên do:

- Một nút SP chưa nhận khóa mới.
- Metadata được phục vụ từ cache khác nhau.
- Một nút phát hành vẫn ký bằng OLD sau khi các nút khác đã chuyển.
- Một phiên bản ứng dụng cũ còn chạy song song.
- Một đường truy cập nội bộ và đường công khai tải metadata khác nhau.

Cần kiểm tra từ đường người dùng thực sự sử dụng, qua cân bằng tải và các vùng triển khai liên quan. Bằng chứng nên cho thấy tập khóa và kết quả xác minh nhất quán, không chỉ một ảnh chụp cấu hình.

Không đếm thời gian nghỉ OLD từ lúc quản trị viên bấm lưu nếu chưa biết mọi nút đã ngừng phát hành OLD.

## 11. Runbook xoay khóa có kế hoạch

### Trước thay đổi

- Kiểm kê issuer/entity ID, các SP/IdP, loại khóa và mọi thông điệp liên quan.
- Xác nhận khả năng nhiều khóa của từng phía.
- Ghi fingerprint công khai và định danh OLD/NEW theo cách kiểm kê thống nhất.
- Ghi cơ chế cập nhật metadata, cache, thời hạn thông điệp và clock skew.
- Xác định tiêu chí thành công, điều kiện dừng và cách khôi phục.
- Chuẩn bị cấu hình được bảo vệ và kiểm thử trên môi trường phù hợp.

### Chuẩn bị tin cậy NEW

Phân phối khóa công khai hoặc metadata đã được xác nhận. Yêu cầu bằng chứng rằng các bên nhận đã nạp NEW. Khi metadata được ký, cần bảo đảm khóa ký metadata và quy trình thiết lập tin cậy cho nó cũng được xử lý đúng.

Không dùng chính một khóa chưa được tin cậy làm bằng chứng duy nhất để tuyên bố rằng nó là khóa thay thế hợp lệ.

### Kích hoạt và theo dõi

Chuyển phát hành theo kế hoạch, thực hiện các giao dịch canary cho client/provider quan trọng và theo dõi lỗi chữ ký, lỗi giải mã, lỗi key selection. Đo tỷ lệ lỗi so với đường cơ sở và xác định client/nút bị ảnh hưởng.

### Kết thúc chuyển tiếp

Chỉ loại OLD khi các điều kiện về phát hành cũ, thời hạn thông điệp và xác nhận bên liên quan đã thỏa mãn. Cập nhật metadata, cấu hình tĩnh, kiểm kê và cách lưu trữ vật liệu khóa theo chính sách.

Bản sao cấu hình hoặc backup chứa khóa riêng cũng thuộc phạm vi bảo vệ và lưu giữ. Không chỉ xóa một mục trên giao diện rồi cho rằng mọi bản sao khóa đã biến mất.

## 12. Rollback cần được thiết kế trước

Trong lần xoay định kỳ không có dấu hiệu lộ khóa, một phương án khôi phục có thể là quay lại ký OLD nếu:

- OLD vẫn được bảo vệ và còn được phép dùng.
- Các bên nhận vẫn tin OLD.
- Cấu hình cũ có thể được phục hồi nhất quán.
- Không có thay đổi khác khiến giao thức hoặc tài khoản không tương thích.

Đây không phải cam kết rằng luôn có thể rollback. Nếu các đối tác đã loại OLD khỏi tin cậy, chỉ đổi lại khóa tại Keycloak có thể gây lỗi diện rộng.

Với khóa bị lộ hoặc bị nghi ngờ nghiêm trọng, không dùng rollback để tiếp tục tin hoặc ký bằng OLD chỉ nhằm khôi phục khả năng đăng nhập. Cần kích hoạt quy trình ứng cứu và cập nhật tin cậy theo mức độ sự cố.

## 13. Xoay do lộ khóa khác với xoay định kỳ

Khoảng chuyển tiếp dài giúp duy trì tương thích khi khóa cũ vẫn an toàn. Khi khóa riêng ký bị lộ, giữ OLD trong tập tin cậy cũng giữ khả năng chấp nhận thông điệp giả được tạo bằng khóa đó.

Quy trình khẩn cấp cần đánh giá:

1. Phạm vi issuer/client/provider và giao thức dùng khóa.
2. Khả năng ngừng tin OLD nhanh ở mọi bên nhận.
3. Việc phân phối NEW qua kênh xác thực độc lập đáng tin cậy.
4. Phiên hoặc quyền có thể đã được tạo từ thông điệp giả.
5. Tác động dịch vụ nếu một số đối tác chưa cập nhật.
6. Nguyên nhân lộ khóa và cách khắc phục quản lý khóa.

Đổi chứng thư không tự xóa phiên ứng dụng đã được tạo từ trước. Cần xử lý phiên và sự cố danh tính theo phạm vi ảnh hưởng, không chỉ sửa metadata.

Khóa riêng giải mã bị lộ có hệ quả khác: dữ liệu mã hóa mà bên tấn công có thể thu thập và giải mã cần được đánh giá. Phân biệt hai loại sự cố để chọn hành động phù hợp.

## 14. Ma trận kiểm chứng cho lần xoay

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| Trước chuyển, message ký OLD | Mọi bên nhận dự kiến vẫn xác minh được |
| Sau phân phối, kiểm thử message ký NEW | Mọi bên nhận đã nạp NEW và chấp nhận theo đúng hợp đồng |
| Trong chuyển tiếp, message OLD còn hợp lệ | Được xử lý theo chính sách nếu OLD vẫn được tin |
| Sau loại OLD, message dùng OLD | Không còn được chấp nhận chỉ vì trước đây từng tin |
| Message NEW nhưng audience sai | Bị từ chối; xoay khóa không làm mất kiểm tra khác |
| Metadata có nhiều khóa | Mỗi bên chọn đúng khóa và đúng mục đích sử dụng |
| Một nút chưa cập nhật | Kiểm thử/giám sát phát hiện sự không đồng nhất |
| Assertion mã hóa cho OLD trong giai đoạn được phép | Bên nhận còn giải mã được nếu mô hình chuyển tiếp hỗ trợ |
| Assertion mã hóa cho NEW | Giải mã thành công và tiếp tục kiểm tra chữ ký/ngữ cảnh |
| Logout có chữ ký sau chuyển | Luồng hoạt động với khóa và chính sách mới |
| Rollback định kỳ được phép | Khôi phục đúng trên các bên liên quan theo kế hoạch |
| Khóa cũ bị lộ | Không kéo dài tin cậy cũ như một khoảng grace thông thường |

Báo cáo nên ghi fingerprint công khai, phía đã cập nhật, thời điểm, kết quả và lỗi liên quan. Không đính kèm khóa riêng hoặc assertion chứa dữ liệu người dùng thật khi không cần thiết.

## 15. Chẩn đoán lỗi trong thời gian chuyển đổi

| Triệu chứng | Giả thuyết ưu tiên |
|---|---|
| Chỉ một số SP lỗi chữ ký | SP chưa nhận NEW, pin chứng thư cũ hoặc cache chưa hết |
| Lỗi ngẫu nhiên cùng một SP | Nhiều nút có tập khóa khác nhau hoặc rollout chưa đồng nhất |
| Đọc metadata thấy NEW nhưng SP vẫn lỗi | SP không tự cập nhật, chưa nạp lại hoặc chọn sai key usage |
| Chữ ký đúng nhưng không giải mã được | Xoay khóa mã hóa và khóa riêng giải mã chưa đồng bộ |
| Đổi chứng thư cùng khóa mà vẫn lỗi | Sản phẩm có thể pin toàn bộ chứng thư/fingerprint hoặc áp dụng chính sách khác |
| Đăng nhập được nhưng logout lỗi | Chưa kiểm kê chính sách chữ ký/khóa của luồng logout |
| Sau rollback vẫn lỗi | Bên nhận đã bỏ OLD hoặc cấu hình không được phục hồi đồng thời |
| HTTPS lỗi sau một thay đổi khác | Kiểm tra chứng thư TLS riêng, không kết luận là chữ ký SAML |

Không tắt xác minh chữ ký hoặc chấp nhận mọi chứng thư do message mang theo để giảm lỗi trong khoảng chuyển tiếp. Cần sửa việc phân phối, nạp và lựa chọn khóa đúng nguồn tin cậy.

Một lần xoay hoàn tất khi mọi bên liên quan đã phát hành, xác minh hoặc giải mã bằng cấu hình mới theo hợp đồng, thông điệp cũ được xử lý đúng trong thời hạn và khóa cũ được loại khỏi sử dụng theo điều kiện đã xác nhận. Khoảng chuyển tiếp phải được thiết kế bằng dữ liệu về hệ thống thực tế, với chính sách khác nhau cho thay đổi định kỳ và sự cố lộ khóa.