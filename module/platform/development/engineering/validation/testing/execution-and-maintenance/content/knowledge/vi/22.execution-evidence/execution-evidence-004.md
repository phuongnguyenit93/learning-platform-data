# Ảnh, video, network trace và tệp đầu ra phục vụ tái hiện

Một kết quả test thất bại chỉ có thể được điều tra hiệu quả khi người khác hiểu được **điều gì đã xảy ra, xảy ra ở đâu, với đầu vào nào và có thể tái hiện bằng cách nào**. Ảnh chụp màn hình, video, network trace và tệp đầu ra bổ sung bằng chứng cho log và báo cáo test. Chúng giúp nhóm nhìn thấy trạng thái giao diện, chuỗi tương tác, trao đổi giữa client và server, cũng như dữ liệu mà runner tạo ra trong lần chạy.

Trong vận hành kiểm thử, các tệp này cần được thu thập có chủ đích, gắn với đúng test run và lưu theo quy tắc bảo mật. Một ảnh không có ngữ cảnh có thể gây hiểu nhầm; một HAR chứa cookie có thể làm lộ phiên đăng nhập; một video thiếu timestamp hoặc test ID khó liên kết với lỗi trong report. Bằng chứng tốt phải đủ để giải thích và tái hiện sự cố, đồng thời có thể truy vết nguồn gốc và kiểm soát được dữ liệu nhạy cảm.

## 1. Chọn loại bằng chứng phù hợp với câu hỏi

Mỗi loại bằng chứng cho thấy một khía cạnh khác nhau. Không cần thu thập tất cả trong mọi test; hãy chọn dữ liệu giúp trả lời câu hỏi điều tra.

| Loại bằng chứng | Thể hiện tốt | Giới hạn cần hiểu |
| --- | --- | --- |
| Ảnh chụp màn hình | Trạng thái giao diện tại một thời điểm, thông báo lỗi, bố cục hoặc dữ liệu đang hiển thị | Không cho biết đầy đủ các bước trước đó hoặc request đã tạo ra trạng thái |
| Video | Trình tự thao tác, chuyển trạng thái, thời gian chờ, lỗi thoáng qua hoặc animation | Có thể khó tìm đúng thời điểm lỗi; thường chứa nhiều thông tin hơn mức cần thiết |
| Network trace/HAR | Request và response, status code, timing, redirect, header và một phần payload tùy công cụ | Có thể chứa token, cookie, dữ liệu cá nhân hoặc nội dung nghiệp vụ nhạy cảm |
| Log ứng dụng/runner | Sự kiện, exception, stack trace, test ID, correlation ID và thời điểm | Có thể thiếu trạng thái giao diện hoặc bị mất do buffering, cấu hình log |
| Tệp đầu ra | Report JUnit, coverage, file sinh ra, export, snapshot hoặc kết quả xử lý | Cần biết file được tạo bởi bước nào, đầu vào nào và có đầy đủ hay không |
| Trace/telemetry | Quan hệ giữa các service, span, thời gian và lỗi xuyên suốt request | Cần cấu hình instrumentation và đồng bộ định danh giữa các thành phần |

Ví dụ: khi test giao diện báo nút “Lưu” không phản hồi, screenshot cho biết nút và thông báo trên trang; video cho biết thao tác và thời điểm; network trace giúp xác định request có được gửi và server phản hồi ra sao; log backend và correlation ID giúp tìm sự kiện tương ứng. Kết hợp các nguồn này sẽ tạo ra bức tranh đầy đủ hơn một ảnh đơn lẻ.

## 2. Xác định ngữ cảnh cho mọi bằng chứng

Mỗi tệp cần liên kết được với lần chạy đã tạo ra nó. Tối thiểu, metadata của bằng chứng nên có:

- Test run ID, pipeline/job ID, shard ID và test case ID.
- Repository, commit SHA hoặc artifact digest được kiểm tra.
- Môi trường, runner image, hệ điều hành, browser/runtime và phiên bản công cụ liên quan.
- Thời điểm bắt đầu/kết thúc cùng múi giờ; nếu cần phân tích thứ tự sự kiện, ghi thêm timestamp đơn điệu (monotonic) hoặc elapsed time.
- Dataset/snapshot, cấu hình, locale, viewport và seed ngẫu nhiên nếu có ảnh hưởng.
- Loại bằng chứng, đường dẫn, định dạng, kích thước và trạng thái làm sạch dữ liệu.
- Correlation ID, request ID hoặc trace ID để nối bằng chứng giữa client, API và backend.

