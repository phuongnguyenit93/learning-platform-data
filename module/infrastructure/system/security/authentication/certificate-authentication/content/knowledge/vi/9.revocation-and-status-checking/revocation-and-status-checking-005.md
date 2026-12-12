# Độ mới của thông tin trạng thái và nguy cơ dùng lại phản hồi cũ

Khi xác minh chứng chỉ số, bên xác thực thường cần biết chứng chỉ có bị thu hồi hay không. Thông tin này có thể được cung cấp qua danh sách thu hồi chứng chỉ (Certificate Revocation List, CRL) hoặc giao thức kiểm tra trạng thái chứng chỉ trực tuyến (Online Certificate Status Protocol, OCSP). Tuy nhiên, một phản hồi có chữ ký hợp lệ chưa chắc phản ánh trạng thái hiện tại. Phản hồi có thể đã được tạo trước khi chứng chỉ bị thu hồi, bị lưu cache quá lâu hoặc bị đối thủ phát lại trong một phiên xác thực mới.

Vì vậy, xác minh trạng thái cần kiểm tra cả **tính xác thực** lẫn **độ mới (freshness)** của thông tin. Chữ ký số chứng minh phản hồi đến từ nguồn có khóa ký được chấp nhận và nội dung không bị sửa đổi; các mốc thời gian, số phiên bản, nonce và chính sách cache giúp xác định phản hồi có còn phù hợp với thời điểm xác thực hay không. Nếu chỉ kiểm tra chữ ký mà bỏ qua độ mới, hệ thống có thể tiếp tục chấp nhận một chứng chỉ đã bị thu hồi.

Bài học trình bày các nguyên tắc chung về độ mới của dữ liệu trạng thái, nguy cơ phát lại và cách xây dựng chính sách kiểm tra phù hợp. Nội dung áp dụng cho PKI và xác thực chứng chỉ trong nhiều môi trường, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao độ mới của trạng thái thu hồi quan trọng?

Chứng chỉ có thể bị thu hồi trước ngày hết hạn nếu khóa riêng bị lộ, chủ thể không còn đủ điều kiện, chứng chỉ được cấp sai hoặc CA phát hiện một vấn đề bảo mật. Sau khi quyết định thu hồi, thông tin đó cần được truyền đến các bên xác thực. Quá trình này không phải lúc nào cũng tức thời: CA cần cập nhật dữ liệu trạng thái, công bố CRL hoặc phản hồi OCSP, các bên cần tải hoặc nhận dữ liệu mới, và cache cần được làm mới.

Trong khoảng thời gian lan truyền, một bên xác thực có thể vẫn đang dùng thông tin cũ cho biết chứng chỉ chưa bị thu hồi. Nếu thông tin cũ được chấp nhận như hiện trạng, chứng chỉ bị thu hồi vẫn có thể được dùng để thiết lập phiên hoặc thực hiện hành động.

Hãy phân biệt ba thuộc tính:

- **Tính xác thực:** dữ liệu trạng thái được ký hoặc bảo vệ bởi nguồn có thẩm quyền và chưa bị sửa đổi.
- **Tính toàn vẹn:** dữ liệu nhận được đúng với nội dung mà nguồn trạng thái đã phát hành.
- **Độ mới:** dữ liệu đủ mới để hỗ trợ quyết định tại thời điểm xác thực hiện tại.

Một CRL được ký hợp lệ từ tuần trước có thể có tính xác thực và toàn vẹn nhưng đã quá cũ để phản ánh một lần thu hồi vừa xảy ra. Tương tự, phản hồi OCSP có chữ ký hợp lệ nhưng có `thisUpdate` cũ và `nextUpdate` đã qua không nên được xem như bằng chứng trạng thái hiện tại nếu chính sách yêu cầu phản hồi mới.

### Ví dụ về phản hồi “good” đã cũ

Giả sử một chứng chỉ được kiểm tra vào buổi sáng và OCSP responder trả về trạng thái `good`. Sau đó, khóa riêng của chủ thể bị phát hiện lộ và CA thu hồi chứng chỉ. Nếu một bên xác thực khác dùng lại phản hồi `good` đã cache từ trước mà không kiểm tra thời điểm và thời hạn, nó có thể chấp nhận chứng chỉ sau khi việc thu hồi đã có hiệu lực.

Phản hồi cũ không nhất thiết bị giả mạo. Nó có thể hoàn toàn hợp lệ tại thời điểm được tạo. Rủi ro xuất hiện khi bên nhận dùng nó cho một quyết định ở thời điểm mà dữ liệu không còn đại diện cho trạng thái mới nhất theo chính sách.

## 2. Những mốc thời gian trong dữ liệu trạng thái

Các cơ chế trạng thái sử dụng những trường thời gian để mô tả dữ liệu được tạo khi nào và có thể được xem là hiện hành đến khi nào. Bên xác thực cần hiểu ý nghĩa từng trường thay vì chỉ kiểm tra chữ ký.

### CRL: `thisUpdate` và `nextUpdate`

CRL là danh sách được CA ký, chứa các chứng chỉ đã bị thu hồi trong phạm vi của CRL. Các trường thời gian quan trọng gồm:

- **`thisUpdate`:** thời điểm CRL hiện tại được phát hành hoặc bắt đầu được xem là có hiệu lực.
- **`nextUpdate`:** thời điểm dự kiến có bản CRL mới; đây thường là mốc giới hạn để bên nhận biết CRL hiện tại không còn mới theo lịch công bố.

Nếu thời điểm hiện tại trước `thisUpdate`, CRL có thể chưa có hiệu lực. Nếu thời điểm hiện tại đã vượt `nextUpdate`, CRL đã quá hạn theo thông tin được công bố. Một CRL quá hạn không nên tự động được coi là trạng thái đầy đủ cho quyết định mới, trừ khi chính sách có quy định rõ cách xử lý ngoại lệ và giới hạn thời gian.

### OCSP: `producedAt`, `thisUpdate` và `nextUpdate`

