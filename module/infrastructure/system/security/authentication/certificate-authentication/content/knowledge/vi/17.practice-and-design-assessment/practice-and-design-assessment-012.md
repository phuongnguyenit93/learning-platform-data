# Thử chứng chỉ bị thu hồi khi dịch vụ thu hồi tạm không khả dụng

Một relying party cần biết chứng chỉ còn được chấp nhận hay đã bị thu hồi. Thông tin này có thể được lấy từ Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP), phản hồi OCSP được gửi kèm hoặc dữ liệu trạng thái đã cache. Trong thực tế, CA, OCSP responder, máy chủ phân phối CRL hoặc đường mạng có thể tạm thời không truy cập được. Khi đó, hệ thống phải quyết định có tiếp tục xác thực dựa trên dữ liệu đã lưu, từ chối kết nối hay chuyển sang quy trình dự phòng.

Kiểm thử tình huống này giúp xác nhận hệ thống xử lý đúng ba trạng thái khác nhau: chứng chỉ được xác nhận là bị thu hồi, chứng chỉ có trạng thái hợp lệ theo dữ liệu đủ mới, và trạng thái không thể xác định vì nguồn dữ liệu không sẵn sàng hoặc đã quá cũ. Không thể coi việc không truy vấn được dịch vụ thu hồi là bằng chứng chứng chỉ còn tốt.

Bài thực hành sử dụng các khái niệm và công cụ PKI độc lập ngôn ngữ. Các thao tác mô phỏng chỉ được thực hiện trong CA, responder và relying party thử nghiệm do tổ chức kiểm soát; không làm gián đoạn dịch vụ thu hồi hoặc endpoint đang phục vụ thật.

## Mục tiêu và phạm vi kiểm thử

Sau bài thực hành, người học có thể:

- Phân biệt trạng thái `good`, `revoked`, `unknown` và lỗi truy cập responder.
- Giải thích sự khác nhau giữa CRL mới, CRL cache cũ và CRL hết hạn.
- Kiểm tra các mốc `thisUpdate`, `nextUpdate`, `producedAt` và `revocationTime`.
- Mô phỏng responder không sẵn sàng trong môi trường cô lập.
- Kiểm tra hành vi khi có hoặc không có dữ liệu trạng thái cache.
- Đánh giá chính sách fail-open, fail-closed và giới hạn tuổi dữ liệu.
- Xác nhận chứng chỉ đã thu hồi bị từ chối khi trạng thái thu hồi được cung cấp hợp lệ.
- Đo độ trễ từ lúc thu hồi đến khi relying party áp dụng trạng thái mới.
- Ghi nhận bằng chứng kiểm thử, kết quả và quyết định khắc phục.

Phạm vi tập trung vào xác minh trạng thái thu hồi. Chứng chỉ vẫn phải vượt qua các kiểm tra khác như chuỗi tin cậy, tên, thời hạn, Key Usage, Extended Key Usage (EKU), chữ ký và chính sách ứng dụng. Một kết quả trạng thái thu hồi tốt không thay thế những kiểm tra đó.

## Các trạng thái cần phân biệt

| Trạng thái hoặc sự kiện | Ý nghĩa | Kết quả cần mong đợi theo chính sách |
|---|---|---|
| `good` | Responder không báo chứng chỉ bị thu hồi theo dữ liệu hiện có | Có thể tiếp tục các bước xác minh khác nếu phản hồi đáng tin cậy và đủ mới |
| `revoked` | Chứng chỉ được báo đã bị thu hồi | Từ chối chứng chỉ theo chính sách; không chấp nhận chỉ vì responder sau đó mất kết nối |
| `unknown` | Responder không thể đưa ra trạng thái cho chứng chỉ được hỏi | Không diễn giải thành `good`; áp dụng chính sách cho trạng thái không xác định |
| Responder timeout hoặc không kết nối được | Không nhận được phản hồi trạng thái | Áp dụng fail-open/closed hoặc dữ liệu cache trong giới hạn được phê duyệt |
| CRL còn mới và có serial bị thu hồi | Danh sách được xác minh có ghi nhận chứng chỉ bị thu hồi | Từ chối chứng chỉ |
| CRL còn mới nhưng chưa có serial | Danh sách hiện tại không liệt kê chứng chỉ | Có thể tiếp tục nếu CRL đúng phạm vi và các kiểm tra khác đạt; lưu ý sự kiện thu hồi có thể chưa được công bố |
| CRL quá `nextUpdate` | Danh sách đã quá thời điểm cập nhật dự kiến | Không coi là dữ liệu mới; áp dụng chính sách stale-data |

