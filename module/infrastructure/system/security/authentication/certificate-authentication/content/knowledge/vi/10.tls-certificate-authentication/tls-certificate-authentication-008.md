# Finished và kiểm tra toàn vẹn tiến trình bắt tay TLS

Trong TLS, hai bên không chỉ cần thống nhất thuật toán và thiết lập khóa phiên. Họ còn phải xác nhận rằng tiến trình bắt tay đã diễn ra đúng thứ tự, các thông điệp quan trọng không bị sửa đổi và cả hai bên đang tính toán trên cùng một lịch sử bắt tay. Thông điệp `Finished` đảm nhiệm vai trò kiểm tra mật mã quan trọng này.

`Finished` chứa một giá trị xác minh được tính từ bí mật của phiên và bản băm của các thông điệp bắt tay trước đó. Bên nhận tự tính giá trị mong đợi rồi so sánh với giá trị nhận được. Nếu khác nhau, bên nhận không được coi bắt tay đã hoàn tất thành công. Cơ chế này ràng buộc khóa phiên với transcript của bắt tay, giúp phát hiện sửa đổi, bỏ sót, chèn hoặc thay đổi thứ tự thông điệp trong phạm vi được giao thức bảo vệ.

Bài học tập trung vào nguyên tắc giao thức và bảo mật TLS, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Transcript của tiến trình bắt tay là gì?

Transcript là chuỗi các thông điệp bắt tay TLS được đưa vào phép băm theo đúng thứ tự và cách mã hóa mà giao thức quy định. Transcript phản ánh những gì hai bên đã trao đổi trong quá trình thương lượng và xác thực.

Các thông điệp có thể xuất hiện trong transcript tùy phiên bản TLS và kiểu bắt tay, ví dụ:

- `ClientHello`: đề xuất phiên bản, bộ mật mã, phần mở rộng và các tham số từ máy khách.
- `ServerHello`: lựa chọn tham số bắt tay của máy chủ.
- `EncryptedExtensions`: các phần mở rộng được máy chủ chọn trong TLS 1.3.
- `Certificate`: chuỗi chứng chỉ được trình bày để xác thực danh tính.
- `CertificateVerify`: chữ ký chứng minh quyền kiểm soát khóa riêng và ràng buộc với transcript trong bắt tay TLS 1.3.
- `ServerKeyExchange`, `ClientKeyExchange` hoặc các thông điệp liên quan đến trao đổi khóa trong những phiên bản/cơ chế tương ứng.
- `CertificateRequest`, `Certificate`, `CertificateVerify` của máy khách khi xác thực hai chiều.

Transcript không đơn thuần là nội dung văn bản đã hiển thị trong log. Nó dựa trên biểu diễn giao thức chính xác của từng thông điệp, gồm header và nội dung được mã hóa theo định dạng TLS. Thay đổi một byte, bỏ một thông điệp hoặc thay đổi thứ tự có thể làm giá trị băm khác đi.

### 1.1. Transcript hash

Thay vì giữ toàn bộ lịch sử để đưa trực tiếp vào mỗi phép tính, TLS dùng hàm băm được quy định bởi bộ mật mã hoặc phiên bản giao thức. Kết quả là `Transcript-Hash` hoặc giá trị băm tương ứng của chuỗi thông điệp bắt tay.

Về khái niệm:

```text
Transcript = HandshakeMessage_1 || HandshakeMessage_2 || ... || HandshakeMessage_n
TranscriptHash = Hash(Transcript)
```

Ký hiệu `||` biểu thị nối các byte theo đúng thứ tự giao thức. Hai bên chỉ thu được cùng transcript hash nếu cùng xử lý một chuỗi thông điệp bắt tay giống nhau theo cùng quy tắc.

Transcript hash không phải hàm băm của toàn bộ dữ liệu ứng dụng truyền sau khi bắt tay. Nó ràng buộc các thông điệp bắt tay thuộc phạm vi mà phiên bản TLS quy định. Sau khi bắt tay, TLS record protection bảo vệ dữ liệu ứng dụng bằng khóa và cơ chế xác thực riêng của record layer.

