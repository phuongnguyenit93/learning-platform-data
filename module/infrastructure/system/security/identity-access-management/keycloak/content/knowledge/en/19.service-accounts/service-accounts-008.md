# Thay secret, vô hiệu hóa client và thu hồi khả năng cấp token

Một service account có thể tiếp tục xin access token miễn là client còn được phép sử dụng grant và phương thức xác thực của nó còn hợp lệ. Vì vậy, vòng đời danh tính máy phải bao gồm thay credential, chặn khả năng cấp token mới và xử lý quyền truy cập đã được cấp trước đó.

Ba thao tác này không có cùng tác động. Thay client secret làm thay đổi thông tin xác thực của client; vô hiệu hóa client chặn hoạt động theo trạng thái client; còn access token đã phát hành có thể tiếp tục được API chấp nhận đến khi hết hạn hoặc đến khi một cơ chế kiểm tra/thu hồi phù hợp có hiệu lực.

Bài học này tập trung vào Client Credentials Flow trong Keycloak, với các quy trình dùng được cho dịch vụ và tác vụ nền độc lập với ngôn ngữ triển khai.

## 1. Tách ba lớp cần thu hồi

```mermaid
flowchart LR
    C[Credential của workload] -->|Xác thực client| K[Keycloak token endpoint]
    K -->|Cấp token mới| T[Access token đã phát hành]
    T -->|Bearer token| A[API kiểm tra và thực thi quyền]
```

| Lớp | Ví dụ thay đổi | Mục tiêu |
|---|---|---|
| Credential | Thay secret, ngừng chấp nhận secret cũ | Bên giữ credential cũ không còn xác thực được |
| Khả năng cấp token | Disable client, tắt service account capability theo phạm vi cần chặn | Không cấp token mới cho luồng bị thu hồi |
| Khả năng dùng token | Thời hạn, kiểm tra trạng thái hoặc cơ chế thu hồi tại API/hạ tầng | Ngừng truy cập bằng token đã có |

Một quy trình hoàn tất phải chỉ rõ lớp nào đã được xử lý. Câu “đã rotate secret” không đủ để khẳng định rằng mọi token cũ đã mất hiệu lực.

## 2. Client secret không phải khóa ký access token

Client secret dùng để client chứng minh danh tính với Keycloak theo phương thức xác thực được cấu hình. Access token JWT thường được Keycloak ký bằng khóa ký của realm theo cấu hình phát hành token.

Do đó:

- Thay secret của một client không làm chữ ký trên token đã phát hành tự sai.
- API không cần dùng client secret của workload để xác minh JWT do Keycloak phát hành.
- Xoay khóa ký realm là một thay đổi khác, có phạm vi ảnh hưởng có thể rộng hơn nhiều client.
- Không xoay khóa ký của cả realm như biện pháp mặc định cho sự cố lộ một client secret.

Cũng cần xác định client có phương thức xác thực nào khác được chấp nhận không. Nếu tích hợp dùng JWT ký bởi client, chứng thư hoặc cơ chế khác, thay một secret không nhất thiết thu hồi những đường xác thực đó.

## 3. Chọn thao tác theo mục tiêu

| Mục tiêu | Hành động cần đánh giá | Điểm cần xác minh |
|---|---|---|
| Thay credential định kỳ, giữ workload hoạt động | Xoay secret có kế hoạch | Hỗ trợ song song secret, phân phối đến mọi instance, ngừng dùng secret cũ |
| Secret bị lộ | Ngừng tin credential bị lộ, có thể disable client trước theo tình huống | Token đã cấp và các phương thức xác thực khác |
| Ngừng toàn bộ hoạt động client | Vô hiệu hóa client | Không cấp token mới trên các đường liên quan; token cũ xử lý riêng |
| Chỉ dừng client credentials | Tắt capability service account phù hợp | Các luồng khác có còn cần được phép không |
| Giảm quyền nghiệp vụ | Thu hồi role/scope ở đúng nguồn | Token mới thay đổi; token cũ có thể vẫn chứa quyền cũ |
| Kết thúc vòng đời danh tính máy | Disable, thu hồi quyền/credential, xử lý dữ liệu rồi mới đánh giá xóa | Audit, phụ thuộc và khả năng khôi phục |

Không dùng xóa client làm bước thử đầu tiên cho một sự cố có thể xử lý bằng trạng thái vô hiệu hóa. Xóa có thể ảnh hưởng service account, role mappings, liên kết và khả năng đối soát.

