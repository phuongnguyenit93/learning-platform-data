# Xử lý mã sinh tự động, mã bên thứ ba và tệp không được bảo trì

## 1. Vì sao phải xác định phạm vi kiểm tra rõ ràng?

Trong hoạt động kiểm tra chất lượng mã liên tục, công cụ thường chạy ở mỗi commit, pull request (PR) và pipeline CI. Một repository có thể chứa mã do nhóm tự viết, mã được sinh từ schema hoặc công cụ tạo mã, thư viện của nhà cung cấp, mã đã được fork và những tệp cũ không còn người phụ trách. Những nhóm tệp này có nguồn gốc, quyền sở hữu và khả năng sửa đổi khác nhau.

Nếu áp dụng cùng một bộ rule và cùng một quality gate cho mọi tệp, kết quả có thể tạo ra nhiều cảnh báo không thể xử lý trực tiếp. Chẳng hạn, một file được sinh lại mỗi lần build có thể liên tục bị báo lỗi định dạng hoặc độ phức tạp; sửa tay file đó có thể mất ở lần sinh tiếp theo. Một thư viện được vendoring có thể tạo hàng trăm cảnh báo phong cách mà nhóm sản phẩm không có quyền sửa từng dòng. Ngược lại, loại trừ toàn bộ các tệp này khỏi mọi bước kiểm tra có thể che khuất lỗ hổng bảo mật, bí mật bị commit hoặc phiên bản thư viện đã lỗi thời.

Vì vậy, xác định phạm vi không chỉ là chọn thư mục nào được phân tích. Đó là quyết định **loại kiểm tra nào áp dụng cho loại tài sản nào, ai chịu trách nhiệm xử lý kết quả và bằng chứng nào được dùng để chấp nhận rủi ro**.

Một chính sách phạm vi tốt cần đáp ứng bốn yêu cầu:

1. **Có lý do:** mỗi phần được đưa vào hoặc loại khỏi một bước kiểm tra phải có mục đích rõ ràng.
2. **Đúng loại kiểm tra:** loại trừ khỏi phân tích maintainability không đồng nghĩa loại trừ khỏi kiểm tra dependency, secret hoặc bảo mật.
3. **Có chủ sở hữu:** phải xác định ai theo dõi, cập nhật hoặc xử lý vấn đề trong phần mã đó.
4. **Có thể rà soát:** ngoại lệ và danh sách loại trừ cần được kiểm tra lại khi mã, công cụ hoặc rủi ro thay đổi.

## 2. Phân biệt ba nhóm tệp thường gặp

### 2.1. Mã sinh tự động (generated code)

Generated code là mã được tạo bởi một công cụ hoặc quy trình từ đầu vào khác, ví dụ:

- Mã client/server được sinh từ OpenAPI, Protocol Buffers hoặc schema dịch vụ.
- Mã ánh xạ dữ liệu, serializer, parser hoặc binding được tạo từ định nghĩa.
- Tệp nguồn được sinh từ template, DSL hoặc công cụ giao diện.
- Mã được sinh trong quá trình build để phục vụ một nền tảng hoặc cấu hình cụ thể.

Đặc điểm quan trọng của nhóm này là **nguồn có thẩm quyền thường nằm ở schema, template, cấu hình hoặc generator**, còn file đầu ra có thể bị ghi đè khi chạy lại công cụ. Nếu sửa trực tiếp file đầu ra, thay đổi có thể biến mất hoặc làm kết quả không còn tái tạo được.

Điều đó không có nghĩa generated code luôn vô hại hoặc không cần kiểm tra. File được sinh vẫn có thể được biên dịch, thực thi, đóng gói và tiếp xúc với dữ liệu không tin cậy. Một generator lỗi thời có thể tạo ra API không an toàn; schema đầu vào có thể làm lộ dữ liệu; phiên bản generator hoặc plugin có thể chứa lỗ hổng. Cần phân biệt kiểm tra chất lượng cấu trúc của file đầu ra với kiểm tra tính an toàn của kết quả được tạo.

### 2.2. Mã bên thứ ba (third-party code)

Third-party code là mã do tổ chức hoặc cá nhân bên ngoài phát triển và được dự án sử dụng. Nó có thể xuất hiện dưới dạng:

- Dependency được tải qua package manager khi build hoặc triển khai.
- Thư viện được chép trực tiếp vào repository (vendored source).
- Một bản fork được nhóm sửa đổi để đáp ứng nhu cầu riêng.
- SDK, mã client, plugin hoặc binary được nhà cung cấp phân phối.
- Mã ví dụ hoặc đoạn mã được sao chép từ dự án khác.

Không phải mọi dạng đều có cùng khả năng quản lý. Dependency được khai báo trong manifest có thể nâng cấp bằng package manager; mã vendored có thể cần cập nhật thủ công; fork có thể cần đồng bộ với upstream và duy trì patch riêng; binary có thể cần xác minh chữ ký hoặc checksum thay vì phân tích source.

Nhóm phát triển sản phẩm thường không kiểm soát thiết kế nội bộ của thư viện bên ngoài. Tuy vậy, tổ chức vẫn chịu trách nhiệm về việc lựa chọn phiên bản, cấu hình sử dụng, nguồn tải, giấy phép, lỗ hổng đã biết và cách cập nhật dependency đó.

### 2.3. Tệp hoặc thành phần không được bảo trì (unmaintained code)

Một tệp không được bảo trì có thể là mã cũ không còn chủ sở hữu, module ít được sử dụng, tích hợp với hệ thống đã ngừng phát triển hoặc thành phần mà nhóm không còn đủ kiến thức để thay đổi an toàn. Dấu hiệu thường gặp gồm:

- Không có người hoặc nhóm chịu trách nhiệm rõ ràng.
- Không có test phù hợp, tài liệu lỗi thời hoặc pipeline đã ngừng chạy.
- Dùng framework, runtime hay thư viện đã hết hỗ trợ.
- Ít thay đổi trong thời gian dài nhưng vẫn nằm trong luồng chạy sản phẩm.
- Mọi lần sửa đều khó khăn vì phụ thuộc ẩn hoặc thiếu môi trường tái hiện.

“Không được bảo trì” là trạng thái về khả năng sở hữu và duy trì, không phải bằng chứng rằng mã ít rủi ro. Một module cũ xử lý đăng nhập, thanh toán hoặc dữ liệu quan trọng có thể cần ưu tiên cao dù ít được chạm tới. Ngược lại, một công cụ nội bộ đã ngừng sử dụng và được cô lập có thể có mức độ ảnh hưởng thấp hơn.

## 3. Không dùng một danh sách loại trừ cho mọi công cụ

Các công cụ kiểm tra chất lượng quan sát những thuộc tính khác nhau. Cùng một file có thể không cần áp dụng một số rule maintainability nhưng vẫn cần được quét bảo mật hoặc kiểm tra nguồn gốc.

| Loại kiểm tra | Generated code | Third-party code | Mã không được bảo trì |
|---|---|---|---|
| Style, naming, maintainability | Có thể giảm hoặc bỏ qua một số rule trên file đầu ra ổn định; ưu tiên schema, template và generator | Có thể không áp dụng gate phong cách của nhóm cho mã upstream nguyên bản | Nên áp dụng theo mức rủi ro và khả năng sửa; cảnh báo cũ có thể cần baseline |
| Build và compatibility | Kiểm tra file đầu ra có biên dịch, tương thích và tái tạo được | Kiểm tra phiên bản, nền tảng và cách tích hợp | Kiểm tra runtime, framework và dependency còn được hỗ trợ |
| SAST và kiểm tra bảo mật mã | Đánh giá đầu ra thực thi được và đường dữ liệu nhạy cảm; xem xét cả generator | Kiểm tra mã được vendoring hoặc fork khi có thể; xem thêm advisory của nhà cung cấp | Ưu tiên theo mức phơi nhiễm và tác động; không loại trừ chỉ vì mã cũ |
| SCA và dependency | Kiểm tra generator, plugin và thư viện được dùng để tạo mã | Kiểm tra trực tiếp; theo dõi phiên bản, lỗ hổng và license | Kiểm tra dependency còn được sử dụng trong module cũ |
| Secret scanning | Quét đầu ra được commit và artifact phù hợp | Quét cả mã được chép vào repository | Quét như các tệp khác, đặc biệt lịch sử và cấu hình liên quan |
| License và provenance | Kiểm tra license của generator, template và đầu vào | Xác minh nguồn, license, thông báo bản quyền và tính toàn vẹn | Kiểm tra quyền sử dụng và nguồn gốc khi lịch sử không rõ |