## 2. Vai trò của thông điệp Finished

`Finished` là thông điệp bắt tay dùng để kiểm tra rằng bên gửi có đúng bí mật mật mã của phiên và đang xác nhận cùng transcript. Giá trị bên trong thông điệp thường được gọi là `verify_data`.

Khi nhận `Finished`, bên nhận cần:

1. Xác định đúng bí mật và khóa xác minh theo phiên bản TLS cùng trạng thái key schedule hiện tại.
2. Tính transcript hash của các thông điệp bắt tay thuộc phạm vi được quy định trước thông điệp `Finished` đang kiểm tra.
3. Tính giá trị `verify_data` mong đợi theo thuật toán của phiên bản TLS.
4. So sánh giá trị mong đợi với giá trị nhận được bằng phép so sánh an toàn phù hợp.
5. Chỉ tiếp tục khi xác minh thành công; nếu thất bại, kết thúc bắt tay theo quy tắc lỗi của phiên bản TLS.

`Finished` tạo ra bằng chứng mật mã rằng bên gửi nắm giữ bí mật liên quan đến phiên và xác nhận transcript mà nó đã xử lý. Điều này giúp ngăn một đối thủ sửa thông điệp bắt tay mà vẫn khiến hai bên tin rằng họ đã thương lượng cùng cấu hình.

### 2.1. Finished không thay thế xác minh chứng chỉ

Trong bắt tay dùng chứng chỉ, bên xác minh vẫn phải kiểm tra chuỗi chứng chỉ, thời hạn, tên hoặc định danh, mục đích sử dụng và trạng thái thu hồi theo chính sách. Trong TLS 1.3, `CertificateVerify` cung cấp chữ ký trên transcript để chứng minh bên trình chứng chỉ kiểm soát khóa riêng tương ứng. `Finished` sau đó xác nhận transcript và bí mật phiên.

Hai thông điệp có vai trò liên quan nhưng khác nhau:

| Cơ chế | Bằng chứng chính |
| --- | --- |
| Xác minh chứng chỉ | Chứng chỉ liên kết khóa công khai với danh tính theo chuỗi tin cậy và chính sách. |
| `CertificateVerify` trong TLS 1.3 | Bên gửi kiểm soát khóa riêng tương ứng và ký đúng ngữ cảnh transcript. |
| `Finished` | Bên gửi nắm giữ bí mật phiên phù hợp và xác nhận transcript bắt tay. |

Một `Finished` hợp lệ không tự biến một chứng chỉ sai tên hoặc không đáng tin thành hợp lệ. Tương tự, chứng chỉ hợp lệ không bù được một `Finished` sai. Việc chấp nhận phiên phải dựa trên toàn bộ các kiểm tra mà TLS và ứng dụng yêu cầu.

## 3. Cách tính Finished trong TLS 1.2

Trong TLS 1.2, giá trị `verify_data` được tính từ `master_secret`, nhãn phân biệt bên gửi và hàm băm của các thông điệp bắt tay trước `Finished`.

Ở dạng khái quát theo RFC 5246:

```text
verify_data = PRF(
    master_secret,
    finished_label,
    Hash(handshake_messages)
)[0..verify_data_length-1]
```

Trong đó:

- `master_secret` là bí mật phiên được dẫn xuất từ quá trình thiết lập khóa.
- `finished_label` phân biệt thông điệp Finished của máy khách (`client finished`) và máy chủ (`server finished`).
- `handshake_messages` là các thông điệp bắt tay theo đúng thứ tự, bắt đầu từ `ClientHello` và kết thúc ở thông điệp bắt tay ngay trước `Finished` đang tính.
- `PRF` là hàm giả ngẫu nhiên được xác định theo bộ mật mã của TLS 1.2.
- Trong TLS 1.2 theo RFC 5246, `verify_data_length` mặc định là 12 byte.

