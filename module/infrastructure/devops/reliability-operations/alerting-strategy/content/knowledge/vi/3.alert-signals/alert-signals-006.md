# Theo dõi giao dịch tổng hợp và kiểm tra chủ động

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo vận hành cần phản ánh khả năng người dùng thực hiện được công việc của họ. Số liệu từ lưu lượng thật cho biết điều gì đã xảy ra với các yêu cầu đang đi qua hệ thống; kiểm tra chủ động giúp phát hiện vấn đề ngay cả khi chưa có người dùng gửi yêu cầu, lưu lượng quá thấp hoặc sự cố chỉ xuất hiện ở một tuyến truy cập cụ thể.

**Kiểm tra chủ động (active check)** là phép thử do hệ thống giám sát chủ động khởi chạy theo lịch hoặc theo sự kiện để xác nhận một thành phần hay một luồng hoạt động đúng. **Giao dịch tổng hợp (synthetic transaction)** là một dạng kiểm tra chủ động mô phỏng một phần hành trình thực tế của người dùng, chẳng hạn mở trang, đăng nhập bằng tài khoản kiểm thử, tìm một mặt hàng và hoàn tất bước xác nhận đơn hàng thử nghiệm.

Các phép thử này không thay thế giám sát lưu lượng thật. Chúng bổ sung một góc nhìn có kiểm soát, lặp lại được và có thể chạy ngay cả khi không có người dùng. Để cảnh báo hữu ích, phép thử phải đại diện cho một khả năng quan trọng, có tiêu chí thành công rõ ràng, không gây tác động ngoài ý muốn và cung cấp đủ ngữ cảnh để người trực điều tra.

## 1. Phân biệt các loại kiểm tra chủ động

Không phải mọi phép kiểm tra đều cần mô phỏng trình duyệt hoặc toàn bộ nghiệp vụ. Chọn loại kiểm tra theo câu hỏi cần trả lời:

| Loại kiểm tra | Cách thực hiện | Có thể phát hiện | Giới hạn chính |
|---|---|---|---|
| Kiểm tra kết nối và endpoint | Gửi yêu cầu tới endpoint sức khỏe, cổng mạng hoặc DNS | Dịch vụ không phản hồi, phân giải tên lỗi, kết nối bị từ chối | Endpoint có thể khỏe trong khi nghiệp vụ thực tế vẫn hỏng |
| Kiểm tra API | Gửi request có xác thực và kiểm tra status, nội dung, header hoặc hợp đồng phản hồi | API lỗi, xác thực sai, dữ liệu trả về không đúng cấu trúc | Có thể bỏ sót lỗi ở giao diện, trình duyệt hoặc chuỗi thao tác nhiều bước |
| Giao dịch tổng hợp nhiều bước | Thực hiện chuỗi hành động đại diện cho một hành trình người dùng | Một bước nghiệp vụ bị lỗi, phụ thuộc giữa các dịch vụ bị gián đoạn, phiên làm việc không hoạt động | Tốn tài nguyên hơn, dễ bị ảnh hưởng bởi dữ liệu và thay đổi giao diện kiểm thử |
| Kiểm tra trình duyệt | Dùng trình duyệt tự động mở trang, thao tác và xác nhận kết quả | Lỗi tải trang, JavaScript, tài nguyên giao diện, điều hướng hoặc tương tác | Chạy chậm và cần bảo trì khi giao diện thay đổi |
| Kiểm tra từ nhiều vị trí | Chạy cùng một phép thử từ nhiều vùng hoặc mạng khác nhau | Lỗi DNS, định tuyến, CDN, firewall hoặc sự cố theo khu vực | Cần phân biệt lỗi của một điểm đo với lỗi người dùng ở khu vực đó |

