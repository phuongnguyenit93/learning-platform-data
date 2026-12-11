# Xử lý lần chạy bị ngắt hoặc hoàn thành một phần

Một đợt kiểm thử có thể dừng trước khi hoàn tất vì pipeline bị hủy, máy chạy test mất kết nối, tiến trình hết thời gian, môi trường gặp sự cố hoặc có người chủ động dừng. Cũng có trường hợp một phần test đã chạy xong nhưng các test còn lại chưa được thực thi. Khi đó, nhóm cần xác định chính xác phần kết quả nào còn đáng tin cậy, phần nào chưa rõ trạng thái và cách tiếp tục kiểm thử mà không làm mất bằng chứng.

Xử lý đúng một lần chạy không hoàn chỉnh gồm ba việc liên tiếp: **bảo toàn dữ liệu của lần chạy ban đầu, xác định trạng thái từng test và phục hồi có kiểm soát**. Mục tiêu là hoàn thành phạm vi kiểm thử đã định, giữ khả năng truy vết và tránh biến test chưa chạy hoặc đang chạy dở thành kết quả đạt.

## 1. Phân biệt trạng thái của lần chạy và trạng thái của từng test

Trước khi xử lý, cần tách trạng thái tổng thể của đợt chạy khỏi trạng thái của từng test case. Một pipeline có thể bị hủy trong khi nhiều test đã `PASS`; ngược lại, pipeline báo hoàn thành nhưng một số test bị đánh dấu `SKIP` hoặc `BLOCKED`.

**Trạng thái lần chạy (run-level status)** mô tả tình trạng của toàn bộ đợt thực thi. Các tên cụ thể tùy test runner hoặc CI platform, nhưng thường có ý nghĩa tương tự:

| Trạng thái lần chạy | Ý nghĩa |
| --- | --- |
| `COMPLETED` / `SUCCESS` | Bộ test được chọn đã kết thúc theo cấu hình chạy; vẫn cần xem trạng thái từng test và tiêu chí kết thúc |
| `FAILED` | Lần chạy kết thúc nhưng có lỗi làm lần chạy không đạt, có thể do test hoặc hạ tầng |
| `CANCELLED` | Lần chạy bị người dùng hoặc hệ thống chủ động hủy |
| `TIMED_OUT` | Vượt quá giới hạn thời gian được cấu hình |
| `INTERRUPTED` / `ABORTED` | Tiến trình hoặc worker dừng bất thường trước khi hoàn tất |
| `PARTIAL` / `INCOMPLETE` | Chỉ một phần phạm vi dự kiến có kết quả cuối cùng |

**Trạng thái test case (test-level status)** cho biết điều gì đã xảy ra với từng trường hợp:

| Trạng thái test | Cách hiểu khi đánh giá |
| --- | --- |
| `PASS` | Test đã thực thi và mọi điều kiện xác minh đều đạt |
| `FAIL` | Test đã thực thi và có bằng chứng hành vi không đáp ứng kết quả mong đợi |
| `SKIPPED` / `NOT RUN` | Test chưa được thực thi theo cấu hình hoặc chưa đến lượt |
| `BLOCKED` | Không thể đánh giá do thiếu điều kiện, dữ liệu, quyền hoặc phụ thuộc |
| `ABORTED` / `INTERRUPTED` | Test đã bắt đầu nhưng không có kết quả cuối cùng do bị ngắt |
| `ERROR` | Test runner hoặc quá trình chuẩn bị gặp lỗi khiến test không thể chạy bình thường |
| `UNKNOWN` | Không đủ dữ liệu để xác định test đã bắt đầu, kết thúc hay tạo tác động gì |

Không nên gộp mọi trường hợp không có `PASS` thành `FAIL`. `FAIL` là kết luận về hành vi được kiểm tra; `ABORTED`, `BLOCKED`, `ERROR` và `NOT RUN` mô tả các tình huống khác nhau, cần cách xử lý khác nhau. Tương tự, trạng thái tổng thể `FAILED` không có nghĩa mọi test đều thất bại.