Nhãn khác nhau giữa client và server bảo đảm hai phía tính giá trị cho đúng vai trò. Một giá trị `Finished` của client không thể được dùng thay cho giá trị của server.

### 3.1. Thứ tự thông điệp và phạm vi transcript

Mỗi bên tính `Finished` dựa trên các thông điệp bắt tay đã gửi và nhận trước thông điệp Finished của chính nó. Vì vậy, `Finished` của máy chủ thường bao gồm `Finished` của máy khách nếu thông điệp đó đã được gửi trước. Hai bên không nhất thiết tính cùng một transcript tại cùng thời điểm; mỗi thông điệp xác nhận lịch sử bắt tay tương ứng tại vị trí nó xuất hiện.

Trong một bắt tay TLS 1.2 điển hình, các thông điệp thương lượng và xác thực được trao đổi trước. Sau đó mỗi bên chuyển sang trạng thái bảo vệ record đã thương lượng và gửi `Finished`. Record layer bảo vệ thông điệp `Finished` theo trạng thái mã hóa của phiên. Bên nhận cần xác minh cả bảo vệ record và giá trị `verify_data` bên trong.

### 3.2. Vì sao Finished phát hiện thay đổi transcript?

Giả sử một đối thủ sửa một phần mở rộng trong `ClientHello`, thay bộ mật mã được chọn hoặc thay đổi một thông điệp trao đổi khóa. Khi hai bên xử lý chuỗi khác nhau, transcript hash của chúng sẽ khác nhau. Vì `verify_data` phụ thuộc vào transcript hash, giá trị `Finished` được tính ở hai bên cũng khác nhau với xác suất áp đảo.

Đối thủ không thể chỉ sửa transcript rồi giữ nguyên `Finished` cũ mà vẫn vượt qua kiểm tra, trừ khi phá vỡ các giả định an toàn của hàm băm, PRF hoặc bí mật phiên. Đây là một phần quan trọng giúp TLS chống sửa đổi tiến trình bắt tay.

## 4. Cách tính Finished trong TLS 1.3

TLS 1.3 dùng key schedule dựa trên HKDF. Khóa xác minh `Finished` được dẫn xuất riêng từ traffic secret của hướng tương ứng. Về khái niệm, TLS 1.3 thực hiện:

```text
finished_key = HKDF-Expand-Label(
    base_key,
    "finished",
    "",
    Hash.length
)

verify_data = HMAC(
    finished_key,
    Transcript-Hash(Handshake Context)
)
```

Trong đó:

- `base_key` là client hoặc server handshake traffic secret phù hợp với bên gửi.
- `HKDF-Expand-Label` là phép dẫn xuất khóa được TLS 1.3 định nghĩa dựa trên HKDF.
- `Hash` là hàm băm của bộ mật mã đã chọn.
- `Handshake Context` là transcript bắt tay đến vị trí trước `Finished` đang được tính.
- `HMAC` tạo giá trị xác minh dựa trên khóa Finished và transcript hash.

Khác với TLS 1.2, TLS 1.3 không dùng công thức PRF với `master_secret` và nhãn client/server như trên. Nó dẫn xuất `finished_key` từ traffic secret riêng rồi dùng HMAC trên transcript hash. Độ dài `verify_data` bằng độ dài đầu ra của hàm băm được chọn.

### 4.1. Finished của máy chủ và máy khách

Trong bắt tay TLS 1.3 đầy đủ, máy chủ gửi `Finished` sau các thông điệp bắt tay máy chủ, gồm các thông điệp xác thực nếu có. Máy khách xác minh `Finished` của máy chủ trước khi hoàn tất phần xác thực máy chủ. Sau đó máy khách gửi `Finished` của mình; transcript của client Finished bao gồm cả server Finished đã nhận.

