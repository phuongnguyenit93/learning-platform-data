# Cấp phát, thu gom rác và biến động do môi trường chạy

Hai lần chạy cùng một thuật toán trên cùng dữ liệu có thể cho thời gian khác nhau. Một nguyên nhân thường bị bỏ qua là lượng bộ nhớ được cấp phát trong quá trình thực hiện và cách môi trường chạy thu hồi bộ nhớ. Thuật toán tạo nhiều đối tượng ngắn hạn có thể kích hoạt bộ thu gom rác (garbage collector, GC); một đợt thu gom có thể làm tăng độ trễ, thay đổi mức sử dụng CPU và ảnh hưởng đến các thao tác khác trong cùng tiến trình.

Chi phí thực nghiệm vì thế không chỉ phụ thuộc số phép toán của thuật toán. Nó còn phụ thuộc tốc độ cấp phát, tuổi thọ đối tượng, kích thước heap, chính sách GC, biên dịch động, bộ nhớ đệm và lịch chạy của hệ điều hành. Muốn so sánh hai cách cài đặt công bằng, cần đo cả thời gian, lượng cấp phát và hành vi thu gom rác, đồng thời kiểm soát các yếu tố môi trường.

Sau bài học, người học có thể:

- Giải thích vì sao cấp phát bộ nhớ và thu gom rác làm thay đổi thời gian chạy.
- Phân biệt số đối tượng được tạo, số byte được cấp phát và lượng bộ nhớ còn sống.
- Mô tả các pha phổ biến của GC thế hệ và GC đánh dấu, quét, nén.
- Phân tích ảnh hưởng của tuổi thọ đối tượng và tốc độ cấp phát đến số lần thu gom.
- Nhận biết biến động do JIT warm-up, hệ điều hành, bộ nhớ đệm và tải nền.
- Thiết kế benchmark có warm-up, lặp lại, đo phân vị và ghi nhận chỉ số GC.
- Diễn giải kết quả đo mà không nhầm chi phí thuật toán với nhiễu môi trường.

## 1. Vì sao cùng thuật toán có thời gian khác nhau?

Độ phức tạp tiệm cận mô tả cách chi phí tăng theo kích thước đầu vào trong một mô hình tính toán. Thời gian đồng hồ của một lần chạy còn chịu ảnh hưởng của trạng thái hệ thống tại thời điểm đo.

Các nguyên nhân phổ biến:

- Heap còn nhiều vùng trống hay sắp chạm ngưỡng kích hoạt GC.
- Đối tượng được tạo ra sống rất ngắn hay tồn tại lâu và phải được giữ lại.
- GC chạy đồng bộ làm tạm dừng luồng ứng dụng hay chạy đồng thời với ứng dụng.
- Mã đã được JIT biên dịch tối ưu hay vẫn đang chạy ở tầng thông dịch.
- Dữ liệu đã nằm trong cache CPU hay phải truy cập RAM.
- Hệ điều hành đang chạy tác vụ nền, đổi lịch luồng hoặc cấp phát bộ nhớ vật lý.
- CPU thay đổi tần số do giới hạn nhiệt hoặc chính sách tiết kiệm năng lượng.

Vì vậy, một benchmark chỉ báo thời gian trung bình mà không ghi nhận trạng thái runtime có thể dẫn đến kết luận sai. Hai thuật toán có cùng số phép toán nhưng tạo lượng đối tượng khác nhau có thể có hành vi GC rất khác.

## 2. Cấp phát là một phần của chi phí thực thi

Khi chương trình tạo một đối tượng, runtime thường phải:

1. Tìm vùng nhớ phù hợp trong heap hoặc vùng cấp phát.
2. Cập nhật con trỏ cấp phát.
3. Khởi tạo header và các trường của đối tượng.
4. Ghi giá trị mặc định hoặc giá trị ban đầu.
5. Cập nhật metadata cần thiết cho GC hoặc bộ nhớ an toàn.

