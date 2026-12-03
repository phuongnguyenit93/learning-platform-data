# Chi phí tạo tác vụ, đồng bộ và truyền dữ liệu

Khi chuyển một thuật toán tuần tự sang nhiều lõi hoặc nhiều máy, việc chia công việc thành các phần nhỏ chỉ tạo ra cơ hội chạy đồng thời. Mỗi phần việc còn cần được tạo, đưa vào hàng đợi, phân công cho bộ xử lý, phối hợp với phần việc khác và trao đổi dữ liệu. Những hoạt động này tiêu tốn thời gian và tài nguyên. Nếu chi phí phụ lớn so với phần tính toán hữu ích, chương trình có thể chạy chậm hơn phiên bản tuần tự dù sử dụng nhiều bộ xử lý.

Bài học này xây dựng cách nhận diện, mô hình hóa và đo lường ba nhóm chi phí thường gặp: tạo và lập lịch tác vụ, đồng bộ, và truyền hoặc di chuyển dữ liệu. Các nhóm chi phí có liên hệ với nhau. Chẳng hạn, chia việc quá nhỏ làm tăng số lần tạo tác vụ và đồng bộ; chia việc quá lớn có thể khiến tải mất cân bằng và buộc các bộ xử lý phải chờ nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt công việc hữu ích với chi phí phụ do hệ thống thực thi song song tạo ra.
- Giải thích chi phí tạo tác vụ, lập lịch, chuyển ngữ cảnh và phân phối tải.
- Phân tích tác động của khóa, hàng rào, phép toán nguyên tử và chờ đợi lên thời gian chạy.
- Ước lượng chi phí truyền dữ liệu từ độ trễ, băng thông và kích thước thông điệp.
- Chọn kích thước hạt công việc phù hợp, gom lô và tổ chức dữ liệu để giảm chi phí.
- Dùng mô hình work-span và phép đo thực nghiệm để giải thích hiệu năng quan sát được.

## 1. Công việc hữu ích và chi phí phụ

Một chương trình tuần tự thực hiện các phép tính theo một thứ tự xác định. Khi chạy song song, chương trình tạo ra nhiều đơn vị công việc có thể thực hiện đồng thời, nhưng hệ thống phải quản lý các đơn vị đó. Ta cần tách hai phần:

- **Công việc hữu ích** là các phép tính mà kết quả của thuật toán yêu cầu, ví dụ cộng một phần tử vào tổng hoặc xử lý một bản ghi.
- **Chi phí phụ** là công việc phát sinh để điều phối việc tính toán, ví dụ cấp phát cấu trúc tác vụ, đưa tác vụ vào hàng đợi, lấy khóa, đánh thức luồng, gửi thông điệp hoặc sao chép bộ đệm.

Chi phí phụ không nhất thiết xuất hiện dưới dạng một lời gọi hàm rõ ràng trong mã nguồn. Một phép ghi vào biến dùng chung có thể kích hoạt giao thức nhất quán bộ nhớ đệm. Một lần đánh thức luồng có thể khiến hệ điều hành lập lịch lại. Một lần gửi dữ liệu có thể kéo theo tuần tự hóa, sao chép và truyền qua mạng.

### Mô hình work-span

Đồ thị phụ thuộc của thuật toán biểu diễn mỗi tác vụ bằng một đỉnh và mỗi quan hệ phải chờ bằng một cạnh có hướng. Hai đại lượng cơ bản là:

- `W`, hay **work**, là tổng lượng công việc cần thực hiện nếu tính tất cả tác vụ. Trong mô hình đơn giản, đây là thời gian chạy trên một bộ xử lý lý tưởng.
- `S`, hay **span**, là độ dài đường đi phụ thuộc dài nhất trong đồ thị, còn gọi là đường găng. Đây là thời gian tối thiểu để hoàn thành thuật toán trên số bộ xử lý không giới hạn, nếu bỏ qua chi phí phụ.

Với `p` bộ xử lý, thời gian chạy lý tưởng `T_p` phải thỏa mãn:

\[
T_p \geq \max\left(\frac{W}{p}, S\right)
\]

Vế `W/p` phản ánh giới hạn tổng công việc phải chia cho `p` bộ xử lý. Vế `S` phản ánh giới hạn do các phụ thuộc tuần tự. Tăng số bộ xử lý không thể làm thời gian thấp hơn đường găng.

Trong chương trình thực tế, ta có thể hình dung thời gian chạy gồm phần hữu ích và các khoản phụ:

\[
T_p \approx T_{\text{compute}} + T_{\text{task}} + T_{\text{sync}} + T_{\text{comm}} + T_{\text{imbalance}}
\]

Trong đó các thành phần lần lượt biểu diễn tính toán, tạo và lập lịch tác vụ, đồng bộ, giao tiếp hoặc di chuyển dữ liệu, và thời gian chờ do phân phối tải không đều. Đây là mô hình kế toán để phân tích, không phải đẳng thức vật lý chính xác: một số hoạt động có thể chồng lấp, còn một số khoản phụ có thể làm tăng lẫn nhau.