Phản hồi OCSP có thể chứa các mốc:

- **`producedAt`:** thời điểm responder tạo phản hồi.
- **`thisUpdate`:** thời điểm trạng thái được xác nhận trong phản hồi bắt đầu có hiệu lực.
- **`nextUpdate`:** thời điểm mà sau đó responder dự kiến có thông tin trạng thái mới hơn; trường này có thể không xuất hiện trong mọi phản hồi.

`producedAt` giúp đánh giá phản hồi được tạo khi nào; `thisUpdate` cho biết trạng thái được khẳng định từ thời điểm nào; `nextUpdate` đặt mốc dự kiến cho lần cập nhật tiếp theo. Các trường không thay thế nhau. Một phản hồi vừa được tạo có thể vẫn dựa trên dữ liệu trạng thái chưa được cập nhật gần đây; ngược lại, phản hồi có `thisUpdate` mới nhưng thời gian tạo và chữ ký không hợp lệ cũng không được chấp nhận.

Khi `nextUpdate` không có, bên xác thực cần áp dụng chính sách riêng về tuổi tối đa của phản hồi, thay vì mặc định phản hồi có hiệu lực vô thời hạn. Chính sách phải cân nhắc tần suất cập nhật của responder, mức độ rủi ro và yêu cầu sẵn sàng.

### So sánh các mốc thời gian

| Trường | Xuất hiện trong | Ý nghĩa chính | Câu hỏi cần kiểm tra |
|---|---|---|---|
| `thisUpdate` | CRL và OCSP | Trạng thái được áp dụng từ thời điểm nào | Có quá cũ hoặc nằm trong tương lai không? |
| `nextUpdate` | CRL và thường có trong OCSP | Khi nào dự kiến cần dữ liệu mới hơn | Đã quá hạn chưa? Chính sách có giới hạn tuổi tối đa không? |
| `producedAt` | OCSP | Khi nào responder tạo phản hồi | Phản hồi có mới và hợp lý so với thời điểm nhận không? |
| Thời điểm nhận | Phía bên xác thực | Khi nào dữ liệu đến nơi sử dụng | Dữ liệu đã bị giữ lại quá lâu trước khi nhận không? |
| Thời điểm xác thực | Phía bên xác thực | Khi nào quyết định tin cậy được đưa ra | Các mốc trên có phù hợp với thời điểm này không? |

## 3. Xác minh phản hồi OCSP và độ mới

OCSP cho phép bên xác thực hỏi trạng thái của một chứng chỉ cụ thể. Responder trả về một phản hồi được ký bởi CA hoặc một responder được ủy quyền. Các trạng thái cơ bản gồm `good`, `revoked` và `unknown`.

- **`good`:** responder không ghi nhận chứng chỉ bị thu hồi theo dữ liệu và phạm vi mà nó đang cung cấp. Trạng thái này không tự chứng minh mọi khía cạnh khác của chứng chỉ đều hợp lệ.
- **`revoked`:** chứng chỉ đã bị thu hồi theo thông tin responder cung cấp; bên xác thực cần từ chối chứng chỉ theo chính sách.
- **`unknown`:** responder không thể xác định trạng thái cho chứng chỉ đó. Đây không đồng nghĩa với `good`.

### Các bước kiểm tra phản hồi

Một bên xác thực cần kiểm tra tối thiểu:

1. Phản hồi có đúng định dạng và gắn với yêu cầu cho đúng chứng chỉ hay không.
2. Chữ ký phản hồi có hợp lệ không.
3. Người ký có phải responder được phép trả lời cho CA phát hành chứng chỉ hay không.
4. Chứng chỉ của responder, nếu là responder được ủy quyền, có chuỗi tin cậy và mục đích ký OCSP phù hợp hay không.
5. Trạng thái là `good`, `revoked` hay `unknown`.
6. `producedAt`, `thisUpdate` và `nextUpdate` có hợp lý, đủ mới và nằm trong giới hạn chính sách không.
7. Phản hồi có gắn với nonce của yêu cầu nếu nonce được sử dụng hay không.
8. Đồng hồ của bên xác thực có đủ chính xác để đánh giá các mốc thời gian không.

Không được chỉ kiểm tra rằng “chữ ký OCSP hợp lệ” rồi bỏ qua danh tính responder và thời gian. Một phản hồi được ký bởi một khóa không có thẩm quyền hoặc phản hồi cho chứng chỉ khác không phải bằng chứng trạng thái hợp lệ.

### Kiểm tra tuổi phản hồi

Bên xác thực có thể tính tuổi phản hồi từ thời điểm hiện tại so với `thisUpdate` hoặc `producedAt`, tùy chính sách và ngữ nghĩa của giao thức. Cần xác định:

- Tuổi tối đa cho phép của phản hồi.
- Khoảng lệch đồng hồ được chấp nhận.
- Cách xử lý `nextUpdate` bị thiếu.
- Cách xử lý mốc thời gian nằm trong tương lai quá mức cho phép.
- Cách xử lý phản hồi đến muộn hoặc được cache từ một yêu cầu trước.

Giới hạn tuổi phải dựa trên mức rủi ro và lịch cập nhật trạng thái. Không nên đặt giới hạn quá rộng chỉ để tránh lỗi kết nối, vì điều đó làm tăng thời gian một chứng chỉ đã bị thu hồi vẫn có thể được chấp nhận.

## 4. Nguy cơ phát lại phản hồi cũ

Phát lại (replay) xảy ra khi một đối thủ lưu một thông điệp hoặc phản hồi hợp lệ rồi gửi lại nó trong một ngữ cảnh mới. Với dữ liệu trạng thái, đối thủ có thể cố tình phát lại một phản hồi `good` được tạo trước khi chứng chỉ bị thu hồi.

Một phản hồi đã ký vẫn giữ chữ ký hợp lệ khi được phát lại. Chữ ký bảo vệ nội dung, nhưng nếu giao thức hoặc bên nhận không kiểm tra độ mới, nó không chứng minh phản hồi vừa được tạo cho lần xác thực hiện tại.

