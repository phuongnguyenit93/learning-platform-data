# Che giá trị trong log và giới hạn đối với dữ liệu biến đổi hoặc bị chia nhỏ

Trong module `DEVSECOPS_PIPELINE_SECURITY`, log CI/CD giúp nhóm hiểu workflow đã chạy gì, vì sao một security gate thất bại và artifact nào được phát hành. Tuy nhiên, log cũng là một kênh có thể làm lộ token, mật khẩu, khóa API, credential tạm thời và dữ liệu nhạy cảm khác. Cơ chế che giá trị (log masking) giảm nguy cơ một chuỗi bí mật xuất hiện nguyên dạng trong log, nhưng nó không phải là ranh giới bảo mật đủ mạnh để bảo vệ mọi cách biểu diễn của dữ liệu.

Một secret có thể bị biến đổi trước khi ghi log: Base64, URL encoding, hex, JSON escaping, nối thêm tiền tố hoặc cắt thành nhiều đoạn. Cơ chế che thường nhận diện giá trị đã đăng ký theo cách cụ thể; nó có thể không nhận ra dạng đã biến đổi hoặc các mảnh rời. Vì vậy, pipeline cần hạn chế dữ liệu được ghi ngay từ đầu, đăng ký các dạng dẫn xuất cần thiết trước khi chúng có thể xuất hiện, và kiểm thử hành vi che theo đúng nền tảng CI/CD đang dùng.

## 1. Log masking bảo vệ điều gì?

Log masking là cơ chế thay thế một giá trị được nhận diện trong đầu ra log bằng chuỗi che, ví dụ `***`. Một số nền tảng tự động đăng ký giá trị của secret được khai báo trong workflow; một số nền tảng cho phép đăng ký thêm giá trị động bằng lệnh hoặc API riêng.

Mục đích là giảm khả năng người đọc log nhìn thấy trực tiếp credential hoặc giá trị nhạy cảm. Điều này hữu ích khi một công cụ in biến môi trường, thông báo lỗi chứa giá trị đầu vào hoặc bước xử lý vô tình ghi một chuỗi đã được đăng ký.

Masking có giới hạn:

- Nó chỉ có thể che những giá trị mà nền tảng biết hoặc nhận diện được theo cơ chế của nền tảng.
- Giá trị đã encode, serialize, chuẩn hóa, cắt ngắn hoặc nối thêm có thể không còn khớp với chuỗi đã đăng ký.
- Dữ liệu bị chia thành nhiều phần hoặc xuất hiện qua nhiều dòng/log event có thể không khớp một secret đầy đủ.
- Masking không ngăn mã độc đọc secret, gửi secret qua mạng, ghi secret vào artifact hoặc lưu vào cache.
- Người có quyền truy cập vào process, runner, debug trace hoặc nguồn log khác vẫn có thể lấy được dữ liệu trước khi cơ chế che xử lý.
- Một giá trị bị che trong giao diện log vẫn có thể tồn tại trong dữ liệu thô, hệ thống lưu trữ, bản xuất hoặc bản sao nếu nền tảng không bảo đảm che ở tất cả lớp.

Do đó, hãy xem masking là một biện pháp giảm lộ lọt trong log, kết hợp với quyền truy cập tối thiểu, secret manager, credential ngắn hạn, kiểm soát runner và chính sách lưu log.

## 2. Những dạng dữ liệu có thể thoát khỏi khớp chính xác

Một giá trị bí mật có thể được biểu diễn theo nhiều cách trong quá trình xử lý. Nếu chỉ đăng ký dạng gốc, nền tảng có thể không nhận ra các dạng khác.

