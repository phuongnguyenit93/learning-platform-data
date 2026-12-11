# Đánh giá tăng tốc cùng với độ ổn định và mức tiêu thụ tài nguyên

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhóm kỹ thuật tổ chức và vận hành các đợt kiểm thử từ chuẩn bị môi trường, dữ liệu, cấu hình đến thực thi, thu thập bằng chứng, phân tích thất bại và bảo trì test suite. Khi chuyển một test suite sang chạy song song, mục tiêu là rút ngắn thời gian phản hồi của CI/CD mà vẫn giữ kết quả đáng tin cậy, có thể tái lập và truy vết. Vì vậy, đánh giá một cấu hình song song phải xem xét đồng thời **tốc độ**, **độ ổn định** và **tài nguyên tiêu thụ**.

Một cấu hình hoàn thành nhanh hơn nhưng tạo ra lỗi chập chờn, tranh chấp dữ liệu hoặc làm cạn bộ nhớ của runner không phải là một cải tiến tốt. Kết quả đánh giá cần trả lời được ba câu hỏi: thời gian được rút ngắn bao nhiêu, chất lượng và tính lặp lại của kết quả có được giữ vững không, và chi phí tài nguyên tăng thêm có nằm trong giới hạn vận hành không?

## 1. Vì sao phải đánh giá cả ba khía cạnh?

Chạy song song chia test suite thành nhiều nhóm và thực thi trên nhiều worker. Khi các nhóm độc lập, tổng thời gian chờ có thể giảm đáng kể. Tuy nhiên, số worker tăng cũng làm tăng số tiến trình, container, kết nối cơ sở dữ liệu, yêu cầu mạng và vùng dữ liệu tạm thời. Nếu các test cùng sửa một bản ghi, dùng chung thư mục, cổng mạng hoặc tài khoản, lịch chạy khác nhau có thể tạo ra kết quả khác nhau.

Ba khía cạnh liên hệ với nhau:

- **Tốc độ** cho biết thời gian thực thi hoặc thời gian pipeline giảm được bao nhiêu.
- **Độ ổn định** cho biết cùng một commit và cấu hình có tạo ra kết quả nhất quán qua nhiều lần chạy hay không.
- **Tài nguyên** cho biết CPU, bộ nhớ, I/O, kết nối dịch vụ và chi phí runner cần để đạt được tốc độ đó.

Không nên gộp cả ba thành một điểm số duy nhất ngay từ đầu. Một điểm tốc độ cao có thể che khuất tỷ lệ thất bại tăng. Hãy dùng độ ổn định và giới hạn tài nguyên làm điều kiện chấp nhận, sau đó mới chọn cấu hình có hiệu quả thời gian và chi phí phù hợp.

## 2. Chỉ số cần thu thập

### 2.1. Tốc độ và hiệu quả song song

Gọi T₁ là thời gian chạy test suite ở chế độ tuần tự, Tₚ là thời gian chạy khi có p worker. Đo cùng một phạm vi test và cùng cách tính thời gian ở mọi cấu hình.

**Hệ số tăng tốc (speedup)**:

S(p) = T₁ / Tₚ

S(p) = 2 nghĩa là cấu hình p worker hoàn thành trong một nửa thời gian của cấu hình tuần tự. Hệ số này chỉ có ý nghĩa khi hai lần đo có cùng phạm vi công việc và điều kiện so sánh.

**Hiệu suất sử dụng worker (parallel efficiency)**:

E(p) = S(p) / p

Hiệu suất giúp nhận ra việc tăng worker có đem lại mức tăng tốc tương xứng hay không. Nếu số worker tăng gấp đôi nhưng thời gian gần như không đổi, phần tài nguyên bổ sung có thể đang chờ khóa, chờ cơ sở dữ liệu hoặc tranh chấp CPU.