## 4. Chuẩn bị trước khi thay secret

Ví dụ client:

```text
Realm: automation
Client ID: inventory-sync-worker
Workload: ba instance tác vụ đồng bộ
Audience: inventory-api
Role: stock-read
Nơi cấp credential: kho bí mật của triển khai
```

Trước khi thay, cần biết:

1. Client đang dùng phương thức xác thực nào.
2. Credential hiện được cấp đến những instance, pipeline hoặc tác vụ theo lịch nào.
3. Workload đọc credential khi khởi động, đọc theo phiên bản hay tự nạp lại.
4. Keycloak có hỗ trợ khoảng chấp nhận đồng thời secret cũ/mới theo cấu hình hiện tại không.
5. Access token có thời hạn bao lâu và workload cache token như thế nào.
6. Nếu chuyển đổi thất bại, điều kiện khôi phục nào còn được phép.

Một tác vụ chỉ chạy vào cuối tháng có thể không báo lỗi ngay sau khi secret đổi. Kiểm kê phải bao gồm cả workload ít hoạt động, không chỉ những instance đang phát sinh request.

Nên nhận diện credential bằng mã phiên bản của kho bí mật hoặc bản ghi quản lý được phép, không đưa giá trị secret vào tên deployment, ticket hoặc log.

## 5. Xoay secret không gián đoạn cần khả năng chuyển tiếp thực sự

Có hai mô hình chính.

### 5.1. Hệ thống hỗ trợ chấp nhận đồng thời secret cũ và mới

Một số triển khai Keycloak có khả năng xoay secret thông qua cơ chế/policy và cấu hình liên quan. Cần xác minh chính xác phiên bản, giới hạn thời gian và cách kết thúc secret cũ.

Mô hình mong muốn:

```text
Giai đoạn A:
  Keycloak chấp nhận OLD.
  Tất cả workload dùng OLD.

Giai đoạn B:
  Keycloak chấp nhận OLD và NEW theo cơ chế được hỗ trợ.
  Triển khai NEW đến các workload.

Giai đoạn C:
  Tất cả workload đã chứng minh dùng NEW thành công.
  Keycloak ngừng chấp nhận OLD.

Giai đoạn D:
  Kiểm thử OLD thất bại, NEW thành công.
```

Không giả định nút **Regenerate** luôn giữ secret trước đó hoạt động trong một khoảng thời gian. Ngữ nghĩa của thao tác phải được kiểm chứng trên cấu hình triển khai thực tế trước khi dựa vào nó cho một rolling update.

### 5.2. Hệ thống chỉ chấp nhận một secret

Nếu tạo secret mới làm secret cũ mất hiệu lực ngay, không thể có khoảng song song chỉ bằng cách kéo dài lịch triển khai workload.

Cần chọn một phương án phù hợp, chẳng hạn:

- Cửa sổ bảo trì/chuyển đổi đã phối hợp.
- Tính năng chuyển tiếp được phiên bản và sản phẩm hỗ trợ.
- Một mô hình thay thế được thiết kế riêng và kiểm chứng đầy đủ.

Tạo một client mới có thể là một phương án di chuyển trong một số hệ thống, nhưng nó thay đổi danh tính máy, audit, role, audience và chính sách liên quan. Không coi đó là cách thay secret tương đương mà không đánh giá các hệ quả.

## 6. Runbook thay secret định kỳ

### Bước 1: chốt phạm vi và điều kiện thành công

Ghi lại client, chủ sở hữu, workload, nơi cấp credential và các API liên quan. Điều kiện thành công tối thiểu gồm:

```text
NEW xin được token.
Token NEW có đúng audience và quyền.
API cho phép thao tác cần thiết, từ chối thao tác ngoài quyền.
Mọi instance/tác vụ cần hoạt động đã nhận NEW.
OLD không còn xin được token sau thời điểm thu hồi.
```

### Bước 2: chuẩn bị secret mới qua cơ chế được hỗ trợ

Tạo credential mới trong đúng client hoặc thực hiện quy trình xoay đã cấu hình. Chuyển secret mới trực tiếp vào hệ thống quản lý bí mật được sử dụng, tránh sao chép qua tài liệu chia sẻ hoặc dòng lệnh được ghi lịch sử.

Không đồng thời thay nhiều quyền và mapper không liên quan nếu mục tiêu chỉ là xoay credential. Giữ thay đổi gọn giúp xác định nguyên nhân khi có lỗi.