## 2. Vì sao một lần chạy có thể bị ngắt hoặc chỉ hoàn thành một phần?

Nhận diện đúng nguyên nhân giúp chọn cách phục hồi và ngăn sự cố lặp lại. Những nhóm nguyên nhân phổ biến gồm:

- **Hủy có chủ đích:** người vận hành dừng pipeline vì phát hiện cấu hình sai, build không phù hợp, rủi ro môi trường hoặc cần giải phóng tài nguyên.
- **Hết thời gian:** job, test case hoặc toàn bộ pipeline vượt timeout. Timeout có thể đến từ giới hạn của CI, test runner, lệnh gọi API hoặc thao tác chờ trong test.
- **Worker hoặc agent gặp sự cố:** máy chạy test khởi động lại, tiến trình bị kill, container bị thu hồi hoặc worker mất kết nối với bộ điều phối.
- **Môi trường kiểm thử không ổn định:** dịch vụ phụ thuộc ngừng hoạt động, cơ sở dữ liệu không truy cập được, mạng gián đoạn hoặc tài nguyên dùng chung cạn kiệt.
- **Lỗi trong cơ chế điều phối:** một shard không được tạo, job phụ thuộc không khởi chạy, hàng đợi bị lỗi hoặc pipeline kết thúc trước khi nhận đủ báo cáo.
- **Lỗi trong test hoặc script:** tiến trình bị treo, vòng lặp không kết thúc, cleanup bị lỗi hoặc script làm dừng runner.

Một số nguyên nhân chỉ ảnh hưởng đến một worker; một số nguyên nhân làm mất hiệu lực toàn bộ môi trường. Vì vậy, cần xác định phạm vi ảnh hưởng trước khi quyết định giữ lại kết quả đã có.

## 3. Bảo toàn bằng chứng ngay khi phát hiện gián đoạn

Khi phát hiện lần chạy không hoàn chỉnh, ưu tiên đầu tiên là lưu trạng thái hiện có. Không xóa workspace, log, container, dữ liệu hoặc báo cáo trước khi thu thập những thông tin cần thiết để điều tra.

Thông tin nên được giữ lại gồm:

1. **Định danh lần chạy:** run ID, pipeline/job ID, shard hoặc worker ID, thời điểm bắt đầu và thời điểm bị ngắt.
2. **Phiên bản được kiểm thử:** commit, build number, artifact hoặc image digest và phiên bản test suite.
3. **Cấu hình thực thi:** môi trường, biến cấu hình không bí mật, feature flag, phiên bản runtime, lệnh chạy, bộ lọc test và giới hạn timeout.
4. **Tiến độ test:** danh sách test dự kiến, test đã bắt đầu, test có kết quả cuối cùng, test chưa chạy và test chưa xác định được trạng thái.
5. **Bằng chứng:** log runner, log ứng dụng, báo cáo XML/JSON, ảnh chụp, trace, request/response và thông tin lỗi từ CI platform.
6. **Trạng thái môi trường và dữ liệu:** tình trạng dịch vụ phụ thuộc, mã seed hoặc fixture, tài nguyên đang được sử dụng và các tác động dữ liệu có thể chưa được hoàn nguyên.

Nên lưu các artifact theo run ID và giữ nguyên bản gốc. Nếu cần chuyển đổi định dạng hoặc tổng hợp báo cáo, tạo bản dẫn xuất có liên kết tới artifact nguồn. Không ghi đè báo cáo cũ bằng kết quả retry vì sẽ làm mất diễn biến của lần chạy ban đầu.

