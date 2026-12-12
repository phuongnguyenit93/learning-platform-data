# Bộ nhớ đệm, thời điểm cập nhật và độ trễ khi một chứng chỉ bị thu hồi

Khi một chứng chỉ số bị thu hồi, CA hoặc đơn vị được ủy quyền công bố trạng thái mới để các bên xác minh biết rằng chứng chỉ không còn được tin cậy theo chính sách áp dụng. Tuy nhiên, trạng thái thu hồi không tự động xuất hiện đồng thời ở mọi máy khách, proxy, gateway và dịch vụ. CRL có thể được tải và lưu trong bộ nhớ đệm; phản hồi OCSP có thể được cache; các hệ thống phân tán có thể cập nhật ở những thời điểm khác nhau. Vì vậy, giữa thời điểm quyết định thu hồi và thời điểm mọi bên phụ thuộc ngừng chấp nhận chứng chỉ có thể tồn tại một khoảng trễ.

Quản lý độ trễ thu hồi là một phần của thiết kế bảo mật và tính sẵn sàng. Tổ chức cần hiểu thời điểm nào dữ liệu trạng thái được tạo, thời hạn dữ liệu có thể được sử dụng, cách cache làm mới, cách thông tin lan truyền và cách ứng dụng phản ứng khi không lấy được trạng thái mới. Việc chỉ gửi yêu cầu thu hồi cho CA chưa chứng minh rằng mọi hệ thống đã ngừng tin chứng chỉ.

Bài học trình bày các nguyên tắc quản lý trạng thái thu hồi ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Thu hồi không đồng nghĩa với hiệu lực thay đổi tức thời ở mọi nơi

Thu hồi là hành động làm cho một chứng chỉ không còn được chấp nhận trước thời điểm hết hạn tự nhiên, theo cơ chế trạng thái và chính sách của bên xác minh. CA phát hành hoặc đơn vị có thẩm quyền cập nhật thông tin trạng thái, ví dụ phát hành CRL mới hoặc cung cấp phản hồi OCSP cho biết chứng chỉ đã bị thu hồi.

Một relying party chỉ có thể đưa ra quyết định dựa trên thông tin mà nó đã nhận và kiểm tra. Nếu nó đang dùng CRL cũ, cache OCSP chưa hết hạn hoặc một bản sao trạng thái chưa được cập nhật, nó có thể chưa biết sự kiện thu hồi mới. Mức độ trễ phụ thuộc vào:

- Thời gian CA xử lý yêu cầu và công bố trạng thái.
- Lịch phát hành CRL, CRL delta và thời gian `nextUpdate`.
- Cache ở responder, proxy, gateway, client hoặc hạ tầng phân phối.
- Thời gian truyền và đồng bộ dữ liệu giữa các vùng hoặc nút.
- Chính sách làm mới, thời gian sống (TTL) và hành vi khi nguồn trạng thái không truy cập được.
- Việc ứng dụng tái sử dụng kết nối, phiên TLS hoặc quyết định xác thực đã có.

Do đó, “CA đã thu hồi” và “mọi dịch vụ đã từ chối chứng chỉ” là hai trạng thái khác nhau. Quy trình vận hành cần theo dõi cả việc công bố lẫn việc các bên phụ thuộc đã nhận biết và áp dụng trạng thái mới.

## CRL và các mốc thời gian quan trọng

Certificate Revocation List (CRL) là danh sách được ký bởi CA hoặc đơn vị phát hành CRL được ủy quyền, liệt kê các chứng chỉ đã bị thu hồi trong phạm vi của danh sách. Một CRL thường chứa:

- `thisUpdate`: thời điểm CRL hiện tại được phát hành hoặc bắt đầu có hiệu lực theo dữ liệu CRL.
- `nextUpdate`: thời điểm dự kiến muộn nhất mà một CRL mới sẽ được phát hành; sau mốc này, CRL hiện tại không còn được xem là mới theo lịch công bố.
- Issuer và thông tin nhận diện phạm vi CRL.
- Các serial number bị thu hồi và thời điểm thu hồi tương ứng.
- Lý do thu hồi nếu được cung cấp.
- Chữ ký của bên phát hành CRL.

