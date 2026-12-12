# Thay đổi kho tin cậy khi đổi CA gốc hoặc CA trung gian

Kho tin cậy (trust store) xác định những điểm tin cậy mà một hệ thống chấp nhận khi xác minh chứng chỉ số. Khi tổ chức thay CA gốc (Root CA) hoặc CA trung gian (Intermediate CA), thay đổi không chỉ là cài một chứng chỉ mới. Nó có thể ảnh hưởng đến khả năng xây dựng đường dẫn chứng chỉ, quyết định xác thực, các dịch vụ đang hoạt động và phạm vi các tổ chức được tin cậy.

Một thay đổi kho tin cậy cần được quản lý như một thay đổi bảo mật có kế hoạch: xác định mục tiêu và phạm vi, lập danh mục phụ thuộc, phân biệt trust anchor với chứng chỉ trung gian, phân phối cấu hình qua kênh đáng tin cậy, kiểm thử các đường dẫn trước khi chuyển đổi và theo dõi kết quả sau triển khai. Việc gỡ một CA cũ chỉ an toàn khi các hệ thống và chứng chỉ còn phụ thuộc vào nó đã được xử lý.

Bài học này giải thích cách thay đổi trust store khi thay Root CA hoặc Intermediate CA, cách lập kế hoạch chuyển tiếp, quản lý ký chéo, xử lý thu hồi và kiểm thử khả năng tương thích. Các nguyên tắc áp dụng chung cho mọi hệ thống xác thực và độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Kho tin cậy và trust anchor

Kho tin cậy là tập hợp các điểm tin cậy được một bên xác minh sử dụng. Trong PKI X.509, một trust anchor thường là khóa công khai của CA cùng các thuộc tính cần thiết để xác định điểm bắt đầu tin cậy. Nhiều hệ thống biểu diễn trust anchor bằng chứng chỉ CA gốc tự ký, nhưng về mặt logic, niềm tin xuất phát từ việc tổ chức chủ động cài đặt hoặc phê duyệt điểm tin cậy đó.

Cần phân biệt ba loại dữ liệu:

- **Trust anchor:** điểm bắt đầu mà bên xác minh chấp nhận theo chính sách của mình.
- **Chứng chỉ CA trung gian:** chứng chỉ nối giữa chứng chỉ đích và trust anchor. Nó thường được gửi cùng chuỗi hoặc tìm từ nguồn chứng chỉ được phép.
- **Chứng chỉ đích (leaf/end-entity):** chứng chỉ của máy chủ, người dùng, thiết bị hoặc dịch vụ cần xác minh.

Một trust store có thể chứa các trust anchor, trong khi một kho chứng chỉ hoặc bộ nhớ đệm khác giữ intermediate để hỗ trợ xây dựng đường dẫn. Một số triển khai lưu nhiều loại chứng chỉ trong cùng một cấu trúc, nhưng ý nghĩa và mức tin cậy vẫn phải được phân biệt bằng chính sách.

**Không nên đưa mọi Intermediate CA vào danh sách trust anchor chỉ để khắc phục lỗi thiếu chuỗi.** Việc nâng một CA trung gian thành điểm tin cậy có thể bỏ qua một phần đường dẫn và mở rộng phạm vi tin cậy. Nếu vấn đề chỉ là thiếu chứng chỉ trung gian, hãy phân phối intermediate phù hợp hoặc sửa cơ chế xây dựng đường dẫn.

### Ví dụ cấu trúc

```text
Trust store của bên xác minh
  +-- Root CA A (trust anchor)
  +-- Root CA B (trust anchor mới, trong giai đoạn chuyển tiếp)

Đường dẫn chứng chỉ:
  Chứng chỉ dịch vụ
       |
       v
  Intermediate CA
       |
       v
  Root CA A hoặc Root CA B
```

Một chứng chỉ chỉ được chấp nhận nếu đường dẫn xây dựng được đến một trust anchor phù hợp và vượt qua các kiểm tra về chữ ký, thời hạn, mục đích, ràng buộc CA, chính sách và trạng thái thu hồi. Có chứng chỉ trong kho không đồng nghĩa mọi chứng chỉ liên quan đều được tin cậy cho mọi mục đích.

## 2. Vì sao phải thay đổi kho tin cậy?

Các thay đổi có thể xuất phát từ nhiều nguyên nhân:

- Root CA sắp hết hạn, cần thay bằng root mới.
- Khóa riêng của CA có nguy cơ bị lộ hoặc đã bị xâm phạm.
- Thuật toán hoặc tham số của CA cũ không còn được chấp nhận.
- Tổ chức thay đổi mô hình PKI, nhà cung cấp hoặc đơn vị phát hành.
- Cần kết nối một miền tin cậy mới.
- CA trung gian được thay thế, chia tách hoặc chuyển sang một root khác.
- Một CA không còn đáp ứng chính sách hoặc không còn được phép phát hành.
- Tổ chức thu hẹp phạm vi tin cậy, loại bỏ CA không còn cần thiết.