Một bản ghi sự cố ngắn nên cho biết ai hoặc thành phần nào phát hiện gián đoạn, dấu hiệu quan sát được, phạm vi bị ảnh hưởng, hành động đã thực hiện và thời điểm. Bản ghi này giúp người tiếp nhận tiếp tục xử lý mà không phải suy đoán trạng thái từ một thông báo lỗi rời rạc.

## 4. Đối soát trạng thái từng test trước khi phục hồi

Sau khi bảo toàn artifact, đối chiếu danh sách test dự kiến với báo cáo thực thi. Không chỉ dựa vào số lượng test pass/fail ở phần tổng kết; cần xác định trạng thái của từng test bằng ID ổn định.

Có thể lập bảng đối soát như sau:

| Nhóm test | Bằng chứng cần tìm | Hướng xử lý ban đầu |
| --- | --- | --- |
| Đã có `PASS` hoặc `FAIL` cuối cùng | Kết quả assertion, log và thời điểm hoàn tất | Giữ kết quả nếu điều kiện thực thi vẫn còn hợp lệ |
| Đã bắt đầu nhưng bị ngắt | Log bước cuối, trace, trạng thái dữ liệu và cleanup | Đánh dấu chưa có kết luận; xác minh tác động trước khi chạy lại |
| Chưa bắt đầu | Không có sự kiện bắt đầu hoặc kết quả | Đưa vào phạm vi cần thực thi |
| Bị `BLOCKED` hoặc `ERROR` | Lỗi môi trường, chuẩn bị, quyền hoặc runner | Khắc phục nguyên nhân rồi chạy lại theo phạm vi phù hợp |
| Không xác định được trạng thái | Artifact thiếu hoặc không nhất quán | Điều tra; nếu không thể chứng minh kết quả hợp lệ, coi là chưa được xác minh |

Đối soát cần tính đến test chạy song song. Một worker có thể hoàn tất test nhưng chưa kịp gửi báo cáo về bộ điều phối trước khi bị ngắt. Ngược lại, log có thể ghi nhận test bắt đầu nhưng tiến trình đã dừng trước assertion cuối. Vì vậy, hãy đối chiếu báo cáo runner với log của worker, timestamp và bằng chứng phía ứng dụng khi có thể.

Nếu một test bị ngắt giữa chừng, không thể kết luận `PASS` chỉ vì một số bước trước đó đã thành công. Chỉ đánh dấu `PASS` khi mọi điều kiện xác minh cần thiết đã được thực hiện và có bằng chứng cuối cùng.

## 5. Chọn tiếp tục, chạy lại hay khởi động lại toàn bộ

Không phải lần chạy nào cũng nên được phục hồi theo cùng một cách. Quyết định phụ thuộc vào khả năng tiếp tục của test runner, tính ổn định của môi trường, mức độ độc lập của test và khả năng chứng minh các kết quả đã có còn hợp lệ.

### Tiếp tục từ điểm dừng (resume)

Chọn resume khi công cụ hỗ trợ checkpoint hoặc phân phối test có thể tiếp tục an toàn, trạng thái môi trường còn nguyên và các test đã hoàn tất có thể được nhận diện chính xác. Resume phù hợp với bộ test dài, test được chia shard độc lập hoặc quy trình có lưu trạng thái tiến độ.

Trước khi resume, xác nhận checkpoint thuộc đúng build, test suite và cấu hình ban đầu. Kiểm tra worker còn hoạt động, dữ liệu không bị thay đổi ngoài dự kiến và các test đang dở có thể được khôi phục. Nếu runner không hỗ trợ tiếp tục một test đang chạy dở, cần đưa test đó vào nhóm phải chạy lại.

### Chạy lại phần chưa hoàn tất (targeted rerun)

Chọn targeted rerun khi có thể xác định chính xác test nào chưa chạy, bị ngắt hoặc không có kết quả đáng tin cậy. Chỉ định test bằng ID hoặc bộ lọc ổn định, ghi rõ run ID nguồn và tạo run ID mới cho lần chạy phục hồi.