Ví dụ về cách đọc mốc thời gian:

```text
thisUpdate = 2026-12-12T00:00:00Z
nextUpdate = 2026-12-12T12:00:00Z

Verifier lấy CRL lúc 08:00Z:
  - CRL đã được phát hành trước thời điểm hiện tại.
  - CRL vẫn nằm trong khoảng thời gian công bố dự kiến.
  - Nhưng CRL có thể chưa chứa một quyết định thu hồi được đưa ra sau 00:00Z.
```

`nextUpdate` không phải cam kết rằng mọi sự kiện thu hồi đều được công bố ngay lập tức trước mốc đó. Nó biểu thị lịch dự kiến cập nhật của CRL. Nếu một chứng chỉ bị thu hồi ngay sau `thisUpdate`, relying party đang dùng CRL đó có thể chưa thấy số sê-ri của chứng chỉ cho đến lần phát hành tiếp theo.

Verifier cần kiểm tra chữ ký CRL, issuer, phạm vi, thời gian, số phiên bản hoặc chỉ báo liên quan theo chuẩn, và tính phù hợp với chứng chỉ cần kiểm tra. Không nên chỉ tải một tệp có tên “crl” rồi tin nội dung. CRL có thể bị cache bởi client hoặc proxy; việc cache giảm số lần tải và tăng khả năng sẵn sàng nhưng kéo dài khoảng thời gian mà dữ liệu cũ có thể được dùng.

### CRL đầy đủ và delta CRL

CRL đầy đủ chứa danh sách trạng thái trong phạm vi được công bố tại thời điểm phát hành. Delta CRL chỉ mang những thay đổi kể từ một CRL cơ sở thích hợp, giúp giảm kích thước dữ liệu cần truyền. Bên xác minh muốn dùng delta CRL phải có CRL cơ sở tương ứng và kết hợp đúng phiên bản theo quy tắc của chuẩn.

Nếu cache giữ CRL cơ sở cũ hoặc delta CRL không khớp, verifier không được tự ghép các danh sách tùy ý. Nó phải xác định bộ dữ liệu trạng thái có đầy đủ, đúng issuer và đúng phạm vi hay không. Một delta CRL mới không tự thay thế mọi CRL cơ sở trong mọi cấu hình.

## OCSP và cache phản hồi trạng thái

Online Certificate Status Protocol (OCSP) cho phép verifier truy vấn trạng thái của một chứng chỉ cụ thể thay vì tải toàn bộ CRL. Phản hồi thường chứa trạng thái như `good`, `revoked` hoặc `unknown`, thông tin thời gian và chữ ký của responder hoặc bên được ủy quyền.

Các mốc thời gian thường gặp trong phản hồi OCSP gồm:

- `producedAt`: thời điểm responder tạo phản hồi.
- `thisUpdate`: thời điểm thông tin trạng thái được xác nhận là hiện hành.
- `nextUpdate`: thời điểm dự kiến có thông tin trạng thái mới hơn.
- `revocationTime`: thời điểm thu hồi được ghi nhận cho chứng chỉ nếu trạng thái là `revoked`.

Verifier cần xác minh chữ ký phản hồi, thẩm quyền của responder, CertID phù hợp với chứng chỉ được hỏi, thời điểm và trạng thái. Phản hồi OCSP có thể được cache để giảm tải và độ trễ. Tuy nhiên, một phản hồi `good` được tạo trước khi chứng chỉ bị thu hồi có thể tiếp tục được sử dụng trong khoảng cache cho phép nếu chính sách và thời hạn phản hồi không buộc làm mới sớm hơn.

Trạng thái `good` có ý nghĩa trong phạm vi dữ liệu mà responder cung cấp: responder không báo chứng chỉ đó bị thu hồi theo thông tin hiện có. Không nên diễn giải nó thành bằng chứng độc lập rằng chứng chỉ đã được phát hành hợp lệ, tên đúng với dịch vụ, khóa chưa bị lộ hoặc mọi chính sách xác minh khác đều đạt.