Điểm quan trọng: `unknown` khác với lỗi mạng; `revoked` khác với dữ liệu cũ; và `good` chỉ có ý nghĩa trong phạm vi phản hồi, nguồn, thời điểm cùng chính sách xác minh. Kiểm thử phải ghi nhận đúng loại kết quả thay vì gom tất cả thành “kiểm tra thu hồi thất bại”.

## Mô hình lab và điều kiện an toàn

Chuẩn bị một môi trường thử nghiệm cô lập gồm:

- Một CA thử nghiệm và trust anchor chỉ dùng cho lab.
- Một chứng chỉ đầu cuối thử nghiệm, ví dụ `client-lab.crt`, cùng khóa riêng tương ứng được bảo vệ.
- Chứng chỉ CA phát hành (issuer) và CRL thử nghiệm.
- Một OCSP responder thử nghiệm hoặc fixture phản hồi OCSP đã được tạo trong lab.
- Một relying party thử nghiệm có thể cấu hình kiểm tra CRL/OCSP và chính sách khi nguồn trạng thái không sẵn sàng.
- Log đồng bộ thời gian để ghi thời điểm tạo trạng thái, thu hồi, truy vấn và quyết định.

```mermaid
flowchart LR
    CA[CA thử nghiệm] -->|Chứng chỉ và sự kiện thu hồi| R[CRL / OCSP responder lab]
    CA --> C[Chứng chỉ client lab]
    R -->|CRL hoặc OCSP| V[Relying party thử nghiệm]
    C -->|Chứng chỉ cần xác minh| V
    V --> L[Log kết quả, thời gian và chính sách]
```

Trước khi bắt đầu:

1. Xác nhận mọi CA, chứng chỉ, responder và relying party đều thuộc môi trường lab.
2. Ghi lại trust anchor, issuer, serial number và fingerprint của chứng chỉ thử nghiệm.
3. Xác nhận chứng chỉ chưa bị thu hồi và trạng thái ban đầu có thể truy vấn được.
4. Ghi cấu hình cache, TTL, thời gian timeout, maximum staleness và fail-open/closed hiện tại.
5. Đồng bộ thời gian lab theo nguồn đã phê duyệt để tránh kết quả sai do clock skew.
6. Chuẩn bị phương án khôi phục responder và xóa các fixture/cache thử nghiệm sau khi hoàn tất.

Không dùng chứng chỉ của người dùng, CA sản xuất, OCSP responder công khai hoặc CRL đang phục vụ thật để mô phỏng outage. Không thay đổi trust store toàn máy hoặc tắt kiểm tra thu hồi trên môi trường dùng chung chỉ để làm cho bài kiểm thử thành công.

## Bước 1: Ghi nhận trạng thái ban đầu

Trước khi thu hồi, xác minh chứng chỉ thử nghiệm và lưu bằng chứng về trạng thái ban đầu. Ghi các thuộc tính:

- Subject/SAN, issuer, serial number và fingerprint.
- `Not Before` và `Not After`.
- CA phát hành và điểm phân phối CRL (CRL Distribution Points) nếu có.
- OCSP responder URL nếu chứng chỉ có thông tin đó.
- Mục đích chứng chỉ và relying party sẽ kiểm tra.
- Thời điểm truy vấn, kết quả, thời hạn phản hồi và nguồn dữ liệu.

Với CRL, đọc thông tin thời gian và issuer:

```bash
openssl crl -in issuer.crl -noout -issuer -lastupdate -nextupdate
```

Đọc danh sách serial và các thuộc tính thu hồi:

```bash
openssl crl -in issuer.crl -noout -text
```

