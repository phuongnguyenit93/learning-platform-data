# Nhận diện test bị chặn trước khi tính kết quả thực thi

Trong một đợt kiểm thử, không phải test case nào được đưa vào kế hoạch cũng có thể chạy đến kết quả. Môi trường có thể chưa sẵn sàng, dữ liệu kiểm thử chưa được tạo, tài khoản thiếu quyền, dịch vụ phụ thuộc không hoạt động hoặc một test tiền điều kiện chưa hoàn tất. Khi đó, test chưa có đủ điều kiện để đưa ra kết luận pass hay fail. Nhóm cần nhận diện và ghi nhận trạng thái **bị chặn (blocked)** trước khi tổng hợp kết quả thực thi.

Nhận diện đúng test bị chặn giúp báo cáo phản ánh trung thực mức độ kiểm thử đã thực hiện, đồng thời chỉ ra việc cần làm tiếp theo: khôi phục môi trường, bổ sung dữ liệu, cấp quyền, xử lý phụ thuộc hay điều chỉnh thứ tự chạy. Nếu gộp test bị chặn vào nhóm fail, nhóm có thể quy lỗi cho sản phẩm khi chưa có bằng chứng. Nếu bỏ chúng khỏi báo cáo, người đọc có thể hiểu nhầm rằng phạm vi đã được kiểm tra đầy đủ.

## 1. Hiểu đúng trạng thái blocked

Một test bị chặn khi một điều kiện cần thiết để bắt đầu hoặc tiếp tục thực thi không đáp ứng, khiến nhóm không thể thu được kết quả đáng tin cậy theo mục tiêu của test. Điều kiện đó có thể nằm ở môi trường, dữ liệu, quyền truy cập, dịch vụ phụ thuộc, test tiền điều kiện hoặc công cụ thực thi.

**Blocked là trạng thái thực thi, không phải kết luận về chất lượng chức năng.** Test bị chặn không chứng minh sản phẩm đúng, cũng không chứng minh sản phẩm sai. Trạng thái này nói rằng hiện tại nhóm chưa thể đánh giá hành vi mà test được thiết kế để xác minh.

Ví dụ, test kiểm tra người dùng áp dụng mã giảm giá hợp lệ cần có một đơn hàng ở trạng thái phù hợp và tài khoản có quyền sử dụng mã. Nếu dữ liệu đơn hàng chưa được tạo, test không thể xác minh quy tắc giảm giá. Việc đánh dấu fail trong trường hợp này sẽ làm sai lệch nguyên nhân: nhóm chưa quan sát được hành vi cần kiểm tra.

### 1.1. Phân biệt các trạng thái thường gặp

Tên trạng thái có thể khác nhau giữa công cụ quản lý test và quy ước của từng dự án. Nhóm nên thống nhất định nghĩa và cách ánh xạ trạng thái trước khi chạy chiến dịch.

| Trạng thái | Ý nghĩa | Có được tính là kết quả pass/fail? |
|---|---|---|
| Passed | Test chạy theo điều kiện đã định và kết quả thực tế đáp ứng kết quả mong đợi | Có, tính vào số pass |
| Failed | Test đã thực hiện đủ bước cần thiết để đánh giá nhưng kết quả thực tế vi phạm kỳ vọng hoặc assertion | Có, tính vào số fail |
| Blocked | Không thể bắt đầu hoặc tiếp tục vì thiếu điều kiện tiên quyết hay phụ thuộc cần thiết | Không |
| Not Run | Test nằm trong kế hoạch nhưng chưa được đưa vào thực thi | Không |
| Skipped | Test được chủ động bỏ qua theo quyết định hoặc quy tắc đã ghi nhận | Không |
| Inconclusive | Có thực thi nhưng bằng chứng thu được chưa đủ để kết luận pass hoặc fail | Không |
| Aborted | Lần chạy bị dừng giữa chừng do người vận hành hoặc cơ chế điều phối hủy | Không |

Điểm phân biệt quan trọng là **lý do test không có kết quả**. Blocked thường gắn với một điều kiện hoặc phụ thuộc không sẵn sàng. Not Run có nghĩa là chưa bắt đầu, nhưng không nhất thiết đã xác định có blocker. Skipped là quyết định bỏ qua có chủ đích. Aborted phản ánh lần chạy bị dừng. Inconclusive phản ánh bằng chứng không đủ để kết luận sau khi đã thực hiện một phần hoặc toàn bộ quy trình.

Nếu một test đã chạy và assertion cho kết quả sai rõ ràng trước khi gặp sự cố ở bước sau, cần giữ kết luận fail cho assertion đó theo quy tắc của dự án. Không đổi một lỗi đã quan sát được thành blocked chỉ vì một blocker khác xuất hiện sau đó. Với test nhiều bước, có thể ghi trạng thái từng bước để bảo toàn bằng chứng và thể hiện chính xác phần bị gián đoạn.

## 2. Nhận diện blocker tại thời điểm nào?

Việc nhận diện nên diễn ra ở hai thời điểm. Trước khi thực thi, nhóm kiểm tra điều kiện đầu vào để phát hiện test chưa đủ khả năng chạy. Trong khi thực thi, người vận hành hoặc hệ thống CI tiếp tục theo dõi các phụ thuộc có thể mất sẵn sàng, chẳng hạn dịch vụ bị ngắt, dữ liệu bị khóa hoặc phiên triển khai bị thay đổi.

### 2.1. Kiểm tra trước khi chạy

Đối chiếu từng test hoặc nhóm test với các điều kiện cần thiết:

- **Đúng đối tượng kiểm thử:** build, artifact, phiên bản dịch vụ và cấu hình đang chạy khớp với baseline của đợt kiểm thử.
- **Môi trường sẵn sàng:** ứng dụng đã triển khai, endpoint cần thiết truy cập được, dịch vụ nền và kết nối mạng hoạt động trong phạm vi yêu cầu.
- **Dữ liệu sẵn sàng:** dữ liệu đầu vào tồn tại, đúng trạng thái, không bị lần chạy khác sửa hoặc khóa ngoài dự kiến và có thể tái lập.
- **Tài khoản và quyền:** tài khoản, vai trò, token thử nghiệm và quyền truy cập đã được chuẩn bị; thông tin bí mật được lấy qua cơ chế an toàn.
- **Phụ thuộc sẵn sàng:** API, dịch vụ bên ngoài, queue, database, simulator hoặc stub cần cho test đã hoạt động và dùng đúng cấu hình.
- **Test tiền điều kiện hoàn tất:** các bước setup hoặc test phụ thuộc đã chạy thành công, tạo ra trạng thái mà test hiện tại cần.
- **Công cụ và tài nguyên:** runner, browser, thiết bị, thư viện, test fixture và dung lượng tài nguyên cần thiết sẵn sàng.

Không nhất thiết phải kiểm tra thủ công mọi mục cho từng test case. Có thể gom các test dùng chung môi trường hoặc dữ liệu vào một nhóm readiness check. Tuy nhiên, cần biết test nào phụ thuộc vào điều kiện nào để khi một điều kiện không đạt, nhóm xác định đúng tập test bị ảnh hưởng.

### 2.2. Theo dõi trong khi chạy

Một test có thể bắt đầu bình thường nhưng bị chặn khi điều kiện thay đổi. Ví dụ, database mất kết nối sau bước tạo dữ liệu; dịch vụ thanh toán sandbox ngừng phản hồi; tài khoản thử nghiệm bị khóa; hoặc một lần triển khai mới làm thay đổi phiên bản ứng dụng giữa chiến dịch.

Khi đó, cần ghi nhận bước cuối cùng hoàn tất, thời điểm sự cố, điều kiện bị mất và bằng chứng đã thu được. Dừng hoặc tạm hoãn các test phụ thuộc vào điều kiện đó nếu tiếp tục sẽ tạo kết quả không đáng tin cậy. Các test độc lập vẫn có thể chạy nếu việc tiếp tục không làm sai lệch baseline hoặc gây rủi ro cho dữ liệu.

## 3. Phân loại nguyên nhân bị chặn

Phân loại nguyên nhân giúp chuyển blocker đến đúng người xử lý và phát hiện vấn đề lặp lại. Có thể sử dụng các nhóm sau:

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Hướng xử lý ban đầu |
|---|---|---|
| Môi trường hoặc triển khai | Ứng dụng không truy cập được, sai build, cấu hình sai, dịch vụ nền chưa khởi động | Kiểm tra deployment, health check, log và baseline môi trường |
| Dữ liệu kiểm thử | Thiếu bản ghi, sai trạng thái dữ liệu, dữ liệu bị trùng hoặc đã bị test khác thay đổi | Tạo lại fixture, khôi phục dữ liệu hoặc cô lập dữ liệu theo lần chạy |
| Tài khoản và quyền | Đăng nhập thất bại, thiếu role, token hết hạn, quyền truy cập bị từ chối | Xác minh tài khoản thử nghiệm và cấp quyền theo quy trình |
| Dịch vụ phụ thuộc | API bên ngoài, queue, database hoặc sandbox không phản hồi | Kiểm tra trạng thái phụ thuộc, kết nối, giới hạn và phương án mô phỏng được phê duyệt |
| Test tiền điều kiện | Setup thất bại, test tạo dữ liệu chưa chạy hoặc một bước phụ thuộc chưa đạt | Khôi phục điều kiện đầu vào và xác định lại thứ tự thực thi |
| Công cụ hoặc test harness | Runner không khởi tạo, browser driver lỗi, fixture hoặc thư viện kiểm thử không tải được | Kiểm tra runner, phiên bản công cụ, log và cấu hình pipeline |
| Lịch chạy hoặc tài nguyên | Thiết bị không sẵn có, slot môi trường bị chiếm, hết dung lượng hoặc hết thời gian cấp phát | Điều phối lại tài nguyên hoặc lịch chạy và ghi nhận ảnh hưởng |

Một blocker có thể có nhiều yếu tố liên quan. Chẳng hạn, runner không thể kết nối database vì thông tin cấu hình sai. Nên ghi một nguyên nhân chính để thống kê nhất quán, đồng thời lưu yếu tố phụ và bằng chứng kỹ thuật để người xử lý không bỏ sót quan hệ nguyên nhân.

### 3.1. Phân biệt blocker với defect của sản phẩm

Không phải mọi lỗi xuất hiện trước khi test hoàn tất đều là blocker. Cần xác định test đang cố gắng kiểm tra điều gì và kết quả quan sát được có phải hành vi sản phẩm thuộc tiêu chí chấp nhận hay không.

- Nếu ứng dụng trả về kết quả sai trong một điều kiện hợp lệ mà test được thiết kế để kiểm tra, đó có thể là **failed** và cần mở hoặc liên kết defect.
- Nếu ứng dụng không thể được khởi tạo vì môi trường chưa triển khai đúng artifact, test liên quan thường là **blocked**; cần xử lý vấn đề triển khai trước khi đánh giá chức năng.
- Nếu môi trường đáp ứng điều kiện nhưng ứng dụng không thể khởi động do lỗi trong chính bản build đang kiểm tra, cần xem đây là lỗi sản phẩm hoặc lỗi triển khai tùy nguyên nhân đã xác minh. Không tự động gán blocked chỉ vì test chưa chạy đến assertion.
- Nếu test harness bị lỗi trước khi gửi yêu cầu đến ứng dụng, đây thường là blocker ở lớp công cụ hoặc hạ tầng kiểm thử, không phải bằng chứng về hành vi chức năng.

Khi chưa đủ bằng chứng để xác định nguồn lỗi, ghi nhận trạng thái tạm thời và yêu cầu phân loại. Không biến giả thuyết thành kết luận defect hoặc kết luận môi trường chỉ để hoàn tất báo cáo.

## 4. Quy trình xử lý test bị chặn

Quy trình dưới đây giúp nhóm xử lý blocker theo cách có thể truy vết và khôi phục kiểm thử có kiểm soát.

1. **Xác nhận test chưa thể cho kết quả.** Kiểm tra bước bị dừng và điều kiện cần thiết. Xác định đã có assertion fail rõ ràng hay chưa để không làm mất kết quả thực tế.
2. **Ghi trạng thái blocked và phạm vi ảnh hưởng.** Liệt kê test case, test step, môi trường và lần chạy liên quan. Nếu nhiều test cùng phụ thuộc một dịch vụ, liên kết chúng với cùng một blocker.
3. **Thu thập bằng chứng.** Lưu thời điểm, Test Run ID, build, môi trường, log, ảnh chụp, mã phản hồi, thông tin dữ liệu và thông báo lỗi phù hợp. Che hoặc loại bỏ token, mật khẩu, dữ liệu cá nhân và bí mật vận hành.
4. **Phân loại và giao xử lý.** Chọn nhóm nguyên nhân, mức độ ảnh hưởng, người hoặc nhóm sở hữu và điều kiện cần để mở khóa. Nếu chưa rõ chủ sở hữu, chỉ định người điều phối tiếp nhận.
5. **Đánh giá ảnh hưởng đến chiến dịch.** Xác định test phụ thuộc, luồng nghiệp vụ và tiêu chí phát hành bị ảnh hưởng. Quyết định test độc lập nào có thể tiếp tục và test nào cần tạm dừng.
6. **Khôi phục điều kiện tiên quyết.** Sửa cấu hình, triển khai đúng build, chuẩn bị dữ liệu, khôi phục dịch vụ hoặc xử lý quyền truy cập theo nguyên nhân đã xác minh.
7. **Xác minh điều kiện đã được khôi phục.** Chạy readiness check hoặc bước setup liên quan. Không đóng blocker chỉ vì người xử lý thông báo đã sửa; cần bằng chứng điều kiện thực tế đã sẵn sàng.
8. **Đưa test trở lại hàng đợi và thực thi lại.** Gắn lần chạy mới với baseline phù hợp, giữ liên kết đến lần bị chặn trước đó và lưu kết quả mới. Không ghi đè lịch sử của lần chạy cũ.
9. **Cập nhật báo cáo.** Ghi thời gian bị chặn, thời gian mở khóa, nguyên nhân, test được khôi phục và rủi ro còn lại. Nếu blocker chưa được giải quyết trước thời điểm quyết định phát hành, nêu rõ phạm vi chưa có kết luận.

Nếu một test bị chặn bởi test tiền điều kiện, cần xử lý từ nút phụ thuộc đầu tiên. Không chạy lặp lại hàng loạt các test phía sau khi điều kiện gốc chưa được khôi phục; việc đó chỉ tạo thêm log lỗi và làm khó phân tích.

## 5. Mô hình phụ thuộc và xác định phạm vi bị ảnh hưởng

Một test suite thường có quan hệ phụ thuộc. Test tạo tài khoản có thể là tiền điều kiện cho test đăng nhập; test tạo đơn hàng là tiền điều kiện cho test thanh toán; dịch vụ xác thực có thể là phụ thuộc chung của nhiều luồng. Khi một nút bị chặn, cần xác định các test hạ nguồn bị ảnh hưởng thay vì đánh dấu tất cả test trong suite cùng trạng thái.

Ví dụ quan hệ phụ thuộc:

```mermaid
flowchart TD
    A[Environment và build sẵn sàng] --> B[Đăng nhập và xác thực]
    B --> C[Tạo giỏ hàng]
    C --> D[Áp dụng mã giảm giá]
    D --> E[Thanh toán]
    C --> F[Lưu giỏ hàng]
    A --> G[Xem danh mục sản phẩm]
```