### Cache key phải nhận diện đúng chứng chỉ

Cache trạng thái không nên được định danh chỉ bằng Subject hoặc SAN. Nhiều chứng chỉ có thể cùng Subject/SAN nhưng khác khóa, issuer hoặc serial. OCSP CertID liên kết truy vấn với issuer và serial theo cơ chế của giao thức; hệ thống cache cần giữ đủ thành phần để không trả trạng thái của chứng chỉ này cho chứng chỉ khác.

Khi chứng chỉ được cấp lại, serial và fingerprint thường thay đổi. Bản ghi cache của chứng chỉ cũ không được áp dụng nhầm cho chứng chỉ mới. Ngược lại, một phản hồi cũ của chứng chỉ mới cũng không làm chứng chỉ cũ trở nên hợp lệ. Cache phải phân biệt chính xác issuer, serial và các yếu tố định danh cần thiết theo giao thức.

## TTL, thời hạn trạng thái và chính sách làm mới

TTL (time to live) quy định một bản ghi cache có thể được dùng trong bao lâu trước khi cần làm mới. Trong hệ thống kiểm tra thu hồi, TTL có thể đến từ chính sách cache, header HTTP, thời hạn dữ liệu CRL/OCSP hoặc quy tắc cục bộ của verifier. Các lớp cache khác nhau có thể có TTL khác nhau.

Một thiết kế cần phân biệt:

| Khái niệm | Ý nghĩa vận hành | Câu hỏi cần trả lời |
|---|---|---|
| Tuổi dữ liệu | Thời gian từ lúc CRL/OCSP được tạo hoặc cập nhật | Dữ liệu đã cũ bao lâu? |
| `nextUpdate` | Mốc dự kiến có trạng thái mới hơn | Sau thời điểm nào không nên tiếp tục coi dữ liệu hiện tại là mới? |
| Cache TTL | Thời gian một lớp cache giữ bản sao | Cache sẽ kiểm tra hoặc tải lại khi nào? |
| Refresh interval | Khoảng cách giữa các lần chủ động làm mới | Hệ thống có chủ động cập nhật trước khi dữ liệu hết hạn không? |
| Maximum staleness | Giới hạn tuổi dữ liệu cũ mà chính sách còn cho phép | Hệ thống chấp nhận rủi ro dùng dữ liệu cũ tối đa bao lâu? |

Không nên đặt TTL dài hơn giới hạn độ mới mà chính sách bảo mật cho phép. Nếu TTL quá dài, một trạng thái `good` cũ có thể tiếp tục được dùng sau khi chứng chỉ đã bị thu hồi. Nếu TTL quá ngắn, hệ thống có thể tạo lượng truy vấn lớn, tăng tải cho CA/responder và phụ thuộc mạnh vào tính sẵn sàng của dịch vụ trạng thái.

Một chiến lược cân bằng thường làm mới trước `nextUpdate`, thêm khoảng đệm để xử lý sự cố mạng và giới hạn tuổi tối đa của dữ liệu. Có thể dùng jitter (độ lệch ngẫu nhiên nhỏ) để tránh mọi client cùng làm mới tại một thời điểm. Khi làm mới thất bại, verifier phải áp dụng chính sách rõ ràng thay vì kéo dài cache vô hạn.

## Độ trễ lan truyền sau khi thu hồi

Một sự kiện thu hồi thường đi qua nhiều bước trước khi được mọi relying party áp dụng:

```mermaid
sequenceDiagram
    participant O as Người có thẩm quyền
    participant CA as CA / hệ thống trạng thái
    participant D as CRL hoặc OCSP responder
    participant C as Cache / proxy / gateway
    participant V as Verifier / dịch vụ
    O->>CA: Gửi và phê duyệt yêu cầu thu hồi
    CA->>CA: Ghi nhận trạng thái thu hồi
    CA->>D: Cập nhật CRL hoặc dữ liệu OCSP
    D-->>C: Dữ liệu trạng thái mới
    C-->>V: Phản hồi mới khi cache được làm mới
    V->>V: Xác minh chữ ký, thời gian và trạng thái
    V-->>V: Từ chối chứng chỉ theo chính sách
```