Có thể đo thêm thông lượng, chẳng hạn số test hoàn thành mỗi phút, nhưng không nên dùng riêng số lượng test để so sánh các suite có thời lượng test rất khác nhau. Với pipeline thực tế, cần ghi cả thời gian thực thi và thời gian từ lúc job được xếp hàng đến khi có kết quả; hai số này giúp phân biệt nút thắt trong test với tình trạng thiếu runner hoặc chờ tài nguyên CI.

### 2.2. Độ ổn định và khả năng tái lập

Một lần chạy thành công chưa đủ chứng minh cấu hình ổn định. Hãy lặp lại cùng một cấu hình trên cùng commit và ghi lại:

- **Tỷ lệ chạy sạch**: số lần toàn bộ suite đạt ngay lần chạy đầu tiên chia cho tổng số lần chạy hợp lệ.
- **Tỷ lệ test chập chờn (flaky)**: tỷ lệ test có kết quả không nhất quán giữa các lần chạy tương đương. Chỉ gọi một test là flaky khi có bằng chứng về tính không xác định; một lỗi sản phẩm tái hiện ổn định vẫn là defect, không phải flaky test.
- **Độ biến thiên thời gian**: độ lệch chuẩn hoặc hệ số biến thiên của thời gian chạy. Hệ số biến thiên được tính bằng độ lệch chuẩn chia cho thời gian trung bình; giá trị lớn cho thấy thời gian khó dự đoán.
- **Tính nhất quán của bằng chứng**: log, report, seed dữ liệu, phiên bản môi trường và cấu hình worker có đủ để tái hiện và truy vết một lần chạy hay không.

Luôn lưu kết quả lần thử đầu tiên và kết quả retry riêng biệt. Retry có thể giúp chẩn đoán, nhưng nếu chỉ hiển thị kết quả cuối cùng thì một test lỗi chập chờn có thể bị che đi và pipeline trông ổn định hơn thực tế.

### 2.3. Mức tiêu thụ tài nguyên

Thu thập cả mức đỉnh và mức sử dụng trong suốt lần chạy:

| Nhóm tài nguyên | Chỉ số nên ghi | Dấu hiệu cần điều tra |
|---|---|---|
| CPU | Mức sử dụng trung bình/đỉnh, CPU time | CPU bão hòa, worker tranh chấp hoặc tăng worker nhưng thông lượng không tăng |
| Bộ nhớ | RAM trung bình/đỉnh, bộ nhớ theo worker | Gần giới hạn runner, tăng swap, tiến trình bị kill |
| Đĩa và I/O | Dung lượng tạm, tốc độ đọc/ghi, thời gian chờ I/O | Log hoặc artifact lớn, nhiều worker ghi cùng vị trí |
| Mạng và dịch vụ | Lưu lượng, độ trễ, số request, lỗi giới hạn tốc độ | API hoặc dịch vụ kiểm thử trở thành nút thắt |
| Cơ sở dữ liệu | Kết nối đồng thời, truy vấn chậm, lock và deadlock | Pool cạn, dữ liệu dùng chung, tranh chấp khóa |
| CI runner | Số runner, thời gian chờ, phút runner và chi phí | Thời gian job giảm nhưng chi phí hoặc hàng đợi tăng mạnh |

Phân biệt **mức đỉnh** với **tổng tiêu thụ**. Một job có thể chạy nhanh hơn nhưng dùng nhiều CPU time hoặc RAM hơn. Khi cần so sánh chi phí, hãy ghi thêm CPU core-minutes, thời gian giữ bộ nhớ (GB-minutes), phút runner hoặc đơn vị chi phí tương ứng với nền tảng CI đang dùng.

## 3. Thiết kế phép đo công bằng và có thể lặp lại

Một phép đo tốt phải kiểm soát các yếu tố có thể làm sai lệch kết quả.