Nếu bước xác thực bị chặn, các test tạo giỏ hàng, áp dụng mã giảm giá, thanh toán và lưu giỏ hàng có thể bị chặn theo. Test xem danh mục sản phẩm chỉ bị ảnh hưởng nếu nó cũng cần xác thực trong cấu hình đang kiểm thử. Vì vậy, cần xác định phụ thuộc thực tế của từng test và ghi rõ lý do cho mỗi quyết định.

Có thể biểu diễn một blocker dùng chung bằng một mã sự cố, sau đó liên kết nhiều test case hoặc execution record với mã đó. Cách làm này giúp phân biệt **một nguyên nhân gốc ảnh hưởng nhiều test** với nhiều lỗi độc lập có biểu hiện tương tự.

## 6. Ghi nhận blocker và bằng chứng

Một bản ghi blocker cần đủ thông tin để người khác hiểu điều gì ngăn test chạy, ảnh hưởng đến đâu và cần điều kiện nào để tiếp tục. Tùy công cụ, các trường có thể được lưu trực tiếp trong test management system, issue tracker hoặc execution report.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Blocker ID | Mã định danh duy nhất để liên kết các bản ghi liên quan |
| Test Case ID và Test Run ID | Test và lần thực thi bị ảnh hưởng |
| Trạng thái và thời điểm | Thời điểm phát hiện, trạng thái hiện tại và lịch sử cập nhật |
| Điều kiện tiên quyết bị thiếu | Môi trường, dữ liệu, quyền, dịch vụ hoặc bước phụ thuộc chưa sẵn sàng |
| Mô tả và bằng chứng | Hành vi quan sát được, log, ảnh chụp hoặc mã phản hồi đã làm sạch thông tin nhạy cảm |
| Phạm vi ảnh hưởng | Test case, test step, luồng nghiệp vụ, môi trường và build liên quan |
| Phân loại nguyên nhân | Nhóm nguyên nhân chính và yếu tố phụ nếu có |
| Mức độ ảnh hưởng | Mức ảnh hưởng đến mục tiêu kiểm thử hoặc quyết định phát hành |
| Người xử lý | Cá nhân hoặc nhóm chịu trách nhiệm mở khóa |
| Điều kiện đóng blocker | Bằng chứng cụ thể cần có để xác nhận test có thể chạy lại |
| Liên kết liên quan | Defect, incident, deployment, change request hoặc ticket hạ tầng nếu có |

Ví dụ một bản ghi rút gọn ở dạng YAML:

```yaml
blocker:
  id: "BLK-042"
  status: "OPEN"
  detected_at: "2026-12-11T09:10:00+07:00"
  test_run_id: "QA-2026-041"
  affected_tests:
    - "TC-CHECKOUT-014"
    - "TC-PROMO-008"
  target:
    build_id: "build-1842"
    environment: "staging"
  category: "TEST_DATA"
  prerequisite: "Đơn hàng thử nghiệm ở trạng thái PENDING chưa được tạo"
  evidence: "setup-step-03.log"
  impact: "Không thể xác minh áp dụng mã giảm giá và thanh toán"
  owner: "QA Data Support"
  unblock_condition: "Tạo được đơn hàng PENDING và xác minh bằng truy vấn kiểm tra"
```

Các giá trị trong ví dụ là minh họa. Không ghi dữ liệu nhạy cảm trực tiếp vào bản ghi. Nếu bằng chứng nằm trong hệ thống có phân quyền, lưu đường dẫn hoặc mã tham chiếu để người có quyền truy cập có thể kiểm tra.

## 7. Tính kết quả thực thi khi có test bị chặn

Test bị chặn phải được thể hiện riêng trong báo cáo. Không cộng chúng vào số pass hoặc fail và cũng không âm thầm loại chúng khỏi tổng phạm vi đã cam kết. Người đọc cần thấy cả số test đã có kết luận lẫn số test chưa thể đánh giá.