Đồng hồ trên runner, browser và service có thể lệch nhau. Vì vậy, khi so sánh timestamp từ nhiều nguồn, hãy lưu timezone/UTC offset và ưu tiên correlation ID hoặc trace ID để nối sự kiện. Với video, có thể ghi mốc thời gian tương đối từ lúc test bắt đầu; với network trace, giữ timing của request và ánh xạ về test step tương ứng.

Ví dụ sidecar metadata cho một ảnh chụp màn hình:

```json
{
  "evidence_id": "ev-8421-017",
  "type": "screenshot",
  "test_run_id": "run-8421",
  "test_case_id": "checkout.test_save_address",
  "commit": "a1b2c3d4e5f6",
  "environment": "staging",
  "captured_at": "2026-12-11T10:42:18+07:00",
  "elapsed_ms": 18432,
  "correlation_id": "req-7f31a2",
  "file": "screenshots/checkout-save-address.png",
  "sanitization": "reviewed"
}
```

Các ID và giá trị trong ví dụ là dữ liệu minh họa. Không đưa token, cookie hoặc thông tin xác thực vào sidecar. Nếu correlation ID có thể được dùng để truy cập hệ thống nội bộ, hãy coi nó là metadata nội bộ và áp dụng quyền truy cập phù hợp.

## 3. Chụp ảnh màn hình đúng thời điểm

Ảnh chụp màn hình hữu ích khi cần lưu trạng thái giao diện chính xác tại thời điểm assertion thất bại hoặc ngay sau một bước quan trọng. Để ảnh có giá trị điều tra:

1. Chụp sau khi giao diện đã đạt điều kiện đồng bộ cần thiết, chẳng hạn phần tử xuất hiện hoặc trạng thái loading kết thúc.
2. Khi test thất bại, chụp ngay trạng thái lỗi trước khi teardown điều hướng hoặc xóa nội dung.
3. Đặt tên tệp gắn với test ID và bước chạy, không dùng tên chung như `error.png` cho mọi test.
4. Lưu viewport, browser và thời điểm chụp trong metadata nếu chúng ảnh hưởng đến bố cục.
5. Kiểm tra ảnh có chứa dữ liệu cá nhân, thông tin tài khoản, địa chỉ, số điện thoại hoặc secret hiển thị hay không.

Một screenshot nên thể hiện đủ ngữ cảnh để người đọc nhận ra màn hình, nhưng không cần chụp toàn bộ desktop nếu vùng ứng dụng là đủ. Nếu lỗi phụ thuộc kích thước màn hình, lưu viewport và device scale factor. Nếu cần so sánh visual regression, giữ nguyên điều kiện render như browser version, font, locale, theme và dữ liệu đầu vào.

Với test tự động, nên có quy tắc chụp ảnh nhất quán: chụp khi assertion quan trọng thất bại, hoặc tại các checkpoint có giá trị. Chụp mọi bước có thể làm artifact tăng nhanh và khiến người điều tra khó tìm ảnh quan trọng. Nếu chỉ chụp khi lỗi, cần chắc chắn cơ chế bắt exception không bị teardown xóa trạng thái trước khi chụp.

## 4. Quay video để giữ lại trình tự

Video hữu ích khi lỗi có yếu tố thời gian: thao tác quá nhanh/chậm, trạng thái loading kéo dài, popup xuất hiện thoáng qua, focus bị chuyển sai hoặc lỗi chỉ xuất hiện sau một chuỗi thao tác. Video cho phép người điều tra xem lại trình tự thay vì suy luận từ trạng thái cuối.

Khi cấu hình quay video:

- Bắt đầu ghi trước thao tác cần quan sát và dừng sau khi lỗi hoặc checkpoint kết thúc.
- Gắn video với test case ID, shard và thời điểm tương ứng trong report.
- Chọn độ phân giải và tốc độ khung hình vừa đủ để thấy thao tác; tránh ghi toàn bộ desktop nếu không cần.
- Giữ một khoảng ngữ cảnh ngắn trước và sau lỗi để người xem hiểu điều kiện dẫn tới lỗi.
- Không ghi âm hoặc quay các cửa sổ khác nếu âm thanh/desktop không liên quan đến kiểm thử.
- Kiểm tra nội dung video trước khi chia sẻ, đặc biệt vùng hiển thị credential, email, thông tin cá nhân hoặc dữ liệu khách hàng.