| Dạng dữ liệu | Ví dụ về thay đổi biểu diễn | Vì sao masking có thể bỏ sót |
|---|---|---|
| Base64 | Byte/chuỗi được mã hóa thành Base64 | Chuỗi đầu ra khác hoàn toàn giá trị gốc |
| URL encoding | Ký tự đặc biệt thành `%xx` hoặc dạng mã hóa tương ứng | Các ký tự được thay thế bằng biểu diễn khác |
| Hex | Mỗi byte được biểu diễn bằng chữ số hex | Không còn chuỗi ký tự gốc |
| JSON escaping | Dấu nháy, dấu gạch chéo hoặc ký tự điều khiển được escape | Serializer có thể thay đổi chuỗi và dấu phân cách |
| Unicode normalization | Ký tự được chuẩn hóa hoặc biểu diễn bằng tổ hợp code point | Hai dạng nhìn giống nhau có thể khác chuỗi byte |
| Prefix/suffix | Thêm `Bearer `, tên biến, nhãn hoặc metadata | Secret nằm trong chuỗi dài hơn; cách khớp phụ thuộc nền tảng |
| Truncation | Chỉ in một phần đầu/cuối hoặc một số ký tự | Giá trị đầy đủ đã bị chia thành các đoạn không khớp |
| Chunking | Chia token/secret thành nhiều phần rồi log riêng | Không phần nào chứa toàn bộ giá trị đã đăng ký |
| Multiline | Giá trị có newline hoặc bị chia theo dòng | Cơ chế xử lý newline khác nhau giữa các nền tảng |
| Serialization | Chuyển thành JSON, YAML, XML hoặc dạng escape khác | Biểu diễn đầu ra không còn khớp chuỗi ban đầu |

Không phải mọi phép biến đổi đều có thể đảo ngược, nhưng dữ liệu dẫn xuất vẫn có thể nhạy cảm. Một token đã encode vẫn có thể dùng được sau khi giải mã. Một đoạn token bị lộ có thể hỗ trợ nhận diện credential hoặc làm giảm không gian tìm kiếm. Một hash của secret entropy thấp có thể bị dò đoán ngoại tuyến. Vì vậy, không nên mặc định dữ liệu đã biến đổi là vô hại.

## 3. Đăng ký dạng dẫn xuất trước khi chúng có thể xuất hiện

Nếu một công việc thực sự cần tạo dạng dẫn xuất của secret, hãy đăng ký dạng đó với cơ chế masking của nền tảng trước khi bất kỳ bước nào có thể ghi nó vào log. Thực hiện việc này ngay sau khi tạo dạng dẫn xuất và trước khi truyền nó đến công cụ khác.

Quy trình an toàn nên là:

1. Lấy secret từ secret manager hoặc cơ chế secret của nền tảng trong job cần dùng.
2. Tắt shell tracing/debug có thể in biến hoặc đối số trước khi xử lý secret.
3. Tạo dạng dẫn xuất trong bộ nhớ hoặc vùng tạm có quyền hạn chế.
4. Đăng ký từng dạng dẫn xuất cần thiết với cơ chế masking của nền tảng.
5. Chỉ sau khi đăng ký mới gọi công cụ có thể tạo log chứa dạng đó.
6. Xóa biến hoặc file tạm khi hoàn tất; không đưa dữ liệu dẫn xuất vào artifact/cache.

Không cần đăng ký một danh sách biến đổi vô hạn. Nếu một quy trình liên tục tạo nhiều dạng biểu diễn của cùng secret, hãy xem lại thiết kế để tránh tạo hoặc ghi các dạng đó. Tốt hơn là truyền secret qua một kênh bảo mật đến công cụ cần dùng và để công cụ không ghi lại nó.

### Ví dụ minh họa với GitHub Actions

GitHub Actions hỗ trợ lệnh workflow `add-mask` để đăng ký một giá trị bổ sung cần che. Ví dụ dưới đây minh họa đăng ký dạng Base64 trước khi gọi bước có thể tạo log. Tên secret là ví dụ; không thay bằng giá trị thật trong mã nguồn.

```yaml
jobs:
  publish:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Prepare derived credential safely
        env:
          API_TOKEN: ${{ secrets.API_TOKEN }}
        shell: bash
        run: |
          set +x
          encoded_token="$(printf '%s' "$API_TOKEN" | base64 | tr -d '\n')"
          printf '::add-mask::%s\n' "$encoded_token"
          printf '%s' "$encoded_token" | ./ci/publish-using-derived-token.sh
          unset encoded_token API_TOKEN
```