Thời điểm cập nhật tại CA, thời điểm CRL/OCSP phản ánh sự kiện, thời điểm cache làm mới và thời điểm verifier dùng dữ liệu mới có thể khác nhau. Độ trễ tổng thể có thể gồm:

1. Thời gian tiếp nhận và phê duyệt yêu cầu thu hồi.
2. Thời gian cập nhật cơ sở dữ liệu trạng thái tại CA.
3. Thời gian tạo CRL mới hoặc cập nhật responder.
4. Thời gian phân phối dữ liệu đến các vùng và cache.
5. Thời gian cache cũ hết hạn hoặc bị vô hiệu hóa.
6. Thời gian verifier kiểm tra lại trạng thái thay vì tái sử dụng kết quả cũ.

Một hệ thống có thể công bố trạng thái mới nhanh ở CA nhưng vẫn có độ trễ dài tại client do cache cũ. Một hệ thống khác có thể cache ngắn nhưng responder cập nhật chậm. Muốn cải thiện độ trễ, cần đo từng giai đoạn và xác định điểm nghẽn thay vì chỉ thay đổi TTL ở một nơi.

## Các lớp cache và điểm cần quản lý

Thông tin trạng thái có thể được lưu ở nhiều lớp:

| Lớp | Ví dụ dữ liệu lưu | Rủi ro khi không làm mới đúng |
|---|---|---|
| CA hoặc kho trạng thái | Bản ghi thu hồi và CRL được phát hành | Dữ liệu nguồn chưa phản ánh quyết định mới |
| OCSP responder | Trạng thái chứng chỉ đã tra cứu hoặc dữ liệu được tổng hợp | Trả phản hồi cũ dù CA đã cập nhật |
| HTTP cache hoặc proxy | CRL/OCSP response được tải qua mạng | Cache trung gian giữ nội dung quá thời hạn |
| Hệ điều hành hoặc thư viện xác minh | CRL, OCSP response hoặc kết quả kiểm tra | Ứng dụng tiếp tục dùng trạng thái đã cache theo chính sách cục bộ |
| Ứng dụng hoặc gateway | Kết quả xác minh chứng chỉ, phiên xác thực hoặc principal | Không kiểm tra lại trạng thái khi có yêu cầu mới |
| Hạ tầng phân phối | Bản sao CRL hoặc dữ liệu trạng thái ở nhiều vùng | Các vùng có thể cập nhật lệch nhau |

Không phải mọi thành phần đều cache cùng một cách. Một số chỉ cache phản hồi HTTP; một số cache kết quả xác minh; một số giữ phiên TLS đã thiết lập. Cần lập bản đồ các lớp cache và xác định TTL, cách làm mới, cách xóa cache, cách quan sát tuổi dữ liệu và chủ sở hữu vận hành cho từng lớp.

### OCSP stapling và trạng thái được máy chủ cung cấp

Với OCSP stapling, máy chủ TLS lấy phản hồi OCSP và gửi kèm phản hồi đó trong quá trình bắt tay để client không cần tự truy vấn responder trong mỗi kết nối. Cách này giảm số truy vấn trực tiếp từ client và cải thiện riêng tư, độ trễ. Tuy nhiên, phản hồi stapled vẫn có thời gian hiệu lực và có thể cũ.

Máy chủ phải làm mới phản hồi trước khi hết thời hạn sử dụng và không tiếp tục staple phản hồi đã quá hạn theo chính sách. Client vẫn phải kiểm tra chữ ký, thẩm quyền responder và các mốc thời gian. Nếu máy chủ không thể lấy phản hồi mới, hành vi của nó và client phụ thuộc vào cấu hình cùng chính sách xác minh; không được giả định stapling luôn cung cấp trạng thái tức thời.