1. **Cố định phạm vi kiểm thử.** Dùng cùng commit, cùng danh sách test, cùng phiên bản runtime, dependency, cấu hình và dữ liệu đầu vào. Ghi rõ test bị bỏ qua hoặc bị retry.
2. **Chuẩn hóa môi trường.** Dùng runner có cùng loại CPU, RAM và giới hạn tài nguyên. Ghi lại trạng thái cache, dịch vụ phụ trợ và tải nền. Nếu muốn đánh giá cả cold cache và warm cache, đo thành hai nhóm riêng.
3. **Chọn các mức song song đại diện.** Bắt đầu với p = 1 làm baseline, sau đó thử các mức như p = 2, 4 và 8 tùy số lõi, bộ nhớ và giới hạn dịch vụ. Không mặc định số worker càng lớn càng tốt.
4. **Lặp lại nhiều lần.** Có thể chạy ít nhất 10 lần để sàng lọc ban đầu; với suite quan trọng hoặc quyết định phát hành, nên tăng số lần lặp, thường là 20–30 lần hoặc theo yêu cầu thống kê của nhóm. Đây là mức tham khảo, không thay thế việc xác định độ tin cậy cần thiết.
5. **Giảm ảnh hưởng của thời điểm chạy.** Xen kẽ hoặc xáo trộn thứ tự thử các mức worker để tránh việc một cấu hình luôn được đo lúc hệ thống rảnh còn cấu hình khác luôn chịu tải nền.
6. **Giữ lại bằng chứng.** Lưu thời gian bắt đầu/kết thúc, commit, cấu hình, seed, kết quả từng test, log, retry, số worker, chỉ số tài nguyên và thông tin runner. Gắn chúng với cùng một mã lần chạy.

Nếu môi trường CI thay đổi giữa các lần đo, chẳng hạn runner bị nâng cấp hoặc cơ sở dữ liệu dùng chung chịu tải đột biến, hãy đánh dấu lần đo đó và quyết định có cần chạy lại hay không. Không âm thầm loại bỏ một kết quả bất lợi mà không ghi lý do.

## 4. Kiểm tra điều kiện cô lập trước khi tăng worker

Độ ổn định khi chạy song song phụ thuộc trực tiếp vào mức độ độc lập của test. Trước khi quy lỗi cho bộ lập lịch, hãy kiểm tra các vùng chia sẻ sau:

| Vùng có thể xung đột | Cách tạo cô lập |
|---|---|
| Dữ liệu cơ sở dữ liệu | Cấp namespace, schema, tenant hoặc bộ dữ liệu riêng cho mỗi worker; dùng khóa định danh duy nhất và dọn dữ liệu theo đúng phạm vi |
| Tệp và thư mục tạm | Tạo thư mục riêng theo worker hoặc test; tránh ghi đè chung một tên file |
| Cổng và dịch vụ cục bộ | Cấp cổng động hoặc endpoint riêng; không giả định mọi worker có thể bind cùng một cổng |
| Queue, topic và bucket | Dùng tên có namespace theo lần chạy; kiểm soát việc tiêu thụ và dọn thông điệp |
| Tài khoản và trạng thái phiên | Cấp tài khoản/phiên độc lập hoặc reset trạng thái trước mỗi test |
| Fixture và cấu hình dùng chung | Tránh thay đổi đối tượng mutable toàn cục; khởi tạo fixture theo test hoặc theo worker với vòng đời rõ ràng |

Nếu bắt buộc dùng chung một tài nguyên, hãy xác định rõ cơ chế đồng bộ và chi phí của nó. Khóa toàn cục có thể làm test đúng hơn nhưng triệt tiêu lợi ích song song. Khi đó, cân nhắc chia nhỏ tài nguyên, dùng dữ liệu độc lập hoặc chỉ tuần tự hóa nhóm test thật sự có phụ thuộc.

## 5. Ví dụ đọc kết quả benchmark

Giả sử một test suite mất 48 phút khi chạy tuần tự. Nhóm đo bốn cấu hình trên cùng loại runner; mỗi cấu hình được chạy 20 lần. Bảng sau là dữ liệu minh họa:

| Worker | Thời gian trung bình | Speedup | Hiệu suất | Chạy sạch | RAM đỉnh |
|---:|---:|---:|---:|---:|---:|
| 1 | 48 phút | 1,00× | 100% | 20/20 | 2,4 GB |
| 2 | 27 phút | 1,78× | 89% | 20/20 | 4,2 GB |
| 4 | 16 phút | 3,00× | 75% | 20/20 | 7,1 GB |
| 8 | 14 phút | 3,43× | 43% | 18/20 | 13,8 GB |