Video có thể làm lộ nhiều dữ liệu hơn screenshot vì nó ghi lại nhiều màn hình và thời điểm. Cần áp dụng thời hạn lưu và quyền truy cập chặt chẽ. Khi chia sẻ cho nhóm rộng hơn, tạo bản đã che dữ liệu hoặc cắt đoạn liên quan; giữ bản gốc trong kho hạn chế quyền nếu chính sách yêu cầu bảo toàn bằng chứng.

Không chỉnh sửa bản gốc theo cách làm mất ngữ cảnh hoặc thay đổi nội dung. Nếu cần cắt, làm mờ hoặc chú thích, lưu bản dẫn xuất riêng và ghi rõ quan hệ với bản gốc, công cụ xử lý và người thực hiện.

## 5. Thu thập network trace và HAR

Network trace giúp phân tích request/response và timing. Đối với ứng dụng web, HAR (HTTP Archive) thường chứa URL, method, status code, header, timing và có thể cả request/response body. Một số công cụ có thể lưu nội dung nhạy cảm đầy đủ, do đó HAR phải được xử lý như dữ liệu có kiểm soát truy cập.

Khi thu thập, cần:

- Bắt đầu ghi trước thao tác gây lỗi và dừng sau khi response liên quan đã hoàn tất.
- Lưu request ID, correlation ID hoặc trace ID nếu ứng dụng cung cấp.
- Ghi rõ browser/proxy version và cấu hình capture để biết header/body nào được lưu.
- Giữ timing, status code, method và quan hệ redirect cần thiết cho điều tra.
- Chỉ lưu payload khi thực sự cần; ưu tiên dữ liệu test giả lập và tối thiểu hóa body.
- Kiểm tra và loại bỏ `Authorization`, `Cookie`, `Set-Cookie`, API key, session ID và dữ liệu nhạy cảm trước khi đưa vào artifact dùng chung.

Không giả định tính năng “sanitize” của công cụ đã loại bỏ mọi secret. Cần kiểm tra bản xuất thực tế, kể cả header lồng trong redirect, query parameter, body, URL có token và nội dung response. Một số HAR lưu dữ liệu trong trường `postData` hoặc `content.text`; việc chỉ xóa header là chưa đủ.

Ví dụ quy trình xử lý an toàn:

1. Lưu bản raw vào khu vực tạm có quyền truy cập giới hạn.
2. Tạo bản sanitized bằng công cụ đã được phê duyệt hoặc quy trình review có thể lặp lại.
3. Quét bản sanitized để tìm tên header/field nhạy cảm và chuỗi credential đã biết.
4. Xác nhận request/response cần thiết cho việc tái hiện vẫn còn nguyên vẹn về mặt kỹ thuật.
5. Chỉ tải bản đã làm sạch lên kho artifact thông thường; bản raw được giữ hoặc xóa theo chính sách dữ liệu.

Nếu phát hiện secret đã bị ghi vào HAR hoặc log, xử lý như sự cố lộ credential: hạn chế quyền truy cập, thu hồi/xoay vòng secret theo quy trình và ghi nhận việc xử lý. Xóa file khỏi giao diện CI không đảm bảo bản sao trong cache, artifact mirror hoặc log đã biến mất.

## 6. Tệp đầu ra và report của test

Tệp đầu ra có thể là report máy đọc được, file export, ảnh so sánh, dữ liệu sinh ra, trace, core dump hoặc gói tái hiện. Chúng cần có định dạng và quy tắc đặt tên nhất quán để công cụ tổng hợp và người điều tra dễ sử dụng.

| Tệp đầu ra | Giá trị điều tra | Kiểm soát cần có |
| --- | --- | --- |
| JUnit XML hoặc report tương đương | Trạng thái từng test, thời lượng, failure message | Giữ test ID ổn định và gắn với run ID |
| Coverage report | Phần mã được thực thi | Gắn commit và phiên bản instrumenter |
| Application/runner log | Exception, stack trace và trình tự sự kiện | Che secret, giới hạn dữ liệu và giữ timestamp |
| File export hoặc snapshot | Nội dung test tạo ra hoặc nhận được | Dùng dữ liệu giả lập, ghi schema/version và checksum |
| Visual diff | Khác biệt giữa ảnh thực tế và baseline | Lưu baseline revision, viewport và công cụ so sánh |
| Crash/core dump | Trạng thái tiến trình tại thời điểm lỗi | Hạn chế quyền truy cập; có thể chứa bộ nhớ, token và dữ liệu nhạy cảm |