Với OCSP, truy vấn chứng chỉ thử nghiệm khi responder đang hoạt động:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

Trong ví dụ, responder chỉ lắng nghe trên loopback của máy lab. Thay đường dẫn tệp và cổng bằng thông tin của môi trường thử nghiệm. Phản hồi cần được xác minh chữ ký, issuer/CertID, thẩm quyền responder và các mốc thời gian. Lưu kết quả `good` ban đầu làm bằng chứng; không sửa nội dung hoặc thời gian của phản hồi đã ký.

Nếu dùng responder được ủy quyền, cần bảo đảm chuỗi chứng chỉ của responder và quyền OCSP Signing được xác minh theo chuẩn. Việc chỉ nhận được một phản hồi HTTP không đủ để tin trạng thái.

## Bước 2: Thu hồi chứng chỉ thử nghiệm

Dùng quy trình quản trị của CA lab để thu hồi `client-lab.crt`. Chọn lý do thu hồi phù hợp với kịch bản thử nghiệm và ghi lại thời điểm CA chấp nhận quyết định. Không chỉnh sửa trực tiếp CRL đã ký hoặc tự tạo một phản hồi OCSP có trạng thái `revoked` bằng cách sửa tệp.

Sau khi CA cập nhật:

1. Xác nhận bản ghi thu hồi được lưu tại CA.
2. Phát hành CRL mới hoặc xác nhận OCSP responder đã phản ánh trạng thái `revoked`.
3. Lưu CRL/OCSP response mới cùng thời điểm tạo.
4. Xác minh chữ ký và phạm vi của dữ liệu trạng thái.
5. Truy vấn lại chứng chỉ để xác nhận trạng thái mới.

Nếu CRL được phát hành theo lịch, trạng thái có thể chưa xuất hiện ngay trong CRL hiện hành. Ghi nhận khoảng thời gian từ lúc CA ghi nhận thu hồi đến lúc CRL mới chứa serial. Không coi việc CRL chưa có serial ngay sau thao tác thu hồi là bằng chứng CA không thực hiện quyết định.

## Bước 3: Kiểm tra chứng chỉ khi trạng thái thu hồi sẵn sàng

### Kiểm tra bằng OCSP

Truy vấn OCSP sau khi responder đã cập nhật:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

Với chứng chỉ đã thu hồi, kết quả mong đợi là trạng thái `revoked`, kèm thông tin thời điểm và lý do nếu responder cung cấp. Công cụ cũng cần xác minh phản hồi. Nếu trạng thái trả về vẫn là `good`, kiểm tra xem responder đang dùng dữ liệu nào, đã đồng bộ với CA chưa và truy vấn có đúng issuer/serial không.

### Kiểm tra bằng CRL

Xác nhận CRL mới chứa serial của chứng chỉ thử nghiệm:

```bash
openssl crl -in current-issuer.crl -noout -text
```

Sau đó yêu cầu OpenSSL kiểm tra chứng chỉ bằng CRL đã tải về:

```bash
openssl verify -CAfile root-ca.crt -untrusted issuer.crt -CRLfile current-issuer.crl -crl_check client-lab.crt
```

Với cấu trúc CA nhiều tầng, cần cung cấp đầy đủ intermediate và CRL phù hợp. Tùy chọn `-crl_check` kiểm tra trạng thái chứng chỉ đầu cuối; `-crl_check_all` yêu cầu kiểm tra CRL cho các chứng chỉ trong chuỗi và cần có CRL tương ứng. Lệnh `openssl verify` sử dụng CRL được cung cấp cục bộ; nó không tự mô phỏng việc tải CRL qua mạng hoặc hành vi cache của mọi ứng dụng.

Kết quả mong đợi khi CRL hợp lệ có chứa serial bị thu hồi là xác minh thất bại với lý do chứng chỉ đã bị thu hồi. Lưu nguyên văn kết quả và phiên bản CRL dùng trong phép thử.

## Bước 4: Mô phỏng dịch vụ trạng thái không khả dụng