Một endpoint `/health` trả về thành công chỉ xác nhận điều kiện mà endpoint đó kiểm tra. Nếu endpoint chỉ kiểm tra tiến trình còn sống, nó không chứng minh rằng người dùng có thể đăng nhập hay tạo giao dịch. Ngược lại, một giao dịch tổng hợp đi qua nhiều thành phần có thể phát hiện vấn đề đầu cuối nhưng khó chỉ ra thành phần gây lỗi. Kết hợp kiểm tra tầng thấp với một số hành trình nghiệp vụ quan trọng giúp cân bằng tốc độ phát hiện và khả năng chẩn đoán.

## 2. Chọn hành trình cần mô phỏng

Bắt đầu từ các việc quan trọng mà người dùng cần hoàn tất, không bắt đầu từ danh sách endpoint mà đội kỹ thuật đang có. Ví dụ với một nền tảng thương mại:

1. Mở trang chủ hoặc trang sản phẩm.
2. Tìm một sản phẩm kiểm thử đã biết.
3. Thêm sản phẩm vào giỏ hàng.
4. Xem lại giỏ và tính tổng tiền.
5. Đi tới bước xác nhận đơn hàng thử nghiệm.
6. Xác nhận hệ thống tạo ra đúng trạng thái mong đợi và lưu mã giao dịch để đối chiếu.

Không nhất thiết phải chạy toàn bộ hành trình ở mọi lần kiểm tra. Có thể tách thành các phép thử nhỏ để xác định nhanh bước lỗi, đồng thời giữ một giao dịch đầu cuối chạy ít thường xuyên hơn để xác nhận các bước kết hợp vẫn hoạt động.

Ưu tiên hành trình theo các tiêu chí:

- **Giá trị nghiệp vụ:** đăng nhập, thanh toán, gửi biểu mẫu, tạo đơn, truy xuất dữ liệu hoặc xử lý công việc cốt lõi.
- **Mức độ quan trọng:** nếu hành trình hỏng, người dùng có bị chặn hoàn toàn hay có cách thay thế an toàn không.
- **Tính đại diện:** phép thử đi qua các thành phần và phụ thuộc mà người dùng thật sử dụng.
- **Khả năng kiểm tra:** có kết quả mong đợi rõ ràng, dữ liệu thử nghiệm ổn định và cách dọn dẹp sau khi chạy.
- **Chi phí vận hành:** thời gian chạy, số lần gọi dịch vụ, chi phí tài nguyên và công sức bảo trì.

Một phép thử tốt không cần mô phỏng mọi biến thể của người dùng. Hãy chọn số ít hành trình có giá trị cao, sau đó mở rộng khi có bằng chứng rằng một luồng khác có rủi ro đáng kể.

## 3. Xác định tiêu chí thành công cho từng bước

Chỉ kiểm tra mã HTTP 200 là chưa đủ. Một request có thể trả về 200 nhưng nội dung sai, người dùng bị chuyển về trang lỗi hoặc thao tác chưa thực sự được lưu. Mỗi bước cần xác nhận kết quả quan sát được và phù hợp với mục đích nghiệp vụ.

Ví dụ cho một phép thử đăng nhập:

| Bước | Điều kiện cần xác nhận | Lỗi có thể gặp |
|---|---|---|
| Mở trang đăng nhập | Trang tải được, biểu mẫu hiện diện, không có lỗi tải tài nguyên quan trọng | DNS, CDN, frontend hoặc JavaScript lỗi |
| Gửi thông tin kiểm thử | Request xác thực hoàn tất trong thời gian cho phép | API không sẵn sàng, timeout hoặc credential hết hạn |
| Nhận kết quả | Có phiên hợp lệ và điều hướng tới đúng khu vực đã đăng nhập | Xác thực thành công nhưng tạo session hoặc redirect lỗi |
| Đọc dữ liệu cá nhân thử nghiệm | Nội dung trả về khớp tài khoản và dữ liệu kỳ vọng | Backend, quyền truy cập hoặc kho dữ liệu lỗi |

Với từng bước, nên ghi nhận:

- Kết quả mong đợi và kết quả thực tế.
- Thời gian thực hiện, thời gian chờ tối đa và bước bị lỗi.
- Mã tương quan (correlation ID) hoặc mã lần chạy để nối với log và trace.
- Vị trí chạy, môi trường, phiên bản hoặc cấu hình liên quan.
- Ảnh chụp màn hình hoặc đoạn phản hồi đã loại bỏ dữ liệu nhạy cảm, nếu cần để chẩn đoán.

Đặt timeout riêng cho từng bước và giới hạn tổng thời gian giao dịch. Nếu chỉ đặt timeout toàn hành trình, một bước bị treo có thể chiếm hết thời gian và làm mất thông tin về nơi xảy ra lỗi. Nếu timeout quá ngắn, phép thử có thể báo lỗi giả khi hệ thống vẫn đáp ứng trong giới hạn người dùng chấp nhận được.

## 4. Thiết kế dữ liệu và tài khoản kiểm thử an toàn

Giao dịch tổng hợp có thể tạo phiên đăng nhập, bản ghi, thông báo hoặc thay đổi trạng thái. Hãy thiết kế dữ liệu thử nghiệm ngay từ đầu để kiểm tra không gây nhiễu cho người dùng thật hay số liệu vận hành.

- Dùng tài khoản kiểm thử chuyên biệt với quyền tối thiểu cần thiết; không dùng tài khoản cá nhân hoặc tài khoản quản trị dùng chung.
- Lưu thông tin xác thực trong kho bí mật phù hợp; luân chuyển khi hết hạn và không ghi mật khẩu, token hay cookie vào log.
- Dùng dữ liệu có thể nhận diện là dữ liệu kiểm thử, ví dụ mã đơn có tiền tố `SYNTH-` hoặc một tenant dành riêng cho giám sát.
- Tạo dữ liệu theo cách có thể lặp lại và dọn dẹp an toàn. Dùng mã lần chạy duy nhất để tránh nhầm dữ liệu của hai lần thử.
- Với thao tác có tác động thật như thanh toán, gửi email, gửi SMS hoặc phát hành hóa đơn, dùng sandbox, cổng giả lập hoặc luồng thử nghiệm đã được thiết kế để không phát sinh giao dịch thật.
- Không dùng thao tác xóa hoặc hoàn tác tùy tiện nếu thao tác đó có thể ảnh hưởng tới dữ liệu khác. Việc dọn dẹp phải giới hạn chính xác vào tài nguyên do phép thử tạo ra.
- Nếu không thể tạo giao dịch thật an toàn, kiểm tra tới bước ngay trước hành động không thể đảo ngược và xác nhận rằng hệ thống đã sẵn sàng thực hiện bước đó.

Một phép thử cần có cơ chế chống chạy chồng lấn. Nếu lần trước chưa kết thúc mà lần mới bắt đầu, hai lần chạy có thể tranh chấp cùng dữ liệu, tạo nhiều bản ghi hoặc làm sai kết quả. Có thể dùng khóa theo hành trình/tài khoản, thời hạn khóa và mã idempotency nếu API hỗ trợ. Khóa phải tự hết hạn để một tiến trình chết không làm ngừng kiểm tra vô thời hạn.

## 5. Chọn vị trí chạy và tần suất

Vị trí chạy quyết định phần nào của đường đi được quan sát. Một phép thử chạy trong cùng mạng nội bộ với dịch vụ có thể xác nhận backend hoạt động nhưng không phát hiện lỗi DNS công cộng, chứng chỉ, CDN hoặc định tuyến từ Internet.

Nên cân nhắc các vị trí sau:

- **Bên ngoài mạng dịch vụ:** xác nhận người dùng có thể truy cập qua DNS, TLS, CDN, gateway và các lớp công khai.
- **Trong từng vùng triển khai:** kiểm tra đường đi nội bộ, phụ thuộc theo vùng và khả năng phục vụ tại nơi đó.
- **Từ mạng hoặc khu vực đại diện người dùng:** phát hiện lỗi theo địa lý, nhà mạng hoặc tuyến truy cập.
- **Từ môi trường kiểm soát:** kiểm tra riêng các phụ thuộc nội bộ mà không công khai endpoint hoặc credential.

Không cần chạy mọi giao dịch từ mọi vị trí. Hãy chọn vị trí theo mức độ phân tán của người dùng và loại lỗi cần phát hiện. Nếu dịch vụ chỉ triển khai ở một vùng nhưng có người dùng toàn cầu, cần ít nhất một phép thử từ ngoài vùng triển khai để đánh giá đường truy cập đầu cuối.

Tần suất nên dựa trên thời gian phát hiện mục tiêu, độ ổn định của hành trình và chi phí. Kiểm tra một endpoint nhẹ có thể chạy thường xuyên hơn giao dịch trình duyệt nhiều bước. Một lịch tham khảo:

| Phép thử | Tần suất tham khảo | Mục đích |
|---|---|---|
| Endpoint hoặc DNS/TLS đơn giản | 30–60 giây | Phát hiện nhanh lỗi kết nối hoặc endpoint ngừng phản hồi |
| API nghiệp vụ nhẹ | 1–5 phút | Xác nhận xác thực và khả năng xử lý một thao tác quan trọng |
| Giao dịch đầu cuối nhiều bước | 5–15 phút | Kiểm tra các thành phần phối hợp thành hành trình hoàn chỉnh |
| Kiểm tra trình duyệt sâu | 10–30 phút hoặc theo nhu cầu | Phát hiện lỗi giao diện và tương tác người dùng |

Đây là khoảng tham khảo để thiết kế, không phải cấu hình mặc định. Điều chỉnh theo RTO phát hiện, SLO, thời gian chạy, tải tạo ra và khả năng chịu đựng của môi trường. Tránh để nhiều điểm đo khởi chạy cùng lúc theo một chu kỳ cố định; thêm độ lệch thời gian (jitter) để giảm tải đột biến. Cũng cần tránh tần suất quá dày khiến chính traffic kiểm thử gây quá tải hoặc che khuất lỗi thật.

## 6. Phân biệt lỗi dịch vụ với lỗi của phép thử

Một lần chạy thất bại không tự động có nghĩa là dịch vụ đang hỏng. Tác nhân có thể là dịch vụ, mạng của điểm đo, tài khoản thử nghiệm, dữ liệu kiểm thử, thay đổi giao diện hoặc chính script. Muốn dùng kết quả làm tín hiệu cảnh báo, cần có cách phân loại và xác minh.

Các dấu hiệu cần phân biệt:

| Dấu hiệu | Khả năng cần điều tra |
|---|---|
| Nhiều vị trí cùng thất bại ở một bước | Sự cố dịch vụ hoặc phụ thuộc dùng chung |
| Chỉ một vị trí thất bại, các vị trí khác thành công | Mạng, DNS, định tuyến hoặc cấu hình riêng của điểm đo |
| Mọi giao dịch dùng một tài khoản đều thất bại | Credential hết hạn, tài khoản bị khóa hoặc dữ liệu tài khoản thay đổi |
| API kiểm tra thành công nhưng trình duyệt thất bại | Frontend, JavaScript, tài nguyên tĩnh, cookie hoặc tương tác trình duyệt |
| Lỗi xuất hiện ngay sau thay đổi script | Bộ chọn phần tử, dữ liệu kiểm thử hoặc logic xác nhận có thể đã lỗi |
| Lỗi chỉ xảy ra ở một bước ngẫu nhiên | Timeout, tải biến động, race condition hoặc phụ thuộc không ổn định |

Có thể xác minh theo các bước:

1. Lưu chi tiết lần chạy thất bại, bước lỗi, thời gian, vị trí và mã tương quan.
2. Chạy lại một lần có giới hạn để loại bỏ lỗi thoáng qua; không retry liên tục vô hạn.
3. Đối chiếu với kiểm tra từ vị trí khác và với lưu lượng thật, log, metric hoặc trace cùng thời điểm.
4. Nếu lỗi tập trung ở tài khoản hoặc script, kiểm tra credential, dữ liệu và phiên bản phép thử.
5. Nếu nhiều tín hiệu độc lập cùng xác nhận lỗi, coi đây là bằng chứng mạnh về sự cố dịch vụ và kích hoạt cảnh báo phù hợp.

Retry phải có giới hạn và khoảng nghỉ. Retry liên tục khi dịch vụ đang quá tải có thể làm tình trạng nặng hơn, đồng thời biến một sự cố thành nhiều cảnh báo. Giữ lại kết quả lần đầu và các lần thử lại để người trực biết lỗi có tự phục hồi hay không.

## 7. Chuyển kết quả kiểm tra thành tín hiệu cảnh báo

Đừng chỉ phát cảnh báo cho mọi lần chạy thất bại. Hãy chuyển kết quả thành một số tín hiệu có ý nghĩa:

- **Tỷ lệ thành công:** số lần chạy đạt yêu cầu trên tổng số lần chạy hợp lệ trong cửa sổ thời gian.
- **Độ trễ giao dịch:** thời gian hoàn tất toàn bộ hành trình và thời gian ở từng bước, có thể theo dõi p50, p95 hoặc p99.
- **Tỷ lệ lỗi theo bước:** xác định bước thường xuyên thất bại để phát hiện một phụ thuộc cụ thể.
- **Độ phủ vị trí:** số vị trí kiểm tra thành công hoặc thất bại, giúp phân biệt lỗi cục bộ và diện rộng.
- **Tuổi của kết quả gần nhất:** phát hiện khi hệ thống kiểm tra không còn gửi kết quả, agent ngừng chạy hoặc dữ liệu giám sát bị gián đoạn.

Điều kiện cảnh báo nên kết hợp số lần thất bại liên tiếp hoặc tỷ lệ lỗi trong cửa sổ, mức độ quan trọng của hành trình và số vị trí độc lập xác nhận. Ví dụ, một lần thất bại tại một điểm đo có thể tạo cảnh báo mức thấp để điều tra; nhiều lần thất bại liên tiếp ở nhiều điểm đo đối với hành trình thanh toán có thể cần page.

Ví dụ logic minh họa:

```text
synthetic_transaction:
  name: checkout_smoke
  environment: production
  interval: 5m
  timeout: 45s
  locations:
    - region-a
    - region-b
  assertions:
    - product_search_returns_expected_item
    - cart_total_matches_test_fixture
    - checkout_reaches_confirmation
  test_data:
    account: synthetic_checkout_account
    order_prefix: SYNTH-
  cleanup: remove_only_run_owned_test_order

alert_condition:
  page_when:
    consecutive_failed_runs >= 2
    AND independent_locations_failed >= 2
    AND journey_criticality == "high"
  notify: checkout_service_on_call
  include:
    - failed_step
    - location
    - run_id
    - correlation_id
    - dashboard
    - runbook
```

Đây là cấu trúc giả lập để diễn đạt ý tưởng, không phải cú pháp cấu hình của một sản phẩm giám sát cụ thể. Ngưỡng hai lần thất bại và hai vị trí cần được hiệu chỉnh theo tần suất chạy, thời gian phát hiện mục tiêu và mức độ ảnh hưởng. Với sự cố có hậu quả nghiêm trọng, một lần thất bại đã được xác nhận bởi tín hiệu độc lập có thể đủ để page; với hành trình ít quan trọng, cần nhiều bằng chứng hơn.

Mỗi cảnh báo nên cho biết đây là phép thử tổng hợp, tên hành trình, môi trường, vị trí, bước lỗi, lần thất bại liên tiếp, thời gian phản hồi và mã tương quan. Kèm dashboard hiển thị lịch sử lần chạy và runbook hướng dẫn kiểm tra điểm đo, tài khoản, dữ liệu và dịch vụ liên quan.

## 8. Giữ số liệu synthetic tách biệt và có thể đối chiếu

Lưu lượng do phép thử tạo ra cần được gắn nhãn rõ ràng, chẳng hạn header `X-Synthetic: true`, user agent riêng hoặc thuộc tính tương đương trong trace. Việc gắn nhãn giúp truy vấn log và phân tích sự cố dễ dàng hơn.