Giả sử một chiến dịch có 120 test case trong phạm vi và kết quả cuối cùng được phân loại như sau:

| Trạng thái | Số lượng | Tỷ lệ trên kế hoạch |
|---|---:|---:|
| Passed | 80 | 66,7% |
| Failed | 10 | 8,3% |
| Blocked | 15 | 12,5% |
| Not Run | 10 | 8,3% |
| Inconclusive | 5 | 4,2% |
| **Tổng kế hoạch** | **120** | **100%** |

Trong ví dụ này, có 90 test cho kết luận pass hoặc fail. Pass rate trên nhóm có kết luận là:

\[
\text{Pass rate} = \frac{\text{Passed}}{\text{Passed} + \text{Failed}} \times 100\%
= \frac{80}{80+10} \times 100\% \approx 88{,}9\%
\]

Con số 88,9% chỉ mô tả tỷ lệ pass trong 90 test có kết luận. Nó không có nghĩa là 88,9% toàn bộ phạm vi đã được xác minh. Chỉ 90/120 test, tương đương 75%, có kết luận pass hoặc fail; 15 test đang bị chặn và 15 test còn lại chưa có kết luận vì Not Run hoặc Inconclusive.

Khi báo cáo, nên công bố đồng thời:

- Tổng số test trong phạm vi đã thống nhất.
- Số và tỷ lệ Passed, Failed, Blocked, Not Run, Skipped, Inconclusive hoặc Aborted theo quy ước dự án.
- Pass rate và mẫu số được sử dụng.
- Số test bị chặn trước khi bắt đầu và số test đã bắt đầu nhưng bị gián đoạn, nếu công cụ cho phép phân biệt.
- Các blocker đang mở, nhóm nguyên nhân, luồng nghiệp vụ bị ảnh hưởng và người xử lý.
- Các test rủi ro cao chưa có kết luận cùng ảnh hưởng đến quyết định phát hành.

Không nên chỉ công bố pass rate. Nếu nhiều test quan trọng bị chặn, pass rate của số test đã chạy có thể cao nhưng mức bảo đảm tổng thể vẫn thấp. Các test bị chặn cũng không nên tự động được xem là đã đạt tiêu chí hoàn tất.

## 8. Xử lý blocked trong CI/CD và kiểm thử hồi quy

Trong CI/CD, blocker có thể khiến pipeline không đủ dữ liệu để đưa ra quyết định chất lượng. Ví dụ, integration test không thể chạy vì dịch vụ phụ thuộc chưa khởi động; hoặc bộ test hồi quy không thể tạo fixture vì database test đang lỗi. Pipeline cần phân biệt lỗi của sản phẩm với lỗi hạ tầng kiểm thử và công bố trạng thái phù hợp.

Một số nguyên tắc vận hành hữu ích:

- **Kiểm tra điều kiện trước khi chạy suite.** Dùng health check, kiểm tra phiên bản, xác minh dữ liệu và kiểm tra quyền để phát hiện blocker sớm.
- **Dừng nhánh phụ thuộc khi điều kiện gốc không đạt.** Tránh tạo ra hàng loạt lỗi thứ cấp từ cùng một nguyên nhân.
- **Tiếp tục test độc lập khi an toàn.** Một dịch vụ lỗi không nhất thiết phải dừng các test không phụ thuộc vào dịch vụ đó.
- **Giữ nguyên trạng thái và log của từng lần chạy.** Khi retry sau khi khôi phục môi trường, tạo attempt hoặc execution record mới theo quy ước, không ghi đè lịch sử.
- **Đặt quality gate minh bạch.** Nếu test bắt buộc bị chặn, pipeline nên thể hiện rằng đánh giá chưa hoàn tất hoặc bị chặn theo chính sách dự án. Không biến trạng thái đó thành pass chỉ để pipeline xanh.
- **Theo dõi blocker lặp lại.** Nếu cùng một nguyên nhân thường xuyên chặn suite, tạo công việc cải thiện môi trường, dữ liệu, runner hoặc cơ chế setup thay vì chỉ xử lý thủ công từng lần.