Bảng trên là định hướng thiết kế chính sách. Phạm vi cụ thể cần căn cứ vào khả năng của công cụ, kiến trúc repository, yêu cầu pháp lý và rủi ro của sản phẩm.

Ví dụ, một thư mục `vendor/` có thể được loại khỏi rule về naming và complexity để tránh tạo cảnh báo không thể sửa từng dòng. Nhưng thư mục đó vẫn có thể cần kiểm tra dependency, license, secret và lỗ hổng bảo mật. Nếu công cụ SAST không hỗ trợ tốt mã của ngôn ngữ hoặc framework đó, nhóm phải ghi nhận khoảng trống và chọn cách đánh giá bổ sung phù hợp.

## 4. Chính sách với mã sinh tự động

### 4.1. Tìm và đánh dấu nguồn sinh mã

Trước tiên, xác định file nào thực sự được sinh tự động. Không nên suy luận chỉ từ tên thư mục hoặc hậu tố file vì repository có thể chứa mã viết tay trong cùng vị trí. Có thể dùng các dấu hiệu:

- Header do generator chèn vào file, ví dụ dòng ghi “generated” hoặc tên công cụ.
- Cấu hình build chỉ rõ thư mục đầu ra và lệnh sinh mã.
- Schema, template hoặc file định nghĩa có quan hệ trực tiếp với đầu ra.
- Quy trình CI có bước tái sinh và kiểm tra chênh lệch.

Nên lưu thông tin về generator và phiên bản của nó ở nơi nhóm có thể tra cứu. Nếu đầu ra được commit vào repository, cần biết lệnh nào tạo ra nó và từ những đầu vào nào.

### 4.2. Ưu tiên kiểm tra nơi có thể sửa bền vững

Khi một cảnh báo xuất hiện trong generated code, hãy lần ngược về nguồn sinh mã:

1. Kiểm tra schema, template hoặc cấu hình đầu vào có hợp lệ và phản ánh đúng yêu cầu không.
2. Kiểm tra generator và plugin có được hỗ trợ, có phiên bản đã biết lỗi hoặc có cấu hình an toàn không.
3. Xác định cảnh báo bắt nguồn từ generator, đầu vào hay cách dự án sử dụng file được sinh.
4. Nếu có thể, sửa đầu vào hoặc nâng cấp generator rồi tái sinh mã.
5. Chạy lại build, test và các kiểm tra phù hợp trên kết quả được tạo.

Không nên sửa trực tiếp file đầu ra nếu lần chạy generator tiếp theo sẽ ghi đè. Nếu cần patch đầu ra vì chưa thể sửa generator, phải có quy trình tái áp dụng patch, người chịu trách nhiệm và kiểm tra để phát hiện khi patch không còn cần thiết.

### 4.3. Quyết định kiểm tra nào được miễn trừ

Có thể cân nhắc miễn trừ một số rule maintainability trên generated code khi:

- File được nhận diện đáng tin cậy và phạm vi loại trừ cụ thể.
- Đầu ra được tái tạo từ nguồn có quản lý phiên bản.
- Generator và đầu vào được kiểm soát, có người chịu trách nhiệm.
- Các kiểm tra phù hợp khác vẫn bao phủ rủi ro thực thi, bảo mật và dependency.
- PR hoặc pipeline có thể phát hiện thay đổi bất thường trong đầu ra.

Không nên dùng một pattern rộng như `**/generated/**` để loại trừ mọi kiểm tra nếu trong đó có cả template, mã viết tay hoặc cấu hình có thể chứa bí mật. Cần phân biệt thư mục chứa đầu vào của generator với thư mục chứa đầu ra. Đầu vào và công cụ sinh mã thường vẫn cần review như mã do nhóm quản lý.

## 5. Chính sách với mã bên thứ ba

### 5.1. Quản lý dependency qua thông tin khai báo

Với dependency được tải tự động, manifest và lockfile là nguồn quan trọng để xác định tên gói, phiên bản trực tiếp và cây phụ thuộc bắc cầu. Nhóm nên:

- Dùng phiên bản được khóa hoặc cơ chế tái tạo dependency có kiểm soát.
- Theo dõi dependency trực tiếp lẫn dependency bắc cầu.
- Ghi nhận nguồn registry hoặc repository đáng tin cậy.
- Kiểm tra advisory bảo mật và thời hạn hỗ trợ của phiên bản.
- Đánh giá license và nghĩa vụ phân phối trước khi đưa gói vào sản phẩm.
- Có quy trình nâng cấp, kiểm thử tương thích và quay lui khi cần.