### Kịch bản phát lại

```text
Thời điểm T1
  Chứng chỉ chưa bị thu hồi
  OCSP responder tạo phản hồi GOOD và ký
          |
          v
  Đối thủ hoặc trung gian lưu bản phản hồi

Thời điểm T2
  CA thu hồi chứng chỉ sau khi phát hiện khóa bị lộ
          |
          v
  Trạng thái mới đã là REVOKED

Thời điểm T3
  Bên xác thực nhận lại phản hồi GOOD cũ
          |
          v
  Nếu chỉ kiểm tra chữ ký và bỏ qua độ mới:
  chứng chỉ có thể bị chấp nhận sai
```

Đối thủ không cần sửa phản hồi hoặc giả mạo chữ ký. Họ chỉ cần khiến bên xác thực sử dụng dữ liệu đúng ở thời điểm cũ nhưng không còn phù hợp với quyết định hiện tại.

### Phát lại không chỉ xảy ra qua mạng

Phản hồi cũ có thể được dùng lại từ cache cục bộ, proxy, thiết bị trung gian, kho lưu trữ hoặc bản sao dữ liệu trạng thái. Một hệ thống cache hợp lệ có thể vô tình giữ dữ liệu quá lâu nếu TTL không được giới hạn hoặc không tôn trọng `nextUpdate`. Vì vậy, chống phát lại cần bao gồm cả chính sách cache và thời gian, không chỉ bảo vệ kênh truyền.

## 5. Nonce và ràng buộc phản hồi với yêu cầu

Nonce là giá trị dùng một lần được tạo cho một yêu cầu. Trong OCSP, bên yêu cầu có thể gửi nonce và mong responder đưa giá trị đó vào phản hồi. Bên nhận so sánh nonce trong phản hồi với nonce của yêu cầu hiện tại. Một phản hồi cũ từ yêu cầu trước sẽ không có nonce đúng, do đó có thể bị phát hiện.

### Quy trình có nonce

```text
Bên xác thực                         OCSP responder
-------------                         --------------
Tạo nonce ngẫu nhiên mới
Gửi yêu cầu + nonce  ---------------->
                                      Xác định trạng thái
                                      Tạo phản hồi có nonce
Nhận phản hồi có nonce  <-------------
Kiểm tra chữ ký và nonce
Kiểm tra mốc thời gian
Đánh giá trạng thái
```

Nonce cần đủ khó đoán và không được tái sử dụng theo cách làm mất tác dụng của nó. Bên xác thực phải kiểm tra giá trị phản hồi đúng với yêu cầu hiện tại, không chỉ kiểm tra rằng phản hồi có chứa một nonce bất kỳ.

### Giới hạn của nonce

- Không phải responder nào cũng hỗ trợ nonce trong mọi triển khai.
- Nonce có thể làm giảm khả năng chia sẻ cache vì mỗi yêu cầu mang một giá trị riêng.
- Nonce không thay thế chữ ký, kiểm tra responder, thời hạn hoặc trạng thái thu hồi.
- Nếu bên xác thực không kiểm tra nonce, việc gửi nonce trong yêu cầu không đem lại bảo vệ.
- Nonce không ngăn một đối thủ đã chiếm quyền responder hoặc khóa ký hợp lệ tạo phản hồi sai.

Do đó, nonce là một cách ràng buộc phản hồi với yêu cầu, nhưng cần được cân nhắc cùng khả năng tương thích và kiến trúc cache. Nếu không dùng nonce, bên xác thực phải dựa vào mốc thời gian, giới hạn tuổi, dữ liệu cache có kiểm soát và chính sách xử lý khi trạng thái không thể xác minh.

## 6. Cache trạng thái: hiệu năng và rủi ro

Truy vấn trạng thái trực tuyến cho mỗi chứng chỉ trong mỗi lần kết nối có thể làm tăng độ trễ, tải cho responder và phụ thuộc vào mạng. Cache giúp tái sử dụng kết quả trong một khoảng thời gian, nhưng thời gian cache cũng tạo ra một cửa sổ mà thay đổi trạng thái mới chưa được phản ánh.

### TTL và thời điểm hết hạn

TTL (Time To Live) là khoảng thời gian một kết quả cache có thể được sử dụng. TTL cần bị giới hạn bởi các mốc hiệu lực của dữ liệu nguồn và chính sách bên xác thực. Không nên đặt TTL dài hơn `nextUpdate` hoặc vượt tuổi tối đa được phép. Nếu dữ liệu nguồn không có `nextUpdate`, phải dùng một giới hạn cục bộ đã được phê duyệt.

Ví dụ, một phản hồi OCSP có `nextUpdate` trong vài giờ. Nếu cache cục bộ giữ phản hồi lâu hơn mốc này, hệ thống có thể dùng trạng thái đã hết hạn. Ngược lại, nếu TTL quá ngắn, mọi kết nối có thể tạo truy vấn mới, làm tăng tải và khiến hệ thống nhạy cảm hơn với sự cố responder.

### Quy tắc cache nên được xác định rõ

- Cache theo đúng định danh chứng chỉ và nguồn trạng thái, tránh dùng kết quả của chứng chỉ này cho chứng chỉ khác.
- Lưu trạng thái cùng chữ ký hoặc bằng chứng xác thực và các mốc thời gian cần thiết.
- Không làm mới TTL chỉ vì dữ liệu được đọc lại; TTL phải gắn với thời điểm và giới hạn của nguồn.
- Không dùng phản hồi đã quá hạn như `good` hiện hành.
- Xử lý `revoked` theo chính sách ưu tiên và không ghi đè bằng một phản hồi `good` cũ hơn.
- Có quy tắc xóa hoặc làm mới cache khi nhận sự kiện thu hồi khẩn cấp.
- Giới hạn tuổi dữ liệu khi `nextUpdate` bị thiếu.
- Ghi nhận nguồn, thời điểm nhận, thời điểm hết hạn và lý do cache bị loại bỏ.