Ở cấu hình 4 worker, thời gian giảm từ 48 xuống 16 phút, tương ứng speedup 3 lần và hiệu suất 75%. Cấu hình 8 worker chỉ giảm thêm 2 phút, tức khoảng 12,5% so với cấu hình 4 worker, trong khi RAM đỉnh tăng từ 7,1 lên 13,8 GB. Hai trong 20 lần chạy ở cấu hình 8 worker không đạt sạch; cần phân tích log và retry để xác định đó là defect, lỗi hạ tầng hay test chập chờn.

Với dữ liệu minh họa này, 4 worker là ứng viên cân bằng tốt hơn để tiếp tục đánh giá. Tuy nhiên, 20 lần chạy sạch không chứng minh xác suất lỗi bằng không. Trước khi đưa vào pipeline phát hành, nhóm vẫn cần xem xét khoảng tin cậy, mức tải CI thực tế, giới hạn RAM và kết quả kiểm tra cô lập. Nếu hai lần chạy không sạch ở cấu hình 8 worker bắt nguồn từ race condition, phải sửa nguyên nhân và benchmark lại sau khi sửa.

## 6. Cách ra quyết định cấu hình

Nên áp dụng các cổng quyết định theo thứ tự sau:

1. **Đạt yêu cầu ổn định.** Không chấp nhận test mới trở nên flaky hoặc kết quả thay đổi không giải thích được. Mọi thất bại phải được phân loại bằng bằng chứng.
2. **Nằm trong ngân sách tài nguyên.** Giữ khoảng dự phòng cho tải nền, tăng trưởng test suite và các job chạy đồng thời. Không chọn cấu hình chỉ vừa khít giới hạn RAM hoặc số kết nối.
3. **Có lợi ích thời gian đủ lớn.** So sánh mức giảm thời gian với chi phí runner và mức tăng tài nguyên. Khi speedup gần bão hòa, tăng worker có thể không còn đáng giá.
4. **Có thể vận hành và truy vết.** Log, report, dữ liệu test và cấu hình phải cho phép xác định worker nào thực thi test nào và tái hiện lỗi.

Có thể biểu diễn các cấu hình trên biểu đồ với trục ngang là tài nguyên/chi phí, trục dọc là thời gian hoàn thành; đánh dấu thêm tỷ lệ chạy sạch. Những cấu hình vừa chậm hơn vừa tốn tài nguyên hơn cấu hình khác thường bị chi phối và có thể loại khỏi danh sách. Trong các cấu hình còn lại, chọn điểm đáp ứng yêu cầu ổn định và ngân sách của tổ chức. Độ ổn định không nên bị bù trừ bằng một điểm speedup cao.

## 7. Phân tích khi kết quả không như mong đợi

**Tăng worker nhưng thời gian gần như không giảm:** kiểm tra phần việc tuần tự, thời gian khởi động worker, giới hạn CPU, pool kết nối, lock cơ sở dữ liệu, giới hạn API và thời gian chờ queue. Định luật Amdahl nhắc rằng phần công việc không thể song song hóa sẽ giới hạn mức tăng tốc tối đa. Nếu tỷ lệ công việc tuần tự là s, speedup lý tưởng bị giới hạn bởi 1 / (s + (1 − s) / p), ngay cả khi không có tranh chấp tài nguyên.

**Thời gian biến động mạnh giữa các lần chạy:** đối chiếu tải nền, cache, dữ liệu, thứ tự test, thời gian chờ dịch vụ và tài nguyên bị tranh chấp. Xem phân phối và percentile, chẳng hạn p50 và p95, thay vì chỉ nhìn trung bình. Một cấu hình có trung bình thấp nhưng p95 rất cao có thể làm pipeline khó dự đoán.