Điểm cần chú ý:

- `set +x` tắt trace của shell trước khi xử lý credential; không bật lại trong đoạn có secret.
- Secret được truyền qua `env`, tránh nội suy trực tiếp vào nội dung shell.
- Giá trị Base64 được đăng ký bằng `add-mask` trước khi truyền cho script tiếp theo.
- Ví dụ truyền dữ liệu qua standard input thay vì command-line argument; script nhận token từ standard input và không được ghi lại giá trị đó.
- Script được gọi vẫn phải tránh in đối số, biến môi trường hoặc request header chứa token.
- Không ghi giá trị secret hoặc dạng dẫn xuất vào artifact, cache hay file log.

Đây là ví dụ minh họa cho GitHub Actions; cú pháp và thời điểm xử lý workflow command phụ thuộc nền tảng. Với nền tảng khác, dùng API masking tương ứng và kiểm tra tài liệu chính thức. Nếu bật shell tracing ở lớp gọi bên ngoài hoặc runner có cơ chế debug ghi đối số, việc tắt trace trong script con có thể không đủ; hãy tắt tracing ở đúng lớp trước khi secret được đưa vào lệnh.

## 4. Giới hạn với dữ liệu bị chia nhỏ hoặc ghép lại

Masking thường được thiết kế để nhận diện một giá trị cụ thể. Khi secret bị chia nhỏ, từng phần có thể không còn khớp với giá trị đã đăng ký. Ví dụ, một token được cắt thành ba đoạn và mỗi đoạn được in ở một log event riêng có thể không bị che nếu nền tảng chỉ biết token đầy đủ.

Các trường hợp thường gặp:

- Một chương trình in prefix để nhận diện token, sau đó in suffix trong một thông báo khác.
- Token bị chia thành các biến hoặc đối số riêng trước khi ghép lại.
- Giá trị multiline bị ghi thành nhiều dòng log.
- Một thư viện ghi từng byte hoặc từng chunk khi truyền dữ liệu.
- Exception hoặc debug log in một phần header, cookie hoặc chuỗi kết nối.
- Dữ liệu được chia qua nhiều job output hoặc nhiều artifact rồi ghép lại ở bước sau.

Không nên giải quyết vấn đề bằng cách chỉ đăng ký từng mảnh rồi tiếp tục cho phép log chúng. Mảnh dữ liệu vẫn có thể nhạy cảm, và người đọc có thể ghép các phần lại. Cách tốt hơn là không ghi bất kỳ phần nào của secret. Nếu công cụ có tùy chọn redaction, tắt logging của trường nhạy cảm hoặc dùng chế độ log an toàn. Nếu cần chẩn đoán, ghi trạng thái, độ dài đã làm tròn, mã lỗi hoặc correlation ID thay vì nội dung.

Ví dụ log phù hợp:

```text
credential_exchange=success
credential_type=registry_token
credential_scope=payments-api/releases
credential_expires_in=short
request_id=build-4821
```

Ví dụ log không phù hợp:

```text
authorization_header=Bearer <token-prefix>...<token-suffix>
token_part_1=<first-chunk>
token_part_2=<second-chunk>
```

Ngay cả prefix/suffix đã được che một phần vẫn có thể tiết lộ định dạng, nguồn phát hành hoặc giúp đối chiếu credential giữa nhiều log. Hãy tránh ghi nội dung token dưới mọi dạng nếu không có nhu cầu điều tra được phê duyệt và kênh xử lý phù hợp.

## 5. Multiline secret và dữ liệu có cấu trúc

Secret nhiều dòng thường xuất hiện dưới dạng private key, chứng thư, cấu hình kết nối hoặc file credential. Cách nền tảng masking xử lý newline, carriage return, Unicode và chuỗi rỗng có thể khác nhau. Một số hệ thống tách giá trị theo dòng; một số giới hạn kích thước hoặc cách đăng ký. Không giả định rằng đăng ký toàn bộ chuỗi multiline sẽ che mọi dạng được serializer tạo ra.