TLS 1.3 bảo vệ các thông điệp bắt tay sau `ServerHello` bằng handshake traffic keys. Vì vậy, `Finished` thường nằm trong các TLS records đã được mã hóa và xác thực ở lớp record. Việc kiểm tra record protection và việc kiểm tra giá trị Finished là các lớp liên quan nhưng riêng biệt.

### 4.2. HelloRetryRequest và transcript đặc biệt

TLS 1.3 có thể dùng `HelloRetryRequest` khi máy chủ cần máy khách gửi lại ClientHello với tham số phù hợp hơn. Trong trường hợp này, transcript không đơn giản là nối mọi thông điệp như một bắt tay không có retry. TLS 1.3 định nghĩa phép biến đổi transcript bằng thông điệp tổng hợp `message_hash` đại diện cho hash của ClientHello đầu tiên, sau đó mới tiếp tục với HelloRetryRequest và ClientHello tiếp theo.

Quy tắc này giúp giữ ràng buộc mật mã với ClientHello ban đầu mà không phải giữ cách xử lý transcript tùy ý. Bên xác minh phải tuân thủ đúng quy tắc của TLS 1.3; tự ghép hoặc bỏ thông điệp retry sẽ làm sai giá trị Finished.

## 5. Finished trong các kiểu bắt tay khác nhau

TLS có nhiều kiểu bắt tay, nhưng vai trò của Finished vẫn là xác nhận transcript và bí mật phiên theo phiên bản giao thức.

### 5.1. Bắt tay dùng chứng chỉ

Trong xác thực dựa trên chứng chỉ, bên trình chứng chỉ cung cấp chuỗi chứng chỉ. Bên kia kiểm tra chuỗi và danh tính theo chính sách. Trong TLS 1.3, `CertificateVerify` ký transcript để chứng minh quyền kiểm soát khóa riêng. `Finished` sau đó xác nhận rằng bên gửi nắm traffic secret đúng và transcript đã xử lý.

Nếu chuỗi chứng chỉ hợp lệ nhưng `CertificateVerify` sai, bằng chứng kiểm soát khóa riêng không đạt. Nếu `CertificateVerify` hợp lệ nhưng `Finished` sai, transcript hoặc bí mật phiên không được xác nhận. Cả hai trường hợp đều phải khiến bắt tay thất bại.

### 5.2. Xác thực hai chiều

Khi máy chủ yêu cầu chứng chỉ máy khách, hai phía có thể trình chứng chỉ và chứng minh kiểm soát khóa riêng theo quy trình tương ứng. `Finished` vẫn được gửi riêng theo từng hướng, sử dụng bí mật và transcript phù hợp. Việc xác minh chứng chỉ máy khách không thay thế Finished của máy khách; ngược lại, Finished không thay thế kiểm tra chuỗi và danh tính chứng chỉ.

### 5.3. Bắt tay dựa trên PSK hoặc nối lại phiên

TLS 1.3 có thể xác thực bằng Pre-Shared Key (PSK), bao gồm một số trường hợp nối lại phiên. Trong những trường hợp không trình chứng chỉ, Finished vẫn quan trọng: giá trị xác minh phụ thuộc traffic secret được dẫn xuất từ PSK và transcript bắt tay. Nó chứng minh bên gửi nắm bí mật phù hợp và ràng buộc bí mật đó với phiên hiện tại.

Nếu có early data trong TLS 1.3, dữ liệu sớm có các giới hạn và quy tắc bảo vệ riêng. Việc gửi hoặc nhận early data không làm mất yêu cầu xác minh Finished để hoàn tất bắt tay. Ứng dụng cần hiểu rõ rủi ro phát lại của early data và không coi Finished là cơ chế loại bỏ mọi rủi ro replay ở tầng ứng dụng.

## 6. Khi Finished không hợp lệ

Nếu giá trị Finished không khớp, bên nhận phải coi bắt tay thất bại. Không được bỏ qua lỗi, tự tạo một giá trị thay thế hoặc tiếp tục dùng phiên như thể xác thực đã thành công.