Không nên tải mọi tệp trong thư mục làm việc lên artifact một cách mặc định. Chỉ chọn các loại tệp có giá trị, đặt giới hạn kích thước và loại bỏ cache, dependency, file tạm hoặc dữ liệu không liên quan. Với core dump hoặc heap dump, cần phê duyệt và kho lưu riêng vì chúng có thể chứa dữ liệu trong bộ nhớ của ứng dụng.

## 7. Tổ chức reproduction bundle

Một reproduction bundle là tập hợp tối thiểu các tệp và metadata để người khác hiểu điều kiện và thử tái hiện lỗi. Cấu trúc có thể như sau:

```text
test-evidence/
  run-metadata.json
  junit.xml
  logs/
    runner.log
    application.log
  screenshots/
    checkout-save-address.png
  videos/
    checkout-save-address.mp4
  network/
    checkout-save-address.sanitized.har
  outputs/
    response-summary.json
  checksums.sha256
```

Không phải test nào cũng cần đủ thư mục trên. Chỉ tạo tệp khi có dữ liệu; không tạo file rỗng để làm cấu trúc trông đầy đủ. Bundle cần có một metadata index liệt kê đường dẫn, loại tệp, kích thước, checksum, test ID và trạng thái sanitization.

Quy tắc đặt tên có thể dùng mẫu:

```text
<run-id>/<shard-id>/<test-id>/<evidence-type>-<sequence>.<ext>
```

Ví dụ: `run-8421/shard-02/checkout.test_save_address/screenshot-01.png`. Chuẩn hóa ký tự trong test ID để tránh ký tự không hợp lệ trên filesystem. Không đưa email, tên người dùng, customer ID hoặc dữ liệu bí mật vào tên file.

Một bundle cần giữ các liên kết sau:

- Test case trong report trỏ tới evidence ID hoặc đường dẫn artifact.
- Evidence index trỏ tới file cụ thể và checksum.
- Metadata trỏ tới commit, artifact, môi trường và test run.
- Network trace/telemetry dùng correlation ID để nối với log service.
- Reproduction note ghi các bước, dữ liệu giả lập và điều kiện cần thiết.

## 8. Bảo toàn tính toàn vẹn và khả năng tái lập

Sau khi thu thập, cần chứng minh tệp không bị thay đổi ngoài dự kiến. Tính checksum cho từng tệp và lưu manifest checksum. Ví dụ trên hệ thống hỗ trợ SHA-256:

```bash
find test-evidence -type f ! -name checksums.sha256 -print0 \
  | sort -z \
  | xargs -0 sha256sum > test-evidence/checksums.sha256
```

Lệnh trên là ví dụ cho môi trường GNU/Linux có `find`, `sort`, `xargs` và `sha256sum`; trên Windows hoặc nền tảng khác có thể dùng công cụ checksum tương đương. Tính checksum sau khi tạo bản sanitized và ghi rõ checksum đó thuộc bản gốc hay bản dẫn xuất. Nếu tệp được nén, ghi cả checksum của các tệp bên trong hoặc manifest trước khi nén để dễ xác minh.

Tính toàn vẹn còn phụ thuộc vào:

- Quyền ghi/xóa artifact được giới hạn; người điều tra có thể đọc nhưng không tự ý thay đổi bản gốc.
- Lưu thời điểm thu thập, người hoặc job tạo tệp và phiên bản công cụ.
- Lưu cấu hình, commit, artifact digest và dataset revision để xác định đầu vào.
- Giữ bản gốc và bản dẫn xuất riêng biệt khi có bước redaction, cắt video hoặc chuyển đổi định dạng.
- Dùng kho artifact có lịch sử hoặc cơ chế retention/audit phù hợp.
- Ghi nhận mọi lần tải xuống, chia sẻ hoặc xóa theo yêu cầu của chính sách nội bộ.

Checksum chứng minh nội dung khớp với giá trị đã ghi nhận; nó không tự chứng minh nguồn tạo ra tệp đáng tin cậy. Vì vậy, cần gắn manifest với pipeline identity, quyền truy cập và lịch sử của hệ thống CI.

## 9. Tự động thu thập trong CI/CD

Nên tự động thu thập bằng chứng ở các điểm có ý nghĩa: khi test thất bại, khi một checkpoint quan trọng không đạt hoặc khi cần giữ bằng chứng cho một lần release. Cơ chế thu thập phải chạy trước teardown nếu teardown sẽ đóng browser, xóa dữ liệu hoặc dừng service cần điều tra.

Ví dụ một job GitHub Actions tải các report và ảnh đã được tạo lên artifact kể cả khi test thất bại:

```yaml
- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: evidence-${{ github.run_id }}-${{ github.job }}
    path: |
      reports/junit.xml
      evidence/index.json
      evidence/screenshots/
      evidence/videos/
      evidence/network/*.sanitized.har
    retention-days: 30
```

Đường dẫn và retention trong ví dụ cần được điều chỉnh theo dự án. Chỉ đưa bản network trace đã được làm sạch vào artifact thông thường. Nếu một file không tồn tại, pipeline nên ghi nhận rõ thay vì làm cho báo cáo hiểu nhầm rằng bằng chứng đã được thu thập đầy đủ.

Quy trình tự động nên gồm các bước:

1. Tạo evidence directory riêng theo run/shard/test.
2. Khi test bắt đầu, ghi metadata cơ bản và correlation ID.
3. Khi assertion thất bại, chụp screenshot và lưu log/trace trước teardown.
4. Kết thúc ghi video và network capture, sau đó tạo bản sanitized.
5. Tạo index và checksum; xác minh đường dẫn, kích thước và trạng thái sanitization.
6. Upload artifact kể cả khi job thất bại; ghi lại trường hợp thu thập/upload không thành công.
7. Tổng hợp report với liên kết tới bằng chứng tương ứng.

Nếu upload artifact thất bại, không được báo rằng reproduction bundle đã hoàn chỉnh. Giữ trạng thái kiểm tra là đã thất bại nhưng bằng chứng chưa đầy đủ, đồng thời lưu lỗi upload trong log của pipeline.

## 10. Bảo mật, quyền truy cập và thời hạn lưu

Ảnh, video, network trace và output có thể chứa dữ liệu nhạy cảm dù test chạy trên staging. Áp dụng nguyên tắc thu thập tối thiểu và quyền truy cập theo nhu cầu công việc:

- Dùng dữ liệu giả lập và tài khoản test; không cố ý đưa dữ liệu khách hàng thật vào màn hình hoặc payload.
- Che token, cookie, mật khẩu, email, số điện thoại, địa chỉ và định danh cá nhân trước khi chia sẻ.
- Giới hạn quyền truy cập raw trace, crash dump và artifact chứa dữ liệu nhạy cảm.
- Đặt retention theo mục đích điều tra và chính sách tổ chức; xóa bản tạm khi hết nhu cầu.
- Không gửi bằng chứng nhạy cảm qua chat hoặc ticket công khai; dùng kho được phê duyệt và liên kết có kiểm soát.
- Nếu phát hiện lộ secret, thu hồi credential và xử lý theo quy trình sự cố, không chỉ xóa bản hiển thị.

Với bằng chứng cần giữ lâu cho mục đích kiểm toán, lưu phiên bản đã được làm sạch cùng metadata nguồn gốc. Không kéo dài retention của video hoặc HAR chỉ vì dung lượng lưu trữ còn đủ; thời hạn cần dựa trên giá trị điều tra, nghĩa vụ lưu trữ và mức độ nhạy cảm.

## 11. Tiêu chí hoàn thành

Một bộ bằng chứng phục vụ tái hiện có chất lượng khi:

- Mỗi tệp được liên kết với test run, test ID, commit/artifact và môi trường tương ứng.
- Ảnh/video ghi lại trạng thái hoặc trình tự có liên quan, kèm thời điểm và cấu hình render khi cần.
- Network trace giữ đủ thông tin để điều tra request/response nhưng đã được kiểm tra và làm sạch secret trước khi chia sẻ.
- Report, log và output có định dạng, tên file, metadata và cấu trúc nhất quán.
- Reproduction bundle có index và checksum, phân biệt bản gốc với bản dẫn xuất.
- Bằng chứng được thu thập trước khi teardown làm mất trạng thái cần điều tra.
- Quyền truy cập, retention, redaction và cleanup tuân thủ chính sách dữ liệu.
- Pipeline thể hiện trung thực trường hợp thiếu bằng chứng hoặc upload thất bại.

Hãy chọn một test thất bại đại diện và thử tái hiện từ bundle của nó trên môi trường tương đương. Người điều tra cần xác định được test nào lỗi, thao tác nào dẫn tới lỗi, request nào liên quan, đầu ra nào được tạo và cấu hình nào đã dùng. Nếu phải đoán một trong các yếu tố đó, hãy bổ sung metadata hoặc loại bằng chứng phù hợp. Khi bằng chứng đủ ngữ cảnh, có thể xác minh và được bảo vệ đúng cách, nhóm sẽ rút ngắn thời gian phân tích thất bại và cải thiện khả năng tái lập kết quả.