**Test thất bại chỉ khi chạy song song:** kiểm tra dữ liệu dùng chung, thứ tự phụ thuộc, fixture có trạng thái mutable, tên tài nguyên trùng, đồng hồ hệ thống và giả định về thứ tự thực thi. Chạy lại test lỗi với cùng seed, rồi thử cô lập từng worker để tìm điều kiện gây lỗi. Không dùng retry vô hạn hoặc tăng timeout để che race condition.

**Tài nguyên tăng nhanh hơn tốc độ:** kiểm tra số tiến trình thực tế, kích thước dữ liệu, log/artifact, truy vấn lặp, cache và thời gian chờ khóa. Có thể giảm worker, chia suite theo nhóm có thời lượng cân bằng hoặc chuyển nhóm phụ thuộc sang chạy tuần tự.

Khi phân loại thất bại, phân biệt ít nhất ba nhóm: defect sản phẩm có thể tái hiện, lỗi test/thiết kế cô lập, và lỗi hạ tầng bên ngoài. Gắn defect với test, commit, worker, log và điều kiện tái hiện để đội ngũ có thể xử lý và xác minh bản sửa.

## 8. Đưa kết quả vào CI/CD và bảo trì test suite

Sau khi chọn cấu hình, lưu nó thành cấu hình có phiên bản và ghi rõ lý do lựa chọn. Pipeline nên xuất report cho mỗi lần chạy, gồm commit, số worker, thời gian, trạng thái từng test, retry, tài nguyên và liên kết tới log/artifact. Dùng cùng định danh lần chạy để nối dữ liệu từ runner, dịch vụ kiểm thử và report.

Thiết lập ngưỡng theo đặc điểm của hệ thống, chẳng hạn giới hạn thời gian p95, RAM đỉnh, tỷ lệ chạy sạch và số test flaky mới. Khi vượt ngưỡng, pipeline cần giữ bằng chứng và tạo tín hiệu điều tra phù hợp. Với test flaky, ghi nhận owner, defect theo dõi, phạm vi ảnh hưởng và thời hạn xử lý; không để retry biến lỗi thành trạng thái xanh mà không có dấu vết.

Benchmark lại khi có thay đổi đáng kể: test suite tăng kích thước, thay runner, nâng cấp runtime, đổi cơ sở dữ liệu, thay dữ liệu kiểm thử hoặc thay đổi cách chia nhóm. Theo dõi xu hướng theo thời gian để phát hiện cấu hình từng phù hợp nhưng nay đã quá tải. Khi sửa lỗi cô lập, chạy lại cùng bộ benchmark để xác nhận cả tốc độ, độ ổn định và tài nguyên.

## 9. Checklist đánh giá trước khi áp dụng

- [ ] Có baseline tuần tự và phạm vi test cố định.
- [ ] Các mức worker được đo trên môi trường có thể so sánh.
- [ ] Có đủ lần lặp cho mức độ rủi ro của suite và lưu cả lần chạy đầu lẫn retry.
- [ ] Có số liệu speedup, hiệu suất, phân phối thời gian và tỷ lệ chạy sạch.
- [ ] Có số liệu CPU, RAM, I/O, dịch vụ phụ trợ và chi phí runner.
- [ ] Dữ liệu, file, cổng, queue và trạng thái test được cô lập hoặc đồng bộ có chủ đích.
- [ ] Mọi thất bại được phân loại và có log/seed/cấu hình để truy vết.
- [ ] Cấu hình được chọn đáp ứng ngưỡng ổn định, ngân sách tài nguyên và mục tiêu thời gian.
- [ ] Pipeline lưu report và có kế hoạch benchmark lại khi môi trường hoặc suite thay đổi.

Đánh giá tăng tốc có giá trị khi nhóm chứng minh được rằng thời gian phản hồi giảm trong khi kết quả kiểm thử vẫn đáng tin cậy, tài nguyên nằm trong giới hạn và mọi lần chạy đều có bằng chứng đủ để giải thích. Đây là cơ sở để vận hành kiểm thử song song bền vững trong CI/CD.