Nguyên nhân có thể gồm:

- Một bên tính transcript khác do thông điệp bị sửa, thiếu hoặc sai thứ tự.
- Hai bên không thống nhất bộ mật mã, hàm băm hoặc trạng thái key schedule.
- Khóa phiên hoặc traffic secret được dẫn xuất khác nhau do lỗi trao đổi khóa hoặc xử lý bí mật.
- Thông điệp bị cắt, ghép, phát lại hoặc gắn nhầm vào một phiên khác.
- Trạng thái record protection không đồng bộ, khiến thông điệp bị giải mã hoặc xác thực sai.
- Lỗi triển khai trong việc cập nhật transcript, xử lý HelloRetryRequest hoặc chuyển trạng thái bắt tay.

TLS 1.3 quy định lỗi xác minh Finished là lỗi nghiêm trọng và thường được báo bằng alert `decrypt_error`. TLS 1.2 có quy tắc alert tương ứng theo phiên bản và tình huống, trong đó lỗi kiểm tra Finished dẫn đến lỗi bắt tay nghiêm trọng. Ứng dụng không nên tự suy đoán rằng phiên có thể tiếp tục sau lỗi này.

### 6.1. Không tiết lộ chi tiết bí mật trong thông báo lỗi

Thông báo lỗi cho bên ngoài nên tránh tiết lộ bí mật, giá trị khóa, transcript đầy đủ hoặc chi tiết nội bộ có thể hỗ trợ đối thủ. Nhật ký chẩn đoán có thể ghi mã lỗi, phiên bản TLS, bộ mật mã, giai đoạn bắt tay và định danh tương quan, nhưng cần bảo vệ quyền truy cập và không ghi vật liệu khóa.

Lỗi Finished có thể xuất hiện do lỗi cấu hình hoặc triển khai ở một phía. Việc ghi nhận đầy đủ các mốc trạng thái giúp điều tra, nhưng không được tắt xác minh để khắc phục tạm thời.

## 7. Finished bảo vệ điều gì và không bảo vệ điều gì?

| Tình huống | Finished có vai trò gì? | Kiểm tra bổ sung cần thiết |
| --- | --- | --- |
| Thông điệp bắt tay bị sửa đổi | Transcript hash thay đổi, dẫn đến Finished không khớp. | Bảo vệ record và xác minh các thông điệp liên quan. |
| Một thông điệp bắt tay bị bỏ hoặc đổi thứ tự | Hai bên xử lý transcript khác nhau. | Tuân thủ máy trạng thái và thứ tự thông điệp TLS. |
| Đối thủ phát lại thông điệp từ phiên khác | Bí mật phiên và transcript của phiên hiện tại khiến giá trị không khớp. | Nonce, khóa phiên riêng và quy tắc chống replay ở các lớp liên quan. |
| Chứng chỉ sai tên hoặc không đáng tin | Finished không tự phát hiện ý nghĩa danh tính sai nếu các bước xác minh bị bỏ qua. | Xác minh chuỗi, hostname/IP, thời hạn, EKU và chính sách. |
| Khóa riêng của chứng chỉ không được kiểm soát bởi bên gửi | Trong TLS 1.3, CertificateVerify cung cấp bằng chứng ký; Finished xác nhận bí mật phiên. | Xác minh chữ ký CertificateVerify và chuỗi chứng chỉ. |
| Dữ liệu ứng dụng bị sửa sau bắt tay | Finished không bảo vệ trực tiếp từng record ứng dụng sau khi hoàn tất. | TLS record protection với khóa ứng dụng. |
| Ứng dụng xử lý sai dữ liệu đã xác thực | Finished không kiểm tra logic nghiệp vụ của ứng dụng. | Xác thực đầu vào và kiểm soát nghiệp vụ ở tầng ứng dụng. |