Không phải mọi thay đổi CA đều yêu cầu sửa trust store. Nếu Intermediate CA mới được ký bởi Root CA đã được tin cậy, và các chứng chỉ được phát hành phù hợp với chính sách hiện tại, bên xác minh có thể chỉ cần nhận được intermediate mới để xây dựng đường dẫn. Ngược lại, nếu chuỗi mới kết thúc ở Root CA chưa được tin cậy, trust anchor mới phải được phân phối và phê duyệt trước khi hệ thống có thể chấp nhận đường dẫn đó.

## 3. Phân biệt thay Root CA và thay Intermediate CA

Hai loại thay đổi có mức ảnh hưởng khác nhau.

| Nội dung | Thay Root CA | Thay Intermediate CA |
|---|---|---|
| Vai trò | Thay đổi điểm tin cậy gốc | Thay đổi CA nằm trong đường dẫn |
| Ảnh hưởng chính | Các hệ thống phải tin root mới hoặc ngừng tin root cũ | Các đường dẫn qua intermediate cũ/mới phải được cập nhật |
| Trust store | Thường cần thêm hoặc gỡ trust anchor | Thường không cần thêm intermediate thành trust anchor nếu root vẫn giữ nguyên |
| Phụ thuộc | Có thể ảnh hưởng rộng đến nhiều CA và dịch vụ | Thường giới hạn trong các nhánh do intermediate quản lý |
| Chuyển tiếp | Thường cần giai đoạn tin cậy đồng thời hoặc phương án chuyển đổi có kiểm soát | Có thể triển khai intermediate mới song song và chuyển dần chứng chỉ cuối |
| Rủi ro | Mất khả năng xác minh trên diện rộng hoặc mở rộng tin cậy ngoài dự kiến | Chuỗi thiếu, sai mục đích, sai ràng buộc hoặc CA cũ vẫn được dùng |
| Điều kiện gỡ bỏ | Tất cả phụ thuộc hợp lệ đã chuyển và có quyết định kết thúc | Không còn chứng chỉ hoặc dịch vụ hợp lệ phụ thuộc intermediate cũ |

### Thay Root CA

Root CA là trust anchor của nhiều đường dẫn. Khi thay root, các bên xác minh phải được cập nhật để chấp nhận root mới nếu chứng chỉ mới sẽ được xác minh qua root đó. Root cũ chỉ nên bị gỡ khi các phụ thuộc còn hợp lệ đã chuyển đổi hoặc có kế hoạch xử lý rõ ràng.

### Thay Intermediate CA

Intermediate CA thường không phải trust anchor. Nếu intermediate mới được ký bởi root đã có trong trust store, hệ thống có thể tiếp tục tin cậy theo cùng root mà không cần thêm một trust anchor. Việc cần làm thường là phân phối chứng chỉ intermediate, phát hành lại hoặc thay chứng chỉ cuối, kiểm tra đường dẫn và ngừng sử dụng intermediate cũ đúng thời điểm.

Nếu intermediate mới được ký bởi một root mới, thay đổi thực tế bao gồm cả thay đổi miền tin cậy. Khi đó cần đánh giá và phân phối trust anchor mới như một phần của kế hoạch thay Root CA.

## 4. Xác định chính xác điều gì đang thay đổi

Trước khi sửa trust store, hãy phân biệt các trường hợp thường bị gọi chung là “đổi CA”:

1. **Gia hạn chứng chỉ CA, giữ nguyên cặp khóa:** chứng chỉ CA mới có thể có thời hạn và serial mới nhưng dùng cùng khóa công khai. Đường dẫn và cách nhận diện có thể khác tùy hệ thống; vẫn cần xác minh issuer, chữ ký, thuộc tính và chính sách.
2. **Thay chứng chỉ CA và thay cặp khóa:** khóa công khai mới làm thay đổi quan hệ mật mã. Chứng chỉ CA cấp dưới hoặc chứng chỉ cuối có thể cần được cấp lại.
3. **Thay Intermediate CA bằng CA khác dưới cùng root:** trust anchor có thể giữ nguyên, nhưng cần thay các đường dẫn và chứng chỉ phụ thuộc.
4. **Thay Root CA bằng root mới:** cần phân phối trust anchor mới và chuyển các nhánh phát hành sang root mới.
5. **Thêm một miền tin cậy độc lập:** trust store mở rộng để chấp nhận thêm root, không nhất thiết thay thế root hiện tại.
6. **Thu hồi do sự cố:** cần vô hiệu hóa niềm tin hoặc chứng chỉ bị ảnh hưởng theo mức khẩn cấp, không thể áp dụng quy trình chuyển đổi thông thường nếu khóa CA đã bị xâm phạm.