## 2. Chi phí tạo và lập lịch tác vụ

### Một tác vụ cần những gì?

Một tác vụ song song thường có mã cần chạy, dữ liệu đầu vào, trạng thái thực thi và thông tin phụ thuộc. Runtime hoặc hệ điều hành có thể phải thực hiện các bước như:

1. Tạo mô tả tác vụ và lưu các tham số cần thiết.
2. Ghi tác vụ vào hàng đợi hoặc cấu trúc lập lịch.
3. Tìm bộ xử lý hay luồng đang rảnh để nhận việc.
4. Chuyển quyền thực thi sang tác vụ và khôi phục trạng thái cần thiết.
5. Ghi nhận kết quả, giải phóng tài nguyên và thông báo cho tác vụ phụ thuộc.

Chi phí phụ thuộc vào ngôn ngữ, runtime, thư viện, hệ điều hành và cách lập lịch. Một tác vụ nhẹ trong runtime có thể chỉ cần vài thao tác quản lý bộ nhớ; một tác vụ chạy qua tiến trình hoặc gửi tới máy khác có thể cần chi phí lớn hơn nhiều. Vì vậy, không nên mặc định mọi đơn vị công việc đều có cùng chi phí tạo.

Nếu tạo `n` tác vụ và chi phí trung bình cho mỗi tác vụ là `c_t`, ước lượng ban đầu cho chi phí tạo là:

\[
T_{\text{task}} \approx n c_t
\]

Ước lượng này bỏ qua việc tạo tác vụ có thể diễn ra đồng thời, chi phí lập lịch thay đổi theo tải và chi phí tranh chấp hàng đợi. Dù vậy, nó giúp phát hiện một vấn đề quan trọng: khi `n` tăng, phần chi phí phụ có thể tăng nhanh hơn phần tính toán hữu ích của mỗi tác vụ.

### Kích thước hạt công việc

**Kích thước hạt** (granularity) mô tả lượng công việc hữu ích trong một tác vụ. Hạt mịn có nhiều tác vụ nhỏ; hạt thô có ít tác vụ lớn.

| Cách chia | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Hạt mịn | Dễ phân phối lại; tận dụng tốt các phần việc không đồng đều; có nhiều cơ hội song song | Tăng số lần tạo, lập lịch, đồng bộ và quản lý dữ liệu |
| Hạt thô | Giảm số tác vụ và chi phí điều phối; dễ gom dữ liệu liên tiếp | Có thể mất cân bằng tải; một tác vụ dài có thể giữ bộ xử lý quá lâu |
| Hạt thích nghi | Có thể điều chỉnh theo tải và kích thước đầu vào | Cần chi phí đo, chia hoặc gộp; chính sách thích nghi có thể khó dự đoán |

Một tác vụ nên đủ lớn để phần tính toán hữu ích bù được chi phí quản lý, nhưng đủ nhỏ để bộ lập lịch có thể phân phối công việc giữa các bộ xử lý. Không có một kích thước hạt tối ưu cho mọi thuật toán và mọi máy.

### Ví dụ: chia vòng lặp thành các lô

Giả sử một vòng lặp xử lý `1.000.000` phần tử. Mỗi phần tử cần trung bình `20 ns`, nên tổng công việc hữu ích là:

\[
1.000.000 \times 20\,ns = 20\,ms
\]

Giả sử runtime cần `2 μs` để tạo và đưa một tác vụ vào lịch.

- Nếu mỗi tác vụ xử lý `1.000` phần tử, chương trình tạo `1.000` tác vụ. Chi phí quản lý ước lượng là `2 ms`, bằng khoảng 10% công việc hữu ích.
- Nếu mỗi tác vụ xử lý `100` phần tử, chương trình tạo `10.000` tác vụ. Chi phí quản lý ước lượng là `20 ms`, bằng toàn bộ công việc hữu ích.

Ví dụ này cho thấy chia nhỏ hơn không tự động làm chương trình nhanh hơn. Trong thực tế, runtime có thể tạo tác vụ theo lô hoặc thực hiện một phần thao tác song song; con số trên chỉ minh họa cách ước lượng tác động của số lượng tác vụ.

### Các cách giảm chi phí tác vụ

- **Gom lô (batching):** một tác vụ xử lý nhiều phần tử liên tiếp thay vì tạo một tác vụ cho từng phần tử.
- **Phân hoạch tĩnh:** khi kích thước và thời gian xử lý tương đối ổn định, chia trước dữ liệu thành một số phần gần bằng số bộ xử lý.
- **Phân hoạch động:** khi thời gian xử lý mỗi phần không đồng đều, dùng hàng đợi chung hoặc cơ chế lấy việc để phân phối lại tác vụ.
- **Tái sử dụng worker:** giữ một nhóm luồng hoặc worker sống lâu để tránh tạo và hủy luồng liên tục.
- **Ngưỡng tuần tự:** nếu phần dữ liệu còn lại nhỏ hơn ngưỡng, xử lý tuần tự thay vì tiếp tục chia đệ quy.
- **Tránh tạo tác vụ lồng nhau không cần thiết:** chỉ chia tiếp khi phần con đủ lớn để bù chi phí quản lý.