### Cache trạng thái khác cache chứng chỉ

Cache chứng chỉ lưu dữ liệu chứng chỉ để hỗ trợ xây dựng đường dẫn. Cache trạng thái lưu kết quả về việc chứng chỉ có bị thu hồi hay không. Hai loại cache có mục đích và thời hạn khác nhau. Một chứng chỉ có thể vẫn được lưu trong cache trong khi trạng thái thu hồi của nó thay đổi. Việc có chứng chỉ trong cache không chứng minh chứng chỉ còn được chấp nhận.

## 7. CRL và độ mới của danh sách thu hồi

CRL là ảnh chụp trạng thái thu hồi do CA phát hành và ký. Bên xác thực tải CRL, kiểm tra chữ ký và phạm vi, sau đó tra cứu số sê-ri chứng chỉ trong danh sách. Nếu số sê-ri xuất hiện với lý do thu hồi tương ứng, chứng chỉ bị thu hồi. Nếu không xuất hiện, kết quả chỉ có ý nghĩa trong phạm vi CRL và thời điểm dữ liệu được công bố.

### CRL là một ảnh chụp theo thời gian

Một CRL được tạo tại thời điểm `thisUpdate` phản ánh các sự kiện thu hồi đã được đưa vào danh sách tại thời điểm đó. Nếu chứng chỉ bị thu hồi ngay sau khi CRL được phát hành, CRL cũ không thể chứa sự kiện mới. Vì vậy, CRL thường có lịch phát hành và `nextUpdate` để bên nhận biết khi nào cần dữ liệu mới.

Không nên diễn giải “không có số sê-ri trong CRL” thành “chứng chỉ chắc chắn chưa bị thu hồi ở thời điểm hiện tại” nếu CRL đã quá hạn hoặc không bao phủ đúng CA, loại chứng chỉ hay phạm vi cần kiểm tra.

### CRL đầy đủ và Delta CRL

CRL đầy đủ chứa trạng thái thu hồi trong phạm vi của danh sách tại thời điểm phát hành. Delta CRL chỉ chứa thay đổi kể từ một CRL nền được xác định. Delta CRL giúp giảm dữ liệu cần phân phối, nhưng bên xác thực phải kết hợp nó với CRL nền phù hợp và kiểm tra các định danh, số phiên bản, phạm vi cũng như thời gian.

Không được áp dụng Delta CRL lên một CRL nền không tương thích hoặc thiếu dữ liệu nền. Nếu kết hợp sai, bên xác thực có thể bỏ sót một mục thu hồi hoặc tạo ra trạng thái không nhất quán.

### CRL Distribution Point và phạm vi

Chứng chỉ có thể chỉ ra nơi lấy CRL và phạm vi danh sách qua các phần mở rộng liên quan. Bên xác thực cần kiểm tra CRL áp dụng cho CA và loại chứng chỉ đang xét. Một CRL hợp lệ về chữ ký nhưng không bao phủ chứng chỉ mục tiêu không đủ để kết luận trạng thái của chứng chỉ đó.

## 8. OCSP Stapling và dữ liệu trạng thái được gửi kèm

Trong một số giao thức, máy chủ có thể lấy phản hồi OCSP đã ký và gửi kèm trong quá trình bắt tay. Cách này thường được gọi là OCSP stapling. Nó giúp bên gọi tránh phải tự truy vấn responder trong mỗi kết nối và giảm việc phụ thuộc trực tiếp vào responder ở thời điểm bắt tay.

Tuy nhiên, stapling không loại bỏ yêu cầu kiểm tra độ mới. Bên gọi vẫn cần xác minh chữ ký, thẩm quyền responder, chứng chỉ được phản hồi đề cập và các mốc thời gian. Máy chủ có thể vô tình hoặc cố ý gửi lại phản hồi cũ. Nếu bên gọi chấp nhận phản hồi đã quá hạn, lợi ích bảo vệ trạng thái bị suy giảm.

### Những điều bên nhận cần kiểm tra

- Phản hồi được gắn với đúng chứng chỉ máy chủ và CA phát hành.
- Chữ ký và thẩm quyền responder hợp lệ.
- Trạng thái không phải `revoked` hoặc `unknown` theo chính sách.
- `thisUpdate`, `nextUpdate` và `producedAt` đáp ứng giới hạn độ mới.
- Khoảng lệch đồng hồ nằm trong giới hạn.
- Phản hồi không bị sử dụng ngoài khoảng thời gian mà bên nhận cho phép.

OCSP stapling cải thiện hiệu năng và quyền riêng tư truy vấn trong một số tình huống, nhưng không biến một phản hồi cũ thành dữ liệu mới. Bên xác thực phải tự quyết định mức tuổi tối đa được chấp nhận.

## 9. Đồng hồ, lệch thời gian và dữ liệu ở tương lai

Đánh giá độ mới phụ thuộc vào đồng hồ của bên xác thực. Nếu đồng hồ chậm, phản hồi cũ có thể bị xem là mới hơn thực tế. Nếu đồng hồ nhanh, dữ liệu hợp lệ có thể bị từ chối sớm. Nếu đồng hồ bị đối thủ điều khiển, các kiểm tra thời gian có thể mất ý nghĩa.

### Các tình huống cần xử lý

- `thisUpdate` nằm trong tương lai xa hơn mức lệch cho phép.
- `producedAt` lớn hơn thời điểm hiện tại một cách bất hợp lý.
- `nextUpdate` đã qua.
- Khoảng thời gian giữa `thisUpdate` và `nextUpdate` vượt giới hạn chính sách.
- Đồng hồ cục bộ không được đồng bộ hoặc có dấu hiệu bị thay đổi.
- Dữ liệu được tạo hợp lệ nhưng đến nơi nhận sau một khoảng trì hoãn dài.

### Clock skew