Mỗi trường hợp có phương án khác nhau. Đặc biệt, gia hạn chứng chỉ CA nhưng giữ nguyên khóa không tương đương với thay khóa CA. Cần đối chiếu Subject, Issuer, public key, SKI/AKI, serial, thời hạn, Basic Constraints, Key Usage, Name Constraints và Certificate Policies để xác định tác động.

## 5. Lập danh mục phụ thuộc trước khi chuyển đổi

Không thể lập kế hoạch an toàn nếu không biết những hệ thống nào đang dựa vào CA cũ. Danh mục phụ thuộc nên bao gồm:

- Root và Intermediate CA đang được tin cậy hoặc sử dụng.
- Chứng chỉ cuối đang còn hiệu lực và CA đã phát hành chúng.
- Các dịch vụ, endpoint, thiết bị, người dùng và workload sử dụng chứng chỉ.
- Các ứng dụng có trust store riêng hoặc cơ chế pinning.
- Các bên đối tác và hệ thống bên ngoài phụ thuộc vào CA.
- Các môi trường phát triển, thử nghiệm, sản xuất, dự phòng và khôi phục.
- Các hệ thống ngoại tuyến hoặc ít được cập nhật.
- Nguồn phân phối intermediate và cơ chế xây dựng đường dẫn.
- Quy trình kiểm tra CRL, OCSP hoặc nguồn trạng thái thu hồi khác.
- Chủ sở hữu nghiệp vụ, nhóm vận hành và đầu mối sự cố.

Không nên chỉ quét các máy chủ đang hoạt động rồi kết luận đã tìm thấy mọi phụ thuộc. Chứng chỉ có thể nằm trong thiết bị ngoại tuyến, bản sao dự phòng, môi trường khôi phục, dịch vụ bên thứ ba hoặc ứng dụng có kho tin cậy độc lập.

### Phân loại phụ thuộc

Có thể phân loại theo mức độ quan trọng:

| Nhóm | Đặc điểm | Cách xử lý |
|---|---|---|
| Quan trọng | Xác thực giao dịch, quản trị, dịch vụ cốt lõi | Có chủ sở hữu, kiểm thử tích hợp, kế hoạch chuyển đổi và khôi phục |
| Nội bộ thông thường | Dịch vụ nội bộ và thiết bị được quản lý | Cập nhật theo nhóm, theo dõi lỗi và thời hạn |
| Bên ngoài | Đối tác, khách hàng, nhà cung cấp | Thông báo trước, cung cấp hướng dẫn và cửa sổ chuyển đổi |
| Ngoại tuyến / hạn chế cập nhật | Thiết bị cũ, hệ thống đóng hoặc môi trường dự phòng | Lập kế hoạch phân phối riêng và xác minh bằng chứng cập nhật |
| Không rõ chủ sở hữu | Tài sản cũ hoặc chứng chỉ không có hồ sơ | Điều tra, không tự ý xóa trust anchor trước khi đánh giá |

Một CA cũ còn trong trust store có thể vẫn được sử dụng bởi hệ thống mà tổ chức không biết. Đây là lý do cần đối soát trước khi gỡ bỏ.

## 6. Quy trình thay Root CA theo giai đoạn

Với thay Root CA thông thường, phương án an toàn thường là chuyển tiếp có kiểm soát. Một kế hoạch tổng quát gồm:

### Giai đoạn 1: Chuẩn bị Root CA mới

- Phê duyệt mục tiêu, thuật toán, tham số, thời hạn và phạm vi phát hành.
- Thiết lập quy trình bảo vệ khóa root, phân tách nhiệm vụ và kiểm soát hoạt động ký.
- Phát hành chứng chỉ root và các intermediate theo cấu trúc đã phê duyệt.
- Xác minh chứng chỉ root và khóa công khai qua kênh độc lập, đáng tin cậy.
- Chuẩn bị metadata, fingerprint, chính sách và hướng dẫn phân phối.

Không được coi một tệp root tải từ nguồn bất kỳ là đáng tin chỉ vì nó tự ký hợp lệ. Fingerprint hoặc khóa công khai phải được xác minh qua kênh đã được phê duyệt.

### Giai đoạn 2: Phân phối trust anchor mới

- Thêm Root CA mới vào các trust store mục tiêu theo quy trình quản lý thay đổi.
- Giữ Root CA cũ trong giai đoạn chuyển tiếp nếu còn chứng chỉ hợp lệ phụ thuộc nó.
- Kiểm tra cấu hình thực tế sau phân phối, không chỉ dựa vào trạng thái công cụ triển khai.
- Xác nhận các ứng dụng có trust store riêng đã được cập nhật.
- Kiểm tra các nhóm thiết bị ngoại tuyến và hệ thống dự phòng.