SCA (Software Composition Analysis) giúp nhận diện thành phần và đối chiếu với dữ liệu lỗ hổng hoặc license. Kết quả SCA phụ thuộc vào khả năng nhận diện package, độ mới của cơ sở dữ liệu và việc công cụ đọc đúng manifest, lockfile, binary hoặc SBOM. “Không có lỗ hổng được báo” không đồng nghĩa dependency không có lỗ hổng chưa được công bố hoặc chưa được công cụ nhận diện.

### 5.2. Quản lý mã vendored và fork

Với mã bên thứ ba được chép vào repository, nhóm cần giữ lại thông tin nguồn và phiên bản upstream. Nếu có patch nội bộ, cần ghi rõ patch giải quyết vấn đề gì và cách đồng bộ với bản upstream tiếp theo.

Đối với fork, nên xác định:

- Repository nguồn và commit upstream gần nhất.
- Các patch nội bộ và lý do tồn tại của chúng.
- Người hoặc nhóm chịu trách nhiệm duy trì fork.
- Quy trình nhận bản sửa lỗi bảo mật từ upstream.
- Kiểm thử cần chạy sau khi đồng bộ.

Nếu không thể nâng cấp một thư viện vì tương thích, cần đánh giá khả năng cô lập, giảm bề mặt sử dụng, áp dụng bản vá, thay thế hoặc chấp nhận rủi ro có thời hạn. Không nên để một fork không có người phụ trách trở thành dependency thiết yếu mà không có kế hoạch.

### 5.3. Kiểm tra license, nguồn gốc và tính toàn vẹn

Rủi ro của mã bên thứ ba không chỉ nằm ở lỗi kỹ thuật. Nhóm cần biết mình được phép sử dụng và phân phối mã theo điều kiện nào, mã đến từ nguồn nào và nội dung tải về có bị thay đổi hay không.

Các biện pháp có thể gồm:

- Duy trì danh mục thành phần hoặc SBOM (Software Bill of Materials) cho bản build/phát hành.
- Lưu license, copyright notice và attribution theo yêu cầu của từng gói.
- Xác minh checksum hoặc chữ ký khi nhà cung cấp công bố.
- Hạn chế nguồn registry và quyền ghi package trong pipeline.
- Theo dõi thay đổi dependency bất thường trong PR.
- Lưu bằng chứng phê duyệt khi có ngoại lệ về license hoặc nguồn cung ứng.

SBOM hỗ trợ trả lời sản phẩm đang chứa thành phần nào, nhưng chất lượng của SBOM phụ thuộc độ đầy đủ của quá trình tạo và khả năng nhận diện các thành phần được đóng gói hoặc chép trực tiếp.

### 5.4. Khi nào cần quét mã nguồn bên thứ ba?

Không phải lúc nào cũng cần áp dụng toàn bộ rule phong cách nội bộ lên source upstream. Tuy nhiên, có những tình huống nên quét mã nguồn trực tiếp:

- Mã được vendoring hoặc fork và có thể sửa trong repository.
- Mã chạy trong tiến trình hoặc quyền của ứng dụng chính.
- Thư viện không có advisory hoặc dữ liệu package đáng tin cậy.
- Nhóm đã sửa patch bảo mật hoặc thay đổi hành vi upstream.
- Yêu cầu hợp đồng, tiêu chuẩn hoặc quy định đòi hỏi kiểm tra mã nguồn.

Khi không thể quét hoặc xác minh mã nguồn, cần ghi nhận giới hạn đó và bù bằng các biện pháp như cập nhật phiên bản, xác minh nguồn, kiểm thử tích hợp, cô lập quyền hoặc đánh giá nhà cung cấp.

## 6. Chính sách với tệp và module không được bảo trì

### 6.1. Lập danh mục thay vì loại trừ mặc định

Khi phát hiện một thành phần không còn người bảo trì, nhóm nên ghi lại tối thiểu:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Đường dẫn/phạm vi | File, thư mục hay module nào đang được nói tới? |
| Chức năng | Thành phần phục vụ luồng nghiệp vụ nào? |
| Chủ sở hữu tạm thời | Ai sẽ nhận cảnh báo và quyết định khi có sự cố? |
| Mức độ quan trọng | Nếu thành phần lỗi hoặc bị khai thác, tác động là gì? |
| Trạng thái hỗ trợ | Runtime, framework và dependency còn được hỗ trợ không? |
| Khả năng kiểm thử | Có test, môi trường chạy và cách tái hiện đáng tin cậy không? |
| Kế hoạch | Tiếp tục duy trì, cô lập, thay thế hay ngừng sử dụng? |