Các test đã có kết quả cuối cùng có thể được giữ lại khi build, test code, cấu hình, dữ liệu và môi trường đáp ứng điều kiện tương đương đã định. Nếu một trong các điều kiện này thay đổi theo cách có thể ảnh hưởng kết quả, cần chạy lại cả những test liên quan đã từng pass.

### Khởi động lại toàn bộ (full rerun)

Chọn full rerun khi không thể xác định đáng tin cậy trạng thái từng test, môi trường đã bị thay đổi đáng kể, dữ liệu dùng chung bị hỏng hoặc bộ test phụ thuộc chặt chẽ vào thứ tự thực thi. Cũng nên cân nhắc full rerun khi runner không hỗ trợ resume và chi phí đối soát lớn hơn chi phí chạy lại.

Trước khi chạy lại toàn bộ, xử lý nguyên nhân gián đoạn, tạo môi trường hoặc baseline dữ liệu sạch và giữ lại run ID cũ để phục vụ điều tra. Full rerun tạo một lần chạy mới; không xóa lịch sử lần chạy trước.

### Bảng quyết định nhanh

| Điều kiện quan sát | Hướng xử lý phù hợp |
| --- | --- |
| Có checkpoint hợp lệ, môi trường còn nguyên, runner hỗ trợ resume | Tiếp tục từ checkpoint và xác minh các test đang dở |
| Xác định rõ test chưa chạy hoặc chưa có kết luận, các kết quả khác còn hợp lệ | Chạy lại có chọn lọc |
| Mất báo cáo, không đối soát được test hoặc trạng thái môi trường không rõ | Tạo baseline mới và chạy lại toàn bộ phạm vi cần xác minh |
| Nguyên nhân là defect sản phẩm đã tái hiện được | Giữ bằng chứng, tạo defect và thực hiện retest sau khi sửa |
| Nguyên nhân là hạ tầng hoặc cấu hình | Khôi phục hạ tầng/cấu hình, kiểm tra sức khỏe rồi chạy lại phần bị ảnh hưởng |

## 6. Xử lý test đang chạy dở và tác động phụ

Test bị ngắt có thể đã tạo dữ liệu hoặc kích hoạt hành động trước khi tiến trình dừng. Chạy lại ngay mà không kiểm tra trạng thái có thể tạo bản ghi trùng, gửi thông báo hai lần, trừ tồn kho nhiều lần hoặc làm thay đổi dữ liệu mà test khác đang sử dụng.

Trước khi chạy lại một test đang dở, hãy xác định:

- Test đã gửi request hoặc thực hiện thao tác ghi dữ liệu nào chưa?
- Hệ thống đã xử lý thao tác đó hoàn tất hay mới nhận một phần?
- Cleanup hoặc teardown đã chạy chưa, và có thành công không?
- Dữ liệu hiện tại có còn đúng tiền điều kiện của test không?
- Test có thể chạy lặp an toàn không, hoặc có cần tạo dữ liệu mới?

Với thao tác có tác động phụ, nên thiết kế test theo hướng có thể lặp an toàn. Có thể dùng mã giao dịch hoặc idempotency key riêng cho từng lần thực thi, dữ liệu được cô lập theo test, transaction rollback khi phù hợp, hoặc API dọn dẹp có kiểm soát. Tuy nhiên, không nên mặc định mọi thao tác đều idempotent; cần kiểm tra hành vi thực tế của hệ thống trước khi retry.

Nếu không thể xác định thao tác trước đó đã được xử lý hay chưa, hãy truy vấn trạng thái hệ thống hoặc đối soát dữ liệu trước. Khi cần, khôi phục baseline hoặc tạo bộ dữ liệu mới rồi mới thực hiện lại. Ghi lại thao tác khôi phục để người đánh giá hiểu được điều kiện của lần chạy sau.