Finished là một mắt xích trong hệ thống bảo vệ TLS. Nó không thay thế xác thực danh tính, kiểm tra quyền ứng dụng hoặc bảo vệ dữ liệu sau bắt tay.

## 8. Phân biệt Finished với bảo vệ TLS Record

TLS record layer đóng gói thông điệp bắt tay và dữ liệu ứng dụng thành các record. Tùy phiên bản và giai đoạn, record có thể được bảo vệ bằng mã hóa và cơ chế xác thực. Finished là một thông điệp thuộc handshake protocol, còn record protection là lớp bảo vệ vận chuyển các thông điệp đó và dữ liệu ứng dụng.

Trong TLS 1.3, các thông điệp bắt tay sau ServerHello được bảo vệ bằng handshake traffic keys. Sau khi hoàn tất bắt tay, hai bên sử dụng application traffic secrets để bảo vệ dữ liệu ứng dụng. Trong TLS 1.2, trạng thái mã hóa record được kích hoạt theo trình tự ChangeCipherSpec của các bộ mật mã truyền thống trước khi gửi Finished được bảo vệ.

Do đó, bên nhận cần xử lý đúng cả hai lớp:

1. Xác minh record được bảo vệ đúng trạng thái và khóa của hướng gửi.
2. Phân tích handshake message bên trong record.
3. Tính và xác minh Finished theo transcript và bí mật phù hợp.
4. Chỉ chuyển sang trạng thái ứng dụng khi máy trạng thái TLS cho phép.

Record xác thực thành công không tự chứng minh nội dung Finished bên trong đúng. Ngược lại, một giá trị Finished đúng không cho phép bỏ qua lỗi xác thực record.

## 9. Máy trạng thái và việc chỉ chấp nhận Finished đúng thời điểm

TLS là giao thức có máy trạng thái. Một thông điệp chỉ hợp lệ khi xuất hiện ở giai đoạn và thứ tự được quy định. Finished không được xem như một token có thể nhận ở bất kỳ thời điểm nào.

Bên triển khai cần bảo đảm:

- Finished được xử lý đúng hướng gửi và đúng giai đoạn bắt tay.
- Transcript được cập nhật chính xác khi mỗi handshake message được gửi hoặc nhận.
- Không đưa Finished đang xác minh vào transcript đầu vào của chính phép tính đó.
- Sau khi xác minh Finished, cập nhật transcript cho các thông điệp tiếp theo theo đúng quy tắc.
- Không chấp nhận dữ liệu ứng dụng trước khi các điều kiện hoàn tất bắt tay cần thiết đạt.
- Không tái sử dụng trạng thái transcript hoặc traffic secret giữa những phiên không liên quan.

Việc cập nhật transcript sai thứ tự là một nguồn lỗi khó phát hiện. Một triển khai có thể xác minh thành công ở môi trường đơn giản nhưng thất bại khi có chứng chỉ máy khách, HelloRetryRequest, nối lại phiên hoặc phần mở rộng bổ sung. Cần kiểm thử theo các kiểu bắt tay mà hệ thống thực sự hỗ trợ.

## 10. Chẩn đoán lỗi Finished một cách an toàn

Khi bắt tay thất bại ở Finished, nên điều tra theo từng lớp thay vì tắt xác minh:

1. Xác định phiên bản TLS và bộ mật mã đã thương lượng.
2. Xác định bên nào gửi Finished và bên nào từ chối.
3. Kiểm tra thứ tự thông điệp bắt tay theo máy trạng thái của phiên bản TLS.
4. Xác nhận hai phía xử lý cùng các thông điệp, bao gồm phần mở rộng và thông điệp retry nếu có.
5. Kiểm tra việc chọn hàm băm, key schedule và traffic secret theo đúng phiên bản.
6. Kiểm tra record protection và chuyển trạng thái mã hóa ở đúng thời điểm.
7. Kiểm tra việc xử lý CertificateVerify, chứng chỉ hoặc PSK trước Finished nếu kiểu bắt tay yêu cầu.
8. Dùng trace hoặc log đã được loại bỏ bí mật để so sánh metadata và giai đoạn lỗi.

