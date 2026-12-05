# Phân tích thực nghiệm

## Khởi động, biên dịch động và trạng thái bộ nhớ đệm

Một phép đo hiệu năng chỉ có ý nghĩa khi ta biết hệ thống đang ở trạng thái nào lúc bắt đầu đo. Lần chạy đầu tiên của một chương trình có thể phải khởi tạo tiến trình, nạp thư viện, phân tích mã, biên dịch mã nóng, cấp phát cấu trúc dữ liệu và đọc dữ liệu từ thiết bị lưu trữ. Những lần chạy sau có thể tận dụng mã đã biên dịch, dữ liệu đã nằm trong bộ nhớ đệm và trạng thái đã được khởi tạo. Vì vậy, thời gian chạy lạnh (cold run) và thời gian chạy ấm (warm run) có thể khác nhau đáng kể.

Trong môi trường có biên dịch động (Just-In-Time compilation, JIT), chương trình có thể bắt đầu bằng thông dịch hoặc mã biên dịch ở mức tối ưu thấp, sau đó thu thập hồ sơ thực thi và biên dịch lại những đoạn được gọi thường xuyên. Hiệu năng vì thế thay đổi ngay trong quá trình benchmark. Nếu đo quá sớm, kết quả có thể phản ánh chi phí khởi động và biên dịch; nếu chỉ đo sau khi hệ thống đã ổn định, kết quả lại phản ánh trạng thái hoạt động lâu dài.

Trạng thái bộ nhớ đệm cũng có nhiều lớp. Cache CPU giữ dữ liệu và lệnh gần lõi xử lý; TLB lưu ánh xạ địa chỉ; bộ dự đoán nhánh giữ thông tin về nhánh thường gặp; hệ điều hành có page cache cho dữ liệu tệp; cơ sở dữ liệu có buffer pool; ứng dụng có thể có cache riêng. Một lần chạy “ấm” ở một lớp không có nghĩa mọi lớp đều đã ấm.

Bài học thuộc chương **Phân tích thực nghiệm** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Hiểu trạng thái khởi động, JIT và cache giúp giải thích vì sao thời gian đo được có thể khác mô hình tiệm cận, đồng thời giúp thiết kế thí nghiệm lặp lại được và phù hợp với mục tiêu sử dụng.

Sau bài học, người học có thể:

- Phân biệt cold start, cold cache, warm-up và steady state.
- Nhận diện các giai đoạn khởi động có thể ảnh hưởng phép đo.
- Giải thích cách JIT thu thập hồ sơ và biên dịch mã nóng.
- Phân biệt thông dịch, biên dịch ban đầu, biên dịch tối ưu và deoptimization.
- Mô tả các lớp cache từ CPU đến hệ điều hành, cơ sở dữ liệu và ứng dụng.
- Xác định lớp trạng thái nào được làm ấm hoặc làm lạnh trong một thí nghiệm.
- Thiết kế giai đoạn warm-up phù hợp với workload.
- Tránh loại bỏ tùy tiện một số vòng lặp đầu tiên mà không có căn cứ.
- Tách phép đo cold-start khỏi phép đo steady-state.
- Kiểm soát dữ liệu, thứ tự chạy, GC, tần số CPU và tiến trình nền.
- Phát hiện các sai lệch do dead-code elimination, constant folding và dữ liệu quá nhỏ.
- Báo cáo phân phối thời gian, độ biến thiên và trạng thái hệ thống.
- Diễn giải kết quả trong đúng phạm vi của môi trường thử nghiệm.

## 1. Vì sao trạng thái khởi động quan trọng?

Giả sử cùng một hàm xử lý một triệu bản ghi. Lần đầu gọi hàm có thể mất 120 ms, còn các lần tiếp theo mất 35 ms. Chênh lệch không nhất thiết có nghĩa thuật toán đã thay đổi. Có thể lần đầu phải nạp lớp, biên dịch mã, cấp phát bộ đệm và đọc dữ liệu từ đĩa; những lần sau dùng mã và dữ liệu đã có sẵn.

Nếu mục tiêu là đánh giá trải nghiệm của một người dùng mở ứng dụng lần đầu, thời gian 120 ms có thể là đại lượng quan trọng. Nếu mục tiêu là đo throughput của một dịch vụ xử lý hàng nghìn yêu cầu sau khi đã hoạt động ổn định, thời gian 35 ms có thể phù hợp hơn.

Không có một trạng thái duy nhất luôn đúng cho mọi benchmark. Trạng thái cần đo phải xuất phát từ câu hỏi thực nghiệm.

### 1.1. Hai câu hỏi khác nhau

**Câu hỏi cold-start:** Người dùng hoặc hệ thống phải chờ bao lâu từ lúc bắt đầu một tiến trình mới đến khi hoàn thành tác vụ đầu tiên?

**Câu hỏi steady-state:** Khi chương trình đã khởi động, mã nóng đã được tối ưu và dữ liệu thường dùng đã có trong cache, mỗi thao tác hoặc mỗi yêu cầu mất bao lâu?

Hai câu hỏi này đo hai hành vi khác nhau. Không nên trộn chúng vào một con số trung bình duy nhất nếu mục tiêu ứng dụng phân biệt rõ lần đầu và các lần tiếp theo.

### 1.2. Ví dụ dịch vụ web

Một dịch vụ Java có thể cần thời gian để:

- Khởi tạo runtime và nạp lớp.
- Thiết lập kết nối cơ sở dữ liệu.
- Nạp cấu hình và dữ liệu tham chiếu.
- JIT biên dịch các phương thức được gọi thường xuyên.
- Điền cache ứng dụng.
- Tạo các luồng xử lý và connection pool.

Nếu đo ngay yêu cầu đầu tiên sau khi tiến trình khởi động, kết quả phản ánh nhiều khoản chi phí này. Nếu đo yêu cầu thứ 10.000, kết quả chủ yếu phản ánh xử lý trong trạng thái hoạt động đã ổn định.

### 1.3. Ví dụ chương trình dòng lệnh

Một chương trình nhỏ chạy một lần rồi thoát có thể không có cơ hội hưởng lợi nhiều từ JIT. Với loại chương trình này, cold-start có thể là chỉ số chính. Một benchmark chỉ đo vòng lặp gọi hàm hàng triệu lần trong cùng tiến trình có thể phóng đại lợi ích của JIT so với cách chương trình được sử dụng thật.

### 1.4. Không gọi mọi chi phí đầu tiên là JIT

Thời gian lần đầu có thể gồm nhiều thành phần:

\[
T_{\mathrm{first}} =
T_{\mathrm{process}}+
T_{\mathrm{load}}+
T_{\mathrm{init}}+
T_{\mathrm{compile}}+
T_{\mathrm{data}}+
T_{\mathrm{work}}
\]

Đây là mô hình phân rã khái niệm; một số giai đoạn có thể chồng lấp hoặc xảy ra không đồng bộ. Chỉ đo tổng thời gian không cho biết thành phần nào chi phối. Cần quan sát log, profiler hoặc bộ đếm phù hợp để phân biệt.

## 2. Các thuật ngữ cần phân biệt

Các thuật ngữ cold và warm thường được dùng không nhất quán. Một báo cáo tốt phải định nghĩa chúng theo phạm vi thí nghiệm.