Ví dụ, một test tạo đơn hàng và gửi yêu cầu thanh toán bị ngắt sau khi gửi request nhưng trước khi nhận response. Hệ thống có thể đã tạo đơn hàng dù test runner không nhận được phản hồi. Nếu gửi lại cùng yêu cầu mà không có cơ chế chống trùng, test có thể tạo đơn thứ hai. Cách xử lý là tìm đơn hàng theo correlation ID hoặc idempotency key của lần thực thi, xác minh trạng thái hiện tại, sau đó quyết định tiếp tục kiểm tra đơn cũ hay tạo dữ liệu mới.

## 7. Phục hồi môi trường và dữ liệu trước khi chạy tiếp

Sau khi xác định phạm vi test cần chạy lại, kiểm tra môi trường đã trở về trạng thái có thể kiểm soát. Việc phục hồi có thể bao gồm:

1. Khởi động lại worker, container hoặc dịch vụ bị lỗi theo quy trình của môi trường.
2. Xác nhận kết nối cơ sở dữ liệu, hàng đợi, API và các dịch vụ phụ thuộc.
3. Kiểm tra cấu hình, secret reference, feature flag và phiên bản artifact vẫn khớp với lần chạy dự kiến.
4. Đối soát hoặc tạo lại dữ liệu test; dọn các bản ghi dở dang theo đúng quy tắc nghiệp vụ.
5. Kiểm tra quyền truy cập, dung lượng, CPU, bộ nhớ và giới hạn kết nối cần thiết.
6. Chạy smoke test hoặc health check để xác nhận môi trường đã sẵn sàng.

Không nên dùng cùng một bộ dữ liệu cho nhiều worker nếu các test có thể ghi đè lẫn nhau. Với test chạy song song, mỗi worker nên có namespace, tenant, tài khoản hoặc bộ dữ liệu riêng; nếu phải dùng tài nguyên chung, cần có cơ chế khóa hoặc điều phối phù hợp.

Khi môi trường đã được dựng lại hoặc reset, cần ghi nhận điều đó. Kết quả pass trước khi reset chỉ được tái sử dụng nếu quy tắc kiểm thử cho phép và có căn cứ cho thấy việc reset không làm thay đổi điều kiện liên quan. Nếu không chắc chắn, chạy lại test chịu ảnh hưởng.

## 8. Tổ chức retry và chạy lại trong CI/CD

Retry tự động hữu ích khi lỗi có tính tạm thời, chẳng hạn worker mất kết nối trong thời gian ngắn. Tuy nhiên, retry cần có giới hạn và ghi lại từng attempt. Không nên cấu hình retry vô hạn hoặc chỉ công bố kết quả cuối cùng mà bỏ qua thất bại ban đầu.

Một mô hình quản lý kết quả nên phân biệt **test case**, **lần thử (attempt)** và **lần chạy (run)**:

```text
Test case: PAY-012
  Run: build-8421
    Attempt 1: INTERRUPTED (worker mất kết nối)
    Attempt 2: PASS (sau khi khôi phục worker và dữ liệu)
```

Trong ví dụ này, kết quả cuối cùng của test có thể là `PASS` theo chính sách tổng hợp đã công bố, nhưng lịch sử vẫn phải thể hiện attempt đầu bị ngắt. Nếu attempt đầu có bằng chứng defect sản phẩm, attempt sau pass không được tự động xóa bỏ phát hiện đó; nhóm cần điều tra sự khác biệt.

Khi thiết kế pipeline, nên:

- Dùng timeout riêng cho test case, job và toàn pipeline; chọn giá trị dựa trên thời gian thực tế và ngưỡng vận hành.
- Đảm bảo luôn xuất artifact trong bước cleanup hoặc cơ chế `finally` khi có thể, kể cả khi test thất bại hoặc bị hủy.
- Lưu run ID, attempt ID, shard ID và test ID trong báo cáo để tổng hợp chính xác.
- Tách retry do hạ tầng khỏi retry do test thất bại về nghiệp vụ; hai loại này có ý nghĩa khác nhau.
- Giới hạn số lần retry, ghi nguyên nhân và theo dõi test thường xuyên cần retry.
- Không cho phép bước tổng hợp đánh dấu pipeline đạt nếu còn test bắt buộc ở trạng thái chưa chạy, bị chặn hoặc chưa xác định.