Không nên ghi khóa phiên, master secret, private key hoặc toàn bộ dữ liệu nhạy cảm vào log để “so sánh cho nhanh”. Nếu cần phân tích sâu, phải dùng môi trường thử nghiệm có kiểm soát, dữ liệu kiểm thử và quy trình bảo vệ bí mật phù hợp.

## 11. Ví dụ diễn giải một bắt tay TLS 1.3

Giả sử một máy khách kết nối đến dịch vụ và máy chủ trình chứng chỉ:

```text
Client                         Server
  |                               |
  |-------- ClientHello --------->|
  |<------- ServerHello ----------|
  |<--- EncryptedExtensions ------|
  |<--------- Certificate --------|
  |<----- CertificateVerify ------|
  |<---------- Finished ----------|
  |                               |
  |  Kiểm tra chuỗi, danh tính,    |
  |  CertificateVerify, Finished  |
  |                               |
  |----------- Finished -------->|
  |                               |
  |<==== Application Data =======>|
```

Máy khách trước hết kiểm tra chứng chỉ máy chủ theo trust store, hostname và chính sách. Nó kiểm tra CertificateVerify để xác nhận chữ ký trên ngữ cảnh transcript bằng khóa công khai của chứng chỉ. Sau đó nó xác minh Finished của máy chủ bằng server handshake traffic secret và transcript tương ứng. Nếu thành công, máy khách gửi Finished của mình bằng client handshake traffic secret. Khi cả hai phía hoàn tất theo quy tắc, phiên chuyển sang bảo vệ dữ liệu ứng dụng.

Nếu một đối thủ thay đổi thông điệp `Certificate` hoặc `EncryptedExtensions`, transcript hash mà máy chủ và máy khách tính sẽ không còn giống nhau. Chữ ký CertificateVerify hoặc Finished sẽ không xác minh được. Nếu một chứng chỉ có SAN không khớp hostname, việc Finished hợp lệ cũng không cho phép máy khách chấp nhận danh tính máy chủ đó.

## 12. Kiểm thử và kiểm soát chất lượng triển khai

Một triển khai TLS cần kiểm tra các trường hợp thành công và thất bại liên quan đến Finished:

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Bắt tay hợp lệ với transcript giống nhau | Hai phía xác minh Finished thành công. |
| Thay đổi một thông điệp bắt tay trước Finished | Giá trị xác minh không khớp; bắt tay bị hủy. |
| Bỏ một thông điệp hoặc thay đổi thứ tự | Máy trạng thái hoặc Finished phát hiện lỗi; không hoàn tất phiên. |
| Dùng nhầm traffic secret hoặc master secret | Finished không hợp lệ. |
| Gửi Finished sai hướng hoặc sai thời điểm | Bị từ chối theo máy trạng thái TLS. |
| Chứng chỉ sai tên nhưng Finished hợp lệ | Xác minh danh tính vẫn thất bại; không chấp nhận máy chủ. |
| Chữ ký CertificateVerify sai nhưng Finished được tạo từ một trạng thái khác | Bắt tay phải thất bại ở bước xác thực tương ứng. |
| TLS 1.3 có HelloRetryRequest | Transcript dùng quy tắc message_hash đặc biệt và Finished được xác minh đúng. |
| Bắt tay nối lại bằng PSK | Finished được xác minh theo traffic secret và transcript của phiên nối lại. |
| Record chứa Finished bị sửa đổi | Bảo vệ record hoặc xác minh Finished thất bại; phiên bị hủy. |