Một số giao thức hoặc triển khai có cơ chế trạng thái khác, nhưng nguyên tắc vẫn giống nhau: dữ liệu được gửi kèm hoặc cache chỉ hữu ích nếu verifier đánh giá tuổi, nguồn và phạm vi áp dụng.

## Cache invalidation và cập nhật khẩn cấp

Khi chứng chỉ bị thu hồi vì nghi lộ khóa hoặc sự cố nghiêm trọng, chờ TTL tự hết có thể không đáp ứng yêu cầu rủi ro. Tổ chức cần một quy trình cập nhật khẩn cấp có thể:

- Yêu cầu CA phát hành CRL mới hoặc cập nhật OCSP theo cơ chế được hỗ trợ.
- Làm mới hoặc vô hiệu hóa cache ở responder, proxy và các lớp phân phối có quyền kiểm soát.
- Gửi tín hiệu đến verifier/gateway để làm mới trạng thái hoặc xóa kết quả xác minh cũ.
- Thu hồi phiên, token hoặc quyền ứng dụng được cấp dựa trên danh tính có thể bị xâm phạm.
- Chuyển dịch vụ sang chứng chỉ và khóa thay thế đã được xác minh.
- Theo dõi các nút, vùng, thiết bị ngoại tuyến và đối tác chưa xác nhận cập nhật.

Cache invalidation cần được thiết kế trước. Nếu không biết bản sao trạng thái đang nằm ở đâu hoặc ai quản lý, việc yêu cầu “xóa cache toàn hệ thống” có thể không thực hiện được hoặc gây gián đoạn. Với cache phân tán, cần xác định cách truyền sự kiện, xác nhận từng vùng đã áp dụng và xử lý nút tạm thời mất kết nối.

Không nên xóa cache tùy tiện mà không có dữ liệu thay thế hoặc chính sách khi không thể truy vấn trạng thái mới. Một verifier có thể chuyển từ dùng CRL cache sang phải gọi responder trực tiếp; nếu responder quá tải, hệ thống có thể tạo sự cố diện rộng. Cập nhật khẩn cấp cần đi kèm kế hoạch năng lực, giám sát và phương án khi nguồn trạng thái không sẵn sàng.

## Fail-open, fail-closed và dữ liệu trạng thái cũ

Khi không thể lấy trạng thái mới, verifier phải quyết định có tiếp tục chấp nhận chứng chỉ dựa trên dữ liệu hiện có hay từ chối kết nối. Hai lựa chọn thường được mô tả là:

- **Fail-closed:** từ chối hoặc không hoàn tất xác thực khi không thể kiểm tra trạng thái theo yêu cầu.
- **Fail-open:** tiếp tục chấp nhận trong một số điều kiện khi nguồn trạng thái không truy cập được hoặc không có dữ liệu mới.

Fail-closed giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng có thể làm gián đoạn dịch vụ khi CA, responder hoặc mạng gặp sự cố. Fail-open cải thiện khả năng sẵn sàng nhưng tạo cửa sổ mà chứng chỉ đã bị thu hồi có thể vẫn được chấp nhận. Một chính sách trung gian có thể cho phép dùng dữ liệu cache trong một giới hạn tuổi tối đa, sau đó chuyển sang từ chối hoặc yêu cầu xử lý khác.

Quyết định cần dựa trên loại dịch vụ và hậu quả. Dịch vụ quản trị nhạy cảm, xác thực quyền cao hoặc xử lý giao dịch quan trọng có thể cần chính sách nghiêm ngặt hơn một dịch vụ ít rủi ro. Không nên đặt một chính sách chung cho mọi chứng chỉ nếu mức tác động khác nhau.