Phân hoạch tĩnh thường giảm điều phối nhưng có thể để một số lõi rảnh khi dữ liệu lệch. Phân hoạch động cân bằng tải tốt hơn trong nhiều trường hợp, nhưng cần trả giá cho hàng đợi, đồng bộ và thao tác lấy việc. Lựa chọn phụ thuộc vào mức độ biến động của thời gian xử lý.

## 3. Chi phí đồng bộ

Đồng bộ bảo đảm các tác vụ phối hợp đúng thứ tự và truy cập dữ liệu dùng chung an toàn. Nó có thể cần thiết cho tính đúng đắn, nhưng mỗi lần đồng bộ có thể khiến một tác vụ chờ, làm giảm khả năng thực thi đồng thời.

### Những cơ chế đồng bộ thường gặp

- **Mutex hoặc khóa:** chỉ cho phép một luồng đi vào vùng tới hạn tại một thời điểm.
- **Semaphore:** giới hạn số tác vụ được sử dụng một tài nguyên hoặc một nhóm tài nguyên.
- **Atomic operation:** cập nhật một giá trị theo cách không bị xen giữa bởi thao tác cạnh tranh, thường có thể dùng cho bộ đếm hoặc cờ.
- **Barrier:** buộc các tác vụ trong một nhóm đợi đến khi tất cả thành viên đến điểm đồng bộ.
- **Future, promise hoặc join:** cho phép một tác vụ chờ kết quả của tác vụ khác.
- **Condition variable:** cho phép luồng ngủ cho đến khi một điều kiện được báo hiệu.

Chi phí của cơ chế đồng bộ gồm thời gian thực hiện thao tác đồng bộ và thời gian chờ do phụ thuộc hoặc tranh chấp. Trong một số trường hợp, phần chờ lớn hơn nhiều so với thời gian gọi hàm khóa hoặc mở khóa.

### Tranh chấp và vùng tới hạn

Khi nhiều luồng cùng muốn lấy một khóa, chỉ một luồng được vào vùng tới hạn; các luồng còn lại phải chờ. Nếu vùng tới hạn dài hoặc bị gọi thường xuyên, nó trở thành nút thắt tuần tự.

Ví dụ, giả sử tám luồng cùng cập nhật một bộ đếm toàn cục. Mỗi luồng thực hiện một triệu lần tăng bộ đếm và phải lấy cùng một khóa cho mỗi lần tăng. Dù có tám luồng, thao tác cập nhật vẫn bị tuần tự hóa quanh khóa. Chi phí lấy khóa, nhường CPU và tranh chấp có thể vượt chi phí phép cộng.

Một thiết kế thường tốt hơn là để mỗi luồng cập nhật bộ đếm riêng, sau đó cộng các bộ đếm cục bộ ở cuối. Cách này giảm số lần truy cập dữ liệu dùng chung. Tuy nhiên, cần chú ý bố trí bộ đếm để chúng không vô tình nằm trên cùng một dòng cache, vì hiện tượng **false sharing** có thể khiến các lõi liên tục phải trao đổi quyền sở hữu dòng cache dù đang cập nhật các biến logic khác nhau.

### Hàng rào và thời gian chờ của tác vụ chậm nhất

Tại một barrier, nhóm chỉ có thể tiếp tục khi tác vụ cuối cùng đến điểm đồng bộ. Nếu bảy tác vụ hoàn tất sau `10 ms` nhưng tác vụ còn lại cần `18 ms`, các tác vụ đến sớm có thể phải chờ gần `8 ms`. Vì vậy, chi phí quan sát được của barrier phụ thuộc vào cả chi phí đồng bộ lẫn độ mất cân bằng trước barrier.

Barrier đặt quá dày làm các tác vụ thường xuyên dừng lại để chờ nhau. Ngược lại, bỏ barrier hoặc bỏ quan hệ phụ thuộc cần thiết có thể làm chương trình đọc dữ liệu chưa sẵn sàng và tạo lỗi khó tái hiện. Mục tiêu là đặt điểm đồng bộ đúng nơi cần bảo đảm thứ tự, đồng thời giảm số lần và giảm lượng công việc phải chờ.

### Đồng bộ bộ nhớ và chi phí cache coherence

Trên hệ thống nhiều lõi dùng chung bộ nhớ, mỗi lõi thường có cache riêng. Khi một lõi ghi vào vị trí được các lõi khác giữ trong cache, giao thức nhất quán cache có thể phải vô hiệu hóa hoặc chuyển quyền sở hữu dòng cache. Các thao tác nguyên tử và biến dùng chung bị ghi thường xuyên có thể tạo ra lưu lượng nhất quán đáng kể.

Một số biểu hiện thường gặp:

- Bộ đếm hoặc cờ dùng chung bị nhiều lõi cập nhật liên tục.
- Nhiều luồng ghi vào các trường khác nhau nhưng cùng một dòng cache.
- Khóa được đặt ở vị trí khiến các lõi liên tục tranh quyền sở hữu cache line.
- Một luồng ghi dữ liệu mà các luồng khác đọc với tần suất cao.

Các hướng xử lý gồm giảm số lần ghi dùng chung, gom cập nhật cục bộ, phân vùng dữ liệu, căn chỉnh cấu trúc khi có bằng chứng false sharing và chỉ dùng thứ tự bộ nhớ mạnh khi thuật toán cần. Không nên thay đổi mức đồng bộ chỉ dựa trên suy đoán; trước hết phải giữ nguyên tính đúng đắn và đo xác nhận nút thắt.

### Ví dụ: tần suất đồng bộ

Giả sử mỗi tác vụ thực hiện `100 μs` tính toán hữu ích rồi mất `10 μs` để đồng bộ. Tỷ lệ thời gian đồng bộ trong một chu kỳ là:

\[
\frac{10}{100+10} \approx 9{,}1\%
\]

Nếu tác vụ chỉ làm `10 μs` tính toán rồi vẫn mất `10 μs` đồng bộ, tỷ lệ tăng thành:

\[
\frac{10}{10+10} = 50\%
\]

Chi phí của một lần đồng bộ không đổi nhưng hiệu quả của tác vụ thay đổi theo lượng công việc hữu ích nằm giữa hai lần đồng bộ. Điều này giải thích vì sao tăng kích thước lô hoặc giảm tần suất cập nhật dùng chung có thể cải thiện hiệu năng.

## 4. Chi phí truyền và di chuyển dữ liệu

Một tác vụ chỉ có thể tính toán khi dữ liệu cần thiết đã sẵn sàng ở nơi nó chạy. Dữ liệu có thể nằm trong thanh ghi, cache, RAM cục bộ, vùng nhớ của socket NUMA khác hoặc trên một máy khác. Khoảng cách và cơ chế truy cập làm thay đổi đáng kể chi phí.

### Độ trễ và băng thông

Hai đại lượng thường dùng để mô hình hóa giao tiếp là:

- **Độ trễ** (latency) là thời gian cố định hoặc gần cố định để một thao tác giao tiếp bắt đầu có kết quả.
- **Băng thông** (bandwidth) là lượng dữ liệu có thể truyền trong một đơn vị thời gian.

Một mô hình đơn giản cho một thông điệp kích thước `m` byte là:

\[
T_{\text{comm}} \approx \alpha + \frac{m}{B}
\]

Trong đó \(\alpha\) là độ trễ khởi tạo giao tiếp và \(B\) là băng thông hiệu dụng. Có thể viết tương đương \(\alpha + \beta m\), với \(\beta=1/B\) là thời gian truyền một byte theo mô hình tuyến tính.

Nếu gửi `k` thông điệp nhỏ, chi phí xấp xỉ:

\[
T_{\text{many}} \approx k\alpha + \frac{\sum_{i=1}^{k}m_i}{B}
\]

Nếu tổng kích thước dữ liệu không đổi, gom thành ít thông điệp lớn thường giảm phần `kα`. Tuy nhiên, thông điệp lớn có thể làm tăng bộ nhớ đệm cần thiết, độ trễ của tác vụ nhận hoặc thời gian chờ nếu dữ liệu chỉ được xử lý sau khi nhận đủ cả lô.

### Di chuyển dữ liệu trong một máy

Ngay cả khi các luồng dùng chung không gian địa chỉ, dữ liệu vẫn có thể phải di chuyển giữa các mức bộ nhớ hoặc giữa các socket:

- Cache hit thường nhanh hơn truy cập RAM.
- Truy cập RAM ở socket NUMA khác có thể chậm hơn truy cập bộ nhớ cục bộ.
- Sao chép mảng hoặc bộ đệm tiêu tốn băng thông bộ nhớ và thời gian CPU.
- Tuần tự hóa cấu trúc dữ liệu tạo thêm thao tác đọc, ghi và cấp phát.
- Ghi dữ liệu dùng chung có thể gây lưu lượng cache coherence.

Vì vậy, “không gửi qua mạng” không có nghĩa là “không có chi phí giao tiếp”. Một thuật toán có thể bị giới hạn bởi băng thông bộ nhớ hoặc chi phí sao chép dù số phép toán số học rất nhỏ.

### Giao tiếp giữa các máy

Trong hệ phân tán, mỗi máy có không gian bộ nhớ riêng. Muốn một máy sử dụng dữ liệu của máy khác, chương trình thường phải đóng gói dữ liệu, gửi qua mạng, nhận và giải mã. Chi phí còn có thể bao gồm hàng đợi mạng, tranh chấp liên kết, định tuyến và xử lý lỗi.

Với nhiều bước trao đổi phụ thuộc, độ trễ tích lũy có thể lớn ngay cả khi tổng số byte nhỏ. Ngược lại, một luồng dữ liệu lớn có thể tận dụng băng thông tốt nếu truyền tuần tự và có thể chồng lấp truyền với tính toán.