### Bước 3: triển khai đến workload

Cập nhật tham chiếu phiên bản secret, nạp lại hoặc khởi động lại theo cơ chế đã biết. Với nhiều instance, thực hiện theo đợt và quan sát kết quả.

Không dùng “deployment đã thành công” làm bằng chứng duy nhất. Workload có thể vẫn đang sử dụng token cũ trong cache và chưa thật sự dùng NEW để xin token.

### Bước 4: buộc kiểm chứng đường xin token mới theo cách được kiểm soát

Thực hiện một lần lấy token bằng NEW trong mỗi nhóm instance/đường triển khai cần xác minh, hoặc dùng một cơ chế canary phù hợp. Không in token hoặc secret ra log.

Kiểm tra cả API, vì một token được cấp thành công có thể vẫn thiếu audience hoặc role do cấu hình khác.

### Bước 5: ngừng chấp nhận OLD

Khi đủ bằng chứng, kết thúc khoảng chuyển tiếp theo cơ chế được hỗ trợ. Nếu secret cũ có thời điểm hết hạn tự động, vẫn cần quan sát rằng điều kiện này thực sự có hiệu lực.

### Bước 6: kiểm thử âm tính và dọn cấu hình

Xác nhận yêu cầu xác thực bằng OLD không nhận được token, còn NEW tiếp tục hoạt động. Dọn tham chiếu secret cũ theo chính sách lưu giữ và cập nhật tài liệu quản lý.

Một bài kiểm tra âm tính có kiểm soát là bằng chứng quan trọng; chỉ thấy NEW hoạt động chưa chứng minh OLD đã bị thu hồi.

## 7. Vô hiệu hóa client để chặn cấp token

Trong realm và client đúng, trạng thái **Enabled** cho phép quản trị khả năng hoạt động của client. Tắt trạng thái này là một biện pháp trực tiếp khi cần ngừng hoạt động client theo thiết kế.

Trước khi thao tác, xác nhận đúng danh tính client. Tên hiển thị có thể không duy nhất hoặc không trùng Client ID. Với API quản trị, nhiều endpoint sử dụng định danh nội bộ của client thay vì chuỗi Client ID; cần tránh nhầm hai giá trị này.

Sau khi vô hiệu hóa, kiểm chứng:

- Yêu cầu `client_credentials` không còn được cấp token.
- Các phương thức xác thực client và luồng cấp token liên quan không tạo đường tiếp tục hoạt động ngoài dự kiến.
- Workload xử lý lỗi rõ ràng, không lặp request vô hạn.
- Những ứng dụng/phụ thuộc dùng chung client đã được nhận diện.

Việc dùng một client riêng cho mỗi workload làm thao tác này có phạm vi rõ hơn. Nếu nhiều hệ thống dùng chung secret/client, disable một client có thể làm ngừng nhiều tác vụ cùng lúc.

## 8. Tắt service account capability và giảm quyền là các lựa chọn khác

Nếu mục tiêu chỉ là không cho client dùng Client Credentials Flow, có thể đánh giá tắt capability service account theo cấu hình hỗ trợ.

Tuy nhiên:

- Client có thể còn các capability/luồng khác đang được bật.
- Tắt một capability không thay thế thu hồi credential nếu credential đã lộ.
- Token đã phát hành không tự bị sửa.
- Cần kiểm chứng kết quả tại token endpoint thay vì chỉ nhìn trạng thái giao diện.

Tương tự, thu hồi role của service account chủ yếu ảnh hưởng quyền trong token phát hành mới. Nếu token JWT cũ vẫn chứa role và API chỉ xác minh cục bộ, quyền đó có thể còn được sử dụng trong thời hạn token.

Lựa chọn thao tác phải bám mục tiêu: ngừng cấp token, giảm quyền hay ngừng tiếp nhận token cũ.

## 9. Token đã phát hành cần được xử lý riêng

Một access token JWT có thể được API xác minh bằng khóa công khai mà không gọi lại Keycloak ở mỗi request. Trong mô hình đó, API có thể tiếp tục chấp nhận token còn hợp lệ sau khi:

- Client secret đã bị thay.
- Client đã bị disable.
- Role service account đã bị gỡ tại Keycloak.

Điều này phụ thuộc cơ chế xác minh và chính sách của API; không nên hứa hiệu lực tức thời chỉ từ một thao tác quản trị client.