Ưu tiên lưu secret nhiều dòng trong secret manager hoặc file mount có quyền hạn chế, tránh in nội dung ra log. Nếu nền tảng yêu cầu chuyển đổi sang một chuỗi một dòng để truyền, đăng ký cả dạng được sử dụng theo hướng dẫn của nền tảng và không log giá trị đó. Khi chuyển đổi, cân nhắc các biến thể line ending (`LF`/`CRLF`), padding và encoding; không tự tạo nhiều bản sao không cần thiết.

Với dữ liệu có cấu trúc như JSON hoặc YAML, không nên coi toàn bộ object là một secret duy nhất rồi trông chờ masking nhận diện mọi trường. Một serializer có thể đổi thứ tự field, khoảng trắng, dấu escape hoặc định dạng số. Hãy phân loại từng field nhạy cảm và tránh ghi chúng. Log metadata không nhạy cảm theo allowlist thay vì ghi toàn bộ object rồi cố redaction.

Ví dụ, thay vì log toàn bộ cấu hình kết nối:

```json
{
  "host": "db.internal",
  "username": "service-account",
  "password": "REDACTED_VALUE",
  "database": "payments"
}
```

hãy ghi các trường không bí mật cần cho vận hành:

```json
{
  "connection_target": "db.internal",
  "database": "payments",
  "connection_result": "failed",
  "error_code": "AUTH_REJECTED",
  "request_id": "deploy-4821"
}
```

Không đưa password hoặc token thật vào log rồi trông cậy vào placeholder. Ví dụ đầu chỉ minh họa cấu trúc redacted; trong pipeline thực tế nên loại bỏ trường bí mật khỏi bản ghi trước khi serialize.

## 6. Tắt các nguồn log có thể tự động tiết lộ secret

Một secret có thể bị lộ trước khi cơ chế masking có cơ hội xử lý. Hãy rà soát những nguồn log gián tiếp sau:

- Shell tracing như `set -x`, debug mode hoặc verbose command line.
- Dump toàn bộ environment (`env`, `printenv`) hoặc cấu hình process.
- HTTP client debug log chứa Authorization header, cookie, query string hoặc request body.
- Exception chứa URL kết nối, connection string, header hoặc đối số.
- Package manager, cloud CLI, container tool hoặc deploy tool chạy ở chế độ verbose.
- Test report, snapshot, crash dump, core dump và file tạm được tải lên như artifact.
- Action/plugin bên ngoài tự ghi input, output hoặc environment vào log.
- Log do ứng dụng tạo trong quá trình test/build, không chỉ log do CI runner tạo.

Các biện pháp giảm rủi ro:

1. Tắt debug/trace trong bước xử lý secret và các tiến trình con liên quan.
2. Dùng tùy chọn tắt log request/response body hoặc redaction header của HTTP client.
3. Cấu hình công cụ chỉ hiển thị mã lỗi và request ID, không hiển thị credential.
4. Tránh truyền secret qua command-line argument vì có thể xuất hiện trong process list hoặc diagnostic dump.
5. Không dump toàn bộ biến môi trường hoặc cấu hình runtime.
6. Rà soát output của action/plugin và dependency bên thứ ba trước khi đưa vào pipeline phát hành.
7. Kiểm soát artifact/report được upload; quét và loại bỏ file có thể chứa secret.

Masking là lớp bảo vệ cuối cùng cho một số đường log, không phải lý do để bật debug toàn phần trong job có credential.

## 7. Thiết kế log an toàn: allowlist thay vì ghi tất cả rồi che

Log hữu ích thường cần biết bước nào đã chạy, kết quả ra sao và làm thế nào để truy vết. Nó hiếm khi cần giá trị credential. Thiết kế log theo allowlist giúp giảm phụ thuộc vào việc nhận diện secret.

Nên ghi:

- Tên job/step và trạng thái thành công/thất bại.
- Mã lỗi ổn định, loại thao tác và thời lượng đã làm tròn.
- Repository, commit SHA, run ID và artifact digest khi không nhạy cảm.
- Tên tham chiếu secret hoặc loại credential, không ghi giá trị.
- Phạm vi role hoặc resource ở mức metadata phù hợp.
- Correlation ID/request ID để đối chiếu với hệ thống đích.
- Người hoặc workload identity đã thực hiện thao tác theo dữ liệu audit.