Trong nhiều runtime, cấp phát một đối tượng nhỏ có thể rất nhanh nhờ con trỏ cấp phát theo luồng. Tuy nhiên, khi tổng lượng cấp phát lớn, chương trình có thể làm heap tăng nhanh và kích hoạt GC. Chi phí toàn bộ gồm cả thao tác tạo đối tượng và phần công việc thu hồi sau đó.

Gọi:

- \(A\): tổng số đối tượng được tạo.
- \(s_i\): kích thước đối tượng thứ \(i\).
- \(B_{\mathrm{alloc}}=\sum_i s_i\): tổng byte được cấp phát trong một khoảng đo.
- \(L\): lượng bộ nhớ của các đối tượng còn sống tại một thời điểm.
- \(\lambda\): tốc độ cấp phát, tính bằng byte trên giây.

Hai chương trình có cùng \(L\) vẫn có thể có \(B_{\mathrm{alloc}}\) rất khác. Chương trình tạo và bỏ đi nhiều đối tượng tạm thời có thể cấp phát hàng gigabyte trong khi heap sống chỉ vài chục megabyte.

## 3. Phân biệt bộ nhớ cấp phát, bộ nhớ sống và bộ nhớ heap

Ba đại lượng sau không nên bị dùng thay thế cho nhau:

| Đại lượng | Ý nghĩa |
|---|---|
| Tổng lượng cấp phát | Tổng byte mà chương trình đã xin trong khoảng đo |
| Heap sống (live heap) | Bộ nhớ của các đối tượng còn được tham chiếu và cần giữ lại |
| Heap đã cam kết hoặc đã cấp cho runtime | Vùng bộ nhớ runtime giữ để phục vụ cấp phát, có thể lớn hơn heap sống |

Ví dụ, một vòng lặp tạo 10 triệu đối tượng nhỏ rồi bỏ tham chiếu. Tổng lượng cấp phát có thể lớn, nhưng sau khi GC thu hồi, heap sống có thể trở lại gần mức ban đầu. Runtime vẫn có thể giữ vùng heap đã cấp để tái sử dụng thay vì trả ngay toàn bộ bộ nhớ cho hệ điều hành.

Do đó, chỉ nhìn biểu đồ heap sau khi chạy không đủ để biết chương trình đã cấp phát bao nhiêu. Cần đo allocation rate hoặc tổng byte cấp phát riêng.

## 4. Bộ thu gom rác làm việc như thế nào?

GC tự động xác định đối tượng nào còn có thể được chương trình truy cập và thu hồi vùng nhớ của đối tượng không còn cần thiết. Các thuật toán GC khác nhau về cách xác định đối tượng sống, cách di chuyển dữ liệu và mức độ tạm dừng ứng dụng.

Một số cơ chế thường gặp:

- **Mark-sweep:** đánh dấu đối tượng còn sống từ các gốc tham chiếu, sau đó quét và thu hồi vùng của đối tượng không được đánh dấu.
- **Mark-compact:** đánh dấu đối tượng sống rồi di chuyển chúng để gom vùng trống thành các đoạn liên tục.
- **Copying collector:** sao chép đối tượng sống sang vùng mới và bỏ toàn bộ vùng cũ sau khi hoàn tất.
- **Reference counting:** duy trì số tham chiếu; khi số đếm về 0, đối tượng có thể được thu hồi, nhưng chu trình tham chiếu cần cơ chế bổ sung.

Mỗi cơ chế có đánh đổi về thời gian CPU, bộ nhớ phụ, phân mảnh và độ trễ. Một runtime có thể kết hợp nhiều cơ chế trong các vùng heap khác nhau.

## 5. GC thế hệ và tuổi thọ đối tượng

Nhiều bộ thu gom rác dùng giả định thực nghiệm rằng phần lớn đối tượng mới tạo sẽ chết sớm. Heap được chia thành các thế hệ:

- Vùng trẻ (young generation) chứa đối tượng mới.
- Đối tượng còn sống qua một số lần thu gom có thể được chuyển lên vùng già (old generation).
- Một số runtime có vùng riêng cho đối tượng lớn hoặc vùng nhớ đặc biệt.

GC trẻ thường thu gom thường xuyên hơn và có thể nhanh vì chỉ cần xem xét vùng nhỏ. GC già thường tốn kém hơn vì vùng dữ liệu lớn và có nhiều đối tượng sống lâu.

Quá trình khái quát:

    Cấp phát đối tượng mới
            |
            v
       Young generation
            |
       còn sống qua GC?
          /       \
        không       có
         |          |
      thu hồi    tiếp tục giữ
                    |
              sống đủ lâu?
                 /    \
               không    có
                |       |
           ở vùng trẻ  promote
                        |
                        v
                 Old generation

Nếu thuật toán tạo nhiều đối tượng ngắn hạn, GC trẻ có thể thu hồi chúng nhanh. Nếu thuật toán giữ nhiều đối tượng sống lâu, chúng có thể được promote và làm các lần GC già tốn kém hơn.

## 6. Allocation rate và thời điểm kích hoạt GC

Tốc độ cấp phát \(\lambda\) cho biết chương trình tạo ra bao nhiêu byte mới trong một đơn vị thời gian. Khi vùng cấp phát còn trống, ứng dụng có thể chạy nhanh. Khi vùng này đầy hoặc đạt ngưỡng chính sách, GC phải chạy để thu hồi hoặc mở rộng vùng nhớ.

Một mô hình trực giác:

\[
\text{thời gian đến ngưỡng}
\approx
\frac{\text{dung lượng trống khả dụng}}{\lambda}.
\]

Đây chỉ là ước lượng đơn giản. Trong runtime thực, dung lượng trống, lượng đối tượng sống, vùng cấp phát theo luồng, ngưỡng heap và lịch GC thay đổi liên tục.

Nếu hai thuật toán có cùng số phép toán nhưng một thuật toán cấp phát 200 MB mỗi giây còn thuật toán kia chỉ cấp phát 5 MB mỗi giây, số lần GC và thời gian dành cho GC có thể khác đáng kể.

Khi benchmark, nên ghi:

- Byte được cấp phát trên mỗi thao tác.
- Tổng byte cấp phát mỗi giây.
- Số lần GC theo từng thế hệ hoặc vùng.
- Thời gian tạm dừng và tổng thời gian GC.
- Heap sống trước và sau các đợt thu gom.

## 7. Stop-the-world và GC đồng thời

Một số pha GC cần tạm dừng các luồng ứng dụng để quét gốc tham chiếu, cập nhật con trỏ hoặc đảm bảo trạng thái heap nhất quán. Khoảng tạm dừng này thường được gọi là stop-the-world pause.

GC đồng thời thực hiện một phần công việc trong khi ứng dụng tiếp tục chạy. Cách này có thể giảm thời gian tạm dừng dài, nhưng không miễn phí:

- GC dùng thêm CPU trong lúc ứng dụng chạy.
- Có thể cần bộ nhớ dự trữ để chứa dữ liệu thay đổi.
- Runtime phải theo dõi các tham chiếu được ghi trong khi GC đang chạy.
- Có thể phát sinh nhiều pha ngắn thay vì một pha dài.

Vì vậy, cần phân biệt:

- **Throughput:** tỷ lệ thời gian CPU dành cho ứng dụng thay vì GC.
- **Pause time:** thời gian ứng dụng bị tạm dừng.
- **Tail latency:** độ trễ ở các phân vị cao như p95, p99.

Một collector tối ưu throughput có thể chấp nhận pause dài hơn. Collector tối ưu độ trễ có thể dùng nhiều CPU hoặc bộ nhớ hơn để giảm pause.

## 8. Chi phí GC không chỉ là thời gian tạm dừng

Nếu benchmark chỉ đo pause, ta có thể bỏ qua phần GC chạy đồng thời. Nếu chỉ đo tổng thời gian GC, ta có thể không thấy một pause ngắn nhưng ảnh hưởng lớn đến p99.