| Thuật ngữ | Ý nghĩa trong benchmark |
|---|---|
| Cold start | Bắt đầu từ một tiến trình hoặc phiên mới, chưa hoàn tất khởi tạo ứng dụng |
| Warm-up | Chạy workload chuẩn bị để đưa runtime và dữ liệu vào trạng thái đại diện |
| Warm run | Lần chạy sau khi một hoặc nhiều trạng thái đã được làm nóng |
| Steady state | Giai đoạn các chỉ số chính tương đối ổn định theo tiêu chí đã chọn |
| Cold CPU cache | Dữ liệu hoặc lệnh cần truy cập chưa có trong cache CPU liên quan |
| Warm CPU cache | Một phần working set đã được nạp vào cache CPU |
| Cold page cache | Dữ liệu tệp chưa được phục vụ từ page cache của hệ điều hành |
| Warm page cache | Dữ liệu tệp có thể được phục vụ từ bộ nhớ hệ điều hành |
| Cold application cache | Cache ở tầng ứng dụng chưa chứa mục cần truy cập |
| Warm application cache | Mục dữ liệu đã có trong cache ứng dụng |

Một tiến trình mới không nhất thiết đồng nghĩa với cache CPU lạnh. Dữ liệu có thể vẫn nằm trong cache phần cứng do hoạt động trước đó. Ngược lại, một tiến trình đã chạy lâu vẫn có thể truy cập một tập dữ liệu mới chưa nằm trong cache.

### 2.1. Trạng thái là một vector

Có thể mô tả trạng thái ban đầu bằng vector:

\[
S=(J,C_{\mathrm{CPU}},C_{\mathrm{OS}},C_{\mathrm{DB}},C_{\mathrm{APP}},G)
\]

Trong đó:

- J: trạng thái biên dịch động.
- \(C_{\mathrm{CPU}}\): trạng thái cache CPU và TLB.
- \(C_{\mathrm{OS}}\): trạng thái page cache.
- \(C_{\mathrm{DB}}\): trạng thái buffer pool của cơ sở dữ liệu.
- \(C_{\mathrm{APP}}\): trạng thái cache ứng dụng.
- G: trạng thái bộ thu gom rác (garbage collector, GC) và heap.

Vector này là cách ghi nhận tư duy, không phải một chuẩn bắt buộc. Một benchmark cụ thể có thể cần thêm trạng thái connection pool, DNS cache, TLS session, bộ dự đoán nhánh hoặc thiết bị lưu trữ.

### 2.2. “Lạnh” phải nói rõ lạnh ở đâu

Câu “đã xóa cache” không đủ chính xác. Cần ghi:

- Cache nào được xóa hoặc làm mất hiệu lực?
- Cách thực hiện là gì?
- Việc làm lạnh có ảnh hưởng các thành phần khác không?
- Có xác minh được trạng thái sau thao tác không?

Ví dụ, khởi động tiến trình mới có thể làm mất cache trong bộ nhớ của ứng dụng đó, nhưng không nhất thiết xóa page cache của hệ điều hành hoặc cache của cơ sở dữ liệu.

## 3. Những giai đoạn khởi động của chương trình

Một ứng dụng thường đi qua nhiều giai đoạn trước khi đạt trạng thái hoạt động ổn định.

### 3.1. Tạo tiến trình và nạp runtime

Hệ điều hành tạo tiến trình, ánh xạ vùng nhớ, nạp thư viện và thiết lập môi trường thực thi. Với ứng dụng có runtime riêng, còn có chi phí khởi tạo máy ảo hoặc môi trường quản lý.

Các yếu tố ảnh hưởng gồm:

- Số lượng thư viện cần nạp.
- Kích thước tệp thực thi.
- Cơ chế dynamic linking.
- Số trang bộ nhớ cần ánh xạ.
- Cấu hình runtime.
- Trạng thái page cache của hệ điều hành.

### 3.2. Khởi tạo lớp và cấu trúc dữ liệu

Ứng dụng có thể đọc cấu hình, tạo đối tượng, xây dựng chỉ mục, khởi tạo bảng tra cứu và thiết lập kết nối. Những thao tác này có thể xảy ra một lần cho mỗi tiến trình hoặc một lần cho mỗi phiên.

Nếu cấu trúc dữ liệu lớn, thời gian khởi tạo có thể đáng kể và mức sử dụng bộ nhớ ban đầu cũng tăng.

### 3.3. Thông dịch và biên dịch ban đầu

Một runtime có thể bắt đầu thực thi mã ở dạng thông dịch hoặc mã máy được biên dịch nhanh với mức tối ưu thấp. Cách này giúp chương trình bắt đầu chạy sớm mà không phải tối ưu toàn bộ mã trước khi thực thi.

### 3.4. Thu thập hồ sơ thực thi

Runtime có thể ghi nhận:

- Phương thức nào được gọi thường xuyên.
- Nhánh nào thường được chọn.
- Kiểu đối tượng xuất hiện tại vị trí gọi đa hình.
- Tần suất vòng lặp.
- Hành vi cấp phát bộ nhớ.
- Các đường thực thi có thể tối ưu.

Hồ sơ này giúp runtime quyết định đoạn mã nào đáng được biên dịch tối ưu.

### 3.5. Biên dịch mã nóng

Khi một phương thức hoặc đoạn mã đạt ngưỡng nóng, JIT có thể biên dịch nó sang mã máy tối ưu hơn. Mã đã biên dịch được lưu trong code cache để dùng ở các lần gọi sau.

Việc biên dịch có thể chạy ở luồng nền. Do đó, thời gian benchmark quan sát được có thể bao gồm cạnh tranh CPU giữa luồng ứng dụng và luồng compiler.

### 3.6. Hoạt động ổn định

Khi phần lớn mã thường dùng đã được biên dịch, dữ liệu đại diện đã nằm trong cache và cấu trúc runtime đã khởi tạo, hiệu năng có thể tiến đến vùng ổn định. Tuy nhiên, steady state không nhất thiết là một hằng số bất biến: GC, thay đổi workload, cache eviction và biên dịch bổ sung vẫn có thể tạo dao động.

## 4. Biên dịch động JIT và warm-up

JIT là kỹ thuật biên dịch mã trong lúc chương trình chạy. Nó cho phép runtime sử dụng thông tin thực tế về hành vi chương trình để tối ưu mã.

### 4.1. Từ thông dịch đến mã máy

Một mô hình đơn giản có thể gồm:

1. Nạp bytecode hoặc biểu diễn trung gian.
2. Thực thi bằng interpreter hoặc compiler nhanh.
3. Thu thập bộ đếm và thông tin kiểu.
4. Nhận diện phương thức hoặc vòng lặp nóng.
5. Biên dịch đoạn mã nóng sang mã máy.
6. Chạy các lần tiếp theo bằng mã đã biên dịch.

Không phải mọi runtime đều dùng đúng chuỗi bước này. Một số runtime biên dịch trước (ahead-of-time, AOT), một số kết hợp AOT và JIT, một số dùng nhiều tầng compiler.

### 4.2. Tiered compilation

Biên dịch nhiều tầng (tiered compilation) dùng nhiều mức tối ưu. Mã có thể được biên dịch nhanh ở mức thấp để giảm thời gian khởi động, sau đó được biên dịch lại ở mức cao khi có đủ hồ sơ thực thi.

Lợi ích:

- Chương trình bắt đầu chạy sớm.
- Compiler có thêm dữ liệu về hành vi thực tế.
- Chỉ mã nóng mới cần đầu tư tối ưu sâu.

Chi phí:

- Compiler dùng CPU và bộ nhớ.
- Có thể tồn tại nhiều phiên bản mã.
- Mã có thể bị thay thế hoặc vô hiệu hóa.
- Hiệu năng trong giai đoạn chuyển tầng có thể dao động.

