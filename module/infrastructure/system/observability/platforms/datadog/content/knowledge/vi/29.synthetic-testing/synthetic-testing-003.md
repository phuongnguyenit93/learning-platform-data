# Multistep API tests và chuỗi giao dịch có xác thực

Một API trả 200 chưa chứng minh người gọi có thể hoàn tất công việc. Hành trình thực thường cần lấy token, gửi yêu cầu có quyền, nhận định danh tài nguyên rồi dùng chính định danh đó để đọc kết quả. Nếu kiểm tra từng URL độc lập với dữ liệu cố định, ta có thể bỏ sót lỗi ở chỗ nối giữa các bước.

Bài học thuộc chương **Kiểm thử tổng hợp**, hướng dẫn thiết kế Datadog Synthetic Multistep API test cho một chuỗi có xác thực và dữ liệu liên kết. Ví dụ chính dùng môi trường lab: lấy access token, tạo một draft giả, đọc lại đúng draft rồi xóa nó. Domain, endpoint, quyền, payload và ngưỡng đều được tự dựng để giải thích; cần thay bằng hợp đồng lab đã được phép sử dụng. Không có test thật, giao dịch thật, thông báo hoặc thay đổi bên ngoài nào được thực hiện trong bài viết.

## 1. Khi nào cần một test nhiều bước

Multistep API test cho phép ghép các request và dùng dữ liệu từ response của bước trước ở bước sau. Datadog hỗ trợ hành trình API có xác thực và chạy từ managed hoặc private locations. Xem [Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/).

Chọn multistep khi câu hỏi có quan hệ phụ thuộc:

```text
Lấy token hợp lệ
  -> token đó có gọi được API tạo draft không?
  -> ID vừa nhận có đọc được đúng dữ liệu vừa ghi không?
  -> tài nguyên thử có được thu hồi không?
```

Một nhóm single API tests vẫn hữu ích để đo sức khỏe từng endpoint. Tuy nhiên, bốn phép thử độc lập dùng token và ID điền tay không chứng minh luồng truyền dữ liệu và quyền giữa chúng.

Chuỗi API cũng không thay thế Browser test. Ví dụ dùng danh tính máy để lấy token không kiểm tra màn hình đăng nhập, MFA, cookie của trình duyệt hay thao tác UI. Nó bảo vệ một hợp đồng API xác định, từ vị trí chạy đã chọn.

## 2. Vẽ trạng thái và phụ thuộc trước khi tạo bước

```mermaid
flowchart LR
    A[Lấy token cho danh tính lab] --> B[Tạo draft giả]
    B -->|DRAFT_ID và RUN_KEY| C[Đọc và kiểm chứng draft]
    C --> D[Xóa đúng draft thử]
    B -.-> E[Cơ chế thu hồi dự phòng theo TTL của lab]
    C -.-> E
```

Mũi tên liền là luồng mong muốn khi mọi bước thực thi được. Đường chấm nhắc rằng test có thể bị ngắt trước cleanup; thu hồi dự phòng là khả năng của môi trường lab, không tự xuất hiện khi thêm bước DELETE.

Với mỗi bước, viết ba điều: nó cần dữ liệu nào, nó chứng minh điều gì và nó để lại trạng thái gì. Ví dụ, bước tạo cần token, trả ID và có thể để lại draft ngay cả khi response bị mất trên đường về.

Một multistep test là chuỗi các lời gọi riêng. Nó không tạo một database transaction bao trùm toàn bộ hành trình và không tự rollback các tác dụng đã xảy ra khi bước sau fail.

## 3. Hợp đồng lab dùng xuyên suốt bài

| Bước | Request của ví dụ | Điều kiện chính | Dữ liệu đưa tiếp |
| --- | --- | --- | --- |
| 1. Lấy token | `POST TOKEN_URL` | Token response đúng contract | `LAB_ACCESS_TOKEN` |
| 2. Tạo draft | `POST BASE_URL/synthetic/drafts` | 201 và draft thuộc run hiện tại | `DRAFT_ID` |
| 3. Đọc draft | `GET BASE_URL/synthetic/drafts/DRAFT_ID` | 200, ID/runKey/state đúng | Bằng chứng nghiệp vụ |
| 4. Thu hồi | `DELETE BASE_URL/synthetic/drafts/DRAFT_ID` | 204 theo contract lab | Kết quả cleanup |

`BASE_URL` là API lab có namespace chỉ dành cho dữ liệu giả. `TOKEN_URL` là endpoint xác thực lab được tin cậy. Cả hai phải là HTTPS và được người quản lý lab xác nhận; không lấy host gọi tiếp tùy ý từ response rồi gửi credential tới đó.

Draft không gửi email, không đặt hàng, không thu tiền và không giữ tài nguyên khách hàng. Nếu lab không có hợp đồng tương tự, bắt đầu bằng chuỗi chỉ đọc hoặc chuẩn bị fixture phù hợp trước khi thực hành phần ghi.