Các chỉ số cần phân biệt:

| Chỉ số | Câu hỏi |
|---|---|
| Số lần GC | Thu gom xảy ra thường xuyên đến đâu? |
| Tổng thời gian GC | Runtime tiêu tốn bao nhiêu thời gian cho thu gom? |
| Pause tối đa | Lần tạm dừng dài nhất là bao nhiêu? |
| Phân vị pause | 95% hoặc 99% lần pause không vượt ngưỡng nào? |
| Allocation rate | Ứng dụng tạo dữ liệu mới nhanh đến đâu? |
| Promotion rate | Bao nhiêu dữ liệu sống lâu và chuyển lên thế hệ già? |
| Heap sống sau GC | Dữ liệu thực sự cần giữ lại có tăng không? |

Một chương trình có pause ngắn nhưng GC chạy liên tục có thể giảm throughput. Một chương trình có throughput cao nhưng thỉnh thoảng pause dài có thể không phù hợp với dịch vụ thời gian thực.

## 9. Biến động do JIT và warm-up

Trong runtime có biên dịch động (Just-in-Time, JIT), mã thường bắt đầu ở dạng thông dịch hoặc mã chưa được tối ưu. Khi một phương thức được gọi đủ nhiều, runtime có thể biên dịch nó thành mã máy và tối ưu dựa trên hành vi quan sát được.

Vì vậy, lần chạy đầu có thể bao gồm:

- Nạp lớp hoặc module.
- Liên kết phương thức và khởi tạo runtime.
- Tạo cấu trúc dữ liệu ban đầu.
- Biên dịch JIT.
- Thu thập hồ sơ thực thi.
- Tối ưu hoặc hủy tối ưu khi giả định thay đổi.

Nếu đo ngay từ lần gọi đầu tiên, kết quả có thể phản ánh chi phí khởi động thay vì hiệu năng ổn định. Benchmark cần phân biệt:

- **Cold start:** thời gian từ lúc khởi chạy đến khi có kết quả đầu tiên.
- **Warm-up:** giai đoạn runtime nạp, biên dịch và ổn định.
- **Steady state:** giai đoạn hành vi đã ổn định theo mô hình đo.

Không nên loại bỏ warm-up nếu ứng dụng thực tế chỉ chạy ngắn. Khi đó cold start là một phần của trải nghiệm và phải được đo riêng.

## 10. Môi trường chạy tạo ra nhiễu như thế nào?

Ngoài GC và JIT, thời gian còn phụ thuộc:

- **CPU cache:** dữ liệu nóng có thể được đọc nhanh hơn dữ liệu phải nạp từ RAM.
- **Bộ nhớ ảo:** page fault có thể gây độ trễ lớn khi trang chưa nằm trong RAM.
- **Lập lịch hệ điều hành:** luồng benchmark có thể bị tạm dừng để chạy tác vụ khác.
- **Tần số CPU:** turbo boost, giới hạn nhiệt và chế độ tiết kiệm điện làm thay đổi tốc độ xử lý.
- **NUMA:** truy cập bộ nhớ ở node khác có thể chậm hơn truy cập bộ nhớ cục bộ.
- **Tải nền:** tiến trình khác tranh CPU, băng thông bộ nhớ hoặc I/O.
- **Trạng thái lưu trữ:** page cache và bộ đệm thiết bị làm các lần đọc có thời gian khác nhau.

Một phép đo đơn lẻ không đủ để tách những ảnh hưởng này. Cần lặp lại, ghi nhận môi trường và báo cáo phân phối thời gian.

## 11. Thiết kế benchmark có warm-up

Một benchmark cơ bản nên tách khởi tạo, warm-up và đo:

    prepare input and runtime state

    for each warmup iteration:
        run workload
        discard timing result

    for each measurement iteration:
        reset or recreate required state
        start timer
        run workload
        stop timer
        record duration and allocation metrics

Các nguyên tắc:

- Warm-up đủ để mã đi vào trạng thái đại diện cho workload thực tế.
- Không tái sử dụng dữ liệu đã bị biến đổi nếu điều đó làm thay đổi công việc giữa các lần chạy.
- Đảm bảo kết quả được sử dụng để compiler không loại bỏ phần tính toán.
- Đo nhiều lần và báo cáo phân phối, không chỉ một giá trị trung bình.
- Nếu cần đo cold start, chạy trong tiến trình mới và báo cáo riêng.

Warm-up không nên được kéo dài tùy ý để loại mọi biến động. Nó phải tương ứng với trạng thái mà ứng dụng thật sẽ đạt tới.

## 12. Đo thời gian và phân vị độ trễ

Giả sử thời gian các lần chạy được sắp xếp:

\[
t_{(1)}\le t_{(2)}\le\cdots\le t_{(m)}.
\]

Trung vị p50 là giá trị ở giữa phân phối. p95 là ngưỡng mà khoảng 95% quan sát không vượt qua; p99 mô tả phần đuôi chậm hơn.

Ví dụ, một benchmark có:

| Chỉ số | Thời gian |
|---|---:|
| p50 | 12 ms |
| p95 | 18 ms |
| p99 | 90 ms |
| lớn nhất quan sát | 140 ms |

Trung vị 12 ms có thể che giấu các lần pause GC hoặc page fault làm p99 tăng cao. Với dịch vụ tương tác hoặc hệ thống có deadline, phân vị cao thường quan trọng hơn trung bình.

Khi so sánh hai phiên bản, cần dùng cùng cách đo, cùng số lần chạy và cùng quy tắc tính phân vị. Không nên so p50 của phiên bản này với trung bình của phiên bản khác.

## 13. Đo lượng cấp phát và hồ sơ bộ nhớ

Để hiểu chi phí cấp phát, cần đo nhiều hơn thời gian:

- Số byte cấp phát trên mỗi thao tác.
- Số đối tượng được tạo theo loại.
- Kích thước đối tượng và cấu trúc chứa.
- Heap sống sau GC.
- Tỷ lệ đối tượng được giữ lại qua nhiều chu kỳ GC.
- Số lần cấp phát mảng lớn hoặc vùng nhớ đặc biệt.

Allocation profiler giúp xác định nơi tạo ra nhiều đối tượng. Heap profiler giúp xem đối tượng nào còn được giữ và đường tham chiếu nào khiến chúng sống lâu. Hai loại hồ sơ trả lời hai câu hỏi khác nhau:

- Allocation profile: chương trình tạo đối tượng ở đâu và với tốc độ nào?
- Heap profile: đối tượng nào còn sống, chiếm bao nhiêu bộ nhớ và vì sao chưa thể thu hồi?

Một thuật toán có allocation rate cao nhưng heap sống nhỏ có thể đang tạo nhiều đối tượng tạm thời. Một thuật toán có allocation rate thấp nhưng heap sống tăng liên tục có thể bị giữ tham chiếu ngoài ý muốn hoặc có cấu trúc dữ liệu tích lũy.

## 14. Thí nghiệm: tạo đối tượng mới hay tái sử dụng bộ đệm?

Giả sử một chương trình xử lý \(N\) bản ghi. Mỗi bản ghi cần một vùng tạm để phân tích.

**Cách A:** tạo một đối tượng tạm mới cho mỗi bản ghi, sau đó bỏ tham chiếu.

**Cách B:** tạo một bộ đệm và tái sử dụng nó cho nhiều bản ghi.

Nếu mỗi đối tượng tạm có kích thước \(s\), cách A có tổng lượng cấp phát xấp xỉ:

\[
B_{\mathrm{alloc}}=Ns.
\]

Cách B có thể chỉ cấp phát một lần hoặc một số lần khi tăng dung lượng. Điều này có thể giảm allocation rate và số lần GC.

Tuy nhiên, tái sử dụng bộ đệm không phải lúc nào cũng nhanh hơn:

- Bộ đệm lớn có thể giữ nhiều bộ nhớ sống lâu.
- Việc xóa hoặc khởi tạo lại bộ đệm có thể tốn thời gian.
- Tái sử dụng không an toàn giữa nhiều luồng nếu thiếu đồng bộ.
- Dữ liệu cũ có thể vô tình bị giữ tham chiếu.
- Object pooling có thể làm tăng độ phức tạp và giảm locality nếu pool quá lớn.

Vì vậy, cần đo cả thời gian, allocation rate, heap sống và độ trễ GC. Không nên kết luận chỉ từ số đối tượng được tạo.

## 15. Kiểm soát biến trong thí nghiệm

Khi so sánh hai cách cài đặt, các yếu tố sau nên được giữ giống nhau:

- Cùng phần cứng, hệ điều hành và phiên bản runtime.
- Cùng dữ liệu đầu vào và cùng thứ tự xử lý.
- Cùng giới hạn heap và cấu hình GC, trừ khi chính cấu hình đó là biến đang nghiên cứu.
- Cùng số luồng và mức tải nền.
- Cùng trạng thái warm-up.
- Cùng cách đo thời gian và allocation.

Nếu đang so sánh hai collector hoặc hai cấu hình heap, chỉ thay đổi yếu tố được nghiên cứu và ghi rõ các thay đổi đó. Không nên thay đồng thời heap size, GC algorithm, số luồng và workload rồi quy kết kết quả cho một yếu tố.

Nên chạy nhiều tiến trình độc lập (forks) khi cần giảm ảnh hưởng của trạng thái runtime tích lũy giữa các lần đo. Thứ tự chạy các biến thể có thể được xáo trộn để tránh việc một phiên bản luôn chạy khi máy đang nóng hoặc tải nền thấp.

## 16. Microbenchmark và macrobenchmark

Microbenchmark đo một thao tác nhỏ, chẳng hạn tạo đối tượng, nối chuỗi hoặc phân tích một bản ghi. Nó hữu ích để cô lập chi phí nhưng dễ bị ảnh hưởng bởi JIT, dead-code elimination, cache và trạng thái GC.

Macrobenchmark đo workload gần với ứng dụng thật, chẳng hạn xử lý một tệp lớn hoặc phục vụ một lượng yêu cầu. Nó phản ánh tương tác giữa thuật toán, runtime, I/O và hệ thống, nhưng khó xác định nguyên nhân của biến động.

| Loại benchmark | Ưu điểm | Hạn chế |
|---|---|---|
| Microbenchmark | Cô lập thao tác, dễ lặp lại | Dễ bị tối ưu hóa và không đại diện workload tổng |
| Macrobenchmark | Phản ánh hành vi toàn hệ thống | Khó cô lập nguyên nhân, cần môi trường kiểm soát |
| Stress/soak test | Phát hiện tích lũy heap và suy giảm dài hạn | Tốn thời gian, chịu ảnh hưởng môi trường |

Một quy trình tốt thường dùng microbenchmark để tìm nguyên nhân và macrobenchmark để xác nhận lợi ích ở cấp ứng dụng.

## 17. Diễn giải log GC và hồ sơ runtime

Khi thời gian chạy có đỉnh bất thường, hãy đối chiếu timestamp của benchmark với log GC:

- Có GC xảy ra đúng lúc độ trễ tăng không?
- Pause có dài hay GC chạy đồng thời?
- Heap sống trước và sau GC thay đổi thế nào?
- Có nhiều đối tượng được promote lên vùng già không?
- Có đợt cấp phát mảng hoặc đối tượng lớn không?
- Có chuỗi GC liên tiếp do tốc độ cấp phát vượt khả năng thu hồi không?

Nếu p99 tăng cùng các pause dài, GC có thể là nguyên nhân trực tiếp. Nếu không có pause nhưng throughput giảm, GC đồng thời có thể đang tranh CPU hoặc băng thông bộ nhớ. Nếu heap sống tăng qua thời gian, cần kiểm tra retention và rò rỉ tham chiếu.

