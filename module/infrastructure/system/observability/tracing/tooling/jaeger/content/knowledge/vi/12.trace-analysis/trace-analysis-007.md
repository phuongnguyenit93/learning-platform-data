# Phân biệt thời gian bao hàm và thời gian riêng khi diễn giải chi phí

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này giải thích cách đọc thời lượng span để xác định phần thời gian thuộc về chính thao tác và phần thời gian được tiêu thụ bởi các thao tác con. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong pipeline Collector, lưu trữ và cung cấp giao diện truy vấn. Khi xem một trace có nhiều span lồng nhau hoặc chạy song song, chỉ nhìn duration của từng span rồi cộng lại có thể dẫn đến kết luận sai về chi phí.

Hai khái niệm cần phân biệt là **thời gian bao hàm** (inclusive time) và **thời gian riêng** (exclusive time). Thời gian bao hàm là toàn bộ khoảng thời gian span tồn tại, kể cả khoảng thời gian các span con đang chạy. Thời gian riêng là phần khoảng thời gian của span không bị bao phủ bởi các span con trực tiếp. Hai giá trị này giúp trả lời những câu hỏi khác nhau: thao tác mất bao lâu theo thời gian thực và bao nhiêu thời gian chưa được quy cho một thao tác con đã instrument.

## 1. Duration của span phản ánh điều gì

Một span có thời điểm bắt đầu, thời điểm kết thúc, tên thao tác, context, thuộc tính và quan hệ với span khác. Duration là hiệu giữa thời điểm kết thúc và thời điểm bắt đầu:

\[
D_{\text{span}} = t_{\text{end}} - t_{\text{start}}
\]

Duration biểu diễn thời gian trôi qua theo đồng hồ (wall-clock time). Nó có thể bao gồm thời gian thực thi CPU, chờ I/O, chờ lock, chờ phản hồi từ service khác, chờ scheduler hoặc các khoảng chờ chưa được instrument thành span riêng.

Vì vậy, span kéo dài 2 giây không có nghĩa thread đã sử dụng CPU liên tục 2 giây. Nếu span bao quanh một lời gọi HTTP, phần lớn duration có thể là thời gian chờ mạng hoặc xử lý ở phía server. Nếu span bao quanh một thao tác database, duration có thể bao gồm thời gian chờ connection pool, thực thi truy vấn và nhận kết quả, tùy vị trí instrument.

Khi mở trace trong Jaeger UI, timeline thể hiện thời điểm bắt đầu tương đối và duration của từng span. Quan hệ cha-con cho biết span nào nằm trong phạm vi của span khác. Để diễn giải chi phí, hãy đọc cả cây span và timeline; chỉ nhìn danh sách duration mà bỏ qua vị trí thời gian có thể làm cộng trùng các đoạn thực thi chồng lấp.

## 2. Thời gian bao hàm (inclusive time)

Thời gian bao hàm của một span là toàn bộ thời gian từ lúc span bắt đầu đến khi span kết thúc:

\[
T_{\text{inclusive}}(S) = t_{\text{end}}(S) - t_{\text{start}}(S)
\]

Khoảng thời gian này bao gồm thời gian của các span con nằm bên trong span cha. Ví dụ một span nghiệp vụ checkout kéo dài 1,2 giây và gọi service thanh toán trong 800 ms. Duration bao hàm của checkout vẫn là 1,2 giây, trong đó khoảng 800 ms của thao tác thanh toán đã nằm trong khoảng tồn tại của checkout.

Inclusive time hữu ích khi cần biết:

- Một request hoặc thao tác nghiệp vụ mất bao lâu từ góc nhìn người gọi.
- Span nào đang vượt SLO hoặc có duration tăng so với baseline.
- Một dependency có làm tăng thời gian hoàn tất của thao tác cha hay không.
- Khoảng thời gian của một nhánh có nằm trên đường găng của request hay không.

Không cộng duration bao hàm của span cha và span con để tính tổng thời gian request. Nếu checkout mất 1,2 giây và payment mất 800 ms, tổng 2 giây là phép cộng hai khoảng thời gian lồng nhau, không phải thời gian thực tế của request.

## 3. Thời gian riêng (exclusive time)

Thời gian riêng của một span là phần thời gian trong khoảng tồn tại của span mà không bị bao phủ bởi các span con trực tiếp. Có thể hình dung:

\[
T_{\text{exclusive}}(S)
=
T_{\text{inclusive}}(S)
-
T_{\text{covered-by-direct-children}}(S)
\]

Phần bị trừ phải là **hợp của các khoảng thời gian span con trực tiếp**, không phải tổng duration riêng lẻ của các span con. Khi hai span con chạy song song hoặc chồng lấp, một thời điểm chỉ được trừ một lần.

Ví dụ đơn giản:

~~~text
checkout.submit        [0 ms -------------------------- 1200 ms]
└── payment.authorize       [200 ms ------------ 1000 ms]
    └── HTTP request         [220 ms ---------- 980 ms]
~~~

Span checkout có inclusive time 1.200 ms. Span con trực tiếp payment.authorize bao phủ 800 ms, do đó exclusive time của checkout là 400 ms. Span HTTP là con của payment.authorize; không trừ span HTTP thêm một lần khỏi checkout vì toàn bộ khoảng HTTP đã nằm trong khoảng của span payment.

Với payment.authorize, inclusive time là 800 ms và span HTTP trực tiếp bao phủ 760 ms. Exclusive time của payment.authorize là 40 ms. Mỗi span có exclusive time riêng dựa trên các con trực tiếp của chính nó.

Exclusive time hữu ích để tìm nơi còn thời gian chưa được giải thích bởi các thao tác con đã instrument. Một span cha có exclusive time lớn có thể đang thực hiện xử lý nội bộ, chờ một thành phần chưa instrument, hoặc bao gồm overhead của framework. Đây là tín hiệu để điều tra tiếp, không phải bằng chứng trực tiếp về CPU time.

## 4. Tính hợp các khoảng thời gian con, không cộng duration thô

Giả sử span gốc kéo dài 1.200 ms và có bốn span con trực tiếp:

| Span con | Bắt đầu tương đối | Kết thúc tương đối | Duration |
|---|---:|---:|---:|
| checkout.validate | 0 ms | 200 ms | 200 ms |
| inventory.reserve | 150 ms | 650 ms | 500 ms |
| payment.authorize | 500 ms | 900 ms | 400 ms |
| order.persist | 950 ms | 1.150 ms | 200 ms |

Tổng duration thô của các span con là:

\[
200 + 500 + 400 + 200 = 1.300\ \text{ms}
\]

Con số này lớn hơn duration của span cha vì các span con bị chồng lấp. Để tính phần thời gian được bao phủ, hãy hợp nhất các khoảng:

- checkout.validate: [0, 200]
- inventory.reserve: [150, 650]
- payment.authorize: [500, 900]
- order.persist: [950, 1.150]

Ba khoảng đầu chồng lấp và hợp thành [0, 900], có độ dài 900 ms. Khoảng cuối dài 200 ms. Tổng thời gian được bao phủ bởi các span con trực tiếp là 1.100 ms.

\[
T_{\text{exclusive}} = 1.200 - (900 + 200) = 100\ \text{ms}
\]

<text>Trong ví dụ này, exclusive time của span gốc là 100 ms. Nếu cộng duration thô của các span con rồi trừ khỏi span cha, kết quả sẽ âm và sai vì phần chồng lấp đã bị tính nhiều lần.</text>

### Quy tắc hợp nhất khoảng

Để tính chính xác, lấy khoảng của mỗi span con trực tiếp, cắt khoảng đó vào phạm vi span cha, sắp xếp theo thời điểm bắt đầu, rồi hợp nhất các khoảng giao nhau hoặc tiếp giáp nhau.

~~~text
parent = [parent.start, parent.end]
intervals = []

for each direct child:
    start = max(child.start, parent.start)
    end   = min(child.end, parent.end)

    if end > start:
        intervals.add([start, end])

sort intervals by start

covered = 0
current = first interval

for next interval:
    if next.start <= current.end:
        current.end = max(current.end, next.end)
    else:
        covered += current.end - current.start
        current = next interval

covered += current.end - current.start
exclusive = parent.duration - covered
~~~

Việc cắt khoảng vào span cha bảo đảm chỉ trừ thời gian nằm trong phạm vi span đang phân tích. Nếu dữ liệu có span con bắt đầu trước hoặc kết thúc sau span cha, cần điều tra vòng đời instrument và quan hệ context. Phần nằm ngoài khoảng cha không thể được trừ khỏi duration của cha.

Thuật toán cần dùng timestamp có cùng đơn vị và cùng hệ quy chiếu. Khi tính từ dữ liệu trace đã export, nên dùng timestamp của span và quy đổi về một đơn vị thống nhất, chẳng hạn nanosecond hoặc millisecond. Tránh làm tròn từng khoảng trước khi hợp nhất vì có thể tạo sai số tích lũy.

## 5. Span lồng nhau và span chạy song song

Trong trace tuần tự, span con thường nằm hoàn toàn trong span cha và ít chồng lấp với các span con cùng cấp. Trong hệ thống bất đồng bộ, một span cha có thể khởi chạy nhiều tác vụ song song. Các span con khi đó có thể chồng lấp thời gian.

Ví dụ:

~~~text
checkout.submit             [0 ms ------------------- 1000 ms]
├── inventory.reserve       [100 ms -------- 700 ms]
└── payment.authorize       [300 ms -------- 900 ms]
~~~

Hai span con có duration lần lượt 600 ms và 600 ms, tổng là 1.200 ms. Tuy nhiên, hợp khoảng của chúng là [100, 900], chỉ 800 ms. Inclusive time của span cha là 1.000 ms; exclusive time là 200 ms.

Không thể suy ra request mất 1.200 ms bằng cách cộng hai nhánh. Cả hai nhánh chạy song song và một phần thời gian diễn ra đồng thời. Duration của request được quyết định bởi thời điểm bắt đầu và kết thúc của span đại diện cho request, không phải tổng duration của các nhánh.

Cần phân biệt:

- **Wall-clock time:** thời gian trôi qua từ đầu đến cuối một khoảng.
- **Exclusive time:** thời gian của span không bị các span con trực tiếp bao phủ.
- **Aggregate span time:** tổng duration hoặc exclusive time của nhiều span, có thể lớn hơn thời gian thực của request khi có thực thi song song.
- **CPU time:** thời gian CPU thực sự được thread hoặc process sử dụng; tracing span không tự cung cấp đại lượng này.

Nếu cần đánh giá CPU, hãy dùng metrics hoặc profiler của runtime. Nếu cần biết nhánh nào kéo dài request, hãy phân tích timeline và đường găng. Exclusive time giúp nhận diện phần xử lý chưa được tách thành span con, nhưng không thay thế profiling.

## 6. Cách đọc timeline trong Jaeger v2

Khi mở một trace trong Jaeger UI, hãy bắt đầu từ span gốc hoặc span server đại diện cho request. Quan sát duration của span gốc, sau đó mở rộng các span con theo thứ tự thời gian. Một số bản UI hiển thị cây span, thanh thời gian và thông tin duration; cách trình bày có thể thay đổi theo phiên bản và bản phân phối.

Quy trình đọc:

1. Xác định span đại diện cho request hoặc thao tác nghiệp vụ.
2. Ghi nhận inclusive duration của span đó.
3. Tìm các span con trực tiếp và vị trí bắt đầu/kết thúc của từng span trên timeline.
4. Nhận diện các khoảng chồng lấp và các nhánh chạy song song.
5. Hợp nhất khoảng của các span con trực tiếp để ước lượng phần thời gian được bao phủ.
6. Tính phần còn lại như exclusive time của span cha.
7. Lặp lại phép tính cho span con có duration lớn để tìm phần thời gian riêng ở cấp sâu hơn.

Không phải mọi phiên bản Jaeger UI đều hiển thị sẵn exclusive time như một cột riêng. Nếu giao diện chỉ cung cấp duration và timeline, có thể tính từ timestamp của span trong dữ liệu trace đã truy xuất hoặc export. Hãy giữ quan hệ parent span ID để chỉ chọn đúng các span con trực tiếp, tránh trừ toàn bộ hậu duệ nhiều lần.

Khi so sánh hai trace, dùng cùng service, operation và loại request. Một trace có nhiều span hơn chưa chắc chậm hơn; trace có ít span hơn chưa chắc rẻ hơn. So sánh inclusive duration, exclusive time ước lượng, cấu trúc nhánh và các span downstream để tìm khác biệt có ý nghĩa.

## 7. Phân tích ví dụ một request checkout chậm

Giả sử span gốc checkout.submit kéo dài 1,8 giây. Timeline cho thấy:

~~~text
checkout.submit                  1800 ms
├── checkout.validate             120 ms
├── inventory.reserve             500 ms
│   └── HTTP inventory             450 ms
├── payment.authorize             1100 ms
│   ├── HTTP payment               900 ms
│   └── payment.audit              250 ms
└── order.persist                  180 ms
~~~

Các span con trực tiếp của checkout là validate, inventory, payment và persist. Không lấy HTTP inventory, HTTP payment hoặc payment.audit để trừ trực tiếp khỏi checkout vì chúng là hậu duệ của các span con khác.

Giả sử các khoảng tương đối của bốn span con trực tiếp là:

| Span con trực tiếp | Khoảng thời gian | Duration |
|---|---|---:|
| checkout.validate | [0, 120] ms | 120 ms |
| inventory.reserve | [120, 620] ms | 500 ms |
| payment.authorize | [620, 1.720] ms | 1.100 ms |
| order.persist | [1.620, 1.800] ms | 180 ms |

Span payment và order.persist chồng lấp từ 1.620 đến 1.720 ms. Hợp khoảng các span con bao phủ toàn bộ [0, 1.800] ms. Vì vậy, exclusive time của checkout.submit là 0 ms theo độ phân giải của ví dụ.

Điều này không có nghĩa checkout không tốn CPU. Nó chỉ nói toàn bộ thời gian của span checkout được bao phủ bởi các span con trực tiếp. Để tìm phần chậm, phân tích tiếp span payment.authorize. Trong khoảng 1.100 ms của nó, HTTP payment chiếm 900 ms và payment.audit chiếm 250 ms. Nếu hai span này chồng lấp, cần hợp khoảng của chúng trước khi tính exclusive time của payment.authorize.

Nếu payment.audit là con trực tiếp của payment.authorize và khoảng của nó nằm hoàn toàn trong HTTP payment, thì phần thời gian được bao phủ vẫn là 900 ms, không phải 1.150 ms. Exclusive time của payment.authorize là 200 ms. Tiếp tục mở span HTTP payment để xác định thời gian ở phía client hay phía server, rồi đối chiếu trace ở service thanh toán.

Ví dụ này cho thấy phép tính exclusive time cần đúng cấp quan hệ. Trừ các span hậu duệ khỏi span gốc trong khi span cha đã bao phủ chúng sẽ làm thời gian bị trừ hai lần.

## 8. Diễn giải exclusive time đúng cách

Exclusive time lớn có thể chỉ ra một số tình huống:

- Service thực hiện nhiều xử lý nội bộ chưa được instrument thành span con.
- Có khoảng chờ hoặc thao tác đồng bộ chưa được mô hình hóa.
- Framework hoặc middleware tiêu tốn thời gian bên ngoài các span con đã tạo.
- Instrumentation thiếu ở một dependency, khiến thời gian gọi không được thể hiện bằng span riêng.
- Các span con không bao phủ toàn bộ vòng đời thực tế của thao tác.

Exclusive time nhỏ cũng không đồng nghĩa service không có chi phí. Nếu thao tác cha chủ yếu điều phối các lời gọi downstream, thời gian của nó có thể gần như được bao phủ hoàn toàn bởi các span con. Chi phí vẫn tồn tại ở những service downstream đó.

Không diễn giải exclusive time như CPU time hoặc thời gian xử lý thuần. Span cha có thể chờ I/O mà không có span con đại diện cho I/O; phần chờ đó vẫn nằm trong exclusive time. Để tách CPU, network, queue và lock, cần kết hợp trace với metrics, logs, profiler hoặc telemetry chuyên biệt.

Khi tổng hợp exclusive time theo service, cần ghi rõ đây là tổng thời gian riêng của các span được chọn. Nếu service xử lý nhiều request song song, tổng exclusive time trong một phút có thể lớn hơn 60 giây vì đó là tổng thời gian trên nhiều request hoặc worker, không phải thời gian đồng hồ của cả hệ thống.

## 9. Các tình huống dễ tính sai

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Cộng duration của span cha và span con | Các khoảng lồng nhau bị tính hai lần | Dùng inclusive duration cho góc nhìn end-to-end và exclusive time cho phần riêng |
| Cộng duration của các span con chồng lấp | Một khoảng thời gian có thể thuộc nhiều nhánh song song | Tính hợp các khoảng con trực tiếp |
| Trừ cả span con lẫn mọi hậu duệ khỏi span cha | Hậu duệ đã nằm trong khoảng của span con | Chỉ trừ hợp khoảng của các con trực tiếp |
| Gọi exclusive time là CPU time | Exclusive vẫn có thể chứa thời gian chờ không được instrument | Dùng profiler và CPU metrics cho phân tích CPU |
| Coi mọi span link là quan hệ cha-con | Span link biểu diễn liên kết, không xác định khoảng lồng nhau | Chỉ dùng quan hệ parent span ID để tính phần được bao phủ |
| Bỏ qua span đến ngoài khoảng cha | Khoảng con vượt ra ngoài vòng đời cha có thể báo hiệu lifecycle hoặc clock issue | Cắt khoảng khi tính và điều tra instrumentation |
| So sánh trace khác operation hoặc môi trường | Khác biệt workload làm phép so sánh thiếu ý nghĩa | So sánh cùng service, operation và nhóm request tương đương |

Một trường hợp đặc biệt là span con kết thúc sau span cha. Nếu span cha đại diện cho toàn bộ request, hãy kiểm tra xem cha có bị kết thúc quá sớm hay không. Với tác vụ tách rời khỏi request, có thể cần một trace hoặc span riêng và liên kết bằng span link thay vì kéo dài span cha một cách giả tạo.

Đồng hồ giữa các máy cũng có thể lệch. Trace phân tán dùng timestamp từ nhiều process và host; sai lệch đồng hồ có thể làm span con trông như bắt đầu trước span cha hoặc kết thúc sau cha. Cần đồng bộ thời gian của node và kiểm tra timestamp trước khi kết luận quan hệ thực thi bất thường. Việc hợp khoảng chỉ có ý nghĩa khi timestamp đủ nhất quán.

## 10. Quy trình điều tra chi phí bằng trace

Có thể áp dụng quy trình sau khi một endpoint chậm hoặc chi phí xử lý tăng:

1. Tìm trace đại diện theo service, operation và khoảng thời gian có cảnh báo.
2. Chọn trace có duration gần p95 hoặc thuộc nhóm chậm bất thường; ghi lại Trace ID và môi trường.
3. Mở span gốc và ghi nhận inclusive duration.
4. Liệt kê span con trực tiếp, lấy timestamp bắt đầu và kết thúc của từng span.
5. Hợp nhất các khoảng con để tính thời gian được bao phủ và exclusive time của span cha.
6. Chọn span con có inclusive duration lớn rồi lặp lại phép tính ở cấp đó.
7. Xác định nhánh chi phối thời gian request, đồng thời phân biệt nhánh tuần tự với nhánh song song.
8. Đối chiếu span có exclusive time lớn với log, metrics, database telemetry hoặc profiler.
9. Lặp lại trên nhiều trace cùng operation để xác nhận mẫu hình có tính lặp lại.
10. Ghi nhận các span chưa được instrument hoặc khoảng thời gian bất thường để cải thiện telemetry.

Một trace duy nhất giúp hình thành giả thuyết, nhưng không đủ để khẳng định nguyên nhân diện rộng. Hãy so sánh nhiều trace và kết hợp metrics về latency, throughput, error rate, queue depth, connection pool và CPU. Jaeger cho biết các thao tác được instrument diễn ra khi nào và liên kết với nhau ra sao; dữ liệu bổ sung giúp giải thích vì sao chúng tốn thời gian.

## 11. Checklist diễn giải thời gian

- [ ] Đã xác định đúng span gốc hoặc span đại diện cho request.
- [ ] Inclusive time được hiểu là toàn bộ thời gian span tồn tại.
- [ ] Exclusive time được tính từ hợp khoảng của các span con trực tiếp.
- [ ] Các span con chồng lấp được hợp nhất trước khi trừ.
- [ ] Không trừ lặp các span hậu duệ đã nằm trong khoảng của con trực tiếp.
- [ ] Span link không bị nhầm thành quan hệ cha-con.
- [ ] Khoảng thời gian con được cắt theo phạm vi span cha khi tính toán.
- [ ] Thực thi song song được phân biệt với thời gian tuần tự.
- [ ] Exclusive time không bị diễn giải nhầm thành CPU time.
- [ ] Timestamp, đơn vị thời gian và đồng hồ giữa các host được kiểm tra.
- [ ] Trace được so sánh với request cùng service, operation và workload.
- [ ] Kết luận được đối chiếu với metrics, logs hoặc profiler khi cần.

Inclusive time cho biết thao tác mất bao lâu theo thời gian thực; exclusive time cho biết phần khoảng thời gian chưa được bao phủ bởi các span con trực tiếp. Khi hợp nhất đúng các khoảng chồng lấp và đọc quan hệ span theo từng cấp, người vận hành có thể tránh cộng trùng duration, nhận diện phần xử lý chưa được instrument và xác định nhánh cần điều tra sâu hơn trong Jaeger v2.