Token cần quyền phục vụ đúng chuỗi, chẳng hạn các scope giả định `drafts:read`, `drafts:write`, `drafts:delete`. Đây là tên quyền của ví dụ ứng dụng, không phải quyền hoặc API key của Datadog.

## 4. Chọn cách xác thực theo mục tiêu quan sát

Datadog có các tùy chọn xác thực cho API/multistep như Basic, Digest, OAuth 2.0, NTLM, AWS Sigv4 và client certificate theo hỗ trợ của loại request. OAuth Client Credentials có thể cấu hình token URL và thông tin client. Xem [Use Authentication in API and Multistep API Tests](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

Có hai thiết kế khác nhau:

- **Auth được cấu hình sẵn trên request:** phù hợp khi muốn đo một API có quyền và để cơ chế hỗ trợ xử lý phần xác thực.
- **Bước lấy token tường minh:** phù hợp khi chính quá trình cấp token là một phần hành trình cần quan sát, có assertions và lỗi riêng.

Bài dùng thiết kế thứ hai để thấy luồng dữ liệu. Không bật thêm một cơ chế auth tự động có thể ghi đè `Authorization` trên cùng request mà không hiểu thứ tự áp dụng.

Client Credentials đại diện một confidential client trong mô hình OAuth, không mô phỏng người dùng cuối hoàn thành đăng nhập tương tác. Xem [RFC 6749, mục Client Credentials](https://www.rfc-editor.org/rfc/rfc6749#section-4.4). Chỉ dùng khi chính API và máy chủ ủy quyền cho phép danh tính máy thực hiện thao tác lab.

Nếu mục tiêu là quyền riêng của người dùng, phiên SSO hoặc login UI, thiết kế một phép đo phù hợp với luồng đó. Không thay thế bằng token có đặc quyền cao rồi tuyên bố đã kiểm tra toàn bộ hành trình đăng nhập của người dùng.

## 5. Phân chia biến theo vòng đời dữ liệu

| Biến của ví dụ | Nguồn | Vòng đời thiết kế | Lưu ý |
| --- | --- | --- | --- |
| `BASE_URL` | Cấu hình lab | Cấu hình test | Origin đã xác nhận |
| `TOKEN_URL` | Cấu hình lab | Cấu hình test | Không đổi theo dữ liệu không tin cậy |
| `LAB_CLIENT_ID` | Cấu hình auth | Theo credential lab | Không lẫn với RUM application ID |
| `LAB_CLIENT_SECRET` | Secret/variable được bảo vệ | Theo vòng xoay credential | Che giá trị và giới hạn quyền truy cập |
| `RUN_KEY` | Giá trị duy nhất cho lượt thử | Theo thao tác thử đã định nghĩa | Để đối chiếu và chống va chạm |
| `LAB_ACCESS_TOKEN` | Response bước 1 | Dùng trong chuỗi hiện tại | Che giá trị, không chia sẻ token giữa các run |
| `DRAFT_ID` | Response bước 2 | Tài nguyên của chuỗi hiện tại | Không có giá trị dự phòng của run cũ |

Global variables dùng lại được trong bộ test; local variables phục vụ phạm vi test. Datadog có tùy chọn obfuscation cho giá trị theo cấu hình. Xem [Synthetic Testing and Monitoring Settings](https://docs.datadoghq.com/synthetics/platform/settings/) và [hướng dẫn xác thực](https://docs.datadoghq.com/synthetics/guide/authentication-protocols/).

Không khai báo cùng tên `LAB_ACCESS_TOKEN` vừa là biến global chứa token điền tay, vừa là output dự kiến của bước lấy token. Tên trùng và giá trị dự phòng có thể khiến test chạy bằng credential cũ khi extraction không diễn ra như dự kiến.

RUN_KEY cần duy nhất giữa các thao tác muốn tách biệt, nhưng ổn định giữa những lần gửi lại được coi là cùng một thao tác. Xác minh giá trị thực trên các attempt trong lab, thay vì suy đoán bộ sinh biến luôn cho vòng đời mình muốn.

## 6. Bước 1: lấy và kiểm chứng access token

Ví dụ máy chủ lab hỗ trợ OAuth Client Credentials với client authentication bằng Basic Auth. Trong cấu hình auth của request token, dùng `LAB_CLIENT_ID` và secret được bảo vệ; không tự dán một header Base64 chứa secret vào tài liệu hoặc thông báo.

Request body minh họa cho contract này:

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=drafts%3Aread%20drafts%3Awrite%20drafts%3Adelete
```

Cách xác thực client, scope và các trường như audience/resource phải theo máy chủ ủy quyền của lab, không suy ra từ tên biến.

Response giả để giải thích:

```json
{
  "access_token": "FAKE_NONFUNCTIONAL_LAB_TOKEN",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "drafts:read drafts:write drafts:delete"
}
```

Assertions của ví dụ gồm status thành công theo contract, body JSON, `access_token` là chuỗi không rỗng và `token_type` là Bearer. Kiểm tra TTL đáp ứng thời gian dự kiến của chuỗi nếu contract cung cấp `expires_in`; không chấp nhận một token gần hết hạn rồi dùng nó cho hành trình dài.

Không yêu cầu mọi nhà cung cấp có nguyên body này. Access token có thể opaque; không giả định nó là JWT. Đọc payload JWT cũng không đồng nghĩa đã xác minh chữ ký hoặc hiệu lực token; quyền sử dụng vẫn phải được API bảo vệ kiểm tra.

## 7. Extract token cho các bước sau

Ở bước lấy token, trích response body theo JSONPath `$.access_token` thành `LAB_ACCESS_TOKEN`. Datadog cho phép extract dữ liệu response và chèn vào bước sau; xem [Extract variables trong Multistep API Testing](https://docs.datadoghq.com/synthetics/multistep/#extract-variables-from-the-response).

Thiết lập che giá trị extracted token theo khả năng cấu hình. API model có trường `secure` cho extracted values; tham khảo [Create an API test](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/). Không in token vào assertion message, tên bước hoặc thông báo lỗi tự viết để kiểm tra extraction.

Ở request API tiếp theo, chọn biến trong trường header theo cú pháp Datadog:

```http
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
Accept: application/json
```

Cách mang Bearer token trong header `Authorization` được mô tả trong [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750#section-2.1). Bảo vệ token trên đường truyền và không đặt vào query string.

Assertions xác nhận response và extraction là hai việc riêng. Nếu bước auth fail, dừng các request nghiệp vụ phụ thuộc token. Không biến lỗi extraction thành request gửi chuỗi rỗng, `undefined` hoặc token mặc định từ một lần thử trước.

Khi preview riêng một bước sau, hiểu rằng nó có thể cần dữ liệu từ những bước trước. Đánh giá thành công của chuỗi bằng một run đầy đủ với dữ liệu phát sinh trong run đó, không chỉ bằng lần gửi tay đã điền token hợp lệ.

## 8. Bước 2: tạo draft trong namespace thử nghiệm

Request tự dựng dưới đây chỉ áp dụng khi lab đã triển khai hợp đồng tương ứng. `RUN_KEY` là biến của lượt thử, đã được cấu hình và kiểm tra vòng đời trước khi chạy.

```http
POST /synthetic/drafts HTTP/1.1
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
Content-Type: application/json
Accept: application/json
Idempotency-Key: {{ RUN_KEY }}

{
  "name": "synthetic-draft",
  "runKey": "{{ RUN_KEY }}",
  "synthetic": true
}
```

`Idempotency-Key` ở đây là hợp đồng giả định của API lab, không phải chức năng tự động mà Datadog bổ sung cho mọi POST. Chỉ dùng khi backend thực sự thực hiện chống trùng theo khóa, payload và phạm vi danh tính đã định nghĩa.

Giả sử response của lab là:

```json
{
  "id": "draft_demo_a1",
  "runKey": "run_demo_b2",
  "state": "draft",
  "synthetic": true
}
```

Các chuỗi `draft_demo_a1` và `run_demo_b2` chỉ minh họa. Trong run thật, kiểm tra `runKey` bằng giá trị `RUN_KEY` đã gửi, không bằng chuỗi ví dụ này. Kỳ vọng 201, ID không rỗng theo định dạng lab, `state` là draft và `synthetic` là true.

Extract `$.id` thành `DRAFT_ID` để dùng tiếp. Không lấy phần tử đầu trong một danh sách draft chung của mọi run, vì location khác hoặc retry có thể tạo tài nguyên vào cùng lúc.

Nếu API không có quyền hoặc khả năng ghi dữ liệu thử tách biệt, đổi hành trình thành lấy token rồi đọc fixture có sẵn. Mục tiêu học là nối dữ liệu và chứng minh hợp đồng, không phải tạo tác dụng ghi trên hệ thống chưa chuẩn bị.

## 9. Bước 3: đọc đúng tài nguyên vừa tạo

Cấu hình URL bước đọc theo base URL đã tin cậy và ID được extract:

```text
{{ BASE_URL }}/synthetic/drafts/{{ DRAFT_ID }}
```

Request dùng method GET cùng header Bearer của run hiện tại. Assertions của ví dụ:

| Điều kiện | Vì sao cần |
| --- | --- |
| Status code bằng 200 | Endpoint trả trạng thái thành công dự kiến |
| `$.id` bằng `DRAFT_ID` | Đang đọc đúng đối tượng vừa tạo |
| `$.runKey` bằng `RUN_KEY` | Dữ liệu thuộc lượt thử hiện tại |
| `$.state` bằng `draft` | Trạng thái nghiệp vụ đạt hợp đồng |
| `$.synthetic` bằng true | Giữ phạm vi dữ liệu thử |
| Response time trong ngân sách lab | Phát hiện chậm ở bước đọc |

HTTP assertions có thể kiểm tra status, headers, body và thời gian theo hỗ trợ. Xem [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/). Bộ điều kiện trên là thiết kế cho lab, không phải payload cấu hình API Datadog để copy nguyên văn.

Một response 200 với draft khác phải bị phát hiện. Đây là chỗ multistep có giá trị hơn kiểm tra một URL tồn tại: nó chứng minh quan hệ giữa dữ liệu đầu vào, kết quả tạo và kết quả đọc.

Nếu hệ thống có eventual consistency, xác định khoảng chờ hợp lệ và cách quan sát có giới hạn. Retry bước GET có thể phù hợp với một mô hình lab đã định nghĩa; không tăng chờ vô hạn hoặc chấp nhận mọi 404 để che việc đọc không bao giờ thành công.

## 10. Biến động không được biến thành endpoint tùy ý

ID ở lab được giả định có định dạng an toàn cho một path segment, chẳng hạn chữ, số, gạch ngang và gạch dưới. Nếu dữ liệu thực có ký tự đặc biệt, áp dụng cách encode phù hợp và kiểm tra URL request đã render. Encode cho URL, form và JSON là các việc khác nhau.

Với body JSON, việc đặt một placeholder giữa dấu nháy không tự chứng minh mọi giá trị thay thế đều thành JSON hợp lệ. RUN_KEY nên có định dạng được kiểm soát; nếu dùng giá trị tùy ý, chọn cơ chế serialize/escape phù hợp theo cách cấu hình hỗ trợ.

Không biến `Location` hoặc một URL trả về chưa kiểm chứng thành đích gửi Bearer token. Giữ origin nằm trong tập API được tin cậy và xác minh redirect theo hợp đồng. Một phép thử vừa extract vừa gửi credential cần rõ ranh giới tin cậy của từng giá trị.

Không dùng dấu ngoặc kép như một phần giá trị token, không thêm chữ Bearer hai lần và không gộp toàn bộ response JSON vào header. Preview và assertions có thể kiểm tra hình thức mà không cần tiết lộ secret trong ghi chép.

## 11. Bước 4: cleanup đúng ID, đúng quyền

Request cleanup của ví dụ dùng DELETE tới chính đường dẫn có `DRAFT_ID`, với Bearer token còn hiệu lực. Kỳ vọng 204 là hợp đồng tự dựng; nếu API lab định nghĩa status khác, dùng đúng định nghĩa đó và ghi rõ.

```http
DELETE /synthetic/drafts/{{ DRAFT_ID }} HTTP/1.1
Authorization: Bearer {{ LAB_ACCESS_TOKEN }}
```

Không thêm assertion JSON vào một response 204 không có body. Nếu muốn xác minh việc xóa đã hoàn tất, thiết kế thêm một phép đọc hoặc tín hiệu xác nhận phù hợp với tính nhất quán của lab; đừng mặc định mọi hệ thống xóa đồng bộ.

Cleanup chỉ được phép xóa tài nguyên xác định là của test. Không dùng đường xóa hàng loạt để bù cho việc mất `DRAFT_ID`. Khi ID thiếu hoặc không đạt định dạng/phạm vi, ưu tiên dừng thao tác nguy hiểm và dựa vào cơ chế thu hồi dự phòng đã chuẩn bị.

Cơ chế dự phòng có thể là TTL cho draft synthetic hoặc job thu hồi thuộc quyền owner của lab. Nó phải do hệ thống lab thực hiện, với nhãn và giới hạn rõ; thêm một dòng ghi chú trong test không tạo ra cơ chế đó.

Nếu token hết hạn trước bước xóa, phân biệt lỗi quyền của cleanup với lỗi nghiệp vụ ở bước đọc. Dự tính đủ TTL hoặc một cơ chế thu hồi độc lập có quyền hẹp, thay vì cấp token toàn quyền để tránh mọi lỗi cleanup.

## 12. Luồng thực thi phải giữ lại lỗi có ý nghĩa

Datadog có lựa chọn tiếp tục sau step failure và vẫn đánh dấu test failed, hoặc bỏ ảnh hưởng của failure đó tới kết quả. Các thuộc tính như `allowFailure`, `isCritical`, `exitIfSucceed` được mô tả trong [API model của Synthetic test](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/). Dùng giao diện và khả năng của đúng loại step đang cấu hình.

Một policy cho bốn bước lab:

| Bước | Khi không đạt | Hướng xử lý thiết kế |
| --- | --- | --- |
| Lấy token | Không có token dùng được | Dừng luồng nghiệp vụ và báo failure |
| Tạo draft | Không có ID được xác nhận | Dừng bước phụ thuộc; dự phòng thu hồi nếu server đã tạo |
| Đọc/kiểm chứng | Draft đã tạo nhưng assertion không đạt | Có thể tiếp tục tới cleanup, giữ kết quả test failed |
| Cleanup | Không thu hồi được tài nguyên | Giữ failure và ghi owner xử lý tồn dư |

Điều quan trọng là phân biệt “cho phép đi tiếp” với “coi bước đó là không ảnh hưởng thành công”. Nếu đọc dữ liệu sai rồi cleanup 204, test vẫn phải thể hiện lỗi đọc theo mục tiêu đã đặt.

Tránh cấu hình exit-and-pass ngay sau auth hoặc tạo draft trong luồng này. Nó có thể kết thúc trước khi kiểm chứng nghiệp vụ và trước cleanup. Một bước đầu tiên tốt không thay thế điều kiện hoàn thành cả hành trình.

Cleanup trong runner vẫn là nỗ lực theo luồng thực thi, không phải cam kết luôn chạy trong mọi hoàn cảnh: worker mất kết nối, test bị dừng hoặc response tạo tài nguyên bị mất đều có thể để lại trạng thái cần xử lý riêng.

## 13. Phân biệt retry một bước và retry cả chuỗi

Datadog có retry ở bước trong multistep theo cấu hình hỗ trợ, và có fast retry của test khi đánh giá kết quả. Xem ví dụ trong [Getting Started with API Tests](https://docs.datadoghq.com/getting_started/synthetics/api_test/) cùng [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Retry bước đọc thường chỉ đọc lại cùng đối tượng. Retry cả chuỗi có thể lấy token mới, gọi tạo mới rồi đọc và cleanup theo một lượt khác. Tác động vào auth server, dữ liệu và tải backend khác nhau.

POST không tự có ngữ nghĩa idempotent chỉ vì nó nằm trong test. Theo [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2), việc gửi lại một thao tác cần hiểu ngữ nghĩa và khả năng lặp của phương thức/hợp đồng.

Tình huống cần dự tính:

```text
Runner gửi POST tạo draft
Server đã lưu draft
Response bị mất, runner thấy timeout
Runner gửi lại POST
```

Nếu backend không chống trùng, có thể tạo hai draft. Nếu ID của lần đầu không tới runner, DELETE theo ID của lần sau không thu hồi tài nguyên đầu tiên.

Với hợp đồng Idempotency-Key của lab, xác minh backend trả lại cùng kết quả hợp lý khi nhận lại cùng khóa và payload. Kiểm tra khóa thực giữa các attempt; không giả định biến random hoặc ID run sẽ giữ nguyên qua mọi tầng retry.

Khi chưa có cơ chế lặp an toàn, tắt retry thao tác ghi hoặc dùng hành trình chỉ đọc để bắt đầu. Tăng retries để làm monitor xanh có thể làm dữ liệu và tải xấu đi mà không sửa nguyên nhân.

## 14. Token, cookie và xác thực tương tác có ranh giới khác nhau

Mẫu Bearer không cần giả định cookie jar giữa các bước. Với hệ thống xác thực theo session cookie, phải kiểm tra cookie nào cần truyền, domain/path áp dụng, CSRF token và điều kiện phía server theo đúng contract.

Không copy nguyên dòng `Set-Cookie` gồm mọi thuộc tính thành header `Cookie`. Cũng không dùng một tùy chọn giữ cookie qua redirect làm bằng chứng rằng toàn bộ trạng thái session qua mọi bước hoặc hành vi browser đã được kiểm tra. API model mô tả `persistCookies` cho redirect; xem [Synthetic API test request model](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

SSO tương tác hoặc MFA có thể cần một Browser test theo chính sách đăng nhập của tổ chức. Một token máy nhận được bằng Client Credentials không chứng minh người dùng cuối hoàn thành challenge đó.

401 và 403 cũng cần đọc theo response của hệ thống. Phân biệt token thiếu/hết hiệu lực, sai audience, thiếu scope, account bị giới hạn và quyền truy cập tài nguyên. Không chữa mọi lỗi bằng cách tăng scope hoặc thay bằng tài khoản quản trị.

Chuỗi nhiều bước có thể đưa auth server vào đường phụ thuộc của Synthetic. Đó là điều mong muốn nếu mục tiêu là toàn hành trình, nhưng cần ghi rõ để nhóm API không bị quy kết cho failure ở bước cấp token.

## 15. Ngân sách thời gian của chuỗi có nhiều thành phần

Thiết kế riêng timeout request, ngưỡng assertion của từng bước và mục tiêu hoàn thành hành trình. Ví dụ tự dựng:

```text
Lấy token:          ngưỡng 800 ms
Tạo draft:          ngưỡng 1.000 ms
Đọc kiểm chứng:     ngưỡng 800 ms
Cleanup:            ngưỡng 800 ms
```

Các con số chỉ minh họa. Tổng thời gian thực có thể bao gồm retry, wait và chi phí runner ngoài từng request. Không coi tổng các ngưỡng vừa điền là một assertion end-to-end đã được Datadog tạo tự động.

Token còn hiệu lực đủ lâu cho đường đi bình thường vẫn có thể hết hạn nếu thêm backoff và retry. Khi thay chính sách chờ, xem lại TTL cần thiết và bước cleanup. Không yêu cầu token sống nhiều ngày chỉ để né việc lấy token đúng vòng đời.

Nếu cần đợi dữ liệu đồng bộ, dùng một khoảng hoặc số lần thử có giới hạn theo contract. Một bước wait cố định có thể làm test lâu hơn ngay cả khi dữ liệu đã sẵn sàng; retry có điều kiện đọc lại có thể cho bằng chứng tốt hơn khi cách thực thi được hỗ trợ và đã kiểm tra.

Phân biệt request chậm với bước bị chờ do điều phối worker hoặc giới hạn thực thi. Ghi loại timeout và phần timing có sẵn; thiếu kết quả cho một bước không luôn đồng nghĩa endpoint của bước đó đang chậm.

## 16. Location phải truy cập được toàn bộ chuỗi

Một multistep run cần đường mạng tới cả token endpoint lẫn resource API. Private location có thể truy cập API nội bộ nhưng egress tới auth bị chặn; managed location có thể lấy token nhưng không tới backend private. Chọn theo đường đi thực, không theo một bước thuận tiện nhất.

Private locations thực thi trong môi trường mạng được triển khai và gửi kết quả về Datadog; xem [Run Synthetic Tests from Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Lập bảng cho mỗi location:

| Đích | Điều phải kiểm tra |
| --- | --- |
| Token endpoint | DNS, HTTPS, trust, quyền truy cập từ nơi chạy |
| API draft | Route, host, port và chính sách API |
| Các hop proxy/edge | Có thay đổi auth header hoặc redirect không? |
| Đường gửi telemetry | Worker có thể nhận cấu hình và gửi kết quả không? |

Không dùng `localhost` trên máy học viên rồi mong worker ở nơi khác thấy cùng endpoint. Xác định đúng namespace mạng, resolver và CA trust của nơi chạy test.

Nếu hai location dùng cùng một credential có giới hạn request, chúng có thể tác động lẫn nhau. Nếu mọi location ghi cùng một draft fixture, chúng có thể xóa tài nguyên của nhau. Cần tách dữ liệu theo lượt thử và hiểu hạn mức trên danh tính dùng chung.

## 17. Đọc kết quả theo lỗi đầu tiên và trạng thái để lại

Khi một chuỗi fail, tìm bước đầu tiên không đáp ứng contract, rồi xem các bước sau đã chạy, bị skip hay chạy để cleanup. Không quy mọi failure vào step cuối cùng đang có màu lỗi.

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng phù hợp |
| --- | --- | --- |
| Bước token lỗi | Credential, token URL, scope hoặc auth service | Response đã giảm dữ liệu nhạy cảm và loại lỗi |
| Extraction token không có giá trị | Body/error khác contract hoặc parser sai | Status, shape JSON và cấu hình extraction |
| Tạo trả 401/403 | Token không dùng được hoặc quyền tạo thiếu | Token type/audience/scope theo hệ thống và log auth |
| Tạo timeout | Chưa tạo, đã tạo nhưng response mất, hoặc backend chậm | Trace/request correlation và dữ liệu lab theo run key |
| Đọc trả đối tượng khác | ID lấy sai hoặc dữ liệu giữa run bị trộn | DRAFT_ID, RUN_KEY và expected/actual |
| Đọc chưa thấy tài nguyên | Nhất quán chậm, routing sai hoặc tạo chưa đạt | Lịch sử attempt và backend tương ứng |
| Cleanup fail | Token, quyền xóa, ID hoặc backend | Kết quả DELETE và tồn dư theo nhãn test |
| Test pass quá sớm | Exit-on-success hoặc lỗi bị coi là không quan trọng | Execution settings và danh sách step thực thi |

Một request có thể fail trước assertion do DNS, TCP, TLS hoặc timeout. Xem [API Testing Errors](https://docs.datadoghq.com/synthetics/api_tests/errors/). Sửa JSONPath không giúp request chưa tới được server.

Ghi cả trạng thái tài nguyên để lại sau lỗi. “Test failed ở bước tạo” chưa đủ để quyết định có cần thu hồi: backend có thể đã nhận và thực hiện thao tác dù runner không có response.

Giữ ID kỹ thuật và run key theo phạm vi được phép trong bằng chứng điều tra; không chép access token, client secret hoặc toàn bộ auth response vào issue để đồng nghiệp xem lỗi.

## 18. Một chuỗi nghiệp vụ có thể liên quan nhiều trace

Datadog có tích hợp Synthetic với APM khi endpoint HTTP được instrument và tiếp nhận distributed tracing; xem [Synthetics APM](https://docs.datadoghq.com/tracing/other_telemetry/synthetics/).

Mỗi HTTP request của chuỗi có thể tương ứng một lần xử lý backend riêng. Không yêu cầu lấy token, tạo, đọc và xóa phải cùng một Trace ID. Quan hệ nghiệp vụ của toàn chuỗi được hiểu qua run, step, ID tài nguyên và run key, còn trace giải thích từng request được nối.

Nếu bước đọc chậm, mở trace của chính bước đọc, xác nhận endpoint và thời gian rồi xem các span downstream. Sau đó đối chiếu log trong context sẵn có và metrics tài nguyên ở cùng khoảng thời gian.

Nếu tạo timeout nhưng server đã ghi dữ liệu, bằng chứng backend có thể giúp xác định thao tác đã hoàn thành. Không tự gửi lại yêu cầu ghi chỉ vì chưa có trace trong giao diện; thiếu liên kết cũng có thể do instrumentation hoặc dữ liệu thu nhận/lưu trữ.

Khi auth fail từ một thành phần bên ngoài phạm vi APM của nhóm, dùng response và bằng chứng được phép từ nhà cung cấp. Không bịa trace của auth service hoặc coi trace resource API chưa tồn tại là nguyên nhân chính.

Tín hiệu tổng hợp phát hiện hợp đồng không đạt; APM, logs và metrics bổ sung cơ chế giải thích. Một biểu đồ tài nguyên tăng cùng lúc vẫn cần bằng chứng để gắn với request và tác động đang điều tra.

## 19. Cảnh báo phải nói rõ phần hành trình bị ảnh hưởng

Tách kết quả một attempt, kết quả test run và trạng thái monitor. Fast retries, location rule và minimum duration cùng ảnh hưởng khi monitor đổi trạng thái; xem [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Thông điệp thiết kế nên có bối cảnh tối thiểu:

```text
Hành trình lab: lấy token -> tạo -> đọc -> thu hồi draft
Môi trường và service liên quan:
Step đầu tiên không đạt và loại lỗi:
Location cùng cửa sổ thời gian:
ID run hoặc liên kết tới kết quả theo quyền truy cập:
Tài nguyên thử có thể còn tồn dư không:
Owner auth / API / cleanup tương ứng:
Hướng kiểm tra đầu tiên:
```

Đây là mẫu nội dung bàn giao, không phải một thông báo đã gửi. Không đưa token hoặc credential vào template thông báo, kể cả để giải thích một lỗi xác thực.

Nếu mục tiêu phát hiện một vùng bị gián đoạn, quy tắc đòi mọi location cùng fail có thể che tác động cục bộ. Nếu auth provider chung đang lỗi, nhiều location fail không đồng nghĩa mọi resource API đều hỏng độc lập.

Khi chèn vào CI/CD, xác định rõ mục tiêu gate và dữ liệu lab của pipeline. Một lần fail không tự cấp quyền rollback hay sửa deployment; các hành động đó cần workflow và quyền được thiết kế riêng.

## 20. Độ phủ và chi phí tăng theo request thật được thực hiện

Một test bốn bước chạy ở hai location không chỉ tương đương một lần gọi API. Trong điều kiện mọi bước đều chạy, không retry:

```text
Request nghiệp vụ và auth cơ sở/ngày
  = lượt chạy theo lịch × số location × số request trong chuỗi

Ví dụ tự dựng:
  288 lượt/ngày × 2 location × 4 request = 2.304 request/ngày
```

Ví dụ giả định lịch 5 phút/lần cả ngày. Đây là ước lượng lưu lượng tới các endpoint, không phải công thức tính hóa đơn Datadog. Lỗi dừng sớm, retries, runs bằng tay, pipeline và request auth ẩn trong cơ chế cấu hình có thể làm thực tế khác.

Theo dõi riêng lượng cấp token, thao tác ghi, cleanup thất bại và tài nguyên tồn dư. Tăng số location hoặc rút ngắn lịch có thể khiến auth quota hay giới hạn ghi của lab thành nút thắt do chính test gây ra.

Nếu tách auth thành thành phần dùng lại, giữ đầu vào/đầu ra rõ và kiểm chứng lại extraction cùng vòng đời token. Tái sử dụng cấu hình không có nghĩa được chia sẻ một token global đang thay đổi giữa các run đồng thời.

Đặt owner cho credential rotation, schema test và thu hồi dữ liệu. Một chuỗi vẫn gọi endpoint cũ bằng secret sắp hết hạn có thể tạo nhiều báo động vận hành trong khi ứng dụng người dùng thực đã chuyển sang luồng mới.

## 21. Thực hành trên lab với một lần đạt và một lỗi có kiểm soát

Bài thực hành là hướng dẫn để học viên thực hiện, chưa phải kết quả đã chạy. Cần endpoint lab có contract rõ, credential riêng, dữ liệu giả, quyền dùng location và khả năng thu hồi được xác nhận.

1. **Ghi sơ đồ bốn bước.** Xác định đầu vào, assertions, output, tác dụng ghi và điều kiện dừng của từng bước. Nếu chưa có API draft thử, dùng fixture chỉ đọc trước.
2. **Tạo cấu hình biến.** Tách URL tin cậy, secret, token output và ID output. Bật che giá trị nhạy cảm, không dùng token có sẵn làm fallback.
3. **Cấu hình bước token.** Dùng phương thức auth đúng với máy chủ lab, kiểm tra response rồi extract token. Xác nhận không có token thật trong thông báo hoặc tên bước.
4. **Cấu hình bước tạo và đọc.** Truyền dữ liệu từ run hiện tại; assertions phải kiểm tra cả ID lẫn run key. Chỉ thêm Idempotency-Key khi backend triển khai hợp đồng đó.
5. **Cấu hình cleanup.** DELETE đúng ID đã tạo; cho phép đi tiếp sau lỗi kiểm chứng khi phù hợp nhưng giữ test failed. Chuẩn bị thu hồi dự phòng cho trường hợp runner bị ngắt.
6. **Chạy ít lượt có chủ đích.** Kiểm tra mọi step và dữ liệu liên kết qua một run đầy đủ. Quan sát khi chạy hai lượt hoặc hai location nếu lab cho phép, để phát hiện va chạm fixture.
7. **Tạo lỗi bằng kỳ vọng trong bản test lab tách biệt.** Ví dụ cố ý đặt expected state khác contract ở bước đọc. Xác nhận lỗi đó vẫn làm test failed dù cleanup đạt; không làm hỏng auth server để tạo bài học.
8. **Kết thúc phép thử.** Pause cấu hình không giữ lại, thu hồi dữ liệu tồn dư và xử lý credential theo thỏa thuận. Lưu bằng chứng đã giảm dữ liệu nhạy cảm.

Nếu muốn kiểm tra retry ghi, dùng khả năng mô phỏng do lab chuẩn bị và quan sát rõ số tài nguyên được tạo. Không gây timeout hoặc phát tải lên dịch vụ dùng chung để đoán hành vi idempotency.

Tiêu chí đạt là chứng minh request sau sử dụng đúng kết quả của request trước, lỗi quan trọng không bị che và dữ liệu thử được quản lý cả khi chuỗi bị gián đoạn. Không ghi “đã kiểm chứng” cho nhánh chưa được thực thi.

## 22. Mẫu bàn giao chuỗi có xác thực

```text
Phạm vi:
  Tên test, env, service và owner:
  Mục tiêu nghiệp vụ ở mức API:
  Locations và đường tới auth/API:

Xác thực:
  Loại danh tính và cơ chế auth:
  URL tin cậy, scope/audience theo hợp đồng:
  Nơi quản lý secret, rotation và TTL cần thiết:
  Token output được che giá trị và dùng ở đâu:

Dữ liệu giữa các bước:
  RUN_KEY và vòng đời qua retries:
  ID được extract, parser và assertions liên quan:
  Quy tắc tạo/đọc/thu hồi tài nguyên thử:

Luồng thực thi:
  Bước dừng khi fail, bước tiếp tục và trạng thái cuối:
  Retry bước, retry test và khả năng lặp thao tác ghi:
  Cleanup cùng thu hồi dự phòng:

Bằng chứng:
  Run/location/thời gian và step đầu tiên không đạt:
  Expected/actual đã giảm dữ liệu nhạy cảm:
  Trace/log/metrics tương ứng nếu có:
  Nhánh đã chạy và nhánh mới thiết kế:

Vận hành:
  Ngân sách thời gian, lịch và quy mô request:
  Alert rule, owner xử lý và điều kiện pause/thu hồi:
```

Giữ quan hệ giữa các bước là trọng tâm của test: token phải thuộc luồng hiện tại, ID phải đến từ kết quả vừa tạo và assertions phải chứng minh đúng hợp đồng. Khi auth, schema hoặc đường đi thay đổi, cập nhật chuỗi theo thay đổi thực của ứng dụng và kiểm tra lại vòng đời dữ liệu. Nhờ đó, kết quả Synthetic có thể dẫn tới điều tra bằng dữ liệu thay vì chỉ báo một URL đang trả thành công.