### Giai đoạn 3: Chuyển phát hành sang root mới

- Cấp intermediate mới dưới Root CA mới.
- Cấp mới hoặc thay thế dần chứng chỉ cuối theo kế hoạch.
- Cập nhật chuỗi chứng chỉ tại các dịch vụ và endpoint.
- Kiểm tra đường dẫn đến Root CA mới trên các nhóm bên xác minh đại diện.
- Theo dõi lỗi xác thực, lỗi xây dựng đường dẫn và lỗi trạng thái thu hồi.

### Giai đoạn 4: Xác nhận chuyển đổi

- Đối soát chứng chỉ đang hoạt động và các bên dựa vào chứng chỉ.
- Xác minh không còn dịch vụ quan trọng phụ thuộc Root CA cũ.
- Kiểm tra cả môi trường dự phòng, khôi phục và hệ thống ngoại tuyến.
- Đánh giá các chứng chỉ còn hiệu lực nhưng chưa chuyển.
- Có xác nhận của chủ sở hữu hệ thống và người chịu trách nhiệm PKI.

### Giai đoạn 5: Gỡ Root CA cũ

- Phê duyệt thời điểm gỡ bỏ dựa trên bằng chứng chuyển đổi.
- Gỡ Root CA cũ khỏi các trust store theo phạm vi đã xác định.
- Xác minh kết quả gỡ bỏ và kiểm tra các ứng dụng có kho tin cậy riêng.
- Theo dõi các lỗi xuất hiện sau khi gỡ.
- Lưu hồ sơ thay đổi và phương án xử lý các tài sản còn sót.

Không nên đặt thời hạn gỡ bỏ chỉ dựa trên ngày phát hành root mới. Thời điểm phải dựa trên phụ thuộc thực tế và mức rủi ro chấp nhận được.

## 7. Thay Intermediate CA dưới cùng một Root CA

Khi thay Intermediate CA mà root không đổi, quy trình có thể đơn giản hơn nhưng vẫn cần quản lý chuỗi chứng chỉ.

Một tình huống điển hình:

```text
Trước:
Root CA A (được tin cậy)
   |
   +-- Intermediate CA cũ
          |
          +-- Chứng chỉ dịch vụ 1
          +-- Chứng chỉ thiết bị 2

Sau:
Root CA A (giữ nguyên)
   |
   +-- Intermediate CA mới
          |
          +-- Chứng chỉ dịch vụ mới
          +-- Chứng chỉ thiết bị mới
```

Các bước chính:

1. Xác định lý do thay intermediate: hết hạn, thay khóa, thay phạm vi, thay chính sách hoặc sự cố.
2. Xác minh intermediate mới được Root CA A ký và đáp ứng Basic Constraints, Key Usage, Path Length, Name Constraints và chính sách.
3. Phân phối intermediate mới đến các thành phần cần xây dựng đường dẫn, hoặc bảo đảm nó được gửi trong chuỗi chứng chỉ theo giao thức.
4. Phát hành mới hoặc thay thế chứng chỉ cuối theo profile đã phê duyệt.
5. Kiểm thử đường dẫn từ chứng chỉ cuối qua intermediate mới đến Root CA A.
6. Theo dõi các dịch vụ còn dùng intermediate cũ.
7. Ngừng phát hành qua intermediate cũ và xử lý các chứng chỉ còn phụ thuộc.
8. Thu hồi intermediate cũ nếu có căn cứ và theo chính sách; xác minh trạng thái thu hồi được các bên dựa vào chứng chỉ xử lý đúng.

Nếu intermediate cũ bị xâm phạm, cần áp dụng quy trình ứng phó sự cố. Có thể phải ngừng sử dụng và thu hồi nhanh, thay vì duy trì giai đoạn song song dài. Việc giữ một intermediate bị xâm phạm chỉ để tương thích có thể duy trì một đường dẫn không còn đáng tin.

### Không thêm intermediate thành trust anchor theo thói quen

Nếu root vẫn được tin và intermediate mới được ký hợp lệ bởi root đó, bên xác minh thường có thể xây dựng đường dẫn qua intermediate. Thêm intermediate trực tiếp thành trust anchor có thể làm thay đổi chính sách xác minh, giảm các ràng buộc được kế thừa từ CA cấp trên và mở rộng phạm vi tin cậy. Chỉ thực hiện khi mô hình tin cậy có chủ đích, được đánh giá và phê duyệt.

## 8. Ký chéo và giai đoạn tin cậy song song

Ký chéo (cross-signing) có thể hỗ trợ chuyển đổi khi các hệ thống chưa cùng tin một Root CA. Một CA có thể có các chứng chỉ khác nhau, cùng Subject và khóa công khai nhưng được ký bởi các root khác nhau. Nhờ đó, một số bên có thể xây dựng đường dẫn qua root cũ, trong khi bên khác đi qua root mới.