Sau khi có trạng thái `revoked` mới, mô phỏng responder tạm ngừng hoạt động trong lab. Có thể dừng tiến trình responder, ngắt đường kết nối trong mạng lab hoặc cấu hình một địa chỉ loopback không có dịch vụ lắng nghe. Không gây outage trên hệ thống dùng chung.

Truy vấn OCSP với timeout ngắn:

```bash
openssl ocsp -issuer issuer.crt -cert client-lab.crt -url http://127.0.0.1:8080 -CAfile root-ca.crt -resp_text -timeout 3
```

Kết quả mong đợi là lỗi kết nối hoặc timeout, không phải `good` hay `revoked`, vì không nhận được phản hồi trạng thái mới. Ghi nhận:

- Thời gian bắt đầu truy vấn và thời gian timeout.
- Mã/lý do lỗi do công cụ hoặc ứng dụng trả về.
- Có hay không dữ liệu OCSP cache trước đó.
- Tuổi của dữ liệu cache và `nextUpdate`.
- Chính sách của relying party khi không có trạng thái mới.
- Quyết định cuối cùng: chấp nhận, từ chối hoặc chuyển sang xử lý ngoại lệ.

Việc responder không khả dụng không làm thay đổi trạng thái chứng chỉ tại CA. Nó chỉ làm relying party không thể lấy trạng thái mới qua đường đó. Không được ghi kết quả truy vấn timeout thành `unknown` nếu giao thức không trả về một OCSP response `unknown`; đây là lỗi truy cập, không phải trạng thái do responder xác nhận.

## Bước 5: Kiểm thử các tình huống cache khác nhau

Kết quả khi responder mất kết nối phụ thuộc vào dữ liệu cache. Cần thử ít nhất các trường hợp sau:

| Trường hợp | Dữ liệu tại relying party | Responder | Kết quả cần xác nhận |
|---|---|---|---|
| A. Đã cache trạng thái `revoked` | Phản hồi/CRL hợp lệ báo revoked và còn trong thời hạn | Không khả dụng | Từ chối chứng chỉ dựa trên trạng thái revoked đã xác minh |
| B. Cache `good` còn mới, được tạo trước khi thu hồi | Phản hồi `good` có chữ ký hợp lệ và chưa quá giới hạn freshness | Không khả dụng | Hành vi đúng theo chính sách; ghi nhận rủi ro stale-good vì thu hồi có thể xảy ra sau thời điểm phản hồi |
| C. Cache `good` đã quá `nextUpdate` hoặc TTL tối đa | Dữ liệu trạng thái cũ | Không khả dụng | Không âm thầm coi dữ liệu cũ là mới; fail-closed hoặc ngoại lệ có giới hạn theo chính sách |
| D. Không có cache | Không có dữ liệu trạng thái | Không khả dụng | Áp dụng fail-open/closed đã phê duyệt; không giả định chứng chỉ `good` |
| E. Cache CRL có serial bị thu hồi | CRL đã xác minh, đúng issuer/phạm vi và còn mới | Không khả dụng | Từ chối chứng chỉ mà không cần truy vấn mạng mới |
| F. Cache CRL được phát hành trước khi thu hồi | CRL còn trong thời gian dự kiến nhưng chưa liệt kê serial | Không khả dụng | Ghi nhận cửa sổ chưa thấy sự kiện; hành vi theo freshness và chính sách công bố |
| G. Trạng thái trả về `unknown` | Có OCSP response hợp lệ nhưng status unknown | Có phản hồi | Không chuyển unknown thành good; áp dụng quy tắc xử lý riêng |

Trường hợp B và F rất quan trọng. Một phản hồi `good` hoặc CRL chưa liệt kê serial có thể còn trong khoảng thời gian công bố hợp lệ nhưng được tạo trước khi CA ghi nhận thu hồi. Relying party không thể biết sự kiện mới nếu nguồn dữ liệu chưa phản ánh nó. Đây là giới hạn độ mới và độ trễ lan truyền, không nhất thiết là lỗi chữ ký hay lỗi cache.

### Kiểm tra thời gian của CRL và OCSP cache

Với CRL cache:

```bash
openssl crl -in cached-issuer.crl -noout -issuer -lastupdate -nextupdate
```