Tránh ghi:

- Token, password, private key, cookie, session ID hoặc authorization header.
- URL chứa userinfo, query parameter nhạy cảm hoặc signed URL còn hiệu lực.
- Toàn bộ environment, request body, response body hoặc object cấu hình.
- Prefix/suffix, mảnh token, giá trị đã encode hoặc hash của secret entropy thấp.
- Nội dung file credential, secret multiline hoặc dữ liệu từ secret manager.

Nếu cần kiểm tra hai lần chạy có sử dụng cùng một credential hay không, không tự tạo hash không khóa của secret rồi ghi vào log. Với giá trị entropy thấp, hash có thể bị dò đoán; với token, việc tạo fingerprint có thể tạo dữ liệu định danh nhạy cảm. Dùng ID credential do secret manager hoặc hệ thống cấp phát cung cấp, hoặc correlation ID riêng không được suy ra từ secret.

## 8. Kiểm thử hiệu quả masking mà không dùng secret thật

Không nên xác minh masking bằng cách cố tình in secret production. Hãy dùng giá trị thử nghiệm không có quyền truy cập, có định dạng đại diện và được đánh dấu rõ là dữ liệu kiểm thử.

Một bài kiểm thử nên bao gồm:

1. Giá trị thử nghiệm nguyên dạng.
2. Dạng Base64, URL-encoded, hex hoặc JSON-escaped nếu pipeline thực sự tạo ra các dạng đó.
3. Giá trị có prefix/suffix hoặc được serialize bởi logger.
4. Dữ liệu multiline với line ending được nền tảng hỗ trợ.
5. Giá trị bị chia thành nhiều phần và ghi qua nhiều log event.
6. Trường hợp debug/trace, exception và tool verbose có thể ghi dữ liệu.
7. Bản export/download log và artifact để xác minh dữ liệu không xuất hiện ở nơi lưu trữ phụ.

Kiểm tra cả hai điều: giá trị nhạy cảm không xuất hiện trong log, và pipeline vẫn cung cấp đủ metadata để chẩn đoán. Nếu một dạng dẫn xuất không được che, sửa thiết kế để loại bỏ log hoặc đăng ký dạng đó trước khi phát sinh; không dựa vào việc người đọc sẽ không nhìn thấy log.

Không đưa giá trị thử nghiệm vào repository lâu dài nếu nó có thể bị hiểu nhầm là credential thật. Không sử dụng token thật hoặc credential có quyền trong bài kiểm thử masking.

## 9. Xử lý khi phát hiện secret trong log

Nếu secret xuất hiện trong log, hãy coi đó là sự cố lộ credential ngay cả khi log chỉ hiển thị cho một nhóm nội bộ. Các bản log có thể đã được lưu, tải xuống, gửi đến hệ thống quan sát hoặc đính kèm trong ticket.

Quy trình xử lý:

1. Xác định loại credential, chủ sở hữu, tài nguyên và quyền mà nó đại diện.
2. Thu hồi hoặc vô hiệu hóa credential; với credential tĩnh, xoay vòng và cập nhật nơi sử dụng.
3. Xác định các workflow run, log stream, artifact, cache, test report và bản export có chứa dữ liệu.
4. Hạn chế quyền truy cập và xóa/đánh dấu các bản sao theo chính sách lưu trữ, điều tra và pháp lý của tổ chức.
5. Rà soát audit log của dịch vụ đích để xác định credential có bị sử dụng hay không.
6. Sửa nguồn log, tắt trace/debug hoặc bổ sung redaction ở đúng lớp.
7. Kiểm thử lại bằng giá trị giả và xác nhận cả log chính lẫn bản export.
8. Ghi nhận phạm vi ảnh hưởng, thời điểm thu hồi, người xử lý và hành động khắc phục.