### Các hướng kiểm soát cần đánh giá

| Cơ chế | Vai trò | Điều cần kiểm chứng |
|---|---|---|
| Access token có thời hạn phù hợp | Giới hạn thời gian token có thể được dùng | Thời hạn thực tế, clock skew và mọi nơi tiếp nhận |
| Introspection/kiểm tra trạng thái phù hợp | Có thể giúp API dựa trên trạng thái được kiểm tra | Trạng thái nào được phản ánh, cache, độ trễ và hành vi khi lỗi |
| Cơ chế thu hồi/deny theo danh tính hoặc token tại hạ tầng | Chặn theo chính sách vận hành đã triển khai | Phạm vi, tiêu chí khớp và tính nhất quán |
| Chính sách not-before nếu được tích hợp đúng | Có thể loại các token phát hành trước mốc theo thiết kế | API có thực sự đọc/thực thi chính sách đó không |
| Thu hồi phiên/refresh token nếu mô hình có sử dụng | Chặn khả năng tiếp tục lấy token từ trạng thái liên quan | Loại phiên/token thực tế và hành vi của token endpoint |

Không mặc định một nút logout hoặc chính sách not-before sẽ tự có hiệu lực với mọi API JWT tùy biến. Phải biết cơ chế mà API thực sự sử dụng.

Client Credentials Flow thường không cần refresh token theo mô hình đơn giản. Nếu triển khai đã bật các khả năng refresh hoặc tạo trạng thái phiên liên quan, chúng phải được đưa vào kiểm kê thu hồi thay vì bị bỏ qua vì “service account không có người dùng”.

## 10. Đo thời gian ngừng truy cập đúng cách

Một quy trình có thể ghi các mốc:

```text
T0: bắt đầu thao tác thu hồi tại Keycloak
T1: mọi đường cấp token cần chặn đã từ chối yêu cầu mới
T2: thời điểm token cuối cùng có thể đã được phát hành trước khi chặn có hiệu lực
T3: mọi API không còn chấp nhận token thuộc phạm vi bị thu hồi
```

Không coi T0 và T1 chắc chắn trùng nhau trong một triển khai nhiều nút hoặc khi có request đang xử lý. Cần tính đến các yêu cầu in-flight và quan sát nhất quán qua đường truy cập thực tế.

Nếu chỉ dựa vào hết hạn JWT, một mô hình ước lượng giới hạn là:

```text
Thời điểm ngừng được chấp nhận
  phụ thuộc token cuối cùng đã cấp
  + thời hạn tối đa liên quan
  + độ lệch thời gian được phép và chính sách xác minh thực tế.
```

Đây không phải cam kết tự động; phải kiểm tra thời hạn và bộ xác minh của các API. Nếu yêu cầu thu hồi nhanh hơn giới hạn đó, cần một cơ chế chặn/kiểm tra trạng thái đáp ứng yêu cầu.

## 11. Runbook khi nghi ngờ lộ secret

Khác với xoay định kỳ, trường hợp lộ secret không nên kéo dài chấp nhận OLD chỉ để chuyển đổi thuận tiện.

Một quy trình mẫu:

1. **Xác định phạm vi.** Đúng client, realm, các workload dùng chung, quyền và API mà token có thể truy cập.
2. **Chặn khả năng tiếp tục cấp token.** Disable client hoặc ngừng chấp nhận credential bị lộ bằng đường đã kiểm chứng, tùy mục tiêu và yêu cầu khẩn cấp.
3. **Đánh giá token đã cấp.** Xác định khoảng thời gian, audience, quyền và cơ chế API để ngừng tiếp nhận nếu cần.
4. **Thay credential qua kênh được bảo vệ.** Không phân phối NEW qua chính nơi được cho là đã làm lộ OLD.
5. **Sửa nguồn rò rỉ.** Mã nguồn, pipeline, log, image, biến cấu hình hoặc hệ thống phân phối bí mật.
6. **Khôi phục có kiểm soát.** Chỉ bật lại client/luồng cần thiết sau khi NEW đã được cấp đúng và rủi ro được xử lý.
7. **Lưu bằng chứng và rà soát hoạt động.** Đối chiếu cấp token và hành động API, không chỉ số lần đăng nhập thất bại.

Không dùng credential bị nghi ngờ đã lộ làm phương án rollback để giữ dịch vụ hoạt động. Cần lựa chọn ứng cứu phù hợp với phạm vi sự cố và yêu cầu dịch vụ.