Nếu chưa tìm được chủ sở hữu, người quản lý kỹ thuật hoặc nhóm vận hành cần chỉ định đầu mối tạm thời. Không có người bảo trì không nên trở thành lý do để cảnh báo bị bỏ mặc.

### 6.2. Ưu tiên theo rủi ro và mức độ thay đổi

Một cách thực tế là xem xét đồng thời hai chiều:

- **Mức độ ảnh hưởng:** dữ liệu, quyền, người dùng, dịch vụ và quy trình nào bị tác động nếu thành phần gặp lỗi?
- **Khả năng phát sinh thay đổi:** thành phần có được gọi thường xuyên, được chỉnh sửa trong PR hoặc phụ thuộc vào API đang thay đổi không?

Module quan trọng nhưng ít thay đổi vẫn cần được bảo vệ bằng kiểm tra bảo mật, giám sát và kế hoạch cập nhật nền tảng. Module thường xuyên thay đổi nhưng không có test cần ưu tiên bổ sung test hoặc tăng review. Một công cụ cũ đã ngừng sử dụng nên được xác minh không còn được gọi trước khi loại khỏi phạm vi hoặc xóa bỏ.

Không nên đánh giá rủi ro chỉ dựa trên số lần commit gần đây. Mã ít thay đổi vẫn có thể là thành phần cốt lõi, và mã có nhiều thay đổi có thể chỉ là tài liệu hoặc công cụ phát triển.

### 6.3. Dùng baseline để quản lý nợ cũ, giữ kiểm soát cho thay đổi mới

Với kho mã lâu năm, số lượng cảnh báo hiện hữu có thể quá lớn để xử lý cùng lúc. Nhóm có thể ghi nhận baseline cho các vấn đề cũ đã được phân loại, sau đó áp dụng quality gate nghiêm hơn cho mã mới hoặc phần mã đang được thay đổi.

Baseline cần có phạm vi, thời điểm hoặc commit tham chiếu rõ ràng. Nó không nên làm cho cảnh báo biến mất khỏi tầm nhìn. Cần theo dõi số vấn đề tồn đọng, tuổi của cảnh báo, mức độ rủi ro và tiến độ xử lý.

Khi PR chạm vào một module cũ, nên xem xét các cảnh báo liên quan đến đoạn mã thay đổi và luồng bị ảnh hưởng. Nếu nhóm sửa một lỗi trong file cũ, thay đổi đó không nên bị coi là miễn kiểm tra chỉ vì file nằm trong danh sách legacy. Có thể áp dụng nguyên tắc “không tạo thêm nợ chất lượng”: thay đổi mới cần đạt tiêu chuẩn hiện hành và, khi hợp lý, giảm bớt vấn đề liên quan đang tồn tại.

## 7. Thiết kế phạm vi theo từng lớp kiểm tra

Một chính sách hiệu quả thường phân chia phạm vi theo loại công cụ thay vì một danh sách include/exclude duy nhất.

| Lớp kiểm tra | Phạm vi nên xác định | Cách xử lý ngoại lệ |
|---|---|---|
| Phân tích maintainability | Source do nhóm sở hữu, mã mới, file có thể chỉnh sửa | Loại trừ hẹp generated/upstream nếu rule không phù hợp; ghi nguồn và lý do |
| Build và test | Mã được đóng gói hoặc ảnh hưởng đến hành vi sản phẩm | Nếu không build/test được, ghi rõ phần chưa xác minh và kế hoạch bù |
| SAST | Mã thực thi, luồng dữ liệu và thành phần quan trọng | Ngoại lệ cần được đánh giá bảo mật, có người duyệt và thời hạn |
| SCA | Manifest, lockfile, binary, container và thành phần đóng gói | Ghi rõ dependency không nhận diện được hoặc không có dữ liệu |
| Secret scanning | Source, cấu hình, script và các file có khả năng chứa thông tin xác thực | Không loại trừ rộng; nếu có false positive cần xác nhận theo từng mẫu |
| License/provenance | Thành phần nội bộ và bên ngoài được phân phối | Lưu phê duyệt và bằng chứng về quyền sử dụng |

Một file có thể xuất hiện trong nhiều phạm vi. Ví dụ, file client được sinh tự động có thể không cần kiểm tra naming, nhưng vẫn phải được build, quét secret và xem xét các đường dẫn dữ liệu nhạy cảm. Dependency vendored có thể không thuộc gate complexity của nhóm nhưng vẫn thuộc SCA hoặc quy trình quản lý license.

## 8. Viết quy tắc include/exclude có kiểm soát

### 8.1. Giữ pattern hẹp và dễ hiểu

Khi cấu hình công cụ, ưu tiên pattern chỉ rõ thư mục hoặc loại file cần xử lý. Tránh loại trừ cả repository chỉ vì một vài file tạo nhiều cảnh báo. Ví dụ về ý tưởng phạm vi:

```text
# Minh họa cách tổ chức phạm vi, không phải cú pháp cấu hình của một công cụ cụ thể.

Phân tích maintainability:
  include: src/application/**, src/domain/**
  exclude: src/generated/client/**

SCA:
  include: dependency manifests, lockfiles, packaged components
  exclude: không loại trừ generated code chỉ vì nó được sinh tự động

Secret scanning:
  include: source, scripts, configuration, committed generated files
  exclude: chỉ bỏ qua mẫu đã xác nhận false positive theo cơ chế của công cụ
```

Ví dụ trên chỉ minh họa việc tách phạm vi theo lớp kiểm tra. Tên trường và cú pháp thực tế phải theo tài liệu của công cụ đang sử dụng.

### 8.2. Phân biệt loại trừ khỏi kiểm tra và bỏ qua cảnh báo

Hai thao tác này có tác động khác nhau:

- **Loại trừ khỏi phạm vi:** công cụ không phân tích một phần tệp hoặc thư mục trong lần chạy đó. Vấn đề nằm trong phần này có thể hoàn toàn không xuất hiện trong báo cáo.
- **Bỏ qua hoặc đánh dấu một cảnh báo:** công cụ đã phát hiện vấn đề, nhưng nhóm quyết định không xử lý cảnh báo cụ thể theo quy trình được hỗ trợ.

Nếu một rule gây false positive ở một dòng hoặc một trường hợp, ngoại lệ theo rule và vị trí thường dễ kiểm soát hơn loại trừ cả thư mục. Tuy nhiên, ngoại lệ cũng phải được giải thích, giới hạn và xem xét lại.

### 8.3. Mỗi ngoại lệ cần có chủ sở hữu và thời hạn

Thông tin ngoại lệ nên bao gồm:

- Phạm vi chính xác: rule, file, module hoặc dependency nào bị ảnh hưởng.
- Lý do: generated code, giới hạn kỹ thuật, false positive hay rủi ro đã được chấp nhận.
- Phân tích tác động: những loại vấn đề nào có thể không được phát hiện.
- Biện pháp thay thế: quét bảo mật khác, review thủ công, cô lập hoặc kiểm thử bổ sung.
- Người phê duyệt và người chịu trách nhiệm theo dõi.
- Ngày hết hạn hoặc điều kiện kích hoạt rà soát lại.

Ngoại lệ vĩnh viễn không có người sở hữu dễ trở thành điểm mù. Nên định kỳ rà soát ngoại lệ đã hết hạn, thư mục đã di chuyển, generator đã thay đổi hoặc dependency đã được thay thế.

## 9. Tích hợp vào commit, PR và CI

Một luồng CI có thể chia việc kiểm tra thành các bước sau:

1. **Nhận diện thay đổi:** xác định commit, file mới/sửa/xóa và thành phần liên quan.
2. **Phân loại nguồn gốc:** xác định file do nhóm viết, generated, vendored/fork hay thuộc module cũ.
3. **Chạy đúng lớp kiểm tra:** áp dụng rule maintainability, build/test, SAST, SCA, secret và license theo chính sách từng loại.
4. **Đánh giá ngoại lệ:** kiểm tra ngoại lệ còn hiệu lực, đúng phạm vi và có người chịu trách nhiệm.
5. **Đưa kết quả vào PR:** hiển thị cảnh báo mới, vấn đề có rủi ro cao và phần phạm vi chưa được kiểm tra.
6. **Theo dõi sau merge:** ghi nhận dependency cần nâng cấp, ngoại lệ sắp hết hạn và nợ chất lượng cần xử lý.