### Tỷ lệ tính toán trên dữ liệu

Một cách nhận diện thuật toán nhạy với di chuyển dữ liệu là xem lượng phép toán hữu ích trên mỗi byte được đọc hoặc ghi. Đại lượng này thường được gọi là **cường độ tính toán** (arithmetic intensity):

\[
I = \frac{\text{số phép toán}}{\text{số byte di chuyển}}
\]

Thuật toán có cường độ tính toán thấp dễ bị giới hạn bởi băng thông bộ nhớ. Thêm lõi không giúp nhiều nếu các lõi đã tranh nhau cùng một băng thông. Thuật toán có cường độ tính toán cao có thể tận dụng thêm bộ xử lý tốt hơn, miễn là đường găng và các chi phí khác không trở thành nút thắt.

### Ví dụ: gửi nhiều thông điệp nhỏ hay một lô lớn

Giả sử độ trễ khởi tạo một thông điệp là `0,2 ms`, băng thông hiệu dụng là `100 MB/s`, và cần chuyển tổng cộng `1 MB`.

- Gửi `100` thông điệp, mỗi thông điệp `10 KB`: phần độ trễ khởi tạo là `100 × 0,2 = 20 ms`; thời gian truyền dữ liệu xấp xỉ `10 ms`. Tổng mô hình khoảng `30 ms`.
- Gửi một thông điệp `1 MB`: phần độ trễ khởi tạo là `0,2 ms`; thời gian truyền dữ liệu vẫn xấp xỉ `10 ms`. Tổng mô hình khoảng `10,2 ms`.

Trong ví dụ lý tưởng, gom lô giảm đáng kể chi phí khởi tạo. Hệ thống thật còn có chi phí đóng gói, sao chép, hàng đợi và giới hạn kích thước thông điệp; vì vậy cần đo trên đường truyền thực tế.

### Các cách giảm chi phí di chuyển dữ liệu

- **Đưa tính toán đến gần dữ liệu:** xử lý dữ liệu tại socket, máy hoặc worker đang giữ dữ liệu khi có thể.
- **Giữ locality:** truy cập các phần tử gần nhau theo thứ tự phù hợp với bố trí bộ nhớ.
- **Gom lô:** giảm số lần giao tiếp và số lần gọi API.
- **Tái sử dụng bộ đệm:** hạn chế cấp phát và sao chép lặp lại.
- **Phân vùng dữ liệu:** giảm truy cập chéo giữa các worker; chỉ trao đổi phần kết quả cần thiết.
- **Chồng lấp giao tiếp với tính toán:** bắt đầu truyền sớm và thực hiện phần việc độc lập trong lúc chờ.
- **Giảm dữ liệu truyền:** lọc, nén hoặc tổng hợp trước khi gửi nếu chi phí xử lý thêm nhỏ hơn chi phí truyền tiết kiệm được.

Các kỹ thuật như zero-copy hoặc truy cập bộ nhớ từ xa có thể giảm sao chép trong một số môi trường, nhưng không loại bỏ độ trễ, tranh chấp băng thông hay yêu cầu đồng bộ.

## 5. Quan hệ giữa work, span và chi phí phụ

Mô hình work-span giúp xác định giới hạn lý tưởng; các chi phí phụ giải thích khoảng cách giữa giới hạn đó và kết quả thực tế.

Giả sử thuật toán có công việc hữu ích `W`, đường găng `S`, và chạy trên `p` bộ xử lý. Nếu tạo tác vụ làm tăng tổng công việc thêm `W_t`, đồng bộ và giao tiếp làm tăng đường găng thêm `S_o`, ta có thể dùng mô hình gần đúng:

\[
W' = W + W_t + W_{\text{comm}} + W_{\text{sync}}
\]

\[
S' = S + S_{\text{serial-overhead}}
\]

Khi đó mức song song hữu hiệu bị giới hạn bởi tỷ số `W'/S'`. Một thuật toán có nhiều công việc nhưng đường găng dài hoặc đồng bộ tuần tự lớn sẽ không tận dụng được nhiều bộ xử lý.

Trong mô hình lý tưởng, tốc độ tăng tốc được giới hạn bởi:

\[
\text{Speedup}(p) \leq \min\left(p, \frac{W}{S}\right)
\]

Tỷ số `W/S` được gọi là parallelism trung bình của DAG. Khi đưa chi phí phụ vào, tỷ số hiệu dụng có thể thấp hơn. Một cơ chế lập lịch tốt có thể phân phối công việc hiệu quả, nhưng không thể xóa bỏ đường găng hoặc chi phí giao tiếp bắt buộc.

Với một thuật toán có phần tuần tự chiếm tỷ lệ `f`, định luật Amdahl cho giới hạn tăng tốc lý tưởng:

\[
\text{Speedup}(p) \leq \frac{1}{f + (1-f)/p}
\]