Không phải mọi đỉnh độ trễ đều do GC. Page fault, tác vụ nền, JIT compilation và I/O cũng có thể tạo đỉnh. Cần kết hợp nhiều nguồn dữ liệu thay vì suy luận từ một biểu đồ.

## 18. Cấp phát và độ phức tạp của thuật toán

Hai thuật toán có cùng độ phức tạp \(O(n\log n)\) vẫn có thể khác nhau về:

- Số đối tượng được tạo.
- Số byte cấp phát.
- Mức độ tái sử dụng dữ liệu.
- Số lần duyệt và sao chép mảng.
- Kích thước working set.
- Áp lực lên GC và cache.

Ví dụ, một thuật toán sắp xếp tạo nhiều nút hoặc tuple tạm thời có thể kích hoạt GC thường xuyên hơn thuật toán sắp xếp tại chỗ. Cả hai có thể có cùng bậc thời gian lý thuyết nhưng hằng số và phân phối độ trễ rất khác.

Khi báo cáo hiệu năng, nên tách:

\[
T_{\mathrm{observed}}
=T_{\mathrm{algorithm}}
+T_{\mathrm{allocation}}
+T_{\mathrm{GC}}
+T_{\mathrm{runtime}}
+T_{\mathrm{environment}}.
\]

Đây là cách phân rã khái niệm, không phải các thành phần luôn cộng độc lập. Một số pha GC có thể chồng lấp với CPU; runtime và môi trường có thể tương tác. Mục đích là nhắc người phân tích xem xét từng nguồn chi phí.

## 19. Quy trình thực nghiệm cho cấp phát và GC

Khi đo một thuật toán có nhiều cấp phát, hãy thực hiện:

1. **Mô tả workload.** Kích thước đầu vào, số thao tác, số luồng và tuổi thọ dữ liệu.
2. **Chốt môi trường.** Phần cứng, hệ điều hành, runtime, heap size và collector.
3. **Tách cold start và steady state.** Quyết định có cần đo cả hai hay không.
4. **Thiết kế warm-up.** Đưa mã vào trạng thái đại diện nhưng không che mất hành vi thực tế.
5. **Đo thời gian nhiều lần.** Ghi p50, p95, p99, trung bình và giá trị lớn nhất quan sát.
6. **Đo cấp phát.** Ghi byte cấp phát, số đối tượng và allocation rate.
7. **Đo GC.** Ghi số lần thu gom, tổng thời gian, pause, promotion và heap sống.
8. **Thu hồ sơ.** Dùng allocation profile, heap profile và log GC để tìm điểm nóng.
9. **Thay đổi một yếu tố.** Ví dụ, so sánh tạo đối tượng mới với tái sử dụng bộ đệm.
10. **Lặp lại trên workload thực.** Xác nhận cải thiện ở macrobenchmark và kiểm tra các trường hợp bất lợi.
11. **Báo cáo giới hạn.** Nêu cấu hình, số lần chạy, phân vị và yếu tố chưa kiểm soát được.

## 20. Những lỗi thực nghiệm thường gặp

**Đo ngay lần chạy đầu rồi kết luận.** JIT, nạp lớp và khởi tạo runtime có thể làm lần đầu khác xa trạng thái ổn định. Cần tách cold start và warm-up.

**Chỉ đo heap sau khi chạy.** Heap hiện tại không cho biết tổng lượng cấp phát. Cần đo allocation rate hoặc tổng byte cấp phát.

**Coi mọi GC là pause của ứng dụng.** GC đồng thời có thể chạy trong khi ứng dụng tiếp tục thực hiện công việc. Cần phân biệt CPU GC, pause và throughput.

**Chỉ báo cáo trung bình.** Một vài pause dài có thể làm p99 xấu dù trung bình tốt. Hãy báo cáo phân vị và số lần chạy.