Với OCSP response được lưu dưới dạng DER, có thể đọc và xác minh phản hồi đã lưu bằng:

```bash
openssl ocsp -respin cached-response.der -CAfile root-ca.crt -resp_text
```

Kiểm tra `producedAt`, `thisUpdate`, `nextUpdate`, trạng thái và danh tính chứng chỉ trong phản hồi. Một phản hồi cũ vẫn có thể có chữ ký hợp lệ; chữ ký hợp lệ không đồng nghĩa dữ liệu còn đủ mới để sử dụng. Không chỉnh sửa thời gian bên trong CRL hoặc OCSP response để tạo kết quả mong muốn vì điều đó làm hỏng chữ ký và không mô phỏng đúng hành vi cache.

## Bước 6: Kiểm thử fail-open và fail-closed

Fail-open cho phép tiếp tục trong một số điều kiện khi không lấy được trạng thái mới. Fail-closed từ chối hoặc không hoàn tất xác thực khi kiểm tra trạng thái bắt buộc không thể thực hiện. Một số hệ thống dùng chính sách trung gian: chấp nhận dữ liệu cache trong giới hạn tuổi tối đa, sau đó từ chối hoặc yêu cầu xử lý ngoại lệ.

Không có một hành vi mặc định giống nhau cho mọi thư viện, thiết bị và ứng dụng. Cần xác định rõ chính sách thực tế tại từng relying party và kiểm thử nó.

| Cấu hình | Khi responder không khả dụng và không có cache đủ mới | Rủi ro và tác động |
|---|---|---|
| Fail-closed | Từ chối xác thực hoặc báo trạng thái không thể xác minh | Giảm nguy cơ chấp nhận chứng chỉ đã thu hồi; có thể ảnh hưởng tính sẵn sàng |
| Fail-open | Tiếp tục xác thực nếu các kiểm tra khác đạt | Tăng khả năng sẵn sàng nhưng có thể chấp nhận chứng chỉ đã bị thu hồi |
| Cache có giới hạn | Dùng dữ liệu cache còn trong maximum staleness; sau ngưỡng thì từ chối hoặc chuyển ngoại lệ | Cân bằng freshness và availability; cần đo và giám sát tuổi dữ liệu |
| Ngoại lệ có phê duyệt | Một vai trò có thẩm quyền quyết định tạm thời theo quy trình sự cố | Cần phạm vi, thời hạn, lý do, giám sát và phê duyệt rõ ràng |

Với chứng chỉ có quyền cao hoặc dùng trong giao dịch nhạy cảm, tổ chức có thể chọn fail-closed hoặc giới hạn stale-data rất chặt. Với một số dịch vụ ít rủi ro, chính sách có thể cho phép fail-open có giới hạn để duy trì hoạt động. Quyết định cần được ghi trong chính sách và có owner chịu trách nhiệm.

Không được biến fail-open thành hành vi mặc định vô thời hạn. Nếu có ngoại lệ, phải xác định thời điểm hết hạn, dịch vụ được áp dụng, loại chứng chỉ, người phê duyệt, giám sát tăng cường và điều kiện khôi phục kiểm tra trạng thái bình thường.

## Bước 7: Kiểm tra relying party có thực sự thực thi chính sách

Một số công cụ dòng lệnh chỉ kiểm tra tệp CRL được chỉ định; một số ứng dụng tự tải CRL; một số truy vấn OCSP; một số dùng stapling hoặc cache nội bộ. Không được suy ra hành vi của ứng dụng chỉ từ kết quả một lệnh OpenSSL.

Với relying party thử nghiệm, kiểm tra:

1. Nguồn trạng thái được cấu hình: CRL, OCSP, stapling hay nhiều nguồn.
2. Cách xác định đúng issuer, serial và phạm vi CRL/OCSP.
3. Timeout và số lần retry khi nguồn không phản hồi.
4. TTL, maximum staleness và điều kiện làm mới cache.
5. Hành vi với `revoked`, `unknown`, timeout và phản hồi sai chữ ký.
6. Hành vi khi CRL/OCSP hết hạn hoặc có thời gian không hợp lệ.
7. Fail-open/closed tại đúng thành phần thực thi xác minh.
8. Log có phân biệt rõ revoked, unknown, timeout, stale và lỗi xác minh chữ ký không.
9. Quyết định có được áp dụng nhất quán qua nhiều node, vùng và phiên bản cấu hình không.
10. Hành vi có thay đổi khi chứng chỉ được dùng trong TLS, mTLS hoặc một quy trình ký khác không.