### 4.3. Deoptimization

Một tối ưu JIT có thể dựa trên giả định về kiểu dữ liệu hoặc nhánh thường gặp. Nếu giả định không còn đúng, runtime có thể hủy hoặc giảm mức tối ưu và quay về đường thực thi tổng quát hơn. Quá trình này gọi là deoptimization.

Ví dụ, compiler tối ưu một vị trí gọi với giả định thường chỉ gặp một kiểu đối tượng. Khi workload sau đó đưa vào nhiều kiểu khác, giả định có thể không còn phù hợp.

Một benchmark chỉ dùng một kiểu dữ liệu có thể đo được mã tối ưu rất tốt, nhưng không đại diện cho workload đa dạng trong sản xuất.

### 4.4. Warm-up thay đổi cả mã lẫn trạng thái dữ liệu

Warm-up không chỉ đưa dữ liệu vào cache. Nó có thể:

- Kích hoạt biên dịch JIT.
- Điền profile và bảng tra cứu.
- Tạo kết nối.
- Nạp metadata.
- Khởi tạo pool.
- Tăng hoặc thay đổi kích thước heap.
- Kích hoạt GC.
- Làm nóng CPU cache và page cache.

Vì nhiều trạng thái thay đổi cùng lúc, cần thiết kế phép đo để xác định hiệu ứng nào đang được khảo sát.

## 5. Các tầng cache ảnh hưởng đến thời gian

Từ “cache” có thể chỉ nhiều cơ chế khác nhau. Mỗi tầng có dung lượng, độ trễ, chính sách thay thế và phạm vi tồn tại riêng.

### 5.1. Cache dữ liệu và lệnh của CPU

Cache CPU lưu các dòng dữ liệu hoặc lệnh gần bộ xử lý. Một truy cập có thể được phục vụ từ L1, L2, L3 hoặc phải lấy từ RAM. Độ trễ tăng khi phải truy cập tầng xa hơn.

Các khái niệm thường gặp:

- **Cache hit:** dữ liệu cần thiết có trong tầng cache đang kiểm tra.
- **Cache miss:** dữ liệu không có và phải tìm ở tầng thấp hơn.
- **Cache line:** đơn vị dữ liệu được truyền giữa các tầng cache.
- **Working set:** tập dữ liệu chương trình đang sử dụng trong một khoảng thời gian.
- **Locality:** xu hướng truy cập dữ liệu gần nhau về thời gian hoặc địa chỉ.

Một vòng lặp lặp lại trên mảng nhỏ có thể chạy nhanh sau lần đầu vì phần lớn dữ liệu đã nằm trong cache. Nếu mảng lớn hơn nhiều so với cache, hành vi có thể khác.

### 5.2. Cache lệnh

Nếu chương trình chạy lặp lại cùng đoạn mã, các dòng lệnh có thể nằm trong instruction cache. Mã có nhiều nhánh hoặc kích thước lớn có thể tạo hành vi khác với một vòng lặp nhỏ, dù số phép toán ở mức ngôn ngữ giống nhau.

### 5.3. TLB

Translation Lookaside Buffer lưu các ánh xạ địa chỉ ảo sang địa chỉ vật lý gần đây. TLB miss có thể cần tra cứu bảng trang, làm tăng chi phí truy cập bộ nhớ.

Một workload truy cập nhiều trang khác nhau có thể bị ảnh hưởng bởi TLB dù tổng dữ liệu vẫn vừa với cache CPU.

### 5.4. Bộ dự đoán nhánh

CPU dự đoán hướng nhánh để giữ pipeline hoạt động. Nếu một nhánh có hành vi ổn định, bộ dự đoán có thể học được mẫu. Nếu nhánh thay đổi khó dự đoán, số lần dự đoán sai có thể tăng.

Một benchmark chỉ dùng dữ liệu đã sắp xếp có thể cho kết quả khác dữ liệu ngẫu nhiên, dù cả hai có cùng số phần tử.

### 5.5. Page cache của hệ điều hành

Hệ điều hành có thể giữ nội dung tệp trong RAM để các lần đọc sau không cần truy cập thiết bị lưu trữ. Một lần đọc tệp đầu tiên có thể chịu chi phí I/O vật lý; lần sau có thể được phục vụ từ page cache.

Page cache không phải cache CPU. Dữ liệu được phục vụ từ page cache vẫn cần được chuyển qua các tầng bộ nhớ để CPU xử lý.

### 5.6. Buffer pool của cơ sở dữ liệu

Hệ quản trị cơ sở dữ liệu thường giữ các trang dữ liệu trong buffer pool. Truy vấn đầu tiên có thể phải đọc trang từ thiết bị lưu trữ; truy vấn sau có thể dùng trang đã ở trong RAM.

Ngoài buffer pool, còn có thể có cache kế hoạch truy vấn, cache kết quả, cache metadata hoặc cache ở tầng ứng dụng. Cần xác định chính xác tầng nào đang được đo.

### 5.7. Cache ứng dụng

Ứng dụng có thể lưu:

- Kết quả truy vấn.
- Đối tượng đã giải mã.
- Cấu hình.
- Token xác thực.
- Nội dung tĩnh.
- Kết quả tính toán đắt đỏ.

Cache ứng dụng có thể làm thay đổi lượng công việc thực hiện. Một benchmark đo cache hit không còn đo cùng thuật toán xử lý dữ liệu như benchmark cache miss.

## 6. Cold cache và warm cache trong thực nghiệm

Một thí nghiệm cold-cache cần xác định rõ trạng thái nào được làm lạnh. Việc khởi động tiến trình mới chỉ là một cách thay đổi một phần trạng thái.

### 6.1. Cold CPU cache

Mục tiêu là đo khi working set chưa có trong cache CPU liên quan. Trong thực tế, rất khó đảm bảo mọi cache CPU hoàn toàn lạnh trên hệ thống đa lõi. Việc chuyển luồng giữa lõi, hoạt động của hệ điều hành và tiến trình nền đều có thể làm thay đổi cache.

Một phương pháp gần đúng là truy cập một vùng dữ liệu đủ lớn để đẩy dữ liệu cũ khỏi cache trước khi đo, nhưng thao tác này cũng có chi phí và không bảo đảm trạng thái lạnh tuyệt đối. Phải mô tả nó là quy trình làm nhiễu hoặc thay working set, không khẳng định đã xóa sạch mọi cache.

### 6.2. Cold page cache

Muốn đo đọc từ thiết bị lưu trữ, cần biết dữ liệu có được phục vụ từ page cache hay không. Việc xóa page cache toàn hệ thống thường cần quyền đặc biệt, ảnh hưởng tiến trình khác và có thể làm sai lệch môi trường. Không nên tùy tiện thực hiện trên máy dùng chung.

Trong nhiều trường hợp, có thể dùng bộ dữ liệu lớn hơn RAM khả dụng, tệp mới hoặc công cụ đo I/O để ước lượng hành vi. Tuy nhiên, dữ liệu lớn hơn RAM không tự động chứng minh mỗi lần đọc đều là I/O vật lý.

### 6.3. Warm page cache

Đọc trước tệp hoặc chạy workload chuẩn bị có thể đưa dữ liệu vào page cache. Khi đo, cần bảo đảm dữ liệu và thứ tự truy cập giống mục tiêu cần đánh giá.

Nếu ứng dụng sản xuất thường đọc cùng một tập tệp nhiều lần, warm page cache có thể là trạng thái đại diện. Nếu tác vụ chỉ đọc một tệp lớn một lần, cold hoặc streaming behavior có thể phù hợp hơn.

### 6.4. Warm database buffer pool

Chạy một truy vấn chuẩn bị có thể nạp các trang dữ liệu và chỉ mục cần thiết vào buffer pool. Khi đo, nên ghi rõ:

- Cơ sở dữ liệu có được khởi động lại không?
- Buffer pool có được giữ nguyên giữa các lần chạy không?
- Cache kế hoạch truy vấn có được giữ không?
- Dữ liệu có thay đổi giữa các lần chạy không?
- Có truy vấn khác cạnh tranh bộ nhớ đệm không?

### 6.5. Cache ứng dụng

Nếu đo đường đi cache miss, cần làm cho khóa dữ liệu chưa có trong cache ứng dụng. Nếu đo đường đi cache hit, cần chuẩn bị khóa trước. Không thể chỉ gọi cả hai trường hợp là “request latency” rồi so sánh mà bỏ qua lượng công việc khác nhau.

## 7. Thiết kế warm-up có kiểm soát

Warm-up là một giai đoạn chuẩn bị, không phải một con số cố định dùng cho mọi chương trình. Mục tiêu là đưa hệ thống đến trạng thái phù hợp với câu hỏi thực nghiệm.

### 7.1. Chọn workload đại diện

Workload warm-up cần phản ánh:

- Các hàm và đường thực thi sẽ được đo.
- Phân bố kiểu dữ liệu.
- Kích thước và cấu trúc đầu vào.
- Mức độ truy cập cache.
- Tần suất các nhánh.
- Mức cấp phát bộ nhớ.
- Mẫu truy cập I/O.

Nếu warm-up chỉ chạy một nhánh đơn giản nhưng benchmark đo nhiều nhánh, JIT có thể tối ưu dựa trên profile không đại diện.

### 7.2. Không dùng một số vòng lặp tùy tiện

Quy tắc như “bỏ 1.000 lần chạy đầu tiên” không phải nguyên lý tổng quát. Với một hàm nhỏ, 1.000 lần có thể quá nhiều; với ứng dụng lớn, 1.000 lần có thể chưa đủ để hoàn tất khởi tạo hoặc JIT.

Nên quan sát thời gian theo từng lô warm-up, profile compiler hoặc các chỉ số trạng thái runtime. Chọn tiêu chí kết thúc trước khi xem kết quả so sánh để tránh điều chỉnh quy tắc theo hướng có lợi cho một phiên bản.

### 7.3. Kiểm tra ổn định

Có thể chia warm-up thành các lô, mỗi lô gồm nhiều thao tác. Sau mỗi lô, tính median hoặc một thống kê ổn định khác. Nếu các lô liên tiếp nằm trong ngưỡng biến thiên đã định trước, có thể coi hệ thống đã đạt vùng ổn định theo tiêu chí đó.

Ví dụ, chọn ngưỡng biến thiên 5% giữa ba lô liên tiếp là một quy tắc thực nghiệm có thể dùng trong một dự án; nó không phải ngưỡng phổ quát. Cần nêu rõ số lô, kích thước lô và cách tính.

### 7.4. Warm-up có thể không hội tụ về một mức duy nhất

Nếu workload thay đổi theo thời gian, JIT có thể biên dịch lại, cache có thể bị thay thế và GC có thể tạo chu kỳ. Khi đó thời gian không nhất thiết tiến đến một hằng số phẳng.

Có thể cần đo theo giai đoạn, chẳng hạn:

- Khởi động.
- Tăng tải.
- Tải ổn định.
- Tải suy giảm hoặc cache eviction.

Nếu hệ thống không có steady state rõ ràng, hãy báo cáo chuỗi thời gian hoặc phân phối theo giai đoạn thay vì ép dữ liệu thành một giá trị trung bình.

### 7.5. Tách warm-up và đo chính thức

Một quy trình phổ biến:

1. Khởi động môi trường theo kịch bản đã định.
2. Chạy workload warm-up.
3. Kiểm tra tiêu chí ổn định.
4. Bắt đầu vùng đo chính thức.
5. Ghi nhận thời gian và trạng thái hệ thống.
6. Kết thúc hoặc khởi động lại theo thiết kế thử nghiệm.

Không tính warm-up vào kết quả steady-state nếu mục tiêu là đo steady-state. Ngược lại, nếu mục tiêu là cold-start, không được bỏ thời gian khởi động khỏi kết quả chính.

## 8. Thiết kế hai loại benchmark

### 8.1. Benchmark cold-start

Mỗi mẫu đo nên bắt đầu từ trạng thái khởi động được định nghĩa. Ví dụ:

- Tạo tiến trình mới.
- Dùng cùng cấu hình.
- Chuẩn bị trạng thái cache theo quy tắc đã nêu.
- Gửi một yêu cầu đầu tiên hoặc chạy một tác vụ duy nhất.
- Đo từ mốc bắt đầu đến khi hoàn thành.
- Ghi nhận thời gian khởi động và thời gian tác vụ nếu có thể tách.

Nếu chỉ đo một thao tác trong mỗi tiến trình, cần tính cả chi phí tạo tiến trình khi mục tiêu sử dụng thật bao gồm chi phí đó.

### 8.2. Benchmark steady-state

Một mẫu đo có thể chạy nhiều thao tác trong cùng tiến trình sau warm-up. Có thể đo:

- Thời gian mỗi thao tác.
- Throughput trên một khoảng thời gian.
- Phân vị độ trễ như p50, p95, p99.
- CPU time và wall-clock time.
- Số cache miss hoặc số lần cấp phát nếu công cụ hỗ trợ.

Cần xác định thao tác nào được tính vào mẫu và có bao gồm thời gian chờ I/O hay không.

### 8.3. So sánh cold và warm

| Đặc điểm | Cold-start | Steady-state |
|---|---|---|
| Tiến trình | Thường mới | Đã khởi động |
| JIT | Có thể chưa tối ưu | Có thể đã biên dịch mã nóng |
| Cache | Trạng thái được định nghĩa là lạnh hoặc chưa chuẩn bị | Một phần working set có thể đã được nạp |
| Khởi tạo | Thường được tính | Thường đã hoàn tất |
| Mục tiêu | Trải nghiệm lần đầu, tác vụ một lần | Throughput hoặc latency dài hạn |
| Đơn vị báo cáo | Thời gian đến kết quả đầu tiên | Thời gian mỗi thao tác hoặc phân phối độ trễ |

Không có lý do để kết luận một hệ thống tốt hơn chỉ dựa trên một cột nếu ứng dụng cần cả hai hành vi.

## 9. JIT và những sai lệch trong microbenchmark

Microbenchmark đo một đoạn mã nhỏ, đôi khi chỉ vài phép toán. Ở quy mô này, tối ưu của compiler và chi phí của harness có thể lớn hơn công việc cần đo.

### 9.1. Dead-code elimination

Compiler có thể loại bỏ phép tính nếu kết quả không được sử dụng và không có tác dụng phụ quan sát được.

Ví dụ:

    benchmark:
        for i from 1 to N:
            compute_value(i)

Nếu compute_value không tạo tác dụng phụ và kết quả bị bỏ đi, compiler có thể loại bỏ một phần hoặc toàn bộ phép tính.

Cần đưa kết quả vào một sink có thể quan sát hoặc dùng framework benchmark có cơ chế ngăn loại bỏ mã phù hợp.

### 9.2. Constant folding

Nếu đầu vào luôn là hằng số, compiler có thể tính trước kết quả tại thời điểm biên dịch. Benchmark tưởng rằng đang đo một phép tính, nhưng thực tế đo việc đọc một giá trị đã tính sẵn.

Dùng dữ liệu biến thiên và kiểm soát cách tạo dữ liệu để tránh vô tình biến phép tính thành hằng số.

### 9.3. Escape analysis và scalar replacement

JIT có thể chứng minh một đối tượng không thoát khỏi phạm vi phương thức và thay việc cấp phát đối tượng bằng các biến vô hướng. Nếu benchmark đo chi phí cấp phát đối tượng, tối ưu này có thể làm kết quả khác với kỳ vọng.

Điều này không nhất thiết là lỗi: nếu ứng dụng thực tế có cùng điều kiện, tối ưu đó là một phần hiệu năng thật. Nhưng nếu benchmark muốn đo chi phí cấp phát trong trường hợp đối tượng thoát ra ngoài, cần thiết kế workload tương ứng.

### 9.4. Inlining

Compiler có thể nội tuyến lời gọi hàm để giảm overhead và mở rộng cơ hội tối ưu. Một microbenchmark gọi hàm nhỏ liên tục có thể được inline hoàn toàn, trong khi ứng dụng thực tế gọi qua interface đa hình hoặc qua ranh giới module khác.

Cần kiểm tra cấu trúc lời gọi có đại diện cho đường thực thi mục tiêu không.

### 9.5. JIT compilation cạnh tranh tài nguyên

Compiler chạy song song với ứng dụng có thể dùng CPU, bộ nhớ và băng thông. Trong giai đoạn warm-up, thời gian đo có thể tăng do biên dịch nền; sau khi compiler hoàn thành, thời gian giảm.

Có thể ghi log biên dịch hoặc dùng profiler để nhận diện giai đoạn này.

### 9.6. Code cache và deoptimization

Code cache có dung lượng hữu hạn. Khi áp lực code cache tăng, runtime có thể phải quản lý hoặc loại bỏ mã đã biên dịch. Deoptimization cũng có thể làm hiệu năng thay đổi đột ngột.

Một benchmark rất ngắn thường không bộc lộ các vấn đề này; workload dài hơn hoặc nhiều phương thức hơn có thể cần thiết.

### 9.7. Framework benchmark

Với JVM, các framework như JMH được thiết kế để xử lý một số vấn đề phổ biến của microbenchmark: warm-up, fork tiến trình, đo lặp, tiêu thụ kết quả và cấu hình compiler. Với runtime khác, cần chọn công cụ tương đương phù hợp.

Dùng framework không tự động bảo đảm benchmark tốt. Vẫn phải chọn workload, trạng thái cache, số fork, thời lượng và cách tổng hợp kết quả phù hợp.

## 10. Garbage collection và trạng thái heap

GC có thể tạo ra dao động lớn trong benchmark, đặc biệt với workload cấp phát nhiều đối tượng.

### 10.1. Heap sau khởi động

Khi chương trình chạy, heap có thể tăng kích thước, các vùng nhớ được cấp phát và GC bắt đầu hoạt động. Những lần chạy đầu có thể chưa phản ánh hành vi GC khi heap đã đạt mức sử dụng bình thường.

### 10.2. GC pause

Một đợt GC có thể tạm dừng một số luồng ứng dụng hoặc làm tăng CPU nền. Nếu mẫu đo ngắn, chỉ một lần pause cũng có thể làm latency tăng mạnh.

Không nên tùy tiện loại bỏ mẫu chậm với lý do “chắc là GC”. Hãy ghi nhận sự kiện GC và xác định liệu nó có thuộc workload thật hay không.

### 10.3. Ép GC trước mỗi mẫu có thể làm đổi bài toán

Ép GC có thể tạo trạng thái heap đặc biệt, không giống hoạt động sản xuất. Nếu ứng dụng thực tế không ép GC trước mỗi yêu cầu, benchmark cũng không nên làm vậy trừ khi đang nghiên cứu riêng chi phí sau GC.

### 10.4. Báo cáo bộ nhớ cùng thời gian

Ngoài thời gian chạy, nên ghi:

- Heap đã cấp phát.
- Heap đang sử dụng.
- Số lần GC.
- Tổng thời gian GC.
- Số byte cấp phát trên mỗi thao tác.
- Mức tăng bộ nhớ qua thời gian.

Điều này giúp giải thích vì sao hai phiên bản có latency tương tự nhưng throughput dài hạn khác nhau.

## 11. Các yếu tố phần cứng và hệ điều hành

Trạng thái CPU và hệ điều hành có thể thay đổi giữa các lần chạy.

### 11.1. Tần số CPU và Turbo

CPU có thể điều chỉnh tần số theo nhiệt độ, mức tải và giới hạn điện năng. Một benchmark ngắn khi CPU còn mát có thể đạt tần số cao hơn một benchmark dài khi CPU nóng.

Nên ghi cấu hình quản lý năng lượng, trạng thái nhiệt và thời lượng chạy. Nếu mục tiêu là hiệu năng trên máy người dùng thông thường, không nhất thiết phải khóa CPU ở một tần số nhân tạo; quan trọng là mô tả điều kiện đo.

### 11.2. Thermal throttling

Khi nhiệt độ hoặc giới hạn công suất vượt ngưỡng, CPU có thể giảm tần số. Điều này khiến mẫu chạy sau chậm hơn dù mã và dữ liệu giống nhau.

Theo dõi nhiệt độ và tần số trong benchmark dài giúp nhận diện xu hướng này.

### 11.3. Tiến trình nền

Tiến trình khác có thể tranh CPU, bộ nhớ, cache và I/O. Một tác vụ nền ngắn có thể làm tăng latency của một mẫu.

Cần kiểm soát hoặc ít nhất ghi nhận tải nền. Không nên giả định máy nhàn rỗi chỉ vì không có cửa sổ ứng dụng khác.

### 11.4. Scheduler và vị trí lõi

Hệ điều hành có thể chuyển luồng giữa các lõi. Việc chuyển lõi có thể làm mất một phần trạng thái cache cục bộ. Pin luồng vào lõi có thể giảm một nguồn biến thiên trong thí nghiệm chuyên biệt, nhưng cũng thay đổi điều kiện chạy so với môi trường sản xuất.

Nếu dùng CPU affinity, phải ghi rõ cấu hình và lý do.

### 11.5. NUMA

Trên hệ thống NUMA, độ trễ truy cập bộ nhớ phụ thuộc vị trí bộ xử lý và nút bộ nhớ. Khởi tạo dữ liệu trên một nút rồi xử lý trên nút khác có thể tạo truy cập bộ nhớ từ xa.

Benchmark song song nên ghi chính sách NUMA và cách phân bổ dữ liệu nếu nó có ảnh hưởng đến kết quả.

## 12. Thiết kế dữ liệu và working set

Kích thước và mẫu truy cập dữ liệu quyết định cache behavior.

### 12.1. Working set nhỏ

Nếu dữ liệu thường dùng vừa trong cache CPU, các lần chạy lặp lại có thể đạt nhiều cache hit. Thời gian chủ yếu phản ánh tính toán và truy cập cache gần.

### 12.2. Working set lớn

Nếu dữ liệu lớn hơn cache, chương trình có thể chịu nhiều cache miss hơn. Nếu dữ liệu vượt RAM, page fault và I/O thiết bị có thể trở thành yếu tố chi phối.

Cần phân biệt dung lượng cache CPU, RAM và bộ nhớ lưu trữ. Một dữ liệu vừa RAM có thể vẫn không vừa cache CPU.

### 12.3. Tuần tự và ngẫu nhiên

Truy cập tuần tự thường tận dụng locality không gian và prefetching. Truy cập ngẫu nhiên có thể làm giảm hiệu quả cache và tăng chi phí TLB.

Một benchmark chỉ truy cập tuần tự không đại diện cho thuật toán có mẫu truy cập ngẫu nhiên.

### 12.4. Dữ liệu lặp lại và dữ liệu mới

Nếu mỗi vòng đo dùng đúng cùng một vùng dữ liệu, cache có thể ngày càng ấm. Nếu mỗi vòng dùng một vùng dữ liệu khác, working set hiệu dụng có thể lớn hơn.

Cần quyết định dữ liệu lặp lại hay thay đổi dựa trên workload thực tế.

### 12.5. Tạo dữ liệu ngoài vùng đo

Nếu mục tiêu là đo thuật toán xử lý dữ liệu, việc tạo dữ liệu ngẫu nhiên có thể không nên nằm trong vùng đo. Nhưng nếu ứng dụng thực tế phải đọc và chuẩn bị dữ liệu trước khi xử lý, cần báo cáo cả chi phí chuẩn bị ở một phép đo riêng.

Không nên để thời gian tạo dữ liệu vô tình chiếm phần lớn phép đo thuật toán.

## 13. Quy trình thực nghiệm mẫu

Một quy trình có thể áp dụng cho benchmark JIT và cache:

### 13.1. Xác định mục tiêu

Viết rõ muốn đo:

- Thời gian khởi động đến kết quả đầu tiên.
- Latency sau warm-up.
- Throughput ở tải ổn định.
- Chi phí cache miss.
- Chi phí đọc tệp khi page cache lạnh.
- Hiệu năng truy vấn với buffer pool ấm.
- Hiệu năng của một hàm sau khi JIT tối ưu.

Mỗi mục tiêu cần trạng thái bắt đầu khác nhau.

### 13.2. Cố định cấu hình

Ghi phiên bản runtime, compiler, hệ điều hành, CPU, RAM, thiết bị lưu trữ, cấu hình heap, GC và các tham số liên quan.

### 13.3. Chuẩn bị dữ liệu

Dùng dữ liệu đại diện, ghi kích thước và phân bố. Nếu dùng seed ngẫu nhiên, lưu seed để có thể tái tạo.

### 13.4. Chọn chiến lược warm-up

Chọn số lô và tiêu chí ổn định. Nếu cần nghiên cứu JIT, có thể ghi profile compiler hoặc thời điểm biên dịch. Nếu đo cold-start, không chạy warm-up trước mẫu chính.

### 13.5. Thực hiện nhiều mẫu độc lập

Với cold-start, mỗi mẫu có thể cần một tiến trình mới. Với steady-state, có thể dùng nhiều fork tiến trình, mỗi fork có warm-up riêng, rồi đo nhiều thao tác. Nhiều thao tác trong một tiến trình không hoàn toàn độc lập vì cùng chia sẻ trạng thái runtime.

### 13.6. Ngẫu nhiên hóa thứ tự

Nếu so sánh phiên bản A và B, không nên luôn chạy A trước rồi B sau. Nhiệt độ, cache, tần số CPU và tiến trình nền có thể thay đổi theo thời gian.

Có thể luân phiên hoặc ngẫu nhiên hóa thứ tự A/B theo từng khối, đồng thời giữ điều kiện khởi tạo giống nhau.

### 13.7. Ghi lại sự kiện

Ghi thời điểm bắt đầu, kết thúc, GC, JIT compilation nếu có, page fault, I/O, CPU utilization và lỗi. Không phải mọi thí nghiệm cần tất cả bộ đếm; chọn những số liệu có khả năng giải thích giả thuyết.

### 13.8. Phân tích và báo cáo

Báo cáo median, quantile, độ phân tán và khoảng tin cậy phù hợp. Trình bày cold-start và steady-state riêng. Ghi rõ số lần chạy, số fork, cách warm-up và cách xử lý mẫu lỗi.

## 14. Ví dụ thực hành: đo một hàm JIT

Giả sử muốn so sánh hai cách tính tổng bình phương của mảng số nguyên.

    sum_squares(values):
        total = 0
        for each value in values:
            total = total + value * value
        return total

### 14.1. Câu hỏi thực nghiệm

Có thể có ba câu hỏi khác nhau:

1. Một tiến trình mới tính tổng lần đầu mất bao lâu?
2. Hàm mất bao lâu sau khi runtime đã tối ưu mã nóng?
3. Throughput đạt được khi xử lý nhiều mảng liên tiếp là bao nhiêu?

Không nên dùng cùng một quy trình đo cho cả ba.

### 14.2. Thiết kế cold-start

- Khởi chạy tiến trình mới cho mỗi mẫu.
- Tạo hoặc nạp mảng theo cách được định nghĩa.
- Gọi hàm một lần.
- Đo thời gian từ mốc đã chọn đến khi có kết quả.
- Ghi riêng thời gian khởi động tiến trình nếu muốn tách nó khỏi thời gian hàm.

Nếu việc tạo mảng nằm ngoài vùng đo, phải ghi rõ. Nếu ứng dụng thực tế phải tạo mảng trong cùng luồng xử lý, có thể đo thêm tổng thời gian end-to-end.

### 14.3. Thiết kế steady-state

- Khởi động một fork tiến trình.
- Chạy hàm trên dữ liệu đại diện nhiều lô.
- Kiểm tra thời gian hoặc profile đã ổn định.
- Chạy vùng đo với nhiều mảng.
- Tiêu thụ kết quả để compiler không loại bỏ phép tính.
- Lặp lại trên nhiều fork độc lập.

### 14.4. Những điều có thể làm sai benchmark

- Dùng cùng một mảng nhỏ đến mức toàn bộ dữ liệu luôn nằm trong cache.
- Dùng hằng số khiến compiler tính trước kết quả.
- Bỏ kết quả trả về khiến compiler loại bỏ phép tính.
- Chỉ đo một lần sau warm-up nhưng runtime vẫn đang biên dịch nền.
- Không kiểm tra kết quả có đúng hay không.
- Trộn thời gian tạo mảng vào một phiên bản nhưng không trộn vào phiên bản còn lại.

### 14.5. Báo cáo mẫu

| Thuộc tính | Giá trị cần ghi |
|---|---|
| Runtime | Tên và phiên bản |
| Kích thước mảng | Số phần tử và kiểu dữ liệu |
| Trạng thái | Cold-start hoặc steady-state |
| Warm-up | Số lô và tiêu chí dừng |
| Fork | Số tiến trình độc lập |
| Đo chính thức | Số thao tác mỗi fork |
| Cache | Dữ liệu lặp lại hay thay đổi |
| Kết quả | Median, p95 nếu phù hợp, độ phân tán |
| Tính đúng | Kiểm tra tổng kết quả |

## 15. Ví dụ thực hành: truy vấn cơ sở dữ liệu

Một truy vấn tìm các bản ghi theo khóa có thể có thời gian khác nhau tùy buffer pool và cache kế hoạch.

### 15.1. Trạng thái lạnh

- Cơ sở dữ liệu vừa khởi động hoặc buffer pool chưa chứa trang cần thiết.
- Trang dữ liệu và chỉ mục có thể phải đọc từ thiết bị lưu trữ.
- Kế hoạch truy vấn có thể chưa được tạo hoặc cache.
- Kết nối có thể chưa được thiết lập.

### 15.2. Trạng thái ấm

- Các trang cần thiết đã nằm trong buffer pool.
- Kế hoạch truy vấn có thể đã được cache.
- Kết nối và session đã được tạo.
- Cache ứng dụng có thể đã có kết quả hoặc dữ liệu liên quan.

Nếu mục tiêu là đo hiệu năng truy vấn DB engine, nên tắt hoặc tách cache kết quả ở tầng ứng dụng để không vô tình đo việc trả lại kết quả đã cache thay vì thực thi truy vấn.

### 15.3. Các đại lượng cần quan sát

- Wall-clock latency.
- CPU time của tiến trình DB.
- Số trang đọc vật lý.
- Số trang đọc logic.
- Số lần cache hit/miss nếu DB cung cấp.
- Số hàng trả về.
- Kế hoạch truy vấn.
- Tải đồng thời và mức tranh chấp.

### 15.4. Cùng truy vấn nhưng khác trạng thái

Một truy vấn chạy 5 ms khi buffer pool ấm và 80 ms khi phải đọc dữ liệu từ thiết bị không nhất thiết có mâu thuẫn. Hai phép đo có trạng thái bắt đầu khác nhau. Cần ghi rõ trạng thái để kết quả có thể được diễn giải đúng.

## 16. Phân tích số liệu và biến thiên

Benchmark không nên chỉ báo một con số đơn lẻ. Thời gian đo có thể chịu nhiễu từ scheduler, GC, JIT, I/O và nhiệt độ.

### 16.1. Median

Median là giá trị ở giữa sau khi sắp xếp các mẫu. Nó ít bị kéo bởi một số mẫu cực lớn hơn mean, nhưng không thay thế việc xem phân phối.

### 16.2. Quantile

Các phân vị như p50, p90, p95 và p99 hữu ích cho latency:

- p50 mô tả mẫu ở giữa.
- p95 cho biết 95% mẫu không vượt quá giá trị đó.
- p99 giúp quan sát phần đuôi chậm.

Để ước lượng p99 đáng tin cậy, cần đủ nhiều mẫu và quy trình đo ổn định.

### 16.3. Khoảng tin cậy

Có thể dùng bootstrap hoặc mô hình thống kê phù hợp để ước lượng khoảng tin cậy cho median, mean hoặc chênh lệch giữa hai phiên bản. Phương pháp cần phù hợp với cấu trúc mẫu và phân phối.

### 16.4. Fork độc lập và mẫu lặp trong một tiến trình

Một nghìn lần gọi trong cùng tiến trình không tương đương một nghìn lần khởi động độc lập. Chúng chia sẻ JIT profile, heap, cache và trạng thái runtime.

Nếu muốn kết luận về cold-start, cần nhiều lần khởi động tiến trình độc lập. Nếu muốn kết luận về steady-state, có thể đo nhiều thao tác trong một fork nhưng cần nhiều fork để đánh giá biến thiên giữa các tiến trình.

### 16.5. Outlier

Một mẫu chậm có thể do GC, context switch, page fault hoặc tác vụ nền. Không nên loại bỏ outlier chỉ vì nó làm kết quả xấu đi. Hãy:

- Ghi lại quy tắc loại mẫu trước.
- Kiểm tra log và bộ đếm.
- Báo cáo cả số mẫu bị loại và lý do.
- Cân nhắc giữ mẫu nếu nó phản ánh hành vi thật của hệ thống.

## 17. Các lỗi thường gặp

1. **Gọi cold-start là cold CPU cache.** Tiến trình mới không bảo đảm cache CPU lạnh.
2. **Gọi warm-up là chạy một số vòng lặp cố định.** Số vòng cần dựa vào workload và trạng thái runtime.
3. **Bỏ mọi mẫu đầu tiên.** Có thể vô tình bỏ đúng chi phí mà người dùng cần đo.
4. **Đo steady-state khi JIT vẫn đang tối ưu.** Cần quan sát trạng thái hoặc kiểm tra độ ổn định.
5. **Nhầm page cache với CPU cache.** Hai tầng có cơ chế và độ trễ khác nhau.
6. **Không kiểm soát cache ứng dụng.** Kết quả cache hit có thể bỏ qua phần xử lý chính.
7. **Dùng dữ liệu quá nhỏ.** Working set có thể luôn nằm trong cache và không đại diện dữ liệu thật.
8. **Dùng dữ liệu hằng.** Compiler có thể constant-fold phép tính.
9. **Không tiêu thụ kết quả.** Compiler có thể loại bỏ công việc không quan sát được.
10. **Không tính đến GC.** Pause hoặc cấp phát có thể tạo đuôi latency.
11. **Không tính đến tần số và nhiệt độ CPU.** Benchmark dài có thể bị throttling.
12. **Chạy A rồi luôn chạy B.** Thứ tự có thể trùng với xu hướng nhiệt hoặc cache.
13. **Coi các lần gọi trong một tiến trình là độc lập.** Chúng chia sẻ trạng thái JIT và bộ nhớ.
14. **Ép xóa cache toàn hệ thống tùy tiện.** Thao tác có thể ảnh hưởng máy dùng chung và thay đổi điều kiện thử.
15. **Chỉ báo mean.** Một số mẫu chậm có thể che khuất phân phối latency.
16. **Không ghi phiên bản runtime và cấu hình.** Kết quả khó tái lập và so sánh.
17. **Không phân biệt thời gian CPU với wall-clock.** I/O và chờ có thể làm hai đại lượng khác nhau.
18. **Khẳng định steady-state là hoàn toàn bất biến.** GC, tải, cache eviction và JIT vẫn có thể làm hiệu năng dao động.

## 18. Checklist cho một benchmark có warm-up

Trước khi chạy, trả lời các câu hỏi sau:

- [ ] Mục tiêu là cold-start, cache miss, warm steady-state hay throughput dài hạn?
- [ ] Mốc bắt đầu và kết thúc phép đo đã được định nghĩa?
- [ ] Trạng thái tiến trình, runtime và cache được mô tả?
- [ ] Workload warm-up đại diện cho workload đo?
- [ ] Tiêu chí kết thúc warm-up được xác định trước?
- [ ] Số fork độc lập và số thao tác mỗi fork được ghi?
- [ ] Kết quả phép tính được tiêu thụ và kiểm tra?
- [ ] Dữ liệu có kích thước và phân bố phù hợp?
- [ ] GC, JIT, page fault và I/O có được ghi nhận khi cần?
- [ ] Thứ tự chạy các phiên bản được luân phiên hoặc ngẫu nhiên hóa?
- [ ] Quy tắc xử lý outlier được định trước?
- [ ] Kết quả báo cáo median hoặc quantile cùng độ biến thiên?
- [ ] Phiên bản phần mềm và cấu hình phần cứng được ghi?

Checklist này giúp phát hiện các điểm mơ hồ trước khi đo. Không phải mọi bài benchmark đều cần mọi bộ đếm, nhưng mọi lựa chọn cần phù hợp với câu hỏi thực nghiệm.

## 19. Bài tập tự kiểm tra

### Bài 1: Cold-start và steady-state

Một dịch vụ mất 2 giây để khởi động và xử lý yêu cầu đầu tiên trong 100 ms. Sau warm-up, mỗi yêu cầu mất 20 ms. Nếu đánh giá trải nghiệm người dùng mở dịch vụ lần đầu, cần báo cáo chỉ số nào?

**Đáp án:**

Cần báo cáo thời gian cold-start end-to-end, bao gồm phần khởi động và yêu cầu đầu tiên theo mốc đo đã định. Có thể tách 2 giây khởi động và 100 ms xử lý để giải thích. Không dùng riêng 20 ms steady-state làm đại diện cho lần đầu.

### Bài 2: JIT

Vì sao một hàm chạy nhanh hơn sau vài nghìn lần gọi trong cùng tiến trình?

**Đáp án:**

Runtime có thể thu thập profile, nhận diện mã nóng và biên dịch tối ưu bằng JIT. Dữ liệu và cấu trúc runtime cũng có thể đã được làm ấm.

### Bài 3: Cache CPU và page cache

Đọc tệp lần thứ hai nhanh hơn có chứng minh dữ liệu nằm trong L1 cache không?

**Đáp án:**

Không. Dữ liệu có thể được phục vụ từ page cache của hệ điều hành, sau đó vẫn đi qua các tầng cache CPU. Cần đo hoặc quan sát riêng từng tầng.

### Bài 4: Warm-up cố định

Có nên luôn bỏ 1.000 lần gọi đầu tiên trong mọi microbenchmark không?

**Đáp án:**

Không. Số vòng warm-up phụ thuộc runtime, workload và mục tiêu. Cần xác định bằng tiêu chí ổn định hoặc trạng thái compiler, không áp dụng một số cố định cho mọi trường hợp.

### Bài 5: Dead-code elimination

Một benchmark gọi hàm nhưng không dùng kết quả trả về có rủi ro gì?

**Đáp án:**

Compiler có thể loại bỏ phép tính nếu nó không tạo tác dụng phụ quan sát được. Cần tiêu thụ kết quả bằng sink hoặc framework benchmark phù hợp.

### Bài 6: Constant folding

Vì sao đầu vào cố định có thể làm benchmark nhanh bất thường?

**Đáp án:**

Compiler có thể tính trước biểu thức tại thời điểm biên dịch và thay phép tính bằng hằng số. Dùng dữ liệu biến thiên phù hợp với workload cần đo.

### Bài 7: Fork độc lập

Muốn đo cold-start, 500 lần gọi trong một tiến trình có tương đương 500 lần khởi động mới không?

**Đáp án:**

Không. Các lần gọi chia sẻ trạng thái JIT, heap và cache. Cần nhiều tiến trình hoặc fork độc lập để đo biến thiên cold-start.

### Bài 8: Garbage collection

Một mẫu latency tăng mạnh đúng lúc có GC pause. Có nên tự động loại mẫu đó không?

**Đáp án:**

Không. Trước hết cần xác định GC có thuộc workload thật hay không. Ghi nhận sự kiện và áp dụng quy tắc xử lý mẫu đã định trước.

### Bài 9: Working set

Một mảng nhỏ hơn nhiều so với cache CPU được lặp lại liên tục. Kết quả chủ yếu phản ánh điều gì?

**Đáp án:**

Nó có thể phản ánh trạng thái cache ấm và locality tốt, không nhất thiết đại diện workload có dữ liệu lớn hơn cache.

### Bài 10: Database buffer pool

Một truy vấn mất 70 ms lần đầu và 6 ms lần thứ hai. Nêu một nguyên nhân có thể.

**Đáp án:**

Lần đầu có thể phải đọc trang dữ liệu hoặc chỉ mục từ thiết bị lưu trữ; lần sau các trang đã nằm trong buffer pool. Cache kế hoạch hoặc cache ứng dụng cũng có thể góp phần.

### Bài 11: Tần số CPU

Vì sao benchmark dài có thể chậm dần dù workload không đổi?

**Đáp án:**

CPU có thể nóng lên và giảm tần số do thermal throttling hoặc giới hạn công suất. Tiến trình nền và GC cũng có thể góp phần.

### Bài 12: Thứ tự A/B

Tại sao không nên luôn đo phiên bản A trước rồi B sau?

**Đáp án:**

Thời gian, nhiệt độ, cache và tải nền có thể thay đổi theo thời gian. Thứ tự cố định có thể khiến hiệu ứng thời gian bị nhầm với khác biệt giữa phiên bản. Nên luân phiên hoặc ngẫu nhiên hóa thứ tự.

### Bài 13: Median và p99

Khi đo latency dịch vụ, p99 bổ sung thông tin gì so với median?

**Đáp án:**

Median mô tả mẫu ở giữa; p99 mô tả phần đuôi chậm, nơi 1% mẫu có latency cao hơn. Cần đủ mẫu để ước lượng p99 có ý nghĩa.

### Bài 14: Làm lạnh cache

Khởi động tiến trình mới có bảo đảm page cache của hệ điều hành đã lạnh không?

**Đáp án:**

Không. Page cache thuộc hệ điều hành và có thể tồn tại qua vòng đời tiến trình. Cần mô tả riêng cách chuẩn bị trạng thái page cache.

### Bài 15: Steady state

Nếu thời gian mỗi lô warm-up vẫn dao động vì GC và workload thay đổi, có nên ép chọn một ngưỡng rồi bỏ phần còn lại không?

**Đáp án:**

Không nhất thiết. Có thể hệ thống không có steady state phẳng. Nên báo cáo theo giai đoạn hoặc chuỗi thời gian và giải thích nguồn dao động.

### Bài 16: Báo cáo thí nghiệm

Liệt kê ít nhất năm thông tin cần ghi khi benchmark có JIT.

**Đáp án:**

Ví dụ: phiên bản runtime, cấu hình compiler, workload, số lô warm-up, tiêu chí ổn định, số fork, số thao tác mỗi fork, trạng thái cache, GC, median và phân vị latency.

## 20. Kết luận về khởi động, biên dịch động và trạng thái bộ nhớ đệm

Thời gian đo được phụ thuộc vào trạng thái của tiến trình, runtime, compiler và nhiều tầng bộ nhớ đệm. Cold-start thường bao gồm chi phí tạo tiến trình, nạp thư viện, khởi tạo, biên dịch và chuẩn bị dữ liệu. Warm-up có thể kích hoạt JIT, hoàn tất khởi tạo và đưa working set vào cache. Steady-state mô tả một giai đoạn hoạt động đại diện sau chuẩn bị, nhưng vẫn có thể dao động do GC, tải nền, cache eviction và thay đổi tần số CPU.

JIT có thể thông dịch hoặc biên dịch nhanh lúc đầu, thu thập profile, tối ưu mã nóng và đôi khi deoptimize khi giả định không còn đúng. Cache CPU, TLB, page cache, buffer pool cơ sở dữ liệu và cache ứng dụng là các tầng riêng biệt; khởi động tiến trình mới không tự động làm lạnh tất cả.

Một benchmark đáng tin cậy bắt đầu bằng việc xác định câu hỏi cần đo. Cold-start và steady-state cần quy trình riêng. Warm-up phải dùng workload đại diện và tiêu chí được định trước; không nên loại tùy tiện các mẫu đầu. Cần kiểm soát dữ liệu, JIT, GC, phần cứng, thứ tự chạy và tải nền, đồng thời báo cáo phân phối thời gian cùng trạng thái hệ thống.

Khi trình bày kết quả, hãy nói rõ mốc đo, số fork, số lần warm-up, cache nào được chuẩn bị, cách kiểm tra ổn định và thống kê được dùng. Một con số chỉ có thể được diễn giải đúng khi người đọc biết hệ thống đã ở trạng thái nào lúc phép đo bắt đầu.