**Ép GC trước mỗi lần đo mà không giải thích.** Việc ép thu gom có thể tạo trạng thái không giống ứng dụng thật và làm thay đổi cache, heap hoặc lịch GC.

**Thay nhiều cấu hình cùng lúc.** Nếu đổi collector, heap size, số luồng và cách cấp phát cùng lúc, khó xác định nguyên nhân cải thiện.

**Cho rằng object pooling luôn tốt.** Pool có thể giảm cấp phát nhưng làm tăng heap sống, đồng bộ và độ phức tạp. Cần đo trong workload thật.

**Bỏ qua tải nền và nhiệt độ CPU.** Hệ điều hành và phần cứng có thể tạo biến động lớn. Cần ghi nhận môi trường và lặp lại thí nghiệm.

## 21. Bài tập tự kiểm tra

### Bài 1. Allocation rate

Một chương trình tạo 50.000 đối tượng mỗi giây, mỗi đối tượng có kích thước trung bình 160 byte. Hãy tính lượng cấp phát xấp xỉ mỗi giây và lượng cấp phát sau 60 giây nếu tốc độ giữ nguyên.

**Gợi ý:** Nhân số đối tượng với kích thước, rồi nhân tiếp với thời gian.

### Bài 2. Heap sống và tổng cấp phát

Một benchmark cấp phát tổng cộng 4 GB nhưng heap sống sau GC chỉ còn 80 MB. Hai con số này mô tả điều gì khác nhau? Vì sao không thể kết luận chương trình chỉ dùng 80 MB bộ nhớ trong toàn bộ lần chạy?

**Gợi ý:** Phân biệt tổng byte đã tạo với dữ liệu còn được tham chiếu tại một thời điểm.

### Bài 3. Phân vị độ trễ

Hai phiên bản có p50 lần lượt 10 ms và 11 ms. Nhưng p99 lần lượt là 80 ms và 25 ms. Nếu dịch vụ có deadline 50 ms, phiên bản nào có hành vi đuôi tốt hơn? Cần kiểm tra chỉ số GC nào để tìm nguyên nhân?

**Gợi ý:** Xem pause, số lần GC, allocation rate và heap sống.

### Bài 4. Tạo mới hay tái sử dụng

Một thuật toán tạo một đối tượng tạm cho mỗi bản ghi. Phiên bản khác tái sử dụng một bộ đệm. Nêu hai lợi ích có thể có và hai rủi ro của tái sử dụng.

**Gợi ý:** Xét allocation rate, GC, heap sống, dữ liệu cũ và an toàn đa luồng.

### Bài 5. Thiết kế benchmark

Bạn muốn so sánh hai phiên bản cùng độ phức tạp tiệm cận nhưng khác cách cấp phát. Hãy liệt kê các biến cần giữ cố định, các chỉ số phải đo và cách xử lý warm-up.

**Gợi ý:** Cùng workload/runtime/heap/GC, đo thời gian phân vị, allocation bytes, GC pause và tách cold start khỏi steady state.

## 22. Kết luận

Cấp phát bộ nhớ và thu gom rác là một phần của chi phí thực thi, đặc biệt với chương trình tạo nhiều đối tượng hoặc có tuổi thọ dữ liệu phức tạp. Tổng lượng cấp phát, heap sống, allocation rate và thời gian GC mô tả các khía cạnh khác nhau. JIT warm-up, cache, hệ điều hành và tải nền tiếp tục làm thời gian giữa các lần chạy biến động.

Một benchmark đáng tin cậy cần tách cold start khỏi steady state, đo nhiều lần, báo cáo phân vị độ trễ, ghi nhận lượng cấp phát và chỉ số GC, đồng thời kiểm soát môi trường. Khi tối ưu cấp phát, hãy xác nhận lợi ích bằng cả allocation profile và macrobenchmark; giảm số đối tượng tạo ra chưa chắc cải thiện toàn hệ thống nếu bộ nhớ sống, đồng bộ hoặc thời gian xử lý lại tăng lên.