Clock skew là độ lệch giữa đồng hồ của các hệ thống. Có thể cho phép một khoảng sai số nhỏ để xử lý khác biệt đồng hồ hợp lý, nhưng khoảng này phải được giới hạn và tài liệu hóa. Nếu dung sai quá lớn, nó làm mở rộng thời gian chấp nhận dữ liệu cũ. Nếu không có dung sai, hệ thống có thể từ chối dữ liệu hợp lệ do sai số nhỏ.

Đồng hồ cần được đồng bộ từ nguồn đáng tin cậy và được bảo vệ khỏi thay đổi trái phép. Với hệ thống phân tán, nên giám sát độ lệch và cảnh báo khi vượt ngưỡng. Không nên tự động nới rộng dung sai khi gặp lỗi thời gian mà không có đánh giá rủi ro.

## 10. Khi không lấy được trạng thái mới

Responder có thể không truy cập được do lỗi mạng, quá tải, bảo trì hoặc sự cố. CRL mới có thể chưa tải được. Đây là vấn đề về khả năng sẵn sàng của nguồn trạng thái, nhưng quyết định tiếp tục hay từ chối là quyết định bảo mật.

| Chính sách | Hành vi | Lợi ích | Rủi ro |
|---|---|---|---|
| Fail closed | Từ chối khi không có trạng thái đủ mới theo yêu cầu | Hạn chế chấp nhận chứng chỉ có thể đã bị thu hồi | Có thể làm gián đoạn dịch vụ khi responder hoặc mạng lỗi |
| Fail open | Tiếp tục với các kiểm tra còn lại | Duy trì tính sẵn sàng | Có thể chấp nhận chứng chỉ đã bị thu hồi |
| Cache có giới hạn | Dùng kết quả đã xác minh gần nhất trong một khoảng tuổi tối đa | Cân bằng độ sẵn sàng và độ mới | Có cửa sổ rủi ro bằng thời gian cache cho phép |
| Ngoại lệ có kiểm soát | Chỉ cho phép phạm vi hẹp, thời hạn ngắn và có ghi nhận | Hỗ trợ hoạt động thiết yếu trong sự cố | Cần kiểm soát phê duyệt và giám sát nghiêm ngặt |

Không có lựa chọn chung cho mọi hệ thống. Dịch vụ xử lý dữ liệu nhạy cảm hoặc quyền cao thường cần chính sách thận trọng hơn. Nếu dùng cache cũ trong tình huống khẩn cấp, cần ghi rõ tuổi tối đa, loại chứng chỉ, tài nguyên được phép và điều kiện kết thúc ngoại lệ.

### Phân biệt `unknown` với lỗi không truy cập được

`unknown` là trạng thái responder trả về khi không thể xác định trạng thái theo phạm vi dữ liệu của nó. Lỗi mạng hoặc timeout là việc bên xác thực không nhận được phản hồi. Hai trường hợp có nguyên nhân khác nhau nhưng đều không phải bằng chứng `good`.

Chính sách cần xác định cách xử lý từng trường hợp. Không nên chuyển `unknown` thành `good` hoặc coi timeout như kết quả không bị thu hồi. Nếu bên xác thực không thể xác minh trạng thái bắt buộc, quyết định phải tuân theo chính sách fail closed, cache hoặc ngoại lệ đã phê duyệt.

## 11. Xác định cửa sổ rủi ro khi thu hồi

Độ mới của trạng thái ảnh hưởng trực tiếp đến khoảng thời gian mà chứng chỉ đã bị thu hồi vẫn có thể được chấp nhận. Cửa sổ này có thể bao gồm:

- Thời gian từ lúc CA quyết định thu hồi đến lúc cập nhật dữ liệu trạng thái.
- Thời gian công bố CRL hoặc phản hồi OCSP mới.
- Thời gian phân phối dữ liệu đến bên xác thực.
- Thời gian cache cũ còn được phép sử dụng.
- Thời gian phiên hiện tại tiếp tục hoạt động sau khi trạng thái thay đổi.

Ví dụ, nếu CA công bố CRL theo chu kỳ, responder cập nhật chậm và bên xác thực cho phép cache thêm một khoảng thời gian dài, tổng cửa sổ chấp nhận trạng thái cũ có thể lớn hơn dự kiến. Do đó, đánh giá không nên chỉ xem lịch phát hành CRL hoặc TTL riêng lẻ mà cần tính tổng độ trễ đầu cuối.

### Các biện pháp giảm cửa sổ

- Tăng tần suất cập nhật trạng thái khi rủi ro yêu cầu.
- Giới hạn tuổi tối đa của phản hồi và cache.
- Dùng nonce hoặc cơ chế ràng buộc yêu cầu-phản hồi khi phù hợp.
- Có kênh thông báo thu hồi khẩn cấp để vô hiệu hóa cache hoặc phiên.
- Giảm thời hạn phiên và hỗ trợ chấm dứt phiên khi chứng chỉ bị thu hồi.
- Theo dõi độ trễ từ lúc thu hồi đến lúc tất cả bên xác thực áp dụng.
- Dùng chứng chỉ thời hạn ngắn như một lớp giảm thời gian tồn tại, không xem đó là thay thế hoàn toàn cho chính sách trạng thái khi rủi ro yêu cầu thu hồi sớm.

### Chứng chỉ ngắn hạn có giải quyết được vấn đề không?

Chứng chỉ ngắn hạn làm giảm khoảng thời gian một chứng chỉ có thể được sử dụng nếu việc thu hồi không được truyền kịp thời. Tuy nhiên, nó không giải quyết mọi tình huống: một khóa có thể bị lộ ngay sau khi cấp chứng chỉ; một phiên đã thiết lập có thể tiếp tục sau khi chứng chỉ hết hạn; và một chứng chỉ ngắn hạn vẫn có thể bị chấp nhận trong thời gian hiệu lực nếu các bên bỏ qua trạng thái thu hồi cần thiết.