## 12. Rollback cho lần thay định kỳ

Khôi phục có thể được phép khi không có dấu hiệu compromise và OLD vẫn được bảo vệ, còn được phép sử dụng theo chính sách. Nhưng cần xác định trước:

- OLD còn được Keycloak chấp nhận không.
- Secret cũ có còn trong kho được quản lý và có thể phân phối an toàn không.
- Mọi instance có thể quay về đồng nhất không.
- Có chính sách ngăn kích hoạt lại credential đã bị thu hồi không.

Không mặc định có thể nhập lại secret cũ hoặc kéo dài thời hạn của nó theo mọi cơ chế xoay. Nếu sản phẩm không hỗ trợ, phương án khôi phục có thể là phát hành credential khác và triển khai lại.

Rollback phải có điều kiện dừng. Lặp thay secret nhiều lần mà không biết instance nào đang dùng phiên bản nào làm tăng lỗi và kéo dài nguy cơ giữ credential không cần thiết.

## 13. Ma trận kiểm chứng

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Trường hợp | Kết quả cần xác nhận |
|---|---|
| NEW đúng và client được bật | Xin được token với audience/quyền dự kiến |
| OLD sau khi kết thúc chuyển tiếp | Không xin được token |
| Secret sai | Không cấp token |
| Client bị disable | Không cấp token mới qua luồng cần chặn |
| Service account capability bị tắt | Client credentials không tiếp tục hoạt động ngoài dự kiến |
| Một instance còn OLD | Giám sát phát hiện và không kết luận rollout hoàn tất |
| Workload còn token cache | Phân biệt gọi API thành công với xác thực bằng NEW thành công |
| Token cũ sau thay secret | Quan sát theo cơ chế xác minh; không mặc định bị vô hiệu hóa |
| Token cũ sau disable client | Quan sát tại API và đo thời điểm ngừng được chấp nhận |
| Role bị thu hồi | Token mới mất quyền, token cũ được xử lý theo chính sách |
| Phương thức xác thực khác còn bật | Không để sót đường cấp token trong phạm vi phải thu hồi |
| Khôi phục client | Chỉ các luồng, role và credential đã được duyệt hoạt động |

Kiểm tra âm tính nên có giới hạn, tránh làm workload retry liên tục hoặc tạo nhiễu audit không cần thiết. Không ghi giá trị secret hay access token vào bằng chứng kiểm thử.

## 14. Quan sát và bằng chứng vận hành

Các thông tin hữu ích có thể gồm:

- Realm và Client ID/định danh nội bộ đúng đối tượng.
- Phiên bản credential trong kho bí mật, không phải giá trị credential.
- Thời điểm thay đổi và người/quy trình thực hiện.
- Workload/instance đã nạp phiên bản mới.
- Kết quả lấy token và loại lỗi được phân loại.
- Audience, quyền và mã tương quan theo phạm vi logging được phép.
- Mốc chặn cấp token mới và mốc API ngừng chấp nhận truy cập.

Một response lỗi xác thực có thể do client sai, credential sai, client disabled hoặc phương thức không phù hợp. Không suy luận nguyên nhân chỉ từ một thông báo chung; dùng cấu hình và log được kiểm soát để đối chiếu.

Một quy trình tốt có bằng chứng tích cực và tiêu cực: NEW hoạt động đúng quyền, OLD không còn cấp được token, và token đã phát hành được xử lý theo thời hạn thu hồi đã đặt ra.

## 15. Kết thúc vòng đời client

Khi workload ngừng sử dụng, nên xử lý như vòng đời một danh tính máy:

1. Xác nhận không còn phụ thuộc đang hoạt động hoặc tác vụ ít chạy.
2. Vô hiệu hóa client theo kế hoạch.
3. Ngừng cấp/phân phối credential và thu hồi quyền cần thiết.
4. Xử lý token và truy cập còn tồn tại theo yêu cầu.
5. Lưu audit và dữ liệu cấu hình cần giữ theo chính sách.
6. Chỉ đánh giá xóa client sau khi đã hiểu tác động tới service account và các liên kết.

Thay secret, disable client và thu hồi token là ba công cụ có phạm vi khác nhau. Thiết kế vòng đời service account cần phối hợp chúng để vừa chặn được khả năng cấp token mới, vừa biết chính xác truy cập bằng token cũ sẽ kết thúc khi nào.