# Nhận biết tối ưu hóa sớm và thời điểm cần đổi cách biểu diễn

Trong chương **Lựa chọn và thiết kế** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta học cách chọn cấu trúc dữ liệu dựa trên thao tác thực tế, bất biến và chi phí thời gian, bộ nhớ. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời rèn cách phân tích để lựa chọn cấu trúc phù hợp với từng bài toán.

Một chương trình chạy chậm không tự động có nghĩa là cấu trúc dữ liệu đang dùng sai. Ngược lại, một cấu trúc có độ phức tạp lý thuyết tốt cũng không bảo đảm chương trình sẽ nhanh trên dữ liệu và phần cứng thực tế. Thiết kế tốt cần biết khi nào nên giữ cách biểu diễn đơn giản, khi nào cần đo đạc, và khi nào bằng chứng cho thấy nên thay đổi cấu trúc dữ liệu.

**Tối ưu hóa sớm** là việc thêm độ phức tạp nhằm cải thiện hiệu năng trước khi hiểu rõ workload hoặc xác định được nút thắt. **Đổi cách biểu diễn** là thay đổi cách lưu và tổ chức dữ liệu để phù hợp hơn với những thao tác chiếm phần lớn chi phí. Hai việc này có liên quan nhưng không giống nhau: tối ưu hóa có thể chỉ thay đổi một đoạn mã, còn đổi biểu diễn thường ảnh hưởng đến bất biến, API, bộ nhớ và nhiều thao tác cùng lúc.

## 1. Vì sao tối ưu hóa sớm dễ gây lãng phí?

Khi bắt đầu một bài toán, ta thường chưa biết đầy đủ:

- Kích thước dữ liệu điển hình và kích thước cực đại.
- Tỷ lệ đọc, ghi, chèn, xóa và duyệt.
- Phân bố khóa, mức độ trùng lặp và tính cục bộ của truy cập.
- Giới hạn độ trễ, thông lượng và bộ nhớ.
- Phần nào của chương trình thực sự tiêu tốn thời gian.

Nếu tối ưu khi chưa có những thông tin này, ta có thể giải quyết một vấn đề không tồn tại. Ví dụ, thay một mảng động đơn giản bằng cấu trúc cây phức tạp để tăng tốc chèn giữa, trong khi ứng dụng gần như chỉ thêm ở cuối và duyệt tuần tự. Cấu trúc mới làm tăng chi phí cấp phát, quản lý con trỏ, kiểm thử và bảo trì mà không cải thiện workload chính.

Tối ưu quá sớm còn có thể khóa thiết kế vào một giả định sai. Một thuật toán dùng bảng băm có thể nhanh khi khóa phân bố tốt, nhưng nếu dữ liệu thực tế có nhiều va chạm hoặc cần duyệt theo thứ tự thì chi phí và yêu cầu thay đổi. Nếu ta viết quá nhiều mã phụ thuộc vào chi tiết nội bộ của bảng băm, việc chuyển sang cây có thứ tự sẽ khó hơn.

Điều này không có nghĩa là bỏ qua hiệu năng khi thiết kế. Cần chọn một cấu trúc có độ phức tạp phù hợp với quy mô dự kiến, tránh những lựa chọn rõ ràng không thể đáp ứng giới hạn. Điều cần tránh là xây dựng tối ưu phức tạp mà chưa có bằng chứng rằng nó cần thiết.

## 2. Phân biệt ba mức quyết định

Có thể suy nghĩ về quyết định hiệu năng theo ba mức.

### Mức 1: chọn cấu trúc phù hợp ngay từ đầu

Đây là thiết kế cơ bản dựa trên yêu cầu đã biết. Nếu cần truy cập phần tử theo chỉ số thường xuyên, mảng động thường là lựa chọn tự nhiên. Nếu cần lấy phần tử ưu tiên cao nhất lặp đi lặp lại, heap có thể phù hợp. Nếu cần kiểm tra thành viên nhanh theo khóa, bảng băm có thể phù hợp.

Ở mức này, ta không cần biết từng mili giây. Ta cần tránh một cấu trúc có độ phức tạp rõ ràng không phù hợp với quy mô và thao tác bắt buộc.

### Mức 2: giữ thiết kế đơn giản và đo thực tế

Khi nhiều lựa chọn đều hợp lý, hãy triển khai cách dễ hiểu, dễ kiểm tra trước. Đo thời gian, bộ nhớ và số lần thực hiện các thao tác trên dữ liệu đại diện. Kết quả đo cho biết chi phí đang tập trung ở đâu.

Ví dụ, một chương trình tìm kiếm tuyến tính trong danh sách có thể đủ nhanh với vài chục phần tử. Chuyển sang bảng băm có thể làm tăng thời gian khởi tạo, bộ nhớ và độ phức tạp của mã. Nếu số phần tử nhỏ và truy vấn hiếm, thay đổi đó có thể không đem lại lợi ích.

### Mức 3: thay đổi khi có bằng chứng

Nếu phép đo cho thấy một thao tác thường xuyên chiếm phần lớn thời gian hoặc cấu trúc hiện tại vượt giới hạn bộ nhớ, ta có lý do để đổi thuật toán hoặc biểu diễn. Khi đó, quyết định cần gắn với một mục tiêu có thể kiểm tra, chẳng hạn giảm thời gian tra cứu p95, giảm số lần cấp phát, hoặc giới hạn bộ nhớ đỉnh.

Ba mức này tạo thành một vòng lặp: hiểu yêu cầu, chọn thiết kế hợp lý, đo workload, tìm nút thắt, thay đổi và đo lại.

## 3. Độ phức tạp là bộ lọc đầu tiên, không phải kết quả benchmark

Phân tích Big-O giúp dự đoán cách chi phí tăng theo kích thước đầu vào. Nó đặc biệt hữu ích khi so sánh những thuật toán có tốc độ tăng trưởng khác nhau.

| Thao tác | Mảng động | Danh sách liên kết đơn | Bảng băm điển hình |
|---|---:|---:|---:|
| Truy cập theo chỉ số | O(1) | O(n) | Không phải thao tác tự nhiên |
| Tìm theo giá trị/khóa | O(n) nếu không có chỉ mục | O(n) | O(1) kỳ vọng |
| Thêm cuối | O(1) khấu hao nếu có dung lượng dự phòng | O(n) nếu không giữ con trỏ cuối; O(1) nếu có | O(1) kỳ vọng |
| Chèn đầu | O(n) do dịch phần tử | O(1) nếu đã có nút mới | Không áp dụng trực tiếp |
| Xóa một phần tử đã định vị | O(n) do dịch phần tử | O(1) nếu đã có nút trước nó và quản lý đúng liên kết | O(1) kỳ vọng theo khóa |

Các độ phức tạp trong bảng là mô hình khái quát. Chúng bỏ qua kích thước phần tử, chi phí băm, va chạm, cấp phát, cache và cách cài đặt. Danh sách liên kết có thể xóa một nút trong O(1) khi đã có đúng con trỏ đến nút trước; nếu phải tìm nút đó, tổng thao tác vẫn là O(n).

Big-O không cho biết hệ số hằng, chi phí cấp phát hay mức độ tận dụng cache. Với n nhỏ, một vòng lặp tuyến tính trên mảng liên tục có thể nhanh hơn một cấu trúc cây dù cây có thời gian tìm kiếm O(log n). Khi n rất lớn hoặc thao tác lặp lại đủ nhiều, xu hướng tăng trưởng có thể trở thành yếu tố quyết định.

Vì vậy, hãy dùng phân tích độ phức tạp để loại lựa chọn không phù hợp, sau đó dùng đo đạc để đánh giá những lựa chọn còn lại.

## 4. Vì sao biểu diễn liên tục thường nhanh hơn dự đoán?

Một mảng động lưu phần tử liên tiếp trong bộ nhớ. Khi duyệt, CPU có thể đọc các phần tử gần nhau, tận dụng cache line và khả năng prefetch. Việc truy cập theo chỉ số cũng không cần lần theo con trỏ.

Danh sách liên kết lưu các nút ở những vị trí có thể rải rác. Mỗi bước duyệt phải đọc con trỏ next để biết địa chỉ tiếp theo. CPU khó dự đoán địa chỉ của nút kế tiếp, và một lần cache miss có thể làm luồng duyệt phải chờ bộ nhớ.

Vì vậy, dù cả hai cách duyệt đều có độ phức tạp O(n), chi phí thực tế có thể khác đáng kể. Một ví dụ đơn giản:

~~~text
Mảng:
[ A ][ B ][ C ][ D ][ E ][ F ]
   ->   ->   ->   ->   ->

Danh sách liên kết:
[ A ] -> [ D ] -> [ B ] -> [ F ] -> [ C ] -> [ E ]
  mỗi nút có thể nằm ở một vùng nhớ khác
~~~

Điều này không có nghĩa mảng luôn tốt hơn. Danh sách liên kết có thể chèn hoặc xóa tại vị trí đã biết mà không cần dịch cả dãy phần tử. Nhưng nếu workload chủ yếu là duyệt, tính cục bộ bộ nhớ có thể quan trọng hơn lợi ích cập nhật tại chỗ.

Khi chọn biểu diễn, hãy hỏi không chỉ “thao tác có O(1) hay O(log n)?” mà còn “dữ liệu nằm ở đâu, có được truy cập tuần tự không, có bao nhiêu lần cấp phát, và mỗi thao tác phải chạm đến bao nhiêu cache line?”

## 5. Ví dụ: khi nào đổi danh sách liên kết thành mảng động?

Giả sử một ứng dụng lưu danh sách tác vụ. Ban đầu, ta chọn danh sách liên kết vì nghĩ rằng thường xuyên thêm và xóa phần tử. Sau khi đo, thấy chương trình thực tế:

- Duyệt gần như toàn bộ danh sách ở mỗi vòng xử lý.
- Thêm phần tử chủ yếu ở cuối.
- Xóa phần tử chỉ xảy ra thỉnh thoảng.
- Số tác vụ thường nằm trong một khoảng tương đối ổn định.

Danh sách liên kết có thể không còn phù hợp. Mảng động cho phép duyệt tuần tự nhanh, giảm số lần cấp phát nút và truy cập theo chỉ số trực tiếp. Thêm cuối có chi phí O(1) khấu hao; thỉnh thoảng mảng phải cấp phát vùng lớn hơn và sao chép phần tử, nhưng chi phí này được phân bổ trên nhiều lần thêm.

Ngược lại, nếu ứng dụng cần chèn/xóa ở giữa rất thường xuyên, giữ con trỏ đến vị trí và không cần truy cập ngẫu nhiên, danh sách liên kết có thể vẫn hợp lý.

Trước khi đổi, cần xác định:

1. Thứ tự phần tử có được giữ nguyên không?
2. Các thành phần khác có lưu con trỏ hoặc iterator đến nút không?
3. Có yêu cầu địa chỉ phần tử ổn định không?
4. Dung lượng tối đa có thể biết trước để dự trữ không?
5. Chi phí dịch phần tử khi xóa có chấp nhận được không?

Một thay đổi biểu diễn không chỉ thay cấu trúc bên trong. Nó có thể thay đổi tính hợp lệ của tham chiếu, thứ tự, chi phí xóa và cách các thành phần khác tương tác.

## 6. Ví dụ: bảng băm, cây có thứ tự và mảng đã sắp xếp

Ba cấu trúc có thể cùng lưu các cặp khóa–giá trị nhưng phục vụ workload khác nhau.

| Nhu cầu | Bảng băm | Cây tìm kiếm cân bằng | Mảng đã sắp xếp |
|---|---|---|---|
| Tra cứu một khóa | O(1) kỳ vọng | O(log n) | O(log n) bằng tìm kiếm nhị phân |
| Duyệt theo thứ tự khóa | Không tự nhiên | O(n) | O(n) |
| Lấy khóa nhỏ nhất/lớn nhất | Không tự nhiên nếu không có cấu trúc phụ | O(log n) hoặc O(1) nếu giữ đầu mút | O(1) |
| Chèn khóa mới | O(1) kỳ vọng, có thể cần resize | O(log n) | O(n) do dịch phần tử |
| Bộ nhớ phụ | Bucket và vùng dự phòng | Nút, con trỏ và metadata cân bằng | Có thể thấp, nhưng cần dung lượng liên tục |

Nếu workload chủ yếu tra cứu chính xác theo khóa và không cần thứ tự, bảng băm thường là lựa chọn tốt. Nếu cần truy vấn khoảng, lấy phần tử nhỏ nhất, hoặc duyệt theo thứ tự, cây cân bằng phù hợp hơn. Nếu dữ liệu ít thay đổi nhưng đọc và quét rất nhiều, mảng đã sắp xếp có thể tiết kiệm bộ nhớ và tận dụng tính cục bộ.

Đừng đổi bảng băm thành cây chỉ vì cây có Big-O ổn định hơn trong trường hợp xấu nhất. Hãy đổi khi yêu cầu thứ tự, truy vấn khoảng, giới hạn độ trễ hoặc phân bố khóa thực tế khiến cây đáp ứng mục tiêu tốt hơn.

## 7. Ví dụ: chọn biểu diễn đồ thị theo mật độ

Đồ thị có thể được lưu bằng ma trận kề hoặc danh sách kề.

- **Ma trận kề** dùng O(V²) ô nhớ. Kiểm tra cạnh giữa hai đỉnh có thể O(1), nhưng với đồ thị thưa, phần lớn ô là rỗng.
- **Danh sách kề** dùng O(V + E) bộ nhớ. Duyệt các cạnh đi ra từ một đỉnh tốn thời gian tỷ lệ với bậc của đỉnh; kiểm tra một cạnh có thể phải quét danh sách kề.

Nếu đồ thị dày, số cạnh E gần V² và cần kiểm tra cạnh liên tục, ma trận kề có thể phù hợp. Nếu đồ thị thưa, danh sách kề thường tiết kiệm bộ nhớ đáng kể và phù hợp với BFS/DFS.

Một lựa chọn khác là lưu danh sách kề bằng mảng liên tục như CSR (*Compressed Sparse Row*). CSR lưu các cạnh của từng đỉnh trong các vùng liên tiếp, nhờ đó giảm overhead con trỏ và cải thiện duyệt tuần tự. Tuy nhiên, cập nhật cạnh động có thể khó hơn vì phải sắp xếp hoặc xây dựng lại vùng lưu trữ.

Đây là ví dụ rõ ràng về việc biểu diễn phụ thuộc vào workload: cùng một đồ thị logic, nhưng yêu cầu truy vấn và cập nhật khác nhau có thể dẫn đến cách lưu khác nhau.

## 8. Dấu hiệu cho thấy đã đến lúc đổi cách biểu diễn

Không nên đổi cấu trúc chỉ vì có một lựa chọn khác nghe có vẻ tối ưu hơn. Hãy tìm các dấu hiệu có thể đo hoặc quan sát được:

- **Một thao tác chiếm phần lớn thời gian:** ví dụ, phần lớn thời gian nằm trong tìm kiếm tuyến tính hoặc duyệt nhiều nút rời rạc.
- **Kích thước dữ liệu đã vượt giả định ban đầu:** cấu trúc phù hợp với vài trăm phần tử nhưng không còn phù hợp với hàng triệu phần tử.
- **Bộ nhớ vượt ngân sách:** overhead của con trỏ, object header, bucket dự phòng hoặc bản sao tạm chiếm phần đáng kể.
- **Tỷ lệ thao tác đã thay đổi:** hệ thống từ đọc nhiều chuyển sang ghi nhiều, hoặc bắt đầu cần truy vấn theo khoảng.
- **Chi phí đuôi quá cao:** độ trễ trung vị tốt nhưng p95/p99 vượt yêu cầu do resize, cấp phát, compaction hoặc các trường hợp xấu.
- **Cấu trúc phụ trợ ngày càng phức tạp:** nhiều cache, chỉ mục và bản sao được thêm vào chỉ để bù cho cách biểu diễn ban đầu.
- **Bất biến khó giữ:** nhiều đoạn mã phải đồng bộ dữ liệu giữa các cấu trúc song song, làm tăng nguy cơ sai lệch.

Một dấu hiệu đơn lẻ chưa đủ để kết luận. Ví dụ, thời gian tăng có thể do I/O, mạng, khóa tranh chấp hoặc thuật toán khác chứ không phải cấu trúc dữ liệu. Cần xác định chi phí nằm ở đâu trước khi thay đổi.

## 9. Đo đúng trước khi tối ưu

Một benchmark có ích phải đại diện cho cách chương trình được sử dụng.

### 9.1. Dùng dữ liệu đại diện

Kích thước, phân bố và mẫu truy cập cần gần với môi trường thực. Nếu bảng băm được thử trên khóa phân bố đều nhưng production có nhiều khóa tập trung, kết quả có thể không phản ánh hiệu năng thật. Nếu đồ thị thử nghiệm dày nhưng dữ liệu thực tế rất thưa, phép so sánh ma trận và danh sách kề sẽ sai lệch.

### 9.2. Đo nhiều chỉ số

Tùy mục tiêu, nên theo dõi:

- Thời gian trung vị, p95 và p99.
- Thông lượng, số thao tác mỗi giây.
- Bộ nhớ đỉnh và bộ nhớ trung bình.
- Số lần cấp phát, giải phóng và resize.
- Số cache miss hoặc chỉ số phần cứng có thể đo.
- Số lần đọc/ghi I/O nếu dữ liệu nằm ngoài RAM.
- Mức sử dụng CPU và thời gian chờ khóa.

Một cấu trúc có thể giảm thời gian trung bình nhưng tăng p99 hoặc bộ nhớ đỉnh. Nếu mục tiêu là đáp ứng thời hạn, các giá trị đuôi có thể quan trọng hơn trung bình.

### 9.3. So sánh công bằng

Khi so sánh hai cách biểu diễn, giữ nguyên dữ liệu, thao tác, môi trường chạy và điều kiện đo. Chạy đủ lần để giảm ảnh hưởng của nhiễu hệ thống. Tách thời gian khởi tạo khỏi thời gian thao tác nếu ứng dụng thực tế có vòng đời dài; nếu chương trình chạy một lần rồi thoát, chi phí khởi tạo lại là một phần của workload.

Không nên kết luận từ một lần chạy duy nhất hoặc một microbenchmark quá nhỏ. Benchmark vi mô hữu ích để tìm hiểu một thao tác, nhưng cần xác nhận kết quả trong ứng dụng hoàn chỉnh.

## 10. Đổi biểu diễn mà không làm hỏng hành vi

Khi bằng chứng cho thấy cần đổi, hãy tiến hành theo từng bước có thể kiểm tra.

1. **Ghi lại hành vi hiện tại:** xác định thứ tự, quy tắc trùng lặp, cách xử lý khóa không tồn tại và các bảo đảm về tham chiếu.
2. **Đặt mục tiêu đo được:** ví dụ giảm thời gian tra cứu p95 30%, giảm bộ nhớ 20%, hoặc xử lý một kích thước dữ liệu cụ thể trong ngân sách.
3. **Tạo một lớp truy cập ổn định:** để phần còn lại của chương trình gọi các thao tác như insert, find, erase, iterate thay vì phụ thuộc trực tiếp vào con trỏ hoặc layout nội bộ.
4. **Thay biểu diễn bên trong:** giữ nguyên hành vi quan sát được nếu yêu cầu không đổi.
5. **Kiểm tra bất biến:** sau mỗi thao tác, dữ liệu phải thỏa điều kiện về thứ tự, duy nhất, liên kết hoặc heap property tương ứng.
6. **So sánh kết quả và hiệu năng:** xác nhận cả tính đúng đắn lẫn mục tiêu hiệu năng.
7. **Theo dõi sau triển khai:** workload thực có thể khác benchmark; tiếp tục quan sát và sẵn sàng điều chỉnh.

Ví dụ, khi thay danh sách liên kết bằng mảng động, một iterator hoặc con trỏ đến phần tử có thể bị vô hiệu hóa sau khi resize. API nên làm rõ quy tắc tham chiếu, hoặc dùng chỉ số/handle ổn định hơn nếu các thành phần khác cần giữ vị trí lâu dài.

Nếu cần chuyển dữ liệu đang chạy, có thể phải xây dựng biểu diễn mới song song, sao chép dữ liệu, đồng bộ các cập nhật phát sinh trong lúc chuyển, rồi chuyển điểm truy cập sang cấu trúc mới. Đây là bài toán riêng về nhất quán và đồng thời; không nên giả định chỉ cần copy một lần là đủ khi có writer đang hoạt động.

## 11. Ngưỡng chuyển đổi và tránh dao động

Một số hệ thống chọn biểu diễn dựa trên kích thước hoặc mật độ dữ liệu. Ví dụ, một tập hợp nhỏ có thể dùng mảng tuyến tính vì tiết kiệm bộ nhớ và duyệt nhanh; khi số phần tử tăng, nó chuyển sang bảng băm hoặc cây.

Nếu ngưỡng chuyển đổi quá sát nhau, hệ thống có thể liên tục đổi qua đổi lại khi kích thước dao động. Việc chuyển đổi có chi phí sao chép, cấp phát và giải phóng. Có thể dùng **hysteresis**: đặt ngưỡng chuyển sang cấu trúc lớn cao hơn ngưỡng chuyển ngược lại.

Ví dụ minh họa:

~~~text
n < 64       -> lưu bằng mảng nhỏ
n >= 96      -> chuyển sang bảng băm
n <= 48      -> có thể chuyển về mảng nhỏ
48 < n < 96  -> giữ biểu diễn hiện tại
~~~

Các con số chỉ để minh họa. Ngưỡng thực tế phải được đo trên workload và nền tảng mục tiêu. Khoảng hysteresis giúp tránh đổi cấu trúc liên tục khi n dao động quanh một mốc.

Ngoài kích thước, quyết định có thể dựa trên mật độ đồ thị, tỷ lệ cập nhật, số lần truy vấn hoặc ngân sách bộ nhớ. Hãy bảo đảm quá trình chuyển đổi giữ nguyên dữ liệu và các bất biến.

## 12. Bảng câu hỏi trước khi thay đổi

Trước khi đổi biểu diễn, hãy trả lời các câu hỏi sau:

| Câu hỏi | Điều cần xác định |
|---|---|
| Thao tác nào chiếm nhiều thời gian nhất? | Tần suất và chi phí thực tế của từng thao tác |
| Quy mô dữ liệu là bao nhiêu? | Kích thước thường gặp, cực đại và tốc độ tăng |
| Dữ liệu có cần thứ tự không? | Duyệt có thứ tự, truy vấn khoảng, min/max |
| Có cần địa chỉ ổn định không? | Con trỏ, iterator, handle và thời gian sống của tham chiếu |
| Tỷ lệ đọc/ghi ra sao? | Workload thiên đọc, thiên ghi hay hỗn hợp |
| Bộ nhớ có giới hạn nào? | Dữ liệu chính, overhead, cache và bộ nhớ đỉnh |
| Độ trễ nào cần đạt? | Trung vị, p95, p99, thông lượng |
| Chuyển đổi có an toàn không? | Cách sao chép, đồng bộ cập nhật và công bố cấu trúc mới |
| Có thể quay lui không? | Khả năng phục hồi khi kết quả thực tế không đạt mục tiêu |

Nếu chưa trả lời được câu hỏi về nút thắt, hãy đo thêm trước khi viết một cơ chế tối ưu mới. Nếu đã có bằng chứng rõ ràng, hãy chọn thay đổi nhỏ nhất có thể giải quyết nguyên nhân và kiểm tra lại các bất biến.

## 13. Tự kiểm tra

1. Vì sao tối ưu hóa trước khi biết workload có thể làm chương trình phức tạp hơn mà không nhanh hơn?
2. Big-O giúp ích gì và bỏ sót những yếu tố hiệu năng nào?
3. Vì sao duyệt mảng liên tục có thể nhanh hơn duyệt danh sách liên kết dù cả hai đều O(n)?
4. Khi nào bảng băm phù hợp hơn cây tìm kiếm cân bằng, và khi nào điều ngược lại đúng?
5. Vì sao danh sách kề thường tiết kiệm bộ nhớ hơn ma trận kề trên đồ thị thưa?
6. Hãy nêu ba dấu hiệu đo được cho thấy một cấu trúc dữ liệu hiện tại không còn phù hợp.
7. Vì sao benchmark cần dữ liệu và mẫu truy cập đại diện?
8. Khi thay mảng động bằng cấu trúc khác, những tham chiếu hoặc iterator nào có thể bị ảnh hưởng?
9. Hysteresis giúp tránh vấn đề gì khi tự động đổi biểu diễn?
10. Làm thế nào để chứng minh thay đổi vừa cải thiện hiệu năng vừa giữ nguyên hành vi?

Khi thiết kế cấu trúc dữ liệu, hãy bắt đầu từ thao tác và bất biến, dùng độ phức tạp để sàng lọc, rồi đo trên workload đại diện. Đổi cách biểu diễn khi dữ liệu cho thấy chi phí hiện tại không còn phù hợp với mục tiêu. Quy trình đó giúp cân bằng hiệu năng, bộ nhớ, độ rõ ràng và khả năng bảo trì của chương trình.