```text
              Root A (trust anchor cũ)
                    |
                    | ký chứng chỉ CA-X-A
                    v
              CA X / khóa công khai Kx
                    ^
                    | ký chứng chỉ CA-X-B
                    |
              Root B (trust anchor mới)
                    |
                    +-- có thể là đường dẫn khác
```

Ký chéo có thể hữu ích khi:

- Một số thiết bị chưa nhận Root CA mới.
- Đối tác cần thời gian cập nhật trust store.
- Tổ chức chuyển đổi dần giữa hai miền PKI.
- Một CA cần duy trì khả năng xác minh trong các môi trường có trust anchor khác nhau.

Tuy nhiên, ký chéo không tự khiến Root A và Root B trở thành trust anchor của nhau trong mọi hệ thống. Bên xác minh vẫn cần có trust anchor phù hợp và phải xác thực đường dẫn theo chính sách.

Một số lưu ý:

- Xác định rõ chứng chỉ cross-signed nào được phân phối và cho nhóm bên xác minh nào.
- Kiểm tra thuật toán, thời hạn, Name Constraints, Certificate Policies và giới hạn CA trên từng đường dẫn.
- Không giữ các đường dẫn chuyển tiếp lâu hơn nhu cầu.
- Xác định cách loại bỏ chứng chỉ cross-signed khi quá trình chuyển đổi kết thúc.
- Kiểm thử hành vi xây dựng đường dẫn của các bên xác minh khác nhau.

Có nhiều đường dẫn không đảm bảo mọi implementation sẽ chọn cùng một đường dẫn. Một bên có thể chọn đường dẫn cũ, bên khác chọn đường dẫn mới. Cần kiểm thử trên các nhóm hệ thống thực tế và ghi nhận đường dẫn được chọn.

## 9. Xác minh tính toàn vẹn và tính xác thực của thay đổi trust store

Trust store là cấu hình bảo mật có ảnh hưởng rộng. Nếu kẻ tấn công có thể thêm một root giả hoặc thay đổi một trust anchor, họ có thể khiến hệ thống chấp nhận chứng chỉ do CA đó phát hành.

Do đó, quy trình cập nhật phải bảo vệ cả nội dung và kênh phân phối:

- Chỉ nhận trust anchor từ nguồn được tổ chức phê duyệt.
- Xác minh fingerprint hoặc khóa công khai qua một kênh độc lập.
- Phê duyệt thay đổi bởi người có thẩm quyền; với root quan trọng, cân nhắc phê duyệt nhiều bên.
- Phân phối cấu hình qua kênh có xác thực và bảo vệ tính toàn vẹn.
- Giới hạn quyền thêm, xóa hoặc thay đổi trust anchor.
- Ghi nhật ký ai phê duyệt, ai triển khai, thời điểm và phạm vi.
- Kiểm tra cấu hình sau triển khai bằng cách đọc lại trạng thái thực tế và đối chiếu với bản đã phê duyệt.

Không được xác minh root mới chỉ bằng cách tải root đó từ cùng một kênh chưa được tin cậy rồi kiểm tra chữ ký tự ký. Cần một kênh tin cậy độc lập, chẳng hạn quy trình phân phối đã được phê duyệt hoặc xác nhận fingerprint qua đầu mối có thẩm quyền.

### Quản lý phiên bản trust bundle

Khi tổ chức phân phối một tập trust anchor, nên có phiên bản hoặc mã định danh cấu hình để biết hệ thống nào đã nhận bản nào. Hồ sơ nên ghi:

- Mã phiên bản trust bundle.
- Danh sách trust anchor được phê duyệt.
- Fingerprint hoặc định danh khóa công khai.
- Mục đích và phạm vi áp dụng.
- Ngày phê duyệt và ngày hiệu lực.
- Người phê duyệt và người triển khai.
- Trạng thái triển khai theo nhóm hệ thống.

Việc quản lý phiên bản giúp phát hiện hệ thống chưa cập nhật, cập nhật nhầm hoặc còn giữ root đã bị loại bỏ.

## 10. Chính sách thu hồi và trường hợp thay đổi khẩn cấp

Thay đổi định kỳ và ứng phó sự cố có yêu cầu khác nhau.

### Thay đổi theo kế hoạch

Với root sắp hết hạn hoặc intermediate được thay thế có kế hoạch, có thể duy trì song song trong thời gian chuyển tiếp. Mục tiêu là không làm gián đoạn dịch vụ và có đủ thời gian cập nhật các bên phụ thuộc.

### Thay đổi khẩn cấp

Nếu khóa riêng của CA bị xâm phạm hoặc CA phát hành sai chứng chỉ nghiêm trọng, việc tiếp tục tin CA đó có thể gây rủi ro lớn. Kế hoạch cần ưu tiên:

1. Xác nhận phạm vi và mức độ sự cố.
2. Ngừng hoặc hạn chế hoạt động phát hành của CA bị ảnh hưởng.
3. Thu hồi chứng chỉ CA hoặc chứng chỉ liên quan theo thẩm quyền.
4. Cập nhật trạng thái thu hồi và trust store theo chính sách khẩn cấp.
5. Phát hành CA thay thế và chứng chỉ mới khi môi trường đã được đánh giá.
6. Xác định các hệ thống chưa nhận cập nhật và áp dụng biện pháp giảm thiểu.
7. Theo dõi sự cố xác thực và bằng chứng lạm dụng.

Nếu Root CA bị xâm phạm, ảnh hưởng có thể lan rộng đến mọi đường dẫn dựa trên root đó. Chỉ thu hồi một intermediate có thể không đủ nếu khóa root hoặc quá trình ký root đã bị kiểm soát. Cần đánh giá toàn bộ miền tin cậy và các trust anchor có liên quan.

### Khi không truy cập được nguồn thu hồi

Các bên xác minh có thể không lấy được CRL hoặc OCSP do lỗi mạng, cấu hình hoặc nguồn trạng thái. Chính sách phải xác định cách xử lý rõ ràng: từ chối, dùng dữ liệu trạng thái còn trong thời hạn cho phép, hoặc áp dụng phương án dự phòng được phê duyệt. Không được tự động coi “không kiểm tra được” là “không bị thu hồi”.

## 11. Kiểm thử trước, trong và sau khi cập nhật

Không nên chỉ kiểm tra rằng root mới đã xuất hiện trong kho tin cậy. Cần xác minh các đường dẫn và mục đích sử dụng thực tế.

| Trường hợp | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Root mới được thêm | Trust store chứa root mới, chứng chỉ có đường dẫn hợp lệ đến root đó | Xác thực thành công theo chính sách |
| Root cũ và mới cùng tồn tại | Chứng chỉ cũ và mới đều còn hợp lệ | Mỗi đường dẫn được chấp nhận đúng theo chính sách chuyển tiếp |
| Root cũ bị gỡ | Chứng chỉ mới dùng root mới | Chứng chỉ mới vẫn xác minh thành công |
| Chứng chỉ cũ phụ thuộc root đã gỡ | Chứng chỉ chỉ có đường dẫn đến root cũ | Bị từ chối nếu không có đường dẫn thay thế hợp lệ |
| Thiếu Intermediate CA mới | Root có trong trust store nhưng intermediate không có sẵn | Không xây dựng được đường dẫn trừ khi có nguồn intermediate hợp lệ khác |
| Intermediate mới dưới root cũ | Root không thay đổi, intermediate mới hợp lệ | Xác thực được khi chuỗi đầy đủ và chính sách phù hợp |
| Intermediate bị thu hồi | Đường dẫn đi qua intermediate đã bị thu hồi | Bị xử lý theo chính sách thu hồi |
| Intermediate sai mục đích | Key Usage, EKU hoặc ràng buộc không phù hợp | Đường dẫn hoặc chứng chỉ đích bị từ chối |
| Root giả hoặc fingerprint không khớp | Cấu hình được đề xuất khác bản đã phê duyệt | Không triển khai; cảnh báo và điều tra |
| Ứng dụng có trust store riêng | Kho tin cậy chung đã cập nhật nhưng ứng dụng chưa cập nhật | Phát hiện chênh lệch và cập nhật đúng phạm vi |
| Hệ thống ngoại tuyến | Không nhận bản trust bundle mới | Ghi nhận chưa cập nhật và xử lý theo kế hoạch |
| Nguồn CRL/OCSP không khả dụng | Không lấy được trạng thái mới | Áp dụng đúng chính sách fail-closed hoặc dự phòng đã phê duyệt |
| Khôi phục từ bản sao lưu | Hệ thống phục hồi cấu hình trust store cũ | Phát hiện phiên bản cũ và cập nhật lại trước khi phục vụ |
| Có nhiều đường dẫn | Chứng chỉ có đường dẫn qua root cũ và mới | Đường dẫn được chọn phù hợp với trust anchor và chính sách |

### Kiểm thử theo nhóm đại diện

Nên chọn các hệ thống đại diện cho các nhóm khác nhau:

- Ứng dụng dùng kho tin cậy chung.
- Ứng dụng có trust store riêng.
- Hệ thống có cơ chế pinning hoặc danh sách CA cho phép.
- Thiết bị không thường xuyên kết nối mạng.
- Hệ thống dự phòng và môi trường khôi phục.
- Đối tác bên ngoài có lịch cập nhật độc lập.

Một thay đổi có thể thành công trên một nhóm nhưng thất bại ở nhóm khác vì trust store, cơ chế xây dựng đường dẫn hoặc chính sách khác nhau.

## 12. Kế hoạch quay lui và giới hạn của rollback

Rollback phải được thiết kế trước khi triển khai. Tuy nhiên, quay lui không phải lúc nào cũng có nghĩa khôi phục nguyên trạng.

Với thay đổi định kỳ, có thể giữ root cũ trong giai đoạn chuyển tiếp để quay lại nếu phát hiện lỗi. Nếu root mới được thêm nhưng chưa được dùng để phát hành, việc gỡ root mới có thể tương đối đơn giản. Nếu chứng chỉ mới đã được phát hành và triển khai, rollback cần tính đến các dịch vụ đang sử dụng chúng.

Với sự cố khóa bị xâm phạm, **không được khôi phục niềm tin vào CA bị xâm phạm chỉ để làm dịch vụ hoạt động trở lại**. Cần dùng CA thay thế, phát hành chứng chỉ mới và khôi phục dịch vụ theo đường dẫn tin cậy.

Một kế hoạch rollback nên ghi:

- Điều kiện kích hoạt và người có quyền quyết định.
- Trust bundle hoặc cấu hình phiên bản trước.
- Hệ thống và chứng chỉ bị ảnh hưởng.
- Tác động khi gỡ root mới hoặc khôi phục root cũ.
- Cách tránh đưa lại trust anchor đã bị thu hồi hoặc bị xâm phạm.
- Cách xác minh trạng thái sau rollback.
- Thông tin liên lạc và trách nhiệm của các bên phụ thuộc.

Rollback cần được kiểm thử ở môi trường phù hợp trước khi thay đổi diện rộng. Bản sao lưu trust store phải được bảo vệ vì nó có thể chứa cấu hình tin cậy đã lỗi thời.

## 13. Giám sát sau chuyển đổi

Sau khi triển khai, cần theo dõi ít nhất:

- Tỷ lệ xác thực thành công và thất bại theo nhóm hệ thống.
- Lỗi xây dựng đường dẫn, thiếu intermediate hoặc không tìm thấy issuer.
- Lỗi xác thực đường dẫn như chữ ký, thời hạn, Name Constraints, EKU hoặc Certificate Policies.
- Lỗi truy cập CRL/OCSP và trạng thái thu hồi.
- Các hệ thống chưa nhận trust bundle mới.
- Các kết nối vẫn sử dụng chứng chỉ do CA cũ phát hành.
- Các ứng dụng có trust store riêng chưa được cập nhật.
- Sự kiện thêm hoặc xóa trust anchor ngoài quy trình.
- Sự khác biệt giữa cấu hình đã phê duyệt và cấu hình thực tế.

Log nên ghi nhận thông tin cần thiết để điều tra như mã trust bundle, trust anchor hoặc đường dẫn được chọn, thời điểm và lý do thất bại. Không ghi bí mật khóa riêng, token hoặc dữ liệu xác thực nhạy cảm.

Nếu một hệ thống tiếp tục dùng đường dẫn cũ sau thời hạn chuyển đổi, cần xác định đó là phụ thuộc hợp lệ, cấu hình chưa cập nhật hay hành vi ngoài kiểm soát. Không tự động kéo dài giai đoạn chuyển tiếp mà không có quyết định và đánh giá rủi ro.

## 14. Ví dụ kế hoạch thay Root CA

Một tổ chức có Root CA A đang được nhiều thiết bị tin cậy. Tổ chức phát hành Root CA B để thay thế theo kế hoạch.

| Giai đoạn | Hành động | Bằng chứng hoàn thành |
|---|---|---|
| Chuẩn bị | Phê duyệt Root B, xác minh fingerprint, phát hành intermediate mới | Hồ sơ CA và quyết định phê duyệt |
| Phân phối | Thêm Root B vào trust store mục tiêu, giữ Root A | Báo cáo phiên bản và kiểm tra cấu hình |
| Chuyển phát hành | Phát hành chứng chỉ mới theo Intermediate dưới Root B | Danh mục chứng chỉ và đường dẫn |
| Thử nghiệm | Kiểm tra các nhóm client, ứng dụng và đối tác | Kết quả kiểm thử, lỗi và khắc phục |
| Chuyển tiếp | Theo dõi các chứng chỉ còn dùng Root A | Báo cáo phụ thuộc còn lại và chủ sở hữu |
| Xác nhận | Chủ sở hữu xác nhận hệ thống đã chuyển hoặc có kế hoạch ngoại lệ | Biên bản xác nhận và danh sách ngoại lệ |
| Gỡ bỏ | Loại Root A theo lịch được phê duyệt | Báo cáo xác minh sau gỡ bỏ |
| Đóng thay đổi | Đối soát, lưu hồ sơ và cập nhật tài liệu vận hành | Hồ sơ thay đổi hoàn tất |