Nếu dùng OCSP stapling, kiểm tra cả phản hồi do máy chủ gửi kèm và cách client xử lý khi phản hồi vắng mặt hoặc quá hạn. Stapling giảm truy vấn trực tiếp từ client nhưng không biến dữ liệu cũ thành trạng thái mới. Client vẫn cần xác minh chữ ký, thẩm quyền responder và thời gian.

### Phân biệt lỗi kiểm tra thu hồi với lỗi xác minh khác

Khi kết nối bị từ chối, log cần cho biết nguyên nhân chính. Chứng chỉ có thể bị từ chối vì hết hạn, SAN sai, chuỗi không đầy đủ, EKU không phù hợp, chữ ký sai hoặc trạng thái thu hồi không xác minh được. Nếu mọi lỗi đều hiển thị chung là “certificate invalid”, người vận hành khó xác định liệu responder đang mất kết nối hay chứng chỉ đã bị thu hồi.

Một bản ghi vận hành hữu ích nên có:

- Fingerprint hoặc serial của chứng chỉ được kiểm tra.
- Issuer và phương thức kiểm tra trạng thái.
- Thời điểm truy vấn và tuổi dữ liệu cache.
- CRL number hoặc mốc thời gian OCSP phù hợp.
- Kết quả trạng thái hoặc loại lỗi truy cập.
- Chính sách fail-open/closed được áp dụng.
- Quyết định cuối cùng và mã tương quan để truy vết.

Không ghi khóa riêng, PIN, bí mật phiên hoặc dữ liệu xác thực có thể tái sử dụng vào log.

## Bước 8: Đo độ trễ và xác nhận khôi phục

Ghi các mốc thời gian theo UTC để đo khoảng trễ từ lúc CA ghi nhận thu hồi đến khi relying party từ chối chứng chỉ. Một bảng kiểm thử có thể dùng các mốc:

| Mốc | Sự kiện |
|---|---|
| T0 | CA chấp nhận quyết định thu hồi |
| T1 | Cơ sở dữ liệu trạng thái của CA phản ánh revoked |
| T2 | CRL mới được phát hành hoặc OCSP responder trả revoked |
| T3 | Cache/proxy/gateway nhận dữ liệu mới |
| T4 | Relying party thử nghiệm từ chối chứng chỉ |
| T5 | Các node trong phạm vi đều xác nhận từ chối |
| T6 | Responder hoạt động lại và mọi thành phần đã trở về chính sách bình thường |

Các khoảng thời gian cần tính gồm:

- `T1 - T0`: thời gian cập nhật tại CA.
- `T2 - T1`: thời gian công bố trạng thái.
- `T3 - T2`: thời gian phân phối và làm mới cache.
- `T5 - T2`: thời gian áp dụng trạng thái tại toàn bộ relying party trong phạm vi.
- `T6 - T0`: thời gian xử lý và khôi phục toàn bộ kịch bản.

Sau khi bật responder trở lại:

1. Xác nhận dịch vụ trả lời và cung cấp dữ liệu trạng thái mới.
2. Xác minh chữ ký, issuer, CertID/phạm vi và thời gian của phản hồi.
3. Làm mới cache theo cơ chế được thiết kế; không giữ cache lỗi vô hạn.
4. Thử lại chứng chỉ đã thu hồi và xác nhận vẫn bị từ chối.
5. Thử chứng chỉ hợp lệ khác để xác nhận dịch vụ bình thường không bị từ chối nhầm.
6. Kiểm tra các node và vùng đều dùng trạng thái mới.
7. Khôi phục chính sách fail-open/closed ban đầu nếu đã áp dụng ngoại lệ tạm thời.
8. Đóng sự cố sau khi owner xác nhận và lưu bằng chứng.