Nếu dùng test sharding, bộ tổng hợp phải kiểm tra tất cả shard dự kiến đã gửi báo cáo. Một shard mất kết nối không được hiểu là shard không có test cần chạy. Báo cáo tổng thể cần cho thấy shard nào hoàn tất, shard nào lỗi và test nào chưa có kết quả.

## 9. Tổng hợp kết quả giữa lần chạy ban đầu và lần phục hồi

Sau khi các test cần thiết đã được tiếp tục hoặc chạy lại, tạo báo cáo tổng hợp có liên kết tới lần chạy nguồn và các lần chạy phục hồi. Việc tổng hợp nên dùng test ID ổn định, không chỉ dựa vào tên hiển thị hoặc vị trí trong log.

Báo cáo nên thể hiện tối thiểu:

- Phạm vi test dự kiến của đợt kiểm thử.
- Số test có kết quả cuối cùng trong lần chạy ban đầu.
- Số test bị ngắt, chưa chạy, bị chặn hoặc chưa xác định.
- Danh sách run ID/attempt ID đã dùng để phục hồi.
- Kết quả cuối cùng của từng test và lịch sử các attempt liên quan.
- Các test được giữ lại từ lần chạy trước và lý do chúng còn hợp lệ.
- Những thay đổi về build, môi trường, cấu hình hoặc dữ liệu giữa các lần chạy.
- Artifact, defect và quyết định còn mở.

Ví dụ, một bộ hồi quy dự kiến có 100 test. Lần chạy đầu hoàn tất 40 test, trong đó 38 `PASS` và 2 `FAIL`; worker bị mất kết nối khi test thứ 41 đang chạy. Còn 59 test chưa bắt đầu. Sau khi đối soát, test thứ 41 được xác định đã gửi request tạo dữ liệu nhưng chưa có kết quả xác minh cuối cùng. Nhóm kiểm tra dữ liệu theo correlation ID, khôi phục tiền điều kiện rồi chạy lại test 41 và 59 test chưa bắt đầu.

Nếu build, cấu hình và môi trường của 40 test đã hoàn tất vẫn hợp lệ, có thể giữ lại kết quả đó trong báo cáo tổng hợp. Hai test `FAIL` ban đầu vẫn phải được giữ và phân tích; không biến chúng thành pass chỉ vì lần chạy phục hồi chỉ chạy các test còn thiếu. Khi toàn bộ 100 test đã có trạng thái được giải thích, nhóm mới đánh giá tiêu chí kết thúc của đợt kiểm thử.

## 10. Đánh giá mức độ hoàn tất sau phục hồi

Một lần chạy phục hồi kết thúc không đồng nghĩa đợt kiểm thử đã hoàn tất. Hãy đối chiếu kết quả tổng hợp với phạm vi và tiêu chí kết thúc đã xác định trước đó.

Các câu hỏi cần trả lời gồm:

1. Tất cả test bắt buộc đã có kết quả cuối cùng hoặc quyết định xử lý được ghi nhận chưa?
2. Có test nào chỉ có một phần bằng chứng hoặc chưa xác định được trạng thái không?
3. Các kết quả giữ lại từ lần chạy cũ có cùng build, cấu hình và điều kiện cần thiết không?
4. Các test bị ngắt đã được kiểm tra tác động phụ và tiền điều kiện trước khi chạy lại chưa?
5. Defect đã xác nhận, lỗi môi trường và flaky test đã được phân loại riêng chưa?
6. Báo cáo có liên kết đầy đủ tới run ID, attempt, log và artifact không?
7. Các tiêu chí vào/ra và ngưỡng rủi ro có đạt không?