Nếu đồng bộ hoặc giao tiếp làm xuất hiện thêm phần tuần tự, tỷ lệ `f` hiệu dụng tăng và giới hạn tốc độ giảm. Do đó, giảm thời gian tính toán của từng tác vụ không đủ nếu chương trình vẫn phải chờ một khóa chung hoặc một bước trao đổi phụ thuộc.

## 6. Ví dụ tổng hợp: phân tích một phép xử lý theo lô

Một chương trình xử lý tập dữ liệu bằng tám worker. Sau khi đo phiên bản tuần tự, nhóm phát triển ước lượng tổng công việc hữu ích là `800 ms`. Đồ thị phụ thuộc cho thấy đường găng lý tưởng là `110 ms`. Trên tám bộ xử lý, cận dưới theo work-span là:

\[
\max(800/8, 110) = 110\,ms
\]

Phép đo và phân tích ban đầu ước lượng các chi phí phụ như sau:

| Thành phần | Thời gian ước lượng | Nguyên nhân |
|---|---:|---|
| Tạo và lập lịch tác vụ | 2 ms | Tạo các lô công việc và phân phối worker |
| Đồng bộ | 5 ms | Chờ kết quả các giai đoạn và gộp kết quả |
| Giao tiếp, di chuyển dữ liệu | 20 ms | Sao chép bộ đệm và trao đổi dữ liệu giữa worker |
| Mất cân bằng tải | 15 ms | Một số lô có nhiều bản ghi khó xử lý hơn |

Theo mô hình cộng gần đúng, thời gian chạy dự kiến là:

\[
T_8 \approx 110 + 2 + 5 + 20 + 15 = 152\,ms
\]

Tốc độ tăng tốc so với phiên bản tuần tự là:

\[
\text{Speedup}(8) \approx 800/152 \approx 5{,}26
\]

Hiệu suất sử dụng tám bộ xử lý là:

\[
E_8 = \frac{\text{Speedup}(8)}{8} \approx 65{,}8\%
\]

Kết quả này cho thấy việc thêm worker đã giảm thời gian đáng kể, nhưng chương trình còn cách xa cận dưới `110 ms`. Tạo và lập lịch chỉ chiếm `2 ms`, nên tối ưu riêng phần đó khó đem lại cải thiện lớn. Giao tiếp và mất cân bằng tải chiếm phần lớn khoản chênh lệch; nhóm phát triển nên kiểm tra cách phân vùng dữ liệu, số lần sao chép và phân phối các lô khó.

Các con số trên là giả định minh họa. Trong hệ thống thực, một số chi phí có thể chồng lấp, chẳng hạn worker vừa tính toán vừa nhận dữ liệu. Khi đo, cần xác định rõ thời gian nào đã nằm trong thời gian chờ và tránh cộng hai lần cùng một khoảng thời gian.

## 7. Đo lường và chẩn đoán chi phí

Một kết quả benchmark chỉ cho biết chương trình nhanh hay chậm trong một cấu hình. Để hiểu nguyên nhân, cần đo các thành phần phù hợp với mô hình.

### Những đại lượng nên theo dõi

| Đại lượng | Câu hỏi cần trả lời |
|---|---|
| Tổng số tác vụ và thời gian tạo tác vụ | Có quá nhiều tác vụ nhỏ không? |
| Thời gian chạy hữu ích mỗi tác vụ | Hạt công việc có đủ lớn không? |
| Độ lệch thời gian giữa các worker | Tải có phân phối đều không? |
| Thời gian chờ khóa, barrier và future | Tác vụ đang chờ điều kiện nào? |
| Số lần đồng bộ và số lần truy cập biến dùng chung | Có thể gom hoặc phân vùng cập nhật không? |
| Số thông điệp, kích thước thông điệp và byte truyền | Chi phí khởi tạo hay băng thông chi phối? |
| Số byte sao chép và số lần cấp phát | Có thể tái sử dụng bộ đệm không? |
| Cache miss, truy cập NUMA và băng thông bộ nhớ | Dữ liệu có ở gần nơi tính toán không? |
| CPU utilization và thời gian worker rảnh | Có thiếu song song, mất cân bằng hoặc chờ I/O không? |

### Quy trình đo thực nghiệm

1. Đo phiên bản tuần tự trên cùng dữ liệu để có mốc so sánh.
2. Chạy với một worker, sau đó tăng dần số worker để quan sát chi phí nền và mức tăng tốc.
3. Giữ nguyên dữ liệu và phép tính, thay đổi kích thước lô để tìm điểm cân bằng giữa chi phí tác vụ và mất cân bằng tải.
4. Đo riêng thời gian tính toán, chờ đồng bộ và giao tiếp nếu runtime cung cấp bộ đếm hoặc trace phù hợp.
5. Thay đổi một yếu tố mỗi lần, chẳng hạn số lần barrier, cách gom thông điệp hoặc vị trí dữ liệu.
6. Lặp lại nhiều lần, ghi nhận trung vị và độ phân tán; tránh kết luận từ một lần chạy.
7. Kiểm tra kết quả với kích thước dữ liệu nhỏ, vừa và lớn để phát hiện ngưỡng mà chi phí phụ bắt đầu chi phối.