| Điều kiện | Hành vi có thể cân nhắc | Điểm phải ghi rõ |
|---|---|---|
| CRL/OCSP mới và hợp lệ | Dùng trạng thái đã xác minh | Kiểm tra chữ ký, issuer, CertID/phạm vi và thời gian |
| Dữ liệu cache còn trong giới hạn tuổi | Dùng dữ liệu cache theo chính sách | Tuổi tối đa, mốc làm mới và mức rủi ro chấp nhận |
| Dữ liệu đã quá `nextUpdate` hoặc quá TTL cho phép | Từ chối hoặc chuyển sang quy trình kiểm tra khác | Không âm thầm coi dữ liệu cũ là mới |
| Responder không truy cập được | Fail-open có giới hạn hoặc fail-closed | Dịch vụ nào được áp dụng, thời gian giới hạn và cách giám sát |
| Phản hồi `unknown` | Không suy diễn thành `good` | Quy trình xử lý và nguồn thay thế nếu có |
| Có thông báo thu hồi khẩn cấp đáng tin cậy | Làm mới hoặc vô hiệu hóa trạng thái cache theo quy trình | Bằng chứng sự kiện, phạm vi và xác nhận các verifier đã cập nhật |

`unknown` không giống `good`. Nó có nghĩa responder không cung cấp được kết luận trạng thái theo yêu cầu. Chính sách cần quy định cách xử lý; không được tự động đổi `unknown` thành `good` chỉ để tránh lỗi kết nối.

## Kết nối TLS đã thiết lập và phiên được tái sử dụng

Thu hồi chứng chỉ không tự động chấm dứt mọi kết nối TLS đã được thiết lập trước đó. Nhiều hệ thống chỉ kiểm tra chứng chỉ và trạng thái trong quá trình bắt tay hoặc tại thời điểm xác thực. Một kết nối dài hạn có thể tiếp tục tồn tại cho đến khi đóng, hết thời hạn hoặc bị hệ thống chủ động chấm dứt.

Việc tái sử dụng phiên TLS hoặc session ticket cũng có thể làm thay đổi thời điểm kiểm tra chứng chỉ, tùy phiên bản giao thức, cấu hình và triển khai. Không nên giả định mọi lần tiếp tục phiên đều thực hiện lại toàn bộ quy trình xác minh chứng chỉ và thu hồi giống một lần bắt tay mới. Với sự cố nghiêm trọng, tổ chức cần xem xét cả kết nối đang mở, phiên có thể được tái sử dụng, token ứng dụng và cache principal.

Các biện pháp vận hành có thể bao gồm:

- Đóng hoặc tái khởi tạo kết nối dài hạn theo chính sách sự cố.
- Thu hồi phiên xác thực, token hoặc credential ứng dụng dựa trên danh tính bị ảnh hưởng.
- Giới hạn thời gian sống của phiên và yêu cầu xác minh lại cho hành động nhạy cảm.
- Làm mới trạng thái tại gateway hoặc điểm kết thúc TLS.
- Xác minh các nút đã nhận cấu hình thu hồi và không còn dùng chứng chỉ cũ.

Đây là quyết định ở cả tầng TLS lẫn tầng ứng dụng. CRL/OCSP cập nhật không tự động thu hồi token hoặc chấm dứt một phiên nghiệp vụ đã được cấp trước đó.

## Đo lường độ trễ thu hồi

Để biết hệ thống thực sự phản ứng nhanh đến đâu, cần đo thời gian ở nhiều mốc thay vì chỉ ghi thời điểm gửi yêu cầu thu hồi. Một tập mốc tham khảo:

| Mốc | Sự kiện |
|---|---|
| T0 | Sự cố hoặc quyết định thu hồi được xác nhận |
| T1 | CA ghi nhận trạng thái revoked |
| T2 | CRL mới được phát hành hoặc OCSP responder phản ánh trạng thái mới |
| T3 | Các cache và vùng phân phối có dữ liệu mới |
| T4 | Verifier/gateway đầu tiên từ chối chứng chỉ |
| T5 | Tất cả verifier trong phạm vi được xác nhận đã từ chối |
| T6 | Phiên, token và các điểm sử dụng liên quan đã được xử lý theo kế hoạch |

Từ các mốc này có thể tính:

- Độ trễ xử lý tại CA: `T1 - T0`.
- Độ trễ công bố trạng thái: `T2 - T1`.
- Độ trễ lan truyền/cache: `T3 - T2`.
- Độ trễ áp dụng ở verifier: `T5 - T2`.
- Thời gian xử lý toàn bộ tác động: `T6 - T0`.

Các chỉ số nên được phân đoạn theo CA, loại trạng thái, vùng địa lý, loại verifier, mức độ quan trọng và phương thức kiểm tra. Cần đồng bộ đồng hồ giữa các hệ thống và ghi nhận nguồn thời gian. Nếu đồng hồ sai, phép đo độ trễ có thể âm hoặc gây hiểu nhầm về thứ tự sự kiện.

Không nên chỉ đo một verifier thử nghiệm rồi suy ra mọi hệ thống đã cập nhật. Cần có danh sách điểm xác minh quan trọng, cơ chế kiểm tra định kỳ và xác nhận từ các đối tác hoặc thiết bị ngoại tuyến khi có thể. Một số relying party bên ngoài không thể được tổ chức quan sát trực tiếp; cần hợp đồng, SLA hoặc quy trình thông báo để quản lý giới hạn đó.

## Ví dụ tình huống vận hành

Một chứng chỉ máy khách của workload bị nghi lộ khóa. Nhóm PKI phê duyệt thu hồi và CA ghi nhận trạng thái `revoked`. Tuy nhiên, một gateway ở vùng khác đang dùng phản hồi OCSP cache được tạo trước sự cố. Một kết nối TLS dài hạn đã xác thực workload trước khi thu hồi vẫn đang mở.

Phản ứng cần giải quyết nhiều lớp:

1. CA cập nhật trạng thái và cung cấp phản hồi mới; nhóm PKI xác minh chữ ký, thời điểm và định danh chứng chỉ.
2. Gateway làm mới hoặc vô hiệu hóa cache cũ theo quy trình khẩn cấp, rồi kiểm tra lại trạng thái.
3. Kết nối đang mở được xử lý theo chính sách; token và principal ứng dụng liên quan được đánh giá riêng.
4. Workload tạo khóa mới và nhận chứng chỉ thay thế sau khi hoàn tất xác minh cần thiết.
5. Các gateway, vùng và dịch vụ phụ thuộc được cập nhật; nhóm vận hành xác nhận chứng chỉ mới hoạt động và chứng chỉ cũ không còn được chấp nhận.
6. Các mốc T0 đến T6 được ghi nhận để đo độ trễ và tìm điểm nghẽn.

Nếu chỉ hoàn thành bước đầu tiên rồi đóng sự cố, hệ thống có thể vẫn chấp nhận chứng chỉ cũ ở một số điểm. Nếu chỉ xóa cache mà không kiểm soát tải lên responder, việc cập nhật khẩn cấp có thể gây quá tải. Quy trình cần phối hợp công bố trạng thái, cache, verifier và tầng ứng dụng.

## Các lỗi thường gặp khi quản lý cache và độ trễ

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng thu hồi tại CA có hiệu lực tức thời ở mọi client | Bỏ sót cache và verifier chưa cập nhật | Theo dõi các mốc công bố, phân phối và áp dụng |
| Cache phản hồi `good` quá lâu | Chứng chỉ đã thu hồi vẫn có thể được chấp nhận | Giới hạn TTL và maximum staleness theo rủi ro |
| Bỏ qua `nextUpdate` | Dùng CRL/OCSP quá cũ | Kiểm tra mốc thời gian và chính sách freshness |
| Dùng cache key chỉ dựa vào Subject/SAN | Trạng thái của chứng chỉ này có thể bị gán nhầm cho chứng chỉ khác | Nhận diện theo issuer và serial/CertID phù hợp |
| Xem `unknown` là `good` | Chấp nhận chứng chỉ khi không có kết luận trạng thái | Quy định riêng hành vi với unknown và lỗi truy vấn |
| Mỗi vùng cache cập nhật độc lập không có giám sát | Một số verifier tiếp tục dùng dữ liệu cũ | Theo dõi phiên bản, tuổi dữ liệu và xác nhận cập nhật theo vùng |
| Xóa cache đồng loạt không chuẩn bị năng lực responder | Tạo đột biến truy vấn và gây gián đoạn | Có kế hoạch refresh theo đợt, jitter và capacity |
| Chỉ xử lý bắt tay mới | Kết nối dài hạn hoặc token cũ tiếp tục hoạt động | Xem xét session, kết nối, token và principal ở tầng ứng dụng |
| Đóng sự cố khi CRL mới đã phát hành | Endpoint vẫn có thể trình bày chứng chỉ cũ hoặc verifier chưa nhận CRL | Xác minh tại các điểm sử dụng và relying party quan trọng |
| Không đồng bộ đồng hồ | Đánh giá sai tuổi dữ liệu và thời điểm thu hồi | Đồng bộ thời gian và giám sát clock skew |