Với kiểm thử hồi quy, cần chọn lại test theo tác động sau khi blocker được gỡ. Nếu nguyên nhân chỉ là dữ liệu bị thiếu và build không đổi, có thể chạy lại test bị ảnh hưởng cùng các test phụ thuộc. Nếu trong thời gian bị chặn có thay đổi artifact, cấu hình hoặc schema, phải đánh giá lại baseline và phạm vi hồi quy trước khi sử dụng kết quả mới.

## 9. Phân biệt blocker với flaky test

Blocked và flaky test là hai vấn đề khác nhau. Test bị chặn không thể tạo kết quả do điều kiện cần thiết chưa sẵn sàng. Flaky test là test có thể chạy nhưng cho kết quả không nhất quán giữa các lần chạy trong điều kiện được cho là tương đương, chẳng hạn lúc pass lúc fail mà không có thay đổi có chủ đích.

Một dịch vụ phụ thuộc không sẵn sàng có thể làm test bị chặn. Một dịch vụ vẫn sẵn sàng nhưng phản hồi không ổn định có thể khiến test flaky hoặc failed tùy bằng chứng và quy tắc phân loại. Retry chỉ có ý nghĩa khi test đã thực sự được thực thi và cần điều tra tính không ổn định. Retry một test chưa đủ điều kiện chạy thường chỉ lặp lại cùng blocker.

Khi điều kiện đã được khôi phục, cần ghi lại nguyên nhân và chạy lại test với dữ liệu, cấu hình và baseline phù hợp. Nếu test tiếp tục cho kết quả không nhất quán dù các điều kiện đã được kiểm soát, chuyển sang quy trình phân tích flaky test: thu thập lịch sử lần chạy, so sánh log, kiểm tra đồng bộ, trạng thái dùng chung và phụ thuộc thời gian.

## 10. Ví dụ xử lý một tình huống thực tế

Một nhóm đang chạy regression suite cho luồng đặt hàng. Test `TC-PROMO-008` xác minh khách hàng áp dụng mã giảm giá trước khi thanh toán. Test setup cần tạo một đơn hàng ở trạng thái `PENDING`, nhưng bước setup không tạo được dữ liệu vì tài khoản seed thiếu quyền ghi vào schema kiểm thử.

Nhóm xử lý như sau:

1. Kiểm tra log và xác nhận request tạo đơn hàng bị từ chối do quyền của tài khoản seed. Chưa có assertion nào của test mã giảm giá được thực hiện.
2. Đánh dấu `TC-PROMO-008` là Blocked với nguyên nhân `TEST_DATA` hoặc `ACCESS`, theo quy ước phân loại của dự án; liên kết log setup và Test Run ID.
3. Kiểm tra các test khác dùng chung tài khoản seed. Chỉ các test phụ thuộc quyền ghi schema đó mới bị ảnh hưởng; test đọc danh mục sản phẩm có thể tiếp tục nếu độc lập.
4. Giao nhóm quản lý dữ liệu kiểm thử xác minh quyền và khôi phục tài khoản seed theo quy trình cấp quyền.
5. Chạy readiness check bằng cách tạo một bản ghi thử nghiệm và xác minh trạng thái dữ liệu. Khi điều kiện đạt, đóng blocker với bằng chứng.
6. Chạy lại test mã giảm giá trong một attempt mới, giữ liên kết đến lần chạy bị chặn. Nếu test pass hoặc fail, kết quả mới được ghi theo hành vi quan sát được.
7. Báo cáo thể hiện một lần chạy trước đó bị blocked và kết quả của attempt sau khi mở khóa. Không sửa lịch sử để làm như test đã pass ngay từ lần đầu.