Nếu một đối tác chưa thể cập nhật Root B, cần quyết định rõ có tiếp tục hỗ trợ đường dẫn cũ trong thời gian giới hạn hay không. Ngoại lệ phải có chủ sở hữu, lý do, thời hạn và biện pháp giảm thiểu. Không nên giữ Root A vô thời hạn chỉ vì chưa có dữ liệu về tình trạng phụ thuộc.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách kiểm soát |
|---|---|---|
| Gỡ Root CA cũ ngay sau khi thêm root mới | Các chứng chỉ cũ và hệ thống chưa cập nhật bị từ chối | Chuyển đổi theo giai đoạn, đối soát phụ thuộc |
| Thêm mọi Intermediate CA thành trust anchor | Mở rộng phạm vi tin cậy và có thể bỏ qua ràng buộc CA cấp trên | Giữ rõ vai trò trust anchor và intermediate |
| Chỉ cập nhật kho tin cậy chung | Ứng dụng có kho riêng vẫn dùng cấu hình cũ | Kiểm kê trust store theo từng ứng dụng |
| Tin root mới chỉ vì chữ ký tự ký hợp lệ | Có thể cài root giả | Xác minh fingerprint qua kênh độc lập |
| Không kiểm thử nhiều đường dẫn | Một số client chọn đường dẫn cũ hoặc không hợp lệ | Kiểm thử trên các nhóm đại diện và ghi đường dẫn thực tế |
| Không theo dõi chứng chỉ đã phát hành bởi CA cũ | Dịch vụ tiếp tục phụ thuộc CA cũ | Đối soát chứng chỉ và bản triển khai |
| Không xử lý thiết bị ngoại tuyến | Trust store cũ còn tồn tại sau thời hạn | Kế hoạch phân phối và xác minh riêng |
| Rollback root bị xâm phạm | Khôi phục lại niềm tin nguy hiểm | Phân biệt lỗi chuyển đổi với sự cố xâm phạm |
| Không quản lý phiên bản trust bundle | Không biết hệ thống đang dùng cấu hình nào | Mã phiên bản, kiểm tra và báo cáo triển khai |
| Không xác định chủ sở hữu ngoại lệ | Giai đoạn chuyển tiếp kéo dài vô thời hạn | Ngoại lệ có người chịu trách nhiệm và ngày hết hạn |

## 16. Checklist phê duyệt thay đổi kho tin cậy

Trước khi phê duyệt, hãy xác nhận:

1. Lý do thay đổi và loại CA bị thay đã được xác định rõ.
2. Đã phân biệt thay chứng chỉ CA, thay khóa CA, thay intermediate và thay trust anchor.
3. Danh mục chứng chỉ, dịch vụ, thiết bị, đối tác và môi trường phụ thuộc đã được rà soát.
4. Root mới được xác minh qua kênh độc lập và được phê duyệt.
5. Phạm vi trust anchor mới phù hợp với mục đích và chính sách.
6. Intermediate mới có Basic Constraints, Key Usage, Path Length và các ràng buộc phù hợp.
7. Trust store riêng và cơ chế pinning đã được kiểm kê.
8. Đã có kế hoạch phân phối, xác minh và quản lý phiên bản trust bundle.
9. Đã kiểm thử path building và path validation với các đường dẫn dự kiến.
10. Đã xác định thời gian chuyển tiếp và tiêu chí gỡ CA cũ.
11. Đã có phương án thu hồi và xử lý sự cố khẩn cấp.
12. Rollback không khôi phục CA hoặc khóa đã bị xâm phạm.
13. Có người chịu trách nhiệm cho từng nhóm hệ thống và ngoại lệ.
14. Có giám sát, báo cáo lỗi và đối soát sau triển khai.
15. Có bằng chứng xác nhận cấu hình thực tế khớp với cấu hình được phê duyệt.

## Kết luận

Thay đổi kho tin cậy khi đổi CA gốc hoặc CA trung gian là một quá trình quản lý niềm tin trên toàn bộ hệ thống phụ thuộc. Thay Root CA thường yêu cầu phân phối trust anchor mới và chuyển đổi các nhánh chứng chỉ; thay Intermediate CA thường tập trung vào chuỗi phát hành và đường dẫn, miễn là root và chính sách tin cậy không thay đổi.

Cần phân biệt trust anchor với intermediate, lập danh mục phụ thuộc, xác minh root mới qua kênh độc lập, chuyển đổi theo giai đoạn, kiểm thử nhiều đường dẫn và chỉ gỡ CA cũ khi có bằng chứng phù hợp. Với sự cố xâm phạm, ưu tiên thu hồi và loại bỏ niềm tin nguy hiểm thay vì duy trì tương thích. Quản lý thay đổi có chủ sở hữu, phiên bản, giám sát và hồ sơ kiểm toán giúp PKI tiếp tục hoạt động mà vẫn giữ phạm vi tin cậy rõ ràng.