Instrumentation có thể làm thay đổi thời gian chạy, đặc biệt khi ghi log cho từng tác vụ nhỏ. Nên dùng bộ đếm tổng hợp hoặc lấy mẫu khi phù hợp, đồng thời so sánh chương trình có và không có instrumentation để ước lượng ảnh hưởng của công cụ đo.

### Đọc dấu hiệu hiệu năng

| Dấu hiệu quan sát | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tăng số worker nhưng thời gian không giảm | Đường găng, khóa chung, giới hạn băng thông hoặc chi phí phụ lớn | Đo span, thời gian chờ và băng thông |
| CPU utilization thấp, nhiều worker chờ | Phụ thuộc, barrier, I/O hoặc tác vụ quá thô | Kiểm tra đồ thị phụ thuộc và thời gian chờ |
| CPU utilization cao nhưng speedup thấp | Tranh chấp cache, đồng bộ quay vòng hoặc tính toán dư | Đo cache miss, atomic và chi phí lập lịch |
| Tác vụ hoàn tất với thời gian rất khác nhau | Phân phối tải lệch hoặc dữ liệu không đồng nhất | Đo thời gian theo lô và thử chia động |
| Tăng số tác vụ làm thời gian xấu đi | Hạt quá mịn và chi phí tạo/lập lịch tăng | Tăng kích thước lô, đặt ngưỡng tuần tự |
| Truyền nhiều thông điệp nhỏ | Độ trễ khởi tạo chi phối | Gom lô và giảm số vòng trao đổi |
| Nhiều byte được sao chép | Bố trí dữ liệu hoặc API tạo bản sao | Tái sử dụng bộ đệm, xử lý gần dữ liệu |
| Hiệu năng dao động giữa các lần chạy | Tranh chấp tài nguyên, tải nền, cấp phát hoặc dữ liệu đầu vào khác nhau | Cố định môi trường và lặp phép đo |

Một dấu hiệu có thể có nhiều nguyên nhân. Ví dụ CPU utilization cao không chứng minh bộ xử lý đang làm công việc hữu ích; các luồng có thể bận quay vòng chờ khóa. Cần kết hợp nhiều bộ đếm và trace trước khi thay đổi thiết kế.

## 8. Nguyên tắc thiết kế để kiểm soát chi phí

Khi thiết kế thuật toán song song, có thể áp dụng các nguyên tắc sau:

1. **Xác định đơn vị công việc trước khi chia nhỏ.** Ước lượng thời gian xử lý hữu ích của một lô và chi phí tạo, lập lịch lô đó.
2. **Giữ đủ công việc độc lập.** Nếu số tác vụ ít hơn số worker hoặc DAG có đường găng dài, nhiều bộ xử lý sẽ không có việc để làm.
3. **Giảm thao tác dùng chung trong đường nóng.** Ưu tiên trạng thái cục bộ và gộp kết quả theo cây hoặc theo lô.
4. **Đồng bộ theo nhu cầu phụ thuộc.** Chỉ chờ khi kết quả thực sự cần thiết; tránh barrier sau mỗi thao tác nhỏ.
5. **Đưa dữ liệu đến nơi xử lý một cách có chủ đích.** Ưu tiên truy cập tuần tự, tái sử dụng dữ liệu và giảm sao chép.
6. **Chọn lập lịch theo phân bố công việc.** Dùng chia tĩnh khi các lô gần tương đương; cân nhắc chia động khi thời gian xử lý biến động mạnh.
7. **Đo trước khi tinh chỉnh.** Xác định khoản chi phí lớn nhất rồi tối ưu khoản đó; không tối ưu một chi phí nhỏ chỉ vì nó dễ nhìn thấy trong mã nguồn.

Một cách tổ chức phổ biến là chia dữ liệu thành các lô tương đối lớn, phân phối lô cho một nhóm worker sống lâu, xử lý phần lớn dữ liệu trong trạng thái cục bộ, rồi gộp kết quả ở cuối. Thiết kế này thường giảm số lần tạo tác vụ, đồng bộ và truyền dữ liệu. Nếu kích thước lô quá lớn hoặc dữ liệu lệch, có thể dùng nhiều lô hơn số worker để runtime phân phối lại khi worker hoàn thành.

## 9. Những ngộ nhận thường gặp