Vì vậy, thời hạn ngắn là một biện pháp bổ sung trong thiết kế vòng đời, cần kết hợp với kiểm tra trạng thái, quản lý phiên và quy trình ứng phó.

## 12. Thiết kế chính sách độ mới

Một chính sách tốt cần mô tả cụ thể cách đánh giá dữ liệu trạng thái thay vì chỉ ghi “kiểm tra OCSP/CRL”. Các yếu tố cần quy định gồm:

1. Nguồn trạng thái được phép cho từng loại chứng chỉ.
2. Cách xác minh chữ ký, danh tính responder và phạm vi dữ liệu.
3. Tuổi tối đa của CRL và OCSP response.
4. Cách diễn giải `thisUpdate`, `nextUpdate` và `producedAt`.
5. Dung sai đồng hồ và cách phát hiện thời gian bất hợp lý.
6. TTL cache, điều kiện làm mới và điều kiện loại bỏ dữ liệu.
7. Có sử dụng nonce hay không và cách kiểm tra nonce.
8. Cách xử lý `good`, `revoked`, `unknown`, timeout và dữ liệu quá hạn.
9. Cách xử lý CRL đầy đủ, Delta CRL và phạm vi phân phối.
10. Chính sách khi responder hoặc nguồn CRL không khả dụng.
11. Cách vô hiệu hóa cache và phiên khi có thu hồi khẩn cấp.
12. Yêu cầu ghi nhận, cảnh báo và kiểm toán.

### Mẫu ma trận chính sách

| Loại tài nguyên | Độ mới yêu cầu | Khi trạng thái không khả dụng | Cache | Phản ứng khi thu hồi |
|---|---|---|---|---|
| Dịch vụ có quyền cao | Rất chặt, theo giới hạn ngắn đã phê duyệt | Thường từ chối nếu không có dữ liệu đủ mới | TTL ngắn và có thể bị vô hiệu hóa khẩn cấp | Thu hồi phiên và chặn kết nối mới |
| Dịch vụ nội bộ thông thường | Theo mức rủi ro và khả năng sẵn sàng | Cache giới hạn hoặc từ chối theo chính sách | Có giới hạn rõ ràng | Cập nhật trạng thái và theo dõi lan truyền |
| Môi trường thử nghiệm cô lập | Có thể dùng chính sách riêng được tài liệu hóa | Chỉ ngoại lệ trong phạm vi cô lập | Không dùng chung cache với môi trường thật | Không để ngoại lệ lan sang sản xuất |

Đây là cách phân loại để thiết kế chính sách, không phải thời hạn cố định. Tổ chức phải chọn giá trị dựa trên khả năng responder, mức độ nhạy cảm, hậu quả khi chấp nhận chứng chỉ đã thu hồi và yêu cầu sẵn sàng.

## 13. Giám sát và vận hành độ mới

Chính sách chỉ có tác dụng nếu vận hành có thể phát hiện khi dữ liệu trạng thái trở nên cũ hoặc không đồng bộ. Cần theo dõi cả nguồn phát hành lẫn các bên xác thực.

### Chỉ số nên theo dõi

- Tuổi trung bình và tuổi lớn nhất của CRL đang được sử dụng.
- Tuổi của OCSP response tại thời điểm chấp nhận.
- Số lần phản hồi đã vượt `nextUpdate` hoặc vượt tuổi tối đa.
- Tỷ lệ `unknown`, timeout và lỗi xác minh chữ ký.
- Thời gian từ khi CA thu hồi đến khi bên xác thực cuối cùng áp dụng trạng thái mới.
- Số lượng phiên bị chấm dứt do thu hồi.
- Số lần dùng dữ liệu cache trong ngoại lệ.
- Độ lệch đồng hồ của các thành phần quan trọng.
- Lỗi kết hợp CRL nền và Delta CRL.

### Cảnh báo và điều tra

Cảnh báo nên được kích hoạt khi CRL không được cập nhật theo lịch, responder trả về mốc thời gian bất thường, tỷ lệ timeout tăng, cache vượt giới hạn hoặc có phản hồi cũ được gửi lặp lại. Log cần lưu thời điểm nhận, mốc thời gian trong dữ liệu, nguồn, chứng chỉ liên quan và lý do quyết định.

Không ghi thông tin bí mật hoặc dữ liệu cá nhân không cần thiết vào log. Cần bảo vệ log khỏi sửa đổi và giới hạn quyền truy cập. Khi phát hiện phản hồi cũ, cần xác định liệu nó chỉ là lỗi cache hay có dấu hiệu phát lại có chủ ý; cả hai trường hợp đều cần xử lý để không tiếp tục dùng dữ liệu quá hạn.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
|---|---|---|
| Chỉ kiểm tra chữ ký phản hồi | Phản hồi cũ vẫn có thể được chấp nhận | Kiểm tra mốc thời gian, tuổi tối đa và nonce nếu dùng |
| Bỏ qua `nextUpdate` | Dữ liệu quá hạn được xem như hiện hành | Từ chối hoặc xử lý theo ngoại lệ có giới hạn |
| Coi `good` là trạng thái vĩnh viễn | Chứng chỉ đã bị thu hồi sau đó vẫn được chấp nhận | Gắn kết quả với thời điểm và giới hạn cache |
| Coi `unknown` như `good` | Không có căn cứ về trạng thái vẫn bị chấp nhận | Xử lý `unknown` theo chính sách riêng |
| Dùng phản hồi OCSP cho chứng chỉ khác | Sai trạng thái được áp dụng cho đối tượng không liên quan | Kiểm tra CertID và ngữ cảnh phản hồi |
| Tin responder không có thẩm quyền | Kẻ tấn công có thể cung cấp trạng thái giả | Xác minh chữ ký và quyền của responder |
| TTL cache dài hơn thời hạn dữ liệu | Cache tiếp tục cung cấp trạng thái quá cũ | Giới hạn TTL bởi `nextUpdate` và tuổi tối đa |
| Làm mới TTL khi đọc cache | Dữ liệu cũ có thể sống vô hạn | TTL dựa trên thời điểm phát hành/nhận có kiểm soát |
| Đồng hồ sai hoặc không được bảo vệ | Đánh giá freshness không đáng tin | Đồng bộ và giám sát đồng hồ |
| Kết hợp Delta CRL sai CRL nền | Bỏ sót hoặc diễn giải sai mục thu hồi | Kiểm tra số phiên bản, phạm vi và CRL nền tương thích |
| Dùng stapling mà không kiểm tra thời gian | Máy chủ có thể gửi phản hồi cũ | Kiểm tra freshness ở phía nhận |
| Fail open không giới hạn | Chứng chỉ đã thu hồi có thể tiếp tục được chấp nhận | Chính sách theo rủi ro, thời hạn ngoại lệ và giám sát |

