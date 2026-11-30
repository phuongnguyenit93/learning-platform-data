# Phân biệt thời gian của span, thời gian chờ và thời gian tự xử lý

Một span dài một giây không có nghĩa CPU đã chạy đoạn mã đó suốt một giây. Thao tác có thể chờ kết nối, đợi dịch vụ phụ thuộc, chờ khóa hoặc tạm dừng theo cơ chế runtime. Ngược lại, phần được gọi là self time trong một góc nhìn trace cũng không tự là CPU time.

Để đọc APM chính xác, cần tách **thời lượng theo ranh giới span**, **những khoảng chờ**, và **phần thời gian chưa được span con bao phủ theo cách tính của công cụ**. Với xử lý song song, còn phải xét những khoảng chồng nhau thay vì cộng hoặc trừ mọi duration.

Bài học dùng timeline giả định để giải thích. Cách Datadog hiển thị self time, thời gian thực thi hoặc thống kê liên quan có thể phụ thuộc loại span, góc nhìn và instrumentation. Các phép tính trong bài là mô hình đọc khoảng thời gian, không khẳng định mọi trường giao diện dùng cùng một thuật toán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích elapsed duration khác CPU time.
- Đọc thời gian bao gồm thao tác con và phần self time theo phạm vi.
- Tính phần child spans bao phủ mà không đếm trùng khoảng song song.
- Nhận diện chờ pool, queue, mạng hoặc runtime có thể nằm ở đâu.
- Phân biệt khoảng trống instrumentation với bằng chứng xử lý CPU.
- Đánh giá thao tác nào nằm trên đường quyết định thời gian hoàn tất.
- Chọn metrics, logs hoặc profiling để kiểm tra một giả thuyết về độ trễ.

Bạn nên hiểu một trace gồm spans có thời điểm bắt đầu, duration và quan hệ. Bài học không yêu cầu sửa instrumentation production.

## 2. Duration là thời gian trôi qua trong ranh giới được đo

Một mô hình đơn giản:

```text
Duration = thời điểm kết thúc - thời điểm bắt đầu.
```

Trong cùng tiến trình, tracer dùng cơ chế đo thời gian phù hợp với runtime. Người đọc cần biết span bắt đầu và kết thúc ở đâu, không chỉ tên span.

Ví dụ:

```text
Span checkout-handler bắt đầu khi handler nhận xử lý.
Nó kết thúc sau khi hoàn tất phần công việc mà instrumentation bao quanh.
```

Khoảng đó có thể gồm:

- Chạy mã ứng dụng.
- Chờ một lời gọi đồng bộ.
- Đợi future hoặc queue theo thiết kế.
- Chờ I/O, khóa hoặc tài nguyên.
- Tác động của lập lịch, pause hoặc những điều kiện runtime.

Span duration không tự phân loại những phần đó thành CPU và wait.

### Elapsed time khác CPU time

Một thread gọi `sleep` trong 400 ms có elapsed time khoảng đó nhưng không cần dùng CPU liên tục. Một lời gọi mạng chờ phản hồi cũng có thể kéo dài trong lúc CPU thấp.

Nhiều thread chạy song song có thể dùng tổng CPU time lớn hơn elapsed time của một request. Hai đại lượng có đơn vị thời gian nhưng đo những thứ khác nhau.

Đừng đổi cách gọi duration thành CPU time chỉ vì span có tên một method Java.

## 3. Thời gian bao gồm thao tác con

Một span cha thường mô tả giai đoạn rộng hơn những span con bên trong. Duration của cha đã bao gồm thời gian trôi qua trong những khoảng con nằm trong ranh giới của nó.

Ví dụ đồng bộ đơn giản:

| Span | Bắt đầu | Kết thúc | Duration |
| --- | --- | --- | --- |
| Handler cha | 0 ms | 1.000 ms | 1.000 ms |
| Database con | 100 ms | 350 ms | 250 ms |
| HTTP client con | 400 ms | 850 ms | 450 ms |

Tổng duration của cha và hai con:

```text
1.000 + 250 + 450 = 1.700 ms.
```

1.700 ms không phải thời gian người gọi chờ trong ví dụ. Những khoảng con đã nằm trong một giây của cha.

### Thời gian cha không được hai con bao phủ

Trong mô hình này, hai con không chồng và đều nằm trong cha:

```text
Phần child spans bao phủ = 250 + 450 = 700 ms.
Phần còn lại của cha = 1.000 - 700 = 300 ms.
```

300 ms là phần chưa được hai span con đó biểu diễn. Nó có thể gồm xử lý tại cha, chờ chưa được instrument hoặc những hoạt động khác.

Chưa có cơ sở gọi toàn bộ 300 ms là tính toán CPU.

## 4. Self time cần được đọc theo cách công cụ định nghĩa

Trong một mô hình timeline, self hoặc exclusive time của cha có thể được hiểu là phần thời lượng không được những khoảng span con liên quan bao phủ.

Một biểu thức khái niệm:

```text
Self time theo mô hình khoảng
= thời lượng cha
- độ dài hợp các khoảng con được xét bên trong cha.
```

Từ “hợp” quan trọng: những khoảng chồng nhau chỉ tính một lần.

Trong giao diện thực tế, hãy xác nhận số liệu đang nói về span riêng, thống kê service, loại span hay một mô hình execution khác. Một số góc nhìn có thể lọc, gộp hoặc diễn giải quan hệ theo quy tắc riêng.

### Self time không có nghĩa chưa có phụ thuộc

Nếu chờ pool xảy ra ngoài span database, nó có thể nằm trong phần còn lại của handler. Nếu thư viện chưa được instrument, cả lời gọi phụ thuộc có thể không có child span.

Self time cao là điểm bắt đầu điều tra, không phải bằng chứng chắc chắn rằng mã ứng dụng đang tính toán chậm.

### Self time thấp không loại trừ vấn đề ở bên gọi

Một client span dài có thể bao gồm thời gian do cách bên gọi sử dụng pool, request serialization hoặc đường kết nối, tùy ranh giới integration.

Không gán mọi duration trong span có tên dịch vụ phụ thuộc thành thời gian CPU của dịch vụ đó.

## 5. Song song: không trừ tổng duration các child spans

Giả sử hai lời gọi chạy chồng nhau:

| Span | Bắt đầu | Kết thúc | Duration |
| --- | --- | --- | --- |
| Handler cha | 0 ms | 1.000 ms | 1.000 ms |
| Child A | 100 ms | 700 ms | 600 ms |
| Child B | 300 ms | 800 ms | 500 ms |

Tổng child duration là 1.100 ms. Nếu trừ thẳng khỏi cha, bạn được -100 ms, một kết quả không có ý nghĩa như self time của mô hình này.

Hai khoảng con chồng từ 300 đến 700 ms, tức 400 ms. Hợp khoảng bao phủ từ 100 đến 800 ms:

```text
Độ dài hợp = 600 + 500 - 400 = 700 ms.
Phần cha ngoài hợp = 1.000 - 700 = 300 ms.
```

### Cách đọc timeline

```text
Cha:  [0 ------------------------------------------------------ 1000]
A:          [100 ---------------------------- 700]
B:                      [300 ---------------------- 800]
```

Hình vẽ minh họa quan hệ, không theo tỷ lệ tuyệt đối. Bảng thời gian là cơ sở phép tính.

Bạn đang đo thời gian trôi qua trên trục chung của request, không cộng thời gian mọi việc như thể chúng diễn ra nối tiếp.

## 6. Span lồng nhiều cấp cũng có thể bị đếm hai lần

Thêm một span cháu C nằm trong A:

```text
A: 100–700 ms.
C: 200–400 ms, là thao tác bên trong A.
```

Nếu A đã được dùng để xác định khoảng cha được bao phủ, cộng thêm duration C lần nữa sẽ đếm trùng phần nằm trong A.

Cần biết phép tính đang dùng direct children, descendants hay những quan hệ đã được công cụ xử lý. Không gom một danh sách tất cả span cùng service rồi trừ mọi duration khỏi root.

### Lọc span có thể làm cách hiểu thay đổi

Một chế độ hiển thị có thể ẩn hoặc gộp những span nhất định. Phần không thấy trên màn hình chưa chắc là phần không có trong dữ liệu.

Khi đọc self time hoặc khoảng trống, kiểm tra filter và cách biểu diễn. Đừng diễn giải khoảng trống thị giác như thể đã có phép đo CPU ở đó.

## 7. Thời gian chờ nằm ở đâu phụ thuộc instrumentation

Xét thao tác truy vấn cơ sở dữ liệu:

```text
Chờ lấy connection từ pool.
Chuẩn bị request hoặc câu truy vấn.
Gửi qua mạng.
Nguồn nhận và xử lý.
Nhận cùng đọc kết quả.
Trả connection theo cơ chế ứng dụng.
```

Một integration có thể bao quanh một tập bước, integration khác có ranh giới khác. Tên “database query” chưa đủ để biết mọi khoảng chờ đã nằm trong span.

| Ranh giới giả định | Hệ quả khi đọc |
| --- | --- |
| Span bắt đầu sau khi lấy connection | Chờ pool có thể nằm ngoài span database |
| Span bao quanh phương thức gồm lấy connection | Một phần chờ pool có thể nằm trong duration đó |
| Nguồn database có telemetry riêng | Có thể đối chiếu nhưng phải cùng thao tác và ngữ nghĩa thời gian |
| Chỉ có span phía client | Chưa tách chắc chắn mạng với xử lý phía server |

Cần xác nhận phạm vi của instrumentation đang dùng hoặc bổ sung phép đo phù hợp. Không suy một ranh giới chung cho mọi database client.

## 8. Thời gian queue và thời gian xử lý khác nhau

Một công việc bất đồng bộ có thể có các mốc:

```text
t0: công việc được tiếp nhận.
t1: được đưa vào queue.
t2: worker bắt đầu xử lý.
t3: worker xử lý xong.
```

Các đại lượng khái niệm:

```text
Thời gian chờ queue = t2 - t1.
Thời gian xử lý worker = t3 - t2.
Thời gian từ tiếp nhận tới hoàn tất = t3 - t0.
```

Nếu span worker chỉ bao quanh `t2–t3`, một duration nhỏ không loại trừ người dùng chờ lâu ở queue.

### Span producer không tự đo toàn bộ hành trình

Span kết thúc khi đưa message vào queue có thể chỉ đo enqueue. Nếu dùng nó như thời gian hoàn tất công việc, sẽ đánh giá thiếu phần chờ và xử lý phía sau.

Quan hệ producer/consumer có thể dùng parent hoặc những cơ chế liên kết được hỗ trợ theo mô hình. Không mặc định mọi công việc nền luôn là một child span nằm gọn trong đời sống HTTP request.

### Đồng hồ giữa hệ thống cần được xem xét

Tính thời gian từ timestamp trên nhiều máy cần đồng hồ và ngữ nghĩa mốc phù hợp. Clock skew có thể làm chênh lệch sai.

Ưu tiên telemetry cùng cơ chế được thiết kế cho việc đo queue; ghi rõ sai số hoặc giới hạn thay vì coi mọi subtraction timestamp là chính xác.

## 9. Async: quan hệ nhân quả không luôn nằm gọn trong khoảng cha

Một HTTP handler có thể khởi tạo công việc nền rồi trả response. Span của công việc đó có thể tiếp tục sau khi handler kết thúc theo mô hình instrumentation.

Ví dụ:

```text
HTTP handler: 0–200 ms.
Công việc nền được khởi tạo lúc 150 ms, chạy tới 900 ms.
```

Không lấy toàn bộ 750 ms của công việc nền trừ khỏi handler 200 ms. Chúng không có cùng ranh giới bao phủ như ví dụ đồng bộ.

Khi tính trên một mô hình khoảng, chỉ phần giao với lifetime cha mới là khoảng có thể liên quan theo cách đó. Tuy nhiên, cách công cụ biểu diễn self time cho quan hệ async phải được đọc theo định nghĩa thực tế.

### Kết thúc span quá sớm làm đổi câu hỏi

Nếu một method trả future, span phương thức có thể chỉ đo tới lúc trả đối tượng future, tùy integration. Nếu muốn đo tới lúc công việc hoàn tất, cần vòng đời instrumentation phù hợp.

Tương tự, để span kéo dài sau khi công việc đã xong cũng làm duration sai. Tên thao tác không sửa được một điểm kết thúc không đúng.

## 10. Đường quyết định thời gian hoàn tất

Trong một workflow có song song, cải thiện một thao tác chưa chắc làm request nhanh hơn cùng lượng đó.

Ví dụ đơn giản:

```text
0–100 ms: chuẩn bị chung.
100–700 ms: nhánh A, dài 600 ms.
100–800 ms: nhánh B, dài 700 ms.
800–1.000 ms: xử lý sau khi đợi cả hai nhánh.
```

Request hoàn tất lúc 1.000 ms. Trong mô hình này, nhánh B hoàn tất muộn hơn và quyết định thời điểm bắt đầu phần cuối.

### Tối ưu A

Nếu A giảm từ 600 xuống 200 ms nhưng B giữ nguyên, phần cuối vẫn đợi tới 800 ms. Tổng thời gian chưa giảm theo 400 ms đã tiết kiệm ở A.

### Tối ưu B

Nếu B giảm từ 700 xuống 500 ms, nó kết thúc lúc 600 ms, nhưng A vẫn tới 700 ms. Phần cuối bắt đầu lúc 700 ms và request còn khoảng 900 ms, theo những giả định không đổi khác.

Cải thiện duration B 200 ms chỉ giảm tổng khoảng 100 ms trong ví dụ. Nhánh quyết định có thể thay đổi sau tối ưu.

### Đừng suy từ một span sang mọi request

Workflow, dữ liệu và lịch chạy có thể khác giữa request. Cần đối chiếu nhiều mẫu cùng số liệu tổng hợp trước khi quyết định một tối ưu có tác động toàn dịch vụ.

Mô hình đường quyết định giúp đặt giả thuyết, không tự thay thế phép đo sau thay đổi.

## 11. Khoảng trống instrumentation chứa nhiều khả năng

Một đoạn handler kéo dài nhưng không có child span có thể gồm:

- Tính toán CPU.
- Chờ khóa hoặc condition.
- Chờ thread pool.
- Thao tác thư viện chưa được instrument.
- Serialization hoặc xử lý dữ liệu.
- Pause của runtime.
- Công việc async chưa nối context.

Không chọn một khả năng chỉ vì nó quen thuộc. Hỏi dữ liệu nào phân biệt được chúng.

| Giả thuyết | Bằng chứng cần xem xét |
| --- | --- |
| Tính toán CPU | CPU cùng profiling phù hợp với kiểu cần đo |
| Chờ pool | Metric pool, thời gian acquire hoặc instrumentation ranh giới phù hợp |
| Chờ khóa | Thread/runtime diagnostics hoặc profiler có khả năng tương ứng |
| Phụ thuộc chưa instrument | Mã, logs và coverage của integration |
| Runtime pause | Telemetry runtime cùng thời điểm liên quan |
| Context async bị mất | Trace tách, cấu hình propagation cùng scope |

Các công cụ có thể dùng sampling và có giới hạn. Một profile không thấy một stack trong mẫu chưa đủ chứng minh nó không bao giờ xảy ra.

## 12. Profiling bổ sung gì cho duration?

Trace cho cấu trúc thao tác và thời gian theo ranh giới spans. Profiling có thể cung cấp góc nhìn về nơi chương trình sử dụng CPU hoặc chờ theo khả năng profiler và loại profile đang dùng.

Cần phân biệt CPU profile với wall-time hoặc những loại dữ liệu khác. Không gọi mọi profile là bản ghi chính xác từng nano giây của request.

Khi đối chiếu:

- Dịch vụ, version và môi trường có đúng không?
- Khoảng thời gian có trùng không?
- Tập workload có đại diện cho request đang điều tra không?
- Loại profile đo hoạt động nào?
- Có cơ chế liên kết profile với span hoặc request theo sản phẩm không?

Không bật một profiler hoặc tính năng mới trên production chỉ để thử mà chưa xác định phạm vi cùng overhead. Trong bài này, mục tiêu là chọn loại bằng chứng cần thiết, chưa thực hiện thay đổi đó.

## 13. Client span dài chưa chứng minh server xử lý chậm

Một HTTP client span có thể bao gồm kết nối, truyền dữ liệu, chờ phản hồi hoặc đọc response theo ranh giới instrumentation.

Server span bên nhận có thể bắt đầu sau một phần thời gian đó. Nếu client duration cao hơn server duration, chênh lệch có thể liên quan những phần ngoài server span hoặc cách đo.

Không lấy hai duration trừ nhau rồi chắc chắn gọi kết quả là network latency nếu chưa xác nhận:

- Hai span có thực sự là hai phía của cùng lần gọi không?
- Có proxy, retry hoặc request trung gian không?
- Ranh giới bắt đầu/kết thúc có tương đương không?
- Đồng hồ, stream hoặc đọc body ảnh hưởng thế nào?
- Có instrumentation thiếu hoặc span được nối sai không?

Propagation đúng giúp tìm quan hệ, nhưng không tự làm mọi interval của hai integration tương đương.

## 14. Đọc timeline giữa nhiều máy với sự thận trọng phù hợp

Duration trong một tiến trình và timestamp tuyệt đối dùng để xếp span trên trace có vai trò khác nhau. Clock skew giữa máy có thể làm các khoảng trông lệch nhau.

Một giao diện có thể có cơ chế xử lý hoặc điều chỉnh biểu diễn. Không mặc định vị trí trên màn hình là đồng hồ vật lý hoàn hảo của mọi hệ thống.

Khi gặp span con dường như bắt đầu trước cha hoặc kết thúc sau ngoài dự kiến, kiểm tra:

- Quan hệ có phải async hoặc link không?
- Context cùng parent có đúng không?
- Clock sync và đơn vị timestamp có vấn đề không?
- Span bị kết thúc sai trong instrumentation thủ công không?
- Cách công cụ hiển thị và những span bị thiếu là gì?

Không “sửa” bằng cách cắt duration hoặc đổi ID bằng tay để cây trông hợp lý. Xác định nguyên nhân và hợp đồng instrumentation.

## 15. Tình huống minh họa: handler self time cao

Một handler có duration khoảng 1.000 ms. Hai child spans tuần tự chỉ bao phủ 300 ms. Phần còn lại theo mô hình khoảng là khoảng 700 ms. CPU trung bình host gần mức nền.

Một kết luận quá sớm là “700 ms mã ứng dụng chạy CPU”. Một quy trình tốt hơn:

1. Xác nhận span bắt đầu và kết thúc đúng handler.
2. Xem child spans có bị lọc hoặc thiếu do coverage không.
3. Kiểm tra mã có lấy connection trước khi span database bắt đầu không.
4. Xem queue, pool, thread hoặc runtime telemetry theo khả năng hiện có.
5. Đối chiếu logs cùng request hoặc trace context được phép.
6. Bổ sung một ranh giới instrumentation nhỏ trong lab nếu cần phân biệt giả thuyết.

Giả sử sau kiểm tra phát hiện 600 ms chờ lấy connection xảy ra ngoài span truy vấn. Khi đó, phần self time lớn chứa wait đáng kể.

Dữ liệu này hỗ trợ hướng điều tra pool và những yếu tố khiến connection bị giữ. Nó chưa tự chứng minh phải tăng pool; cần đánh giá nguồn, cấu hình, transaction và tải phụ thuộc.

## 16. Tình huống minh họa: tổng child time lớn hơn request

Một request 1.000 ms có hai child spans A 600 ms và B 500 ms. Người điều tra cộng thành 1.100 ms rồi báo dữ liệu sai.

Cần kiểm tra timeline. Nếu A là 100–700 ms và B là 300–800 ms, chúng chồng 400 ms. Không có mâu thuẫn chỉ từ tổng duration lớn hơn cha.

Những điều có thể hỏi tiếp:

- Hai nhánh có thực sự chạy song song không?
- Handler chờ cả hai hay chỉ một nhánh?
- Phần sau khi join làm gì?
- Có thao tác nào nằm ngoài lifetime cha không?
- Đường quyết định hoàn tất là nhánh nào trong mẫu này?

Trace phản ánh quan hệ cùng khoảng thời gian. Cách cộng phải phù hợp với workflow, không chỉ số lượng dòng trong bảng spans.

## 17. So thống kê nhiều request cần giữ cùng định nghĩa

Một self time trung bình, P95 duration hoặc tổng child time qua nhiều request có thể đại diện những phép tổng hợp khác nhau.

Không lấy:

```text
P95 duration cha - P95 duration con
```

rồi gọi kết quả là P95 self time. Hai phân vị có thể thuộc những request khác nhau và không hỗ trợ phép trừ đó theo ý nghĩa mong muốn.

Tương tự, trung bình P95 từng instance không tự là P95 toàn dịch vụ.

Khi cần thống kê self time, kiểm tra metric hoặc công cụ có định nghĩa phù hợp không. Nếu tính trên từng trace lab, giữ từng cặp khoảng của cùng request trước khi tổng hợp theo phương pháp rõ ràng.

### Tập mẫu có thể không đại diện toàn lưu lượng

Trace được giữ chịu sampling và chính sách dữ liệu. Một tập toàn request chậm không thể được gọi là phân bố độ trễ của mọi request.

Dùng trace để hiểu cơ chế mẫu và số liệu phù hợp để đánh giá tần suất cùng tác động toàn dịch vụ.

## 18. Thiết kế instrumentation để phân biệt chờ và xử lý

Không cần tạo span cho mọi method. Chọn những ranh giới giúp kiểm tra giả thuyết:

```text
Chờ lấy tài nguyên, nếu cần đo và có cơ chế phù hợp.
Thực hiện một giai đoạn nghiệp vụ.
Lời gọi phụ thuộc.
Thời gian trong queue hoặc quá trình xử lý nền theo mô hình hỗ trợ.
```

Tránh một span có tên “CPU work” khi nó bao gồm cả I/O và chờ mà chưa được tách.

Bảo đảm:

- Scope cùng parent context đúng.
- Span kết thúc khi công việc đã hoàn tất theo hợp đồng.
- Async, exception, timeout và hủy được xử lý.
- Không tạo trùng với instrumentation tự động.
- Thuộc tính có tập giá trị phù hợp, không đưa request ID vào tên resource.

Đo overhead cùng dữ liệu sinh thêm ở phạm vi đại diện. Chi tiết có ích là chi tiết giúp quyết định, không phải số span tối đa có thể tạo.

## 19. Quy trình điều tra một span dài

1. Xác nhận đúng service, env, version, resource và request mẫu.
2. Đọc định nghĩa ranh giới của span.
3. Xem các child spans cùng quan hệ tuần tự, lồng hoặc song song.
4. Phân biệt phần được child intervals bao phủ với phần chưa có giải thích.
5. Kiểm tra async, span thiếu hoặc lệch clock nếu timeline bất thường.
6. Đặt những giả thuyết về CPU, pool, queue, I/O hoặc runtime.
7. Chọn metrics, logs, profile hoặc diagnostics có khả năng phân biệt.
8. Kiểm chứng trong đúng khoảng và tập workload.
9. Sau hành động, đo tác động lên duration tổng cùng lỗi và lưu lượng.

Một child span giảm duration không đủ xác nhận trải nghiệm cải thiện nếu nó không nằm trên đường quyết định, hoặc lỗi đã tăng làm request thất bại nhanh hơn.

Không chỉnh hệ thống chỉ vì màu của một phần timeline lớn. Gắn bằng chứng với hành động dự kiến.

## 20. Mẫu ghi nhận phân tích thời gian

```text
Trace / request mẫu được phép:
Service / env / version / resource:
Khoảng thời gian và đơn vị:

Span chính và ranh giới đo:
Duration:
Những child intervals liên quan:
Quan hệ: tuần tự / song song / async / link
Cách tính phần bao phủ và phần còn lại:
Định nghĩa self hoặc execution time của góc nhìn đã kiểm tra:

Những khoảng chờ đã có bằng chứng:
Những khoảng chưa được instrument:
Giả thuyết CPU hoặc runtime:
Metrics / logs / profile đối chiếu:
Clock hoặc dữ liệu thiếu cần xem xét:

Thao tác trên đường quyết định hoàn tất:
Hành động thử và kết quả tổng request:
Giới hạn suy rộng từ mẫu trace:
Bước kiểm tra tiếp theo:
```

Không đưa secret, payload nhạy cảm hoặc dump tiến trình không cần thiết vào báo cáo. Dùng mã tham chiếu và dữ liệu lab theo quyền phù hợp.

## 21. Bài tập thực hành tư duy

Một span cha chạy từ 0 tới 1.000 ms. Child A chạy 100–700 ms, child B chạy 300–800 ms. Một child của A chạy 200–400 ms. Sau khi đợi A và B, handler còn xử lý tới 1.000 ms.

Hãy trả lời:

1. Tổng duration A và B là bao nhiêu?
2. Độ dài hợp hai khoảng là bao nhiêu?
3. Phần cha ngoài hợp là bao nhiêu theo mô hình của bài?
4. Vì sao không trừ thêm 200 ms của span cháu lần nữa?
5. Phần còn lại có chắc là CPU time không?
6. Nếu A nhanh hơn nhưng B giữ nguyên và còn là nhánh kết thúc muộn, request có thể thay đổi thế nào?
7. Cần bằng chứng gì để phân biệt chờ pool với tính toán trong phần chưa có child span?
8. Nếu công việc nền kéo dài sau khi cha kết thúc, phép tính cùng cách diễn giải cần xem lại ra sao?

Bài làm đạt yêu cầu khi dùng hợp khoảng, giữ đúng ranh giới và không biến phần chưa quan sát thành một kết luận nguyên nhân.

## 22. Tự kiểm tra

1. Elapsed duration khác CPU time ở đối tượng đo nào?
2. Duration cha bao gồm child spans như thế nào trong mô hình đồng bộ?
3. Self time theo mô hình khoảng cần dùng hợp thay vì tổng vì sao?
4. Một wait chưa instrument có thể nằm trong self time ra sao?
5. Ranh giới database hoặc HTTP client quyết định những loại thời gian nào nằm bên trong?
6. Queue wait, worker time và end-to-end time khác nhau thế nào?
7. Async cùng clock skew có thể làm timeline cần được xem xét thêm ra sao?
8. Vì sao trừ hai P95 không tự cho P95 phần thời gian còn lại?
9. Bằng chứng nào cần có để kết luận một tối ưu span đã giảm tác động người dùng?

Hãy trả lời bằng các mốc bắt đầu, kết thúc và những khoảng chồng nhau cụ thể. Đọc thời gian đúng giúp trace trở thành bản đồ kiểm tra giả thuyết, đồng thời giữ rõ phần nào đã được đo và phần nào còn cần dữ liệu để giải thích.