Không đóng bài kiểm thử chỉ vì responder đã mở cổng hoặc tiến trình đã chạy. Cần xác minh relying party đã nhận và thực thi trạng thái đúng.

## Ma trận kết quả mong đợi

Ma trận sau có thể dùng làm tiêu chí chấp nhận cho bài thực hành:

| ID | Trạng thái chứng chỉ thực tế | Dữ liệu tại verifier | Dịch vụ trạng thái | Chính sách | Kết quả mong đợi |
|---|---|---|---|---|---|
| TC-01 | Đã thu hồi | CRL/OCSP mới báo revoked | Hoạt động | Bất kỳ chính sách chuẩn nào | Từ chối |
| TC-02 | Đã thu hồi | Cache revoked còn hợp lệ | Không khả dụng | Dùng cache trong giới hạn | Từ chối |
| TC-03 | Đã thu hồi sau thời điểm phản hồi `good` | Cache good còn trong TTL | Không khả dụng | Cache cho phép stale trong giới hạn | Hành vi theo chính sách; ghi nhận cửa sổ rủi ro và thời điểm cache hết hạn |
| TC-04 | Đã thu hồi | Không có cache | Không khả dụng | Fail-closed | Từ chối vì không thể xác minh trạng thái |
| TC-05 | Có thể đã thu hồi | Không có cache | Không khả dụng | Fail-open | Có thể tiếp tục theo ngoại lệ đã duyệt; phải log và giới hạn thời gian |
| TC-06 | Hợp lệ | CRL mới không liệt kê serial hoặc OCSP good mới | Hoạt động | Kiểm tra bình thường | Tiếp tục các bước xác minh khác |
| TC-07 | Hợp lệ nhưng chưa biết với responder | OCSP unknown | Hoạt động | Unknown không được coi là good | Từ chối hoặc xử lý theo quy tắc unknown đã phê duyệt |
| TC-08 | Đã thu hồi | CRL đã quá nextUpdate | Không khả dụng | Fail-closed hoặc stale-data limit | Không coi CRL cũ là trạng thái mới |
| TC-09 | Đã thu hồi | Cache revoked hợp lệ nhưng ứng dụng vẫn chấp nhận | Không khả dụng | Chính sách yêu cầu từ chối revoked | Kiểm thử thất bại; điều tra lỗi thực thi hoặc cache key |
| TC-10 | Hợp lệ | Dữ liệu trạng thái hợp lệ | Đã khôi phục | Chính sách chuẩn | Chấp nhận nếu mọi kiểm tra chứng chỉ và authorization khác đạt |

Kết quả TC-03 không thể chỉ ghi “pass” nếu hệ thống vẫn chấp nhận chứng chỉ bị thu hồi. Cần đánh giá theo chính sách stale-data đã được phê duyệt, xác định khoảng rủi ro và kiểm tra hệ thống có từ chối sau ngưỡng hay không. Nếu yêu cầu bảo mật quy định phải từ chối ngay khi không thể xác minh, hành vi chấp nhận là lỗi.