Nếu vẫn còn test `BLOCKED`, `NOT RUN`, `ABORTED` hoặc `UNKNOWN`, báo cáo phải nêu rõ phạm vi và lý do. Người chịu trách nhiệm phát hành hoặc chủ sở hữu chất lượng có thể quyết định chấp nhận rủi ro theo quy trình của tổ chức, nhưng quyết định đó cần được ghi lại. Không tự chuyển các trạng thái chưa xác minh thành `PASS` để làm đẹp tỷ lệ.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chạy lại toàn bộ mà không lưu log lần đầu | Mất bằng chứng về nguyên nhân gián đoạn và kết quả ban đầu | Lưu artifact, run ID và tiến độ trước khi phục hồi |
| Đánh dấu test đang chạy dở là `FAIL` hoặc `PASS` ngay lập tức | Phân loại sai giữa defect và gián đoạn | Để trạng thái chưa kết luận cho tới khi có bằng chứng đủ |
| Retry thao tác ghi dữ liệu mà không đối soát | Tạo bản ghi hoặc tác động trùng lặp | Kiểm tra trạng thái, dùng dữ liệu cô lập và cơ chế chống trùng phù hợp |
| Chỉ nhìn tỷ lệ pass của lần chạy cuối | Che khuất test chưa chạy hoặc thất bại ở attempt trước | Tổng hợp theo test ID và giữ lịch sử attempt |
| Dùng kết quả cũ sau khi đổi build hoặc reset môi trường | Ghép các kết quả không cùng điều kiện | Đánh giá tính tương đương và chạy lại test bị ảnh hưởng |
| Retry vô hạn để pipeline cuối cùng chuyển xanh | Che giấu flaky test và lỗi hạ tầng kéo dài | Giới hạn retry, ghi nguyên nhân và theo dõi xu hướng |
| Coi pipeline kết thúc là toàn bộ test đã hoàn tất | Bỏ sót shard hoặc test chưa được điều phối | Đối soát danh sách test dự kiến với báo cáo của từng shard |

## 12. Checklist vận hành một lần chạy không hoàn chỉnh

Trước khi đóng sự cố, người vận hành có thể dùng checklist sau:

- [ ] Đã lưu run ID, attempt ID, build, cấu hình và thời điểm gián đoạn.
- [ ] Đã bảo toàn log, báo cáo, trace và artifact của lần chạy ban đầu.
- [ ] Đã đối soát danh sách test dự kiến với trạng thái từng test và từng shard.
- [ ] Đã phân biệt test `FAIL` với test bị ngắt, bị chặn, chưa chạy hoặc chưa xác định.
- [ ] Đã xác định nguyên nhân và phạm vi ảnh hưởng của sự cố.
- [ ] Đã kiểm tra dữ liệu, cleanup và tác động phụ của test đang chạy dở.
- [ ] Đã chọn resume, targeted rerun hoặc full rerun dựa trên bằng chứng.
- [ ] Đã kiểm tra sức khỏe môi trường và tiền điều kiện trước khi chạy tiếp.
- [ ] Đã giữ lịch sử các attempt và liên kết kết quả phục hồi với run nguồn.
- [ ] Đã đánh giá lại phạm vi, defect, rủi ro và tiêu chí kết thúc.

Xử lý một lần chạy bị ngắt là một phần của vận hành kiểm thử, vì kết quả chỉ có giá trị khi biết test nào thực sự được thực thi, trong điều kiện nào và bằng chứng nào hỗ trợ kết luận. Bảo toàn lịch sử, đối soát từng test, phục hồi môi trường có kiểm soát và tổng hợp theo định danh ổn định giúp nhóm tiếp tục công việc an toàn, tái lập được và truy vết được trong CI/CD.