Khi tính SLI từ lưu lượng người dùng thật, cần quyết định rõ cách xử lý traffic kiểm thử. Thông thường, giao dịch tổng hợp được theo dõi như một tín hiệu riêng và loại khỏi mẫu số SLI người dùng để phép thử không làm đẹp hoặc làm xấu số liệu một cách giả tạo. Nếu SLO được định nghĩa rõ ràng bao gồm cả kiểm tra tổng hợp thì phải giữ phương pháp nhất quán và công bố cách tính. Không được âm thầm trộn hai loại lưu lượng.

Đối chiếu synthetic với real-user monitoring (RUM) và metric phía máy chủ:

- Synthetic thành công nhưng RUM lỗi: có thể vấn đề chỉ ảnh hưởng một nhóm thiết bị, trình duyệt, tài khoản hoặc tuyến mạng của người dùng.
- Synthetic lỗi nhưng lưu lượng thật bình thường: kiểm tra điểm đo, credential, dữ liệu hoặc độ đại diện của hành trình thử.
- Cả synthetic và real traffic cùng suy giảm: bằng chứng mạnh hơn về lỗi dịch vụ hoặc phụ thuộc chung.
- Synthetic không có kết quả mới: có thể chính hệ thống giám sát đã ngừng hoạt động; cần cảnh báo riêng về độ sống của agent và pipeline thu thập.

## 9. Kiểm thử và vận hành hệ thống kiểm tra chủ động

Một phép thử giám sát cũng là phần mềm cần được quản lý. Trước khi đưa vào lịch chạy thường xuyên, hãy xác nhận:

- [ ] Hành trình đại diện cho một khả năng quan trọng của người dùng và có chủ sở hữu rõ ràng.
- [ ] Mỗi bước có điều kiện thành công cụ thể, timeout và thông tin chẩn đoán.
- [ ] Tài khoản, secret và dữ liệu thử nghiệm có quyền tối thiểu, được quản lý và luân chuyển an toàn.
- [ ] Không tạo thanh toán, thông báo, đơn hàng hoặc thay đổi thật ngoài ý muốn.
- [ ] Dữ liệu do phép thử tạo ra được nhận diện, không tranh chấp giữa các lần chạy và có quy trình dọn dẹp an toàn.
- [ ] Vị trí và tần suất chạy phù hợp với đường truy cập người dùng, mục tiêu phát hiện và chi phí.
- [ ] Có giới hạn retry, chống chạy chồng lấn và cảnh báo khi agent hoặc kết quả kiểm tra bị mất.
- [ ] Kết quả được gắn nhãn để phân tích riêng với traffic thật và có thể đối chiếu qua log/trace.
- [ ] Điều kiện cảnh báo đã được thử nghiệm với cả tình huống thành công, lỗi dịch vụ và lỗi của chính phép thử.
- [ ] Cảnh báo định tuyến tới đúng đội, có dashboard và runbook đủ để xử lý.

Sau khi triển khai, theo dõi tỷ lệ thành công của phép thử, tỷ lệ lỗi giả, thời gian chạy, số lần retry, tuổi dữ liệu gần nhất và thời gian bảo trì script. Khi giao diện hoặc API thay đổi, cập nhật phép thử cùng thay đổi đó và xác minh lại các điều kiện thành công. Nếu một phép thử thường xuyên lỗi do script hoặc dữ liệu, hãy sửa nguyên nhân thay vì tăng retry hoặc tắt cảnh báo kéo dài.

Theo dõi chủ động có giá trị khi nó chứng minh được một hành trình quan trọng vẫn hoạt động và báo sớm khi hành trình đó bị gián đoạn. Một bộ kiểm tra nhỏ, ổn định, an toàn và có tín hiệu rõ ràng sẽ giúp đội vận hành phát hiện vấn đề trước khi nhiều người dùng phải tự báo lỗi.