## Các lỗi kiểm thử thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Coi timeout là trạng thái `good` | Không có phản hồi xác nhận chứng chỉ còn hợp lệ | Ghi nhận lỗi truy cập riêng và áp dụng fail-open/closed đã duyệt |
| Coi `unknown` là `revoked` trong mọi trường hợp | Unknown có nghĩa responder không thể kết luận, không khẳng định đã thu hồi | Xử lý theo chính sách unknown riêng, không gộp với revoked |
| Dùng CRL cũ nhưng không kiểm tra `nextUpdate` | Có thể dùng dữ liệu đã quá hạn | Kiểm tra issuer, chữ ký, thisUpdate/nextUpdate và maximum staleness |
| Chỉ dừng OCSP responder mà không xác nhận client thực sự truy vấn | Ứng dụng có thể dùng stapling, cache hoặc CRL khác | Quan sát đường trạng thái thực tế tại relying party |
| Chỉ thử một node | Các node khác có thể dùng cache hoặc cấu hình khác | Kiểm tra tất cả node/vùng thuộc phạm vi |
| Sửa thời gian hoặc chữ ký của response để tạo dữ liệu cũ | Làm hỏng tính xác thực và không mô phỏng đúng cache | Dùng fixture được ký hợp lệ và tạo trước sự kiện thu hồi |
| Xem CRL không có serial là bằng chứng chắc chắn chưa thu hồi | Sự kiện có thể chưa được công bố trong CRL hiện tại | Đối chiếu thời điểm CA ghi nhận và thời điểm CRL phát hành |
| Dùng `openssl verify` với CRL cục bộ để kết luận ứng dụng xử lý outage đúng | Lệnh không tự kiểm tra việc tải CRL và chính sách cache của ứng dụng | Kiểm thử thêm tại chính relying party |
| Tắt kiểm tra thu hồi để dịch vụ hoạt động | Mất khả năng phát hiện chứng chỉ bị thu hồi | Sửa nguồn trạng thái hoặc áp dụng ngoại lệ có thời hạn và phê duyệt |
| Không khôi phục cấu hình sau lab | Có thể để lại fail-open hoặc responder thử nghiệm ngoài dự kiến | Có checklist teardown và xác nhận cấu hình ban đầu |

## Hồ sơ kiểm thử và tiêu chí review

Mỗi lần kiểm thử nên lưu một hồ sơ có thể tái hiện, gồm:

- Mục tiêu, phạm vi, người phê duyệt và môi trường.
- Fingerprint/serial, issuer và mục đích chứng chỉ thử nghiệm.
- Phiên bản CRL/OCSP response, chữ ký, `thisUpdate`, `nextUpdate` và `producedAt`.
- Cấu hình cache, TTL, timeout, retry, maximum staleness và fail-open/closed.
- Thời điểm T0–T6 theo UTC và độ lệch đồng hồ nếu có.
- Log truy vấn, lỗi mạng, quyết định của verifier và trạng thái ứng dụng.
- Kết quả từng test case, kỳ vọng, thực tế và sai khác.
- Hành động khắc phục, owner, thời hạn và bằng chứng kiểm thử lại.

Khi review thiết kế, xác nhận:

1. Hệ thống phân biệt revoked, good, unknown, timeout và dữ liệu stale.
2. Dữ liệu trạng thái được xác minh chữ ký, issuer, phạm vi/CertID và thời gian.
3. Cache có giới hạn tuổi, có cơ chế refresh và invalidation rõ ràng.
4. Chính sách fail-open/closed được phê duyệt theo mức rủi ro của dịch vụ.
5. Không có đường đi âm thầm biến timeout hoặc unknown thành good.
6. Responder outage có timeout, retry và giám sát để tránh treo xác thực vô hạn.
7. Tình trạng revoked đã cache vẫn được thực thi khi nguồn trạng thái mất kết nối.
8. Các node, gateway và vùng phân tán áp dụng chính sách nhất quán.
9. Kết nối dài hạn, token và phiên đã cấp được xem xét riêng nếu sự cố yêu cầu vô hiệu hóa ngay.
10. Có quy trình khôi phục responder, làm mới cache và xác nhận trạng thái sau khôi phục.

## Kết luận

Khi dịch vụ thu hồi tạm không khả dụng, relying party không thể mặc định chứng chỉ là hợp lệ. Kết quả phụ thuộc vào trạng thái đã xác minh trong cache, tuổi dữ liệu, `nextUpdate`, chính sách fail-open/closed và cách ứng dụng thực thi. Một trạng thái `revoked` đã được xác nhận phải tiếp tục bị từ chối; một phản hồi `good` cũ có thể chưa phản ánh sự kiện thu hồi mới; `unknown` và timeout không phải `good`. Bài kiểm thử cần mô phỏng outage trong lab, thử cả cache mới/cũ/không có cache, kiểm tra tại chính relying party, đo độ trễ và xác nhận cấu hình được khôi phục. Mục tiêu là cân bằng tính sẵn sàng với nguy cơ chấp nhận chứng chỉ đã bị thu hồi, bằng một chính sách rõ ràng và có thể kiểm chứng.