Sơ đồ sau minh họa cách phân luồng:

```mermaid
flowchart TD
    A[Commit hoặc pull request] --> B[Nhận diện file và thành phần]
    B --> C{Phân loại nguồn gốc}
    C -->|Mã nhóm sở hữu| D[Maintainability, build, test và bảo mật]
    C -->|Mã sinh tự động| E[Kiểm tra generator, đầu vào và đầu ra phù hợp]
    C -->|Mã bên thứ ba| F[SCA, license, provenance và kiểm tra tích hợp]
    C -->|Mã cũ không có owner| G[Đánh giá rủi ro và chỉ định đầu mối]
    D --> H[Tổng hợp bằng chứng và ngoại lệ]
    E --> H
    F --> H
    G --> H
    H --> I{Có vấn đề mới nghiêm trọng?}
    I -->|Có| J[Chặn hoặc yêu cầu xử lý theo quality gate]
    I -->|Không| K[Review và ghi nhận phần chưa được bao phủ]
    J --> L[Sửa, cập nhật hoặc phê duyệt ngoại lệ có thời hạn]
    K --> M[Theo dõi nợ chất lượng và ngoại lệ]
    L --> M
```

Không phải mọi loại kiểm tra đều cần chạy ở cùng thời điểm. Secret scanning và kiểm tra nhanh có thể chạy ở commit; phân tích sâu, SCA toàn bộ cây dependency hoặc kiểm tra artifact có thể chạy ở các bước CI khác. Điều quan trọng là rủi ro có một bước kiểm soát rõ ràng và kết quả có thể truy về đúng commit hoặc artifact.

## 10. Ví dụ thực tế: repository có mã client được sinh và thư viện vendored

Giả sử một dịch vụ có cấu trúc:

```text
src/
  application/          # Mã nghiệp vụ do nhóm viết
  generated/client/     # Client được sinh từ OpenAPI
vendor/payment-sdk/     # SDK được chép vào repository
legacy/reporting/       # Module cũ, chưa rõ người bảo trì
api/openapi.yaml        # Schema nguồn của client
```

Nhóm có thể đưa ra chính sách như sau:

- `src/application/`: áp dụng đầy đủ rule maintainability, test, SAST và kiểm tra thay đổi mới.
- `src/generated/client/`: kiểm tra nguồn OpenAPI, phiên bản generator, khả năng tái tạo, build và các kiểm tra bảo mật phù hợp. Có thể miễn một số rule phong cách trên file đầu ra nếu đã xác minh đó là mã sinh tự động.
- `vendor/payment-sdk/`: ghi nhận phiên bản và nguồn upstream; theo dõi license, advisory và patch. Chạy kiểm tra bảo mật trên mã vendored khi có thể; không để cảnh báo phong cách upstream lấn át các cảnh báo rủi ro thực tế.
- `legacy/reporting/`: xác định luồng sử dụng và chủ sở hữu tạm thời; kiểm tra dependency và rủi ro bảo mật; dùng baseline cho nợ cũ nhưng kiểm soát nghiêm thay đổi mới.
- `api/openapi.yaml`: review như đầu vào do dự án quản lý vì thay đổi schema có thể làm thay đổi mã được sinh và hợp đồng API.

Khi PR thay đổi `api/openapi.yaml`, CI nên tái sinh client và phát hiện nếu đầu ra không đồng bộ. Khi SDK thanh toán có advisory mới, nhóm cần đánh giá phiên bản và khả năng nâng cấp dù file SDK nằm trong thư mục vendor. Khi PR thay đổi module reporting, các kiểm tra liên quan đến phần mã cũ cần được chạy lại và người chịu trách nhiệm phải xem kết quả.