Ví dụ này cho thấy việc ghi nhận blocker giúp nhóm tìm đúng điểm cần xử lý, giữ nguyên tính trung thực của lịch sử thực thi và tránh làm nhiễu số liệu defect của sản phẩm.

## 11. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Đánh dấu fail khi môi trường hoặc dữ liệu chưa sẵn sàng | Tạo defect giả hoặc sai nguyên nhân | Xác minh điều kiện thực thi và assertion đã được đánh giá hay chưa |
| Bỏ test bị chặn khỏi báo cáo | Làm phạm vi có vẻ hoàn tất hơn thực tế | Báo cáo riêng số lượng, tỷ lệ và lý do blocked |
| Dùng Blocked cho mọi test chưa chạy | Không phân biệt được blocker với Not Run hoặc Skipped | Thống nhất định nghĩa và yêu cầu ghi lý do cho từng trạng thái |
| Đánh dấu toàn bộ suite bị chặn khi một phụ thuộc lỗi | Làm giảm không cần thiết phạm vi kiểm thử | Dùng quan hệ phụ thuộc để xác định đúng tập test bị ảnh hưởng |
| Đóng blocker ngay khi có thông báo đã sửa | Test có thể tiếp tục trên điều kiện vẫn chưa sẵn sàng | Yêu cầu readiness check hoặc bằng chứng xác minh trước khi đóng |
| Retry liên tục khi blocker chưa được xử lý | Tạo log trùng lặp và tiêu tốn tài nguyên CI | Khôi phục điều kiện gốc rồi mới đưa test vào hàng đợi lại |
| Ghi đè kết quả lần chạy cũ sau khi mở khóa | Mất lịch sử và không truy vết được thời gian bị chặn | Tạo attempt mới và liên kết với blocker cũ |
| Không chỉ định người xử lý hoặc điều kiện mở khóa | Blocker tồn tại lâu mà không có hành động tiếp theo | Ghi owner, hạn xử lý theo mức độ ảnh hưởng và tiêu chí đóng rõ ràng |

## 12. Checklist nhận diện và báo cáo test bị chặn

- [ ] Đã xác định test chưa thể bắt đầu hoặc không thể tiếp tục do điều kiện nào.
- [ ] Đã kiểm tra xem có assertion fail rõ ràng nào cần giữ lại hay không.
- [ ] Đã phân biệt Blocked với Failed, Not Run, Skipped, Inconclusive và Aborted.
- [ ] Đã xác định build, môi trường, dữ liệu và phụ thuộc liên quan.
- [ ] Đã ghi Blocker ID, Test Case ID, Test Run ID và thời điểm phát hiện.
- [ ] Đã lưu log hoặc bằng chứng cần thiết, đồng thời loại bỏ thông tin nhạy cảm.
- [ ] Đã xác định các test và luồng nghiệp vụ bị ảnh hưởng theo quan hệ phụ thuộc.
- [ ] Đã phân loại nguyên nhân và chỉ định người hoặc nhóm xử lý.
- [ ] Đã nêu điều kiện cụ thể để xác nhận blocker được gỡ.
- [ ] Đã xác minh điều kiện sẵn sàng trước khi chạy lại.
- [ ] Đã tạo lần chạy mới và giữ lịch sử của lần bị chặn.
- [ ] Đã đưa số liệu blocked vào báo cáo và nêu rõ ảnh hưởng đến phạm vi chưa có kết luận.

Nhận diện test bị chặn trước khi tính kết quả giúp nhóm phân biệt điều chưa thể kiểm tra với hành vi đã được kiểm tra và cho kết quả sai. Khi trạng thái, nguyên nhân, bằng chứng và quan hệ phụ thuộc được ghi nhận nhất quán, nhóm có thể xử lý blocker đúng nơi, khôi phục kiểm thử có kiểm soát và đưa ra báo cáo phản ánh chính xác mức độ bảo đảm của đợt kiểm thử.