## Tiêu chí kiểm thử và review

Khi review hệ thống kiểm tra trạng thái chứng chỉ, hãy xác nhận:

1. CRL và OCSP được xác minh chữ ký, issuer, phạm vi, CertID và các mốc thời gian thích hợp.
2. `thisUpdate`, `nextUpdate`, `producedAt`, `revocationTime`, TTL và maximum staleness được hiểu đúng và không mâu thuẫn.
3. Cache key phân biệt chứng chỉ theo issuer và serial hoặc định danh giao thức tương ứng, không chỉ theo Subject/SAN.
4. Cache được làm mới trước khi dữ liệu vượt giới hạn tuổi; lỗi refresh không kéo dài cache vô hạn.
5. Cơ chế cache invalidation khẩn cấp có chủ sở hữu, phạm vi, xác nhận và phương án khi nguồn trạng thái quá tải.
6. OCSP stapling không tiếp tục cung cấp phản hồi quá hạn theo chính sách; client vẫn xác minh phản hồi.
7. `unknown`, lỗi mạng và dữ liệu quá hạn có hành vi rõ ràng theo fail-open/fail-closed đã được phê duyệt.
8. Các lớp cache và verifier ở nhiều vùng được quan sát; độ trễ lan truyền được đo từ sự kiện thu hồi đến lúc áp dụng.
9. Kết nối dài hạn, TLS session resumption, token và principal ứng dụng được xem xét trong sự cố nghiêm trọng.
10. Chứng chỉ thay thế được xác minh và triển khai; mọi điểm sử dụng còn dựa vào chứng chỉ cũ đều được theo dõi.

Các tình huống kiểm thử nên gồm thu hồi ngay sau khi CRL được phát hành, phản hồi OCSP `good` còn trong TTL, dữ liệu đã quá `nextUpdate`, responder không truy cập được, `unknown`, cache phân tán lệch phiên bản, OCSP stapling cũ, hai verifier nhận dữ liệu ở thời điểm khác nhau và một kết nối dài hạn đã mở trước khi thu hồi. Kiểm thử cần xác nhận cả quyết định bảo mật lẫn khả năng phục hồi khi nguồn trạng thái hoạt động trở lại.

## Kết luận

Độ trễ thu hồi xuất hiện vì trạng thái phải được ghi nhận, công bố, phân phối, làm mới qua các lớp cache và áp dụng tại từng verifier. `thisUpdate`, `nextUpdate`, TTL và tuổi dữ liệu giúp xác định freshness; CRL, delta CRL, OCSP và OCSP stapling có cơ chế phân phối khác nhau nhưng đều cần kiểm tra chữ ký, phạm vi và thời gian. Chính sách phải quy định maximum staleness, fail-open/fail-closed, cách xử lý `unknown` và quy trình cache invalidation khẩn cấp. Thu hồi cũng không tự chấm dứt kết nối TLS hoặc token đã được cấp. Chỉ khi đo và xác nhận từ sự kiện thu hồi đến tất cả điểm xác minh cùng các phiên liên quan, tổ chức mới có thể đánh giá độ trễ thực tế và mức độ rủi ro còn lại.