Ví dụ này cho thấy một repository có thể có nhiều chính sách kiểm tra cùng tồn tại. Chính sách được chọn theo nguồn gốc và rủi ro của từng thành phần, đồng thời vẫn giữ được trách nhiệm rõ ràng.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý tốt hơn |
|---|---|---|
| Loại trừ toàn bộ `generated/` khỏi mọi công cụ | Có thể bỏ sót secret hoặc lỗi bảo mật trong mã thực thi | Chỉ miễn trừ rule không phù hợp; giữ các kiểm tra an toàn cần thiết |
| Cho rằng dependency bên thứ ba không thuộc trách nhiệm nhóm | Không theo dõi CVE, license hoặc phiên bản hết hỗ trợ | Duy trì SCA, SBOM và quy trình nâng cấp |
| Sửa trực tiếp generated code | Thay đổi bị mất khi tái sinh hoặc làm đầu ra không tái tạo được | Sửa schema, template hoặc generator; nếu cần patch thì quản lý rõ ràng |
| Loại trừ module cũ vì không ai muốn sửa | Điểm mù kéo dài ở thành phần có thể vẫn đang phục vụ sản phẩm | Chỉ định owner tạm thời, đánh giá rủi ro và lập kế hoạch |
| Dùng một wildcard rộng cho nhiều loại kiểm tra | Phạm vi có thể vô tình che cả mã viết tay và cấu hình | Tách cấu hình theo lớp kiểm tra và dùng pattern hẹp |
| Baseline mọi cảnh báo cũ mà không theo dõi | Nợ chất lượng bị che khuất và có thể tăng thêm | Theo dõi tuổi, mức độ rủi ro và quy tắc cho mã mới |
| Không kiểm tra lại ngoại lệ | Ngoại lệ hết lý do tồn tại nhưng vẫn tiếp tục | Gắn người sở hữu, thời hạn và rà soát định kỳ |

## 12. Checklist khi thiết lập hoặc rà soát phạm vi

- [ ] Đã nhận diện mã do nhóm viết, generated code, dependency, vendored/fork và module không được bảo trì.
- [ ] Đã xác định nguồn có thẩm quyền của generated code và phiên bản generator.
- [ ] Đã phân biệt file đầu vào, template và file đầu ra được sinh.
- [ ] Đã xác định dependency trực tiếp, bắc cầu và thành phần được đóng gói.
- [ ] Đã lưu nguồn upstream, phiên bản, patch nội bộ và license của mã bên thứ ba.
- [ ] Đã xác định chủ sở hữu hoặc đầu mối tạm thời cho thành phần cũ.
- [ ] Đã phân chia include/exclude theo từng lớp kiểm tra.
- [ ] Các pattern loại trừ đủ hẹp để không vô tình bỏ qua mã viết tay hoặc cấu hình quan trọng.
- [ ] Secret scanning và các kiểm tra bảo mật cần thiết vẫn bao phủ file có thể thực thi hoặc chứa dữ liệu nhạy cảm.
- [ ] Baseline có mốc tham chiếu và cách theo dõi vấn đề cũ.
- [ ] Mỗi ngoại lệ có lý do, người phê duyệt, biện pháp thay thế và thời hạn rà soát.
- [ ] PR hiển thị rõ phần đã kiểm tra, phần chưa kiểm tra và các vấn đề mới.

## 13. Nguyên tắc duy trì theo thời gian

Phạm vi kiểm tra không nên được xem là cấu hình thiết lập một lần. Repository thay đổi khi thêm generator, nâng framework, thay thư viện, di chuyển thư mục hoặc ngừng một module. Công cụ cũng thay đổi khả năng nhận diện file, rule và cách xử lý ngoại lệ.

Nhóm nên rà soát phạm vi khi có thay đổi lớn về kiến trúc hoặc pipeline, khi một dependency quan trọng có advisory, khi generated code chuyển sang quy trình mới, hoặc khi một thành phần không còn người bảo trì. Có thể theo dõi các tín hiệu như số ngoại lệ còn hiệu lực, số dependency quá hạn cập nhật, tuổi của cảnh báo rủi ro cao, số module chưa có owner và tỷ lệ file quan trọng thực sự được kiểm tra.

Khi điều chỉnh chính sách, hãy so sánh kết quả trước và sau trên cùng một commit nếu có thể. Điều này giúp phân biệt thay đổi chất lượng mã với thay đổi do phạm vi hoặc cấu hình công cụ. Nếu cần thu hẹp phạm vi vì giới hạn kỹ thuật, ghi rõ khoảng trống và biện pháp kiểm soát bù đắp.

Trong continuous inspection, mã sinh tự động, mã bên thứ ba và mã không được bảo trì cần cách quản lý khác nhau vì nguồn gốc và quyền sửa đổi của chúng khác nhau. Tuy nhiên, mỗi thành phần vẫn phải có một cách kiểm soát rủi ro phù hợp. Phạm vi tốt giúp công cụ đưa ra tín hiệu có thể hành động, giúp nhóm hiểu phần nào đã được kiểm tra và bảo đảm ngoại lệ không trở thành điểm mù lâu dài.