Không chỉ xóa dòng log hiển thị trong giao diện rồi coi sự cố đã kết thúc. Cần xác định bản sao và nơi lưu trữ phụ, đồng thời xác minh credential cũ không còn sử dụng được. Nếu nền tảng không cho xóa log bất biến, hãy giới hạn quyền truy cập và làm theo quy trình incident response của tổ chức.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đăng ký secret gốc | Dạng encode/serialize có thể xuất hiện nguyên dạng | Đăng ký dạng dẫn xuất cần thiết trước khi dùng hoặc không log dạng đó |
| Nghĩ rằng masking xử lý mọi mảnh | Prefix, suffix hoặc chunk có thể không khớp secret đầy đủ | Không log một phần của credential |
| Bật `set -x` trong bước có secret | Shell trace có thể in lệnh và giá trị đã mở rộng | Tắt tracing trước khi lấy/xử lý secret |
| Dump toàn bộ environment | Secret và metadata nhạy cảm bị in cùng lúc | Dùng allowlist các biến không nhạy cảm |
| Log HTTP request/response đầy đủ | Header, cookie hoặc body có thể chứa credential | Tắt body/header logging hoặc redaction ở HTTP client |
| Dựa vào masking cho multiline secret | Cách xử lý newline khác nhau giữa nền tảng | Không log nội dung; kiểm thử theo nền tảng và chuẩn hóa kênh truyền |
| Log JSON object chứa password rồi che sau | Serializer có thể đổi định dạng khiến khớp thất bại | Loại trường bí mật trước khi serialize |
| Đưa secret vào command-line argument | Có thể lộ qua process list và diagnostic | Dùng secret store, file mount hoặc input an toàn của công cụ |
| Chỉ kiểm tra log trên giao diện | Bản export, artifact hoặc log phụ có thể còn dữ liệu | Kiểm thử cả bản lưu trữ và các bản sao |
| Không thu hồi sau khi lộ | Credential có thể tiếp tục được sử dụng | Revoke/rotate và rà soát audit của dịch vụ đích |

## 11. Checklist che giá trị và giới hạn dữ liệu trong log

- [ ] Log được thiết kế theo allowlist và không ghi credential theo mặc định.
- [ ] Secret được lấy trong đúng job/môi trường cần dùng và có phạm vi tối thiểu.
- [ ] Shell tracing, debug mode và verbose logging được tắt trước khi xử lý secret.
- [ ] HTTP client không ghi Authorization header, cookie, signed URL hoặc request/response body nhạy cảm.
- [ ] Dạng dẫn xuất cần dùng được đăng ký masking trước khi có thể xuất hiện trong log.
- [ ] Không log prefix/suffix, mảnh token hoặc dữ liệu secret bị chia nhỏ.
- [ ] Multiline và dữ liệu có cấu trúc được xử lý theo cơ chế đã kiểm thử của nền tảng.
- [ ] Secret không đi vào command-line argument, artifact, cache, output hoặc crash dump.
- [ ] Action/plugin và công cụ bên thứ ba không tự ghi input/secret vào log.
- [ ] Kiểm thử masking bằng giá trị giả ở dạng nguyên bản, biến đổi và chia nhỏ.
- [ ] Bản export, artifact, test report và log lưu trữ được kiểm tra cùng log trực tiếp.
- [ ] Quy trình revoke/rotate và xử lý bản sao log được xác định khi phát hiện lộ lọt.
- [ ] Audit log ghi metadata đủ truy vết nhưng không ghi giá trị bí mật hoặc fingerprint dễ dò đoán.

Masking giúp giảm khả năng secret xuất hiện nguyên dạng trong log, nhưng không bảo đảm che mọi cách biểu diễn hoặc mọi bản sao của dữ liệu. Pipeline an toàn cần tránh ghi secret ngay từ đầu, kiểm soát các dạng dẫn xuất và dữ liệu chia nhỏ, giới hạn quyền truy cập log, đồng thời kiểm thử cơ chế che theo nền tảng thực tế. Khi log chỉ chứa metadata cần thiết, nhóm vẫn có thể điều tra pipeline mà không biến log thành một kho credential thứ hai.