## 15. Quy trình đánh giá một phản hồi trạng thái

Khi nhận CRL hoặc OCSP response, bên xác thực có thể áp dụng trình tự sau:

1. **Xác định đối tượng:** kiểm tra dữ liệu trạng thái áp dụng cho đúng CA, chứng chỉ và phạm vi.
2. **Xác minh nguồn:** kiểm tra chữ ký, chuỗi tin cậy và thẩm quyền của người ký hoặc responder.
3. **Kiểm tra nội dung:** xác định trạng thái `good`, `revoked` hoặc `unknown`, cùng các trường liên quan.
4. **Kiểm tra thời gian:** đánh giá `thisUpdate`, `nextUpdate`, `producedAt` và thời điểm nhận.
5. **Kiểm tra ràng buộc yêu cầu:** nếu dùng nonce, xác minh nonce phản hồi khớp yêu cầu hiện tại.
6. **Đánh giá cache:** xác định dữ liệu có trong TTL, còn trong giới hạn tuổi và không bị thay thế bởi trạng thái mới hơn hay không.
7. **Áp dụng chính sách lỗi:** xử lý timeout, `unknown`, thiếu `nextUpdate`, dữ liệu tương lai hoặc nguồn không khả dụng.
8. **Ra quyết định:** chỉ chấp nhận khi trạng thái và độ mới đáp ứng chính sách; nếu không, từ chối hoặc dùng ngoại lệ đã phê duyệt.
9. **Ghi nhận:** lưu nguồn, thời điểm, trạng thái, tuổi dữ liệu và lý do chấp nhận/từ chối.

Nếu nhận được nhiều phản hồi có thời điểm hoặc trạng thái khác nhau, không nên chọn phản hồi `good` chỉ vì nó thuận tiện. Cần xác định phản hồi nào mới hơn, có thẩm quyền, thuộc đúng phạm vi và đáp ứng chính sách. Một trạng thái `revoked` đã được xác minh phải được xử lý theo quy trình thu hồi; không ghi đè bằng một phản hồi `good` cũ hơn.

## 16. Ma trận kiểm thử độ mới và phát lại

Kiểm thử cần chứng minh bên xác thực từ chối dữ liệu không còn mới, phát hiện phản hồi không gắn với yêu cầu hiện tại và áp dụng đúng chính sách khi nguồn trạng thái không khả dụng.

| Trường hợp | Dữ liệu nhận được | Kết quả mong đợi |
|---|---|---|
| Phản hồi mới, chữ ký hợp lệ, trạng thái `good` | Mốc thời gian nằm trong giới hạn | Có thể tiếp tục các kiểm tra chứng chỉ khác |
| Phản hồi mới, trạng thái `revoked` | Chữ ký và nguồn hợp lệ | Từ chối chứng chỉ theo chính sách |
| Phản hồi `good` đã quá `nextUpdate` | Chữ ký vẫn hợp lệ | Không chấp nhận như trạng thái hiện hành |
| `thisUpdate` quá cũ | Dữ liệu vượt tuổi tối đa | Từ chối hoặc áp dụng ngoại lệ đã định, không mặc định `good` |
| `producedAt` nằm xa trong tương lai | Mốc thời gian bất hợp lý | Từ chối và ghi nhận lỗi thời gian |
| Phản hồi có nonce không khớp | Phản hồi có thể thuộc yêu cầu trước | Từ chối phản hồi |
| Phản hồi không có nonce trong chế độ bắt buộc nonce | Không ràng buộc với yêu cầu hiện tại | Từ chối |
| Phản hồi ký bởi responder không được ủy quyền | Chữ ký có thể đúng về toán học | Từ chối vì nguồn không có thẩm quyền |
| OCSP trả `unknown` | Không xác định được trạng thái | Áp dụng chính sách `unknown`, không coi là `good` |
| Responder timeout | Không có phản hồi mới | Áp dụng fail closed, cache giới hạn hoặc ngoại lệ được phê duyệt |
| CRL quá hạn | Chưa có CRL mới | Không coi CRL cũ là trạng thái hiện hành vô thời hạn |
| Delta CRL không khớp CRL nền | Không thể kết hợp đúng phạm vi | Từ chối bộ dữ liệu hoặc tải lại CRL đầy đủ phù hợp |
| Phản hồi `good` cũ sau khi có `revoked` mới | Hai dữ liệu xung đột thời gian | Không để phản hồi cũ ghi đè trạng thái thu hồi mới |
| Đồng hồ cục bộ lệch quá giới hạn | Mốc thời gian không đáng tin | Báo lỗi đồng hồ và áp dụng chính sách an toàn |
| Cache vượt TTL | Dữ liệu cũ còn lưu | Làm mới hoặc từ chối theo chính sách |

### Kiểm thử tình huống thu hồi đầu cuối

Một bài kiểm thử hữu ích mô phỏng toàn bộ vòng đời:

1. Tạo một chứng chỉ thử nghiệm chưa bị thu hồi.
2. Lấy phản hồi trạng thái `good` và lưu lại trong cache kiểm thử.
3. Thực hiện thu hồi chứng chỉ qua quy trình được kiểm soát.
4. Chờ hoặc kích hoạt việc công bố trạng thái mới theo cơ chế thử nghiệm.
5. Gửi lại phản hồi `good` cũ cho bên xác thực.
6. Xác nhận bên xác thực kiểm tra mốc thời gian, nonce hoặc giới hạn cache và không chấp nhận dữ liệu cũ ngoài chính sách.
7. Lấy trạng thái mới và xác nhận chứng chỉ bị từ chối.
8. Kiểm tra log ghi rõ phản hồi cũ, trạng thái mới và lý do quyết định.

Kiểm thử cần chạy trong môi trường cô lập với chứng chỉ và khóa thử nghiệm. Không thử phát lại phản hồi hoặc thao tác thu hồi trên chứng chỉ đang được dùng cho dịch vụ thật.

## 17. Ví dụ vận hành: responder gián đoạn trong lúc có sự cố khóa

Một tổ chức phát hiện khóa riêng của một dịch vụ có thể đã bị lộ và yêu cầu CA thu hồi chứng chỉ. Responder OCSP đang quá tải nên một số bên xác thực không lấy được trạng thái mới. Các bên này vẫn có phản hồi `good` trong cache từ trước sự cố.

Nếu chính sách chỉ dựa vào chữ ký phản hồi, các bên có thể tiếp tục chấp nhận chứng chỉ bị thu hồi. Một thiết kế có kiểm soát sẽ:

- Kiểm tra tuổi phản hồi và `nextUpdate` trước khi sử dụng cache.
- Không làm mới TTL chỉ vì phản hồi được đọc lại.
- Áp dụng fail closed cho tài nguyên có quyền cao khi không có trạng thái đủ mới.
- Nếu cần duy trì hoạt động thiết yếu, dùng ngoại lệ có thời hạn, giới hạn phạm vi và có phê duyệt.
- Phát thông báo thu hồi khẩn cấp đến các bên xác thực và vô hiệu hóa cache liên quan.
- Chấm dứt phiên hiện tại có thể phụ thuộc vào chứng chỉ bị ảnh hưởng.
- Theo dõi thời gian từ lúc thu hồi đến khi từng bên áp dụng trạng thái mới.
- Cấp cặp khóa và chứng chỉ mới sau khi xử lý nguyên nhân lộ khóa.

Khi responder phục hồi, các bên xác thực tải dữ liệu trạng thái mới, xác minh chữ ký và thời gian, sau đó xác nhận chứng chỉ cũ bị từ chối. Sự cố chỉ được xem là khép lại khi cả dữ liệu trạng thái, cache và phiên liên quan đã được xử lý theo chính sách.

## 18. Bảng kiểm triển khai

Trước khi đưa kiểm tra trạng thái chứng chỉ vào vận hành, hãy xác nhận:

1. Nguồn CRL/OCSP được xác định và có thẩm quyền cho CA phát hành.
2. Chữ ký, phạm vi và danh tính responder được xác minh.
3. `thisUpdate`, `nextUpdate`, `producedAt` và thời điểm nhận được kiểm tra theo chính sách.
4. Có tuổi tối đa khi `nextUpdate` không xuất hiện.
5. Đồng hồ được đồng bộ và có giám sát độ lệch.
6. Nonce được sử dụng và kiểm tra đúng nếu chính sách yêu cầu.
7. TTL cache không vượt giới hạn dữ liệu nguồn hoặc tuổi tối đa.
8. Cache có thể bị vô hiệu hóa khi có thu hồi khẩn cấp.
9. `good`, `revoked`, `unknown`, timeout và dữ liệu quá hạn có cách xử lý riêng.
10. CRL đầy đủ và Delta CRL được kết hợp theo đúng phạm vi và phiên bản.
11. Chính sách fail open/fail closed và ngoại lệ được tài liệu hóa theo mức rủi ro.
12. Có giám sát độ trễ thu hồi từ CA đến các bên xác thực.
13. Phiên hiện tại có thể bị chấm dứt khi trạng thái chứng chỉ thay đổi.
14. Các bài kiểm thử phát lại, cache cũ, sai nonce và lệch đồng hồ đã đạt.
15. Log ghi nhận đủ tuổi dữ liệu và lý do quyết định mà không làm lộ bí mật.

## 19. Những điều cần ghi nhớ

Một phản hồi trạng thái có chữ ký hợp lệ không tự chứng minh dữ liệu còn mới. CRL và OCSP đều có mốc thời gian để bên xác thực đánh giá tuổi và khoảng hiệu lực. `thisUpdate` mô tả thời điểm trạng thái được áp dụng; `nextUpdate` đặt giới hạn dự kiến cho dữ liệu mới hơn; `producedAt` cho biết thời điểm responder tạo phản hồi. Khi các mốc không hợp lý, quá hạn hoặc vượt tuổi tối đa, bên xác thực không nên coi dữ liệu là trạng thái hiện hành.

Phát lại phản hồi `good` cũ có thể khiến chứng chỉ đã bị thu hồi vẫn được chấp nhận. Nonce giúp ràng buộc phản hồi với yêu cầu hiện tại khi được hỗ trợ và kiểm tra đúng. Cache cải thiện hiệu năng nhưng phải có TTL giới hạn, tôn trọng thời hạn nguồn và có cơ chế vô hiệu hóa khi thu hồi khẩn cấp. CRL đầy đủ, Delta CRL và OCSP stapling đều cần được kiểm tra đúng phạm vi và độ mới.

Cuối cùng, độ mới là một quyết định chính sách cân bằng giữa an toàn và khả năng sẵn sàng. Hệ thống cần quy định cách xử lý dữ liệu `unknown`, timeout, nguồn không khả dụng và đồng hồ sai; đồng thời giám sát độ trễ từ khi thu hồi đến khi mọi bên xác thực áp dụng. Khi kiểm tra cả nguồn, nội dung, thời gian và ngữ cảnh yêu cầu, hệ thống giảm nguy cơ dùng lại phản hồi cũ để chấp nhận một chứng chỉ không còn được tin cậy.