Kiểm thử nên bao gồm các phiên bản và kiểu bắt tay được cho phép trong chính sách. Cần xác nhận thư viện hoặc thành phần TLS được sử dụng tuân thủ tiêu chuẩn, xử lý alert đúng và không có đường đi tiếp tục phiên sau lỗi xác minh.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Xem Finished như chữ ký chứng chỉ | Nhầm lẫn bằng chứng khóa phiên với xác thực danh tính. | Phân biệt xác minh chứng chỉ, CertificateVerify và Finished. |
| Chỉ kiểm tra chữ ký chứng chỉ | Bỏ qua việc transcript và bí mật phiên có được xác nhận không. | Bắt buộc xác minh Finished theo giao thức. |
| Bỏ qua lỗi Finished để tăng tương thích | Có thể chấp nhận phiên mà hai bên không xác nhận cùng transcript. | Kết thúc bắt tay khi xác minh thất bại. |
| Băm sai phạm vi thông điệp | Hai bên tính verify_data khác nhau hoặc transcript không còn ràng buộc đúng. | Tuân thủ thứ tự, encoding và phạm vi transcript của từng phiên bản. |
| Dùng công thức TLS 1.2 cho TLS 1.3 | Dẫn xuất giá trị xác minh sai. | Dùng key schedule và công thức Finished đúng phiên bản. |
| Bỏ qua HelloRetryRequest trong transcript TLS 1.3 | Transcript hash không đúng chuẩn. | Áp dụng quy tắc message_hash được TLS 1.3 định nghĩa. |
| Nhầm Finished với record authentication | Bỏ qua một trong hai lớp kiểm tra. | Xác minh record protection và nội dung Finished riêng biệt. |
| Chấp nhận danh tính chỉ vì Finished hợp lệ | Có thể chấp nhận chứng chỉ sai tên hoặc không đáng tin nếu bước khác bị bỏ qua. | Hoàn tất mọi kiểm tra chứng chỉ và danh tính. |
| Ghi bí mật phiên vào log để chẩn đoán | Tạo thêm điểm rò rỉ khóa và dữ liệu nhạy cảm. | Chỉ ghi metadata cần thiết, bảo vệ log và dùng môi trường thử nghiệm an toàn. |

## 14. Danh sách kiểm tra khi xác minh Finished

Trước khi coi một bắt tay TLS là hoàn tất, hãy xác nhận:

1. Phiên bản TLS và bộ mật mã đã thương lượng được hỗ trợ và được chính sách chấp nhận.
2. Transcript được xây dựng từ đúng các handshake message, đúng encoding và đúng thứ tự.
3. Phạm vi transcript loại trừ Finished đang được tính theo quy tắc giao thức.
4. TLS 1.2 sử dụng PRF, master secret và nhãn đúng hướng gửi.
5. TLS 1.3 dẫn xuất finished_key từ traffic secret đúng hướng và dùng HMAC trên transcript hash.
6. HelloRetryRequest và các kiểu bắt tay đặc biệt được xử lý theo quy tắc transcript tương ứng.
7. Record protection được xác minh riêng với giá trị Finished bên trong.
8. Finished được nhận đúng hướng và đúng thời điểm trong máy trạng thái.
9. Chứng chỉ, danh tính, CertificateVerify hoặc PSK được xác minh theo kiểu bắt tay.
10. Lỗi Finished dẫn đến kết thúc bắt tay, không có fallback bỏ qua xác minh.
11. Nhật ký chẩn đoán không làm lộ khóa, bí mật phiên hoặc dữ liệu nhạy cảm.

`Finished` là bước xác nhận mật mã rằng hai bên đã thiết lập bí mật phiên phù hợp và xử lý cùng transcript bắt tay theo quy tắc TLS. TLS 1.2 và TLS 1.3 dùng cách dẫn xuất `verify_data` khác nhau, nhưng cùng mục tiêu ràng buộc bí mật phiên với lịch sử bắt tay. Khi kiểm tra Finished đúng phạm vi, đúng khóa và đúng thời điểm, đồng thời vẫn xác minh độc lập chứng chỉ và danh tính, hệ thống có cơ sở vững chắc để chuyển từ thương lượng sang bảo vệ dữ liệu ứng dụng.