- **“Nhiều tác vụ hơn luôn tạo ra nhiều song song hơn.”** Nhiều tác vụ chỉ hữu ích khi lượng công việc độc lập đủ lớn và chi phí quản lý không lấn át.
- **“Khóa rất nhanh nên không ảnh hưởng.”** Một thao tác khóa riêng lẻ có thể rẻ, nhưng hàng nghìn luồng tranh cùng khóa tạo ra thời gian chờ và tuần tự hóa.
- **“Dùng chung bộ nhớ thì không có chi phí giao tiếp.”** Cache coherence, NUMA, sao chép và băng thông bộ nhớ vẫn có thể giới hạn chương trình.
- **“Thông điệp nhỏ tiết kiệm dữ liệu nên luôn tốt.”** Nhiều thông điệp nhỏ có thể trả chi phí khởi tạo nhiều lần.
- **“CPU chạy 100% nghĩa là chương trình đã song song hiệu quả.”** CPU có thể đang bận chờ chủ động, xử lý công việc trùng lặp hoặc tranh chấp bộ nhớ.
- **“Tối ưu thời gian tạo tác vụ chắc chắn cải thiện toàn chương trình.”** Chỉ khoản chi phí chiếm tỷ trọng đáng kể mới có tiềm năng tạo khác biệt lớn.

## 10. Tự kiểm tra

### Câu 1

Một chương trình tạo `5.000` tác vụ. Mỗi tác vụ cần `3 μs` để tạo và đưa vào lịch. Ước lượng tổng chi phí quản lý theo mô hình tuần tự đơn giản là bao nhiêu?

**Đáp án:**

\[
5.000 \times 3\,\mu s = 15.000\,\mu s = 15\,ms
\]

Đây là ước lượng ban đầu; runtime thực tế có thể phân phối chi phí này đồng thời hoặc phát sinh thêm tranh chấp hàng đợi.

### Câu 2

Vì sao chia một vòng lặp thành tác vụ cho từng phần tử có thể chậm hơn chia thành các lô?

**Đáp án:** Mỗi tác vụ cần metadata, lập lịch và hoàn tất. Khi mỗi tác vụ chỉ xử lý một phần tử, công việc hữu ích có thể nhỏ hơn chi phí điều phối. Chia theo lô làm giảm số tác vụ và cho phép truy cập dữ liệu liên tiếp, đổi lại cần chọn kích thước lô để tránh mất cân bằng tải.

### Câu 3

Tám worker cập nhật cùng một bộ đếm bằng khóa. Vì sao thời gian chạy có thể gần với xử lý tuần tự?

**Đáp án:** Khóa chỉ cho một worker cập nhật tại một thời điểm. Các worker còn lại chờ, nên phần cập nhật bị tuần tự hóa. Có thể giảm tranh chấp bằng bộ đếm cục bộ rồi gộp kết quả sau khi xử lý.

### Câu 4

Một chương trình cần gửi tổng cộng `4 MB`. Độ trễ khởi tạo mỗi thông điệp là `0,5 ms`. So sánh phần chi phí khởi tạo khi gửi 40 thông điệp với khi gửi một thông điệp.

**Đáp án:** Gửi 40 thông điệp có phần khởi tạo `40 × 0,5 = 20 ms`. Gửi một thông điệp có phần khởi tạo `0,5 ms`. Kết quả chưa tính thời gian truyền byte, sao chép và xử lý ở đầu nhận.

### Câu 5

Một chương trình có `W = 600 ms`, `S = 90 ms` và chạy trên sáu bộ xử lý. Cận dưới theo work-span là bao nhiêu?

**Đáp án:**

\[
T_6 \geq \max(600/6, 90) = 100\,ms
\]

Giới hạn `W/p` là `100 ms`, lớn hơn span `90 ms`. Thời gian thực tế sẽ cao hơn hoặc bằng cận dưới do chi phí tạo tác vụ, đồng bộ, giao tiếp và mất cân bằng tải.

### Câu 6

Một chương trình dùng nhiều worker nhưng CPU utilization thấp và thời gian chờ barrier cao. Nên kiểm tra điều gì trước?

**Đáp án:** Kiểm tra độ lệch thời gian giữa các tác vụ trước barrier, các phụ thuộc khiến worker đến muộn, và kích thước lô. Nếu một số lô lớn hơn hẳn, chia lại hoặc dùng lập lịch động có thể giảm thời gian chờ. Cũng cần xác minh barrier có được đặt thường xuyên hơn mức cần thiết hay không.

## 11. Kết luận

Hiệu năng song song phụ thuộc vào cả công việc hữu ích lẫn chi phí để tạo, lập lịch, đồng bộ và di chuyển dữ liệu. Hạt công việc quá mịn làm tăng điều phối; hạt quá thô làm tăng thời gian chờ do mất cân bằng. Đồng bộ quá thường xuyên tạo điểm tuần tự, còn giao tiếp nhiều thông điệp nhỏ làm chi phí độ trễ tích lũy. Mô hình work-span cung cấp cận lý tưởng, trong khi phép đo theo từng thành phần giúp xác định khoảng cách đến cận đó.

Khi tối ưu, hãy tìm khoản chi phí chi phối bằng số liệu, thay đổi cách chia việc hoặc tổ chức dữ liệu có mục tiêu, rồi đo lại trên cùng điều kiện. Cách tiếp cận này giúp giải thích được vì sao một thiết kế song song nhanh hơn hoặc chậm hơn và cho biết nên cải thiện phần nào tiếp theo.
