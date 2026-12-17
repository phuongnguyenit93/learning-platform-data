# Lựa chọn CPU, GPU và cấu hình thiết bị cho phòng thực hành

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **CPU, GPU, RAM, VRAM, lưu trữ và đường truyền dữ liệu** trong vòng huấn luyện mạng nơ-ron.
2. Phân biệt trường hợp nên ưu tiên CPU, GPU cục bộ, GPU dùng chung hoặc tài nguyên tính toán từ xa.
3. Ước lượng sơ bộ nhu cầu bộ nhớ từ số tham số, kiểu dữ liệu, optimizer, batch size và activation; nhận biết giới hạn của phép ước lượng.
4. Kiểm tra framework có nhận đúng thiết bị, chạy thử một vòng huấn luyện và đo tốc độ theo phương pháp có thể lặp lại.
5. Thiết kế cấu hình tối thiểu và cấu hình mở rộng cho một phòng thực hành có nhiều người học, cân nhắc hiệu năng, vận hành và chi phí.
6. Chẩn đoán các lỗi phổ biến như không nhận GPU, thiếu VRAM, GPU nhàn rỗi do tải dữ liệu và kết quả benchmark thiếu công bằng.

Bài học thuộc chương **Công cụ thực hành**, module **AI_DEEP_LEARNING**. Mục tiêu của module là thiết kế, huấn luyện và đánh giá mạng nơ-ron cho **ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**, đồng thời so sánh kiến trúc, học biểu diễn và cách tối ưu thông qua thực nghiệm. Trong bối cảnh đó, thiết bị phù hợp là thiết bị giúp người học **chạy được bài thực hành, đo được kết quả và tái lập được thí nghiệm** trong ngân sách cho phép.

> **Phạm vi:** Các cấu hình và dung lượng số dưới đây là *ví dụ thiết kế để học cách ra quyết định*, không phải cấu hình tối thiểu bắt buộc cho mọi mô hình hoặc bảng giá phần cứng. Nhu cầu thực tế phụ thuộc phiên bản framework, kiến trúc, độ dài đầu vào, độ chính xác số học, số người dùng đồng thời và ngân sách.

## 1. Mỗi thành phần phần cứng tham gia vào quá trình học sâu như thế nào?

Trong một vòng huấn luyện, dữ liệu được đọc từ lưu trữ, giải mã và biến đổi, chuyển đến thiết bị tính toán, đi qua mô hình để tạo dự đoán, tính loss, thực hiện backpropagation rồi cập nhật trọng số. Các giai đoạn này có thể trở thành nút thắt riêng biệt.

~~~mermaid
flowchart LR
    A["SSD / lưu trữ dữ liệu"] --> B["CPU: đọc, giải mã, augmentation"]
    B --> C["RAM: batch, bộ đệm"]
    C --> D["Đường truyền CPU → GPU"]
    D --> E["VRAM: dữ liệu + mô hình + trạng thái huấn luyện"]
    E --> F["GPU: forward, backward, optimizer"]
    F --> G["Metric, log, checkpoint"]
    G --> A
~~~

Sơ đồ minh họa đường đi **thường gặp** khi huấn luyện trên GPU rời. Nếu huấn luyện trên CPU, các phép tính diễn ra trong RAM hệ thống; nếu dùng bộ nhớ hợp nhất (unified memory) trên một số máy, cách chia RAM/VRAM vật lý có thể khác. Không phải mọi batch đều phải đi qua đúng từng khối như sơ đồ.

| Thành phần | Việc chính | Khi nào thành nút thắt? |
|---|---|---|
| **CPU** | Điều phối chương trình, đọc và xử lý đầu vào, tokenization, giải mã ảnh/âm thanh, một số phép toán mô hình. | DataLoader/augmentation nặng; tác vụ nhỏ ít song song; ít nhân CPU hoặc giới hạn RAM. |
| **GPU** | Thực hiện nhiều phép nhân ma trận, tích chập và phép toán tensor song song. | Mô hình hoặc batch lớn; cần giảm thời gian mỗi epoch; thao tác không được kernel hỗ trợ có thể gây chậm. |
| **RAM** | Giữ dataset/batch, cache, tiến trình xử lý dữ liệu, hệ điều hành và ứng dụng. | Tập dữ liệu lớn hoặc nhiều worker nạp dữ liệu; hệ điều hành phải swap ra đĩa. |
| **VRAM / bộ nhớ thiết bị** | Giữ tham số, gradient, trạng thái optimizer, activation và tensor trên GPU. | Thông báo out-of-memory; batch, độ phân giải hoặc chiều dài chuỗi quá lớn. |
| **SSD / NVMe** | Giữ dataset, môi trường, cache, checkpoint, log và kết quả. | Nhiều tiến trình đọc các tệp nhỏ, ghi checkpoint thường xuyên hoặc thiếu dung lượng. |
| **Kết nối CPU–GPU / mạng** | Chuyển tensor từ máy chủ sang GPU hoặc giữa máy/nút tính toán. | Batch nhỏ chuyển thường xuyên, training phân tán hoặc dữ liệu đặt trên kho mạng chậm. |
| **Nguồn điện, tản nhiệt** | Duy trì công suất và độ ổn định vận hành. | Máy chạy dài bị giảm xung do nhiệt, mất điện làm mất tiến độ hoặc quá tải điện phòng máy. |

**CPU và GPU là hai công cụ bổ trợ.** GPU phù hợp nhiều phép toán song song; CPU vẫn cần để chuẩn bị dữ liệu, chạy môi trường và điều phối. Một GPU mạnh cũng có thể chờ CPU hoặc ổ đĩa nếu pipeline dữ liệu không cung cấp batch đủ nhanh.

### 1.1. Tại sao GPU không luôn nhanh hơn CPU?

GPU cần thời gian chuẩn bị và chuyển dữ liệu, khởi tạo kernel, đồng bộ kết quả. Với mô hình nhỏ, batch rất nhỏ hoặc nhiều thao tác tuần tự, phần chi phí cố định có thể lớn hơn lợi ích tính toán song song. Một số phép toán đặc thù chưa có triển khai hiệu quả trên GPU. Vì vậy cần **đo thời gian của đúng tác vụ** thay vì kết luận dựa vào tên thiết bị.

Ví dụ:

- Kiểm tra hình dạng tensor, tính đạo hàm một hàm nhỏ, minh họa logistic regression với vài trăm dòng dữ liệu: **CPU thường đủ**.
- Huấn luyện CNN trên tập ảnh đáng kể với nhiều epoch: **GPU thường hữu ích** nếu pipeline dữ liệu tốt.
- Fine-tuning Transformer trên chuỗi dài: **VRAM, cách batch và độ dài token** thường quyết định có chạy được hay không.
- Mô phỏng hoặc tạo dữ liệu dùng thuật toán tuần tự: có thể **bị giới hạn bởi CPU** trước khi mô hình bắt đầu huấn luyện.

## 2. Phân biệt loại bộ nhớ: RAM và VRAM

**RAM** là bộ nhớ mà CPU và hệ điều hành sử dụng; **VRAM** là bộ nhớ phục vụ GPU. Trên card đồ họa rời, hai loại thường tách biệt. Với nền tảng dùng bộ nhớ hợp nhất, CPU và GPU có thể chia sẻ một vùng nhớ vật lý nhưng vẫn tồn tại giới hạn cấp phát, chi phí truy cập và quy tắc của backend.

Nâng RAM không tự động làm VRAM trên GPU rời tăng. Tương tự, nhiều GPU **không mặc định cộng VRAM** để một mô hình có thể đặt nguyên vào tổng bộ nhớ đó; điều này thường đòi hỏi chiến lược song song hóa, chia mô hình hoặc offloading được hỗ trợ.

### 2.1. Ước lượng bộ nhớ cho huấn luyện

Giả sử mạng có \(P\) tham số và đang huấn luyện với trọng số/gradient **float32**. Để ước lượng nhanh dung lượng thô:

\[
\begin{aligned}
M_{\mathrm{weights}} &\approx 4P\text{ byte},\\
M_{\mathrm{gradients}} &\approx 4P\text{ byte},\\
M_{\mathrm{Adam\ states}} &\approx 8P\text{ byte},\\
M_{\mathrm{cơ\ bản}} &\approx 16P\text{ byte}.
\end{aligned}
\]

Hai trạng thái Adam/AdamW thường là moment bậc một và bậc hai, mỗi phần tử float32 chiếm 4 byte. Đây chỉ là **ước lượng bộ nhớ lưu tham số, gradient và trạng thái optimizer**. Công thức **chưa tính** activation cần cho backpropagation, batch và nhãn, workspace của kernel, bộ đệm framework, bản sao tham số cho mixed precision, phân mảnh bộ nhớ hoặc dữ liệu khác cùng chiếm GPU. Một số optimizer và chế độ huấn luyện có thể dùng lượng bộ nhớ khác.

**Ví dụ tính tay:** Mô hình có 50 triệu tham số, huấn luyện bằng AdamW với trọng số và trạng thái float32:

| Khoản mục | Phép tính | Dung lượng thô |
|---|---|---:|
| Trọng số | \(50\cdot10^6\times4\) byte | 200 MB |
| Gradient | \(50\cdot10^6\times4\) byte | 200 MB |
| Hai trạng thái AdamW | \(50\cdot10^6\times8\) byte | 400 MB |
| **Tổng phần cơ bản** | \(50\cdot10^6\times16\) byte | **800 MB** |

Ở đây, **MB là megabyte thập phân** \((10^6\) byte). **800 MB không có nghĩa card 1 GB đủ để huấn luyện**: activation và workspace có thể cần thêm nhiều gigabyte tùy kiến trúc, độ phân giải và batch. Với mạng Transformer, chiều dài chuỗi và cache/attention có thể làm nhu cầu nhớ thay đổi rất mạnh.

### 2.2. Điều gì khiến nhu cầu VRAM tăng?

- **Số tham số:** Nhiều tham số làm tăng trọng số và trạng thái optimizer.
- **Batch size:** Nhiều mẫu thường làm các activation trong một bước tăng; hiệu ứng chính xác phụ thuộc mô hình.
- **Độ phân giải ảnh:** Ảnh kích thước lớn tạo feature map lớn hơn; mức tăng qua các tầng CNN không luôn tuyến tính đơn giản.
- **Độ dài văn bản/âm thanh/chuỗi thời gian:** Tăng số bước hoặc token làm tensor kích thước lớn; attention đầy đủ có thành phần chi phí theo bình phương chiều dài chuỗi trong các triển khai thông thường.
- **Kiểu số học:** float32 thường chiếm 4 byte/phần tử, float16 hoặc bfloat16 thường chiếm 2 byte/phần tử; huấn luyện mixed precision có thể vẫn giữ một số trạng thái float32.
- **Chiến lược optimizer:** SGD, SGD momentum và AdamW có số lượng trạng thái khác nhau.
- **Kiểu huấn luyện:** Inference, fine-tuning một phần tham số, fine-tuning toàn bộ và pretraining có nhu cầu bộ nhớ rất khác nhau.

**Quy trình ước lượng hợp lý:** ước lượng phần cơ bản → chạy thử batch thật với mô hình và input shape thật → theo dõi đỉnh bộ nhớ → giữ khoảng trống vận hành → mới quyết định cấu hình. Một con số số tham số đơn lẻ không đủ để chọn VRAM.

### 2.3. Batch size và gradient accumulation

Khi VRAM không đủ cho batch lớn, có thể dùng **gradient accumulation**: tính gradient trên nhiều micro-batch rồi mới cập nhật optimizer. Nếu một lần cập nhật tương ứng \(k\) micro-batch cùng kích thước \(b\), batch hiệu dụng thường là \(b\times k\).

Ví dụ: micro-batch \(b=8\), tích lũy \(k=4\) → batch hiệu dụng **32 mẫu** cho mỗi bước optimizer. Khi dùng mean loss từng micro-batch và các micro-batch có cùng số mẫu, có thể chia loss cho 4 trước backpropagation để gradient tổng có quy mô tương ứng. Nếu các micro-batch khác kích thước, cách chuẩn hóa phải dựa trên **tổng số mẫu/token hợp lệ**, đặc biệt trong tác vụ chuỗi có padding. Batch accumulation có thể ảnh hưởng cách hoạt động của batch normalization, stochastic layers và thời gian chạy; nó không mặc định tái tạo hoàn toàn hành vi của một batch thật lớn.

**Activation checkpointing** (tính lại một phần activation khi backward) cũng tiết kiệm bộ nhớ, đổi lấy chi phí tính toán. Chỉ bật kỹ thuật khi có lý do và kiểm tra tốc độ thực.

## 3. Chọn CPU hay GPU theo mục tiêu bài học

Trước khi chọn phần cứng, hãy mô tả **công việc lớn nhất cần chạy bắt buộc** trong khóa học: kích thước đầu vào, kiến trúc, số epoch, số nhóm học, khung thời gian mỗi buổi và yêu cầu đánh giá.

| Hoạt động học tập | CPU | GPU | Nhận xét về lựa chọn |
|---|---|---|---|
| Tensor cơ bản, autograd, loss, optimizer, neural network rất nhỏ | Phù hợp | Không bắt buộc | Ưu tiên môi trường dễ cài và phản hồi nhanh. |
| MLP với dữ liệu bảng hoặc đặc trưng nhỏ | Thường phù hợp | Tùy quy mô | GPU có thể không tạo lợi thế cho workload nhỏ. |
| CNN phân loại ảnh ở độ phân giải vừa, tập dữ liệu lớn hơn | Chạy được nhưng có thể chậm | Thường có lợi | Đo thời gian mỗi epoch và độ trễ cấp phát. |
| Audio feature extraction, resampling, tiền xử lý | Thường thực hiện được | Tăng tốc một số bước tùy thư viện | Nút thắt có thể nằm ở giải mã và I/O. |
| Fine-tuning Transformer văn bản/âm thanh | Có thể rất chậm | Thường cần, tùy kích thước | VRAM và độ dài chuỗi là ràng buộc lớn. |
| Dự báo chuỗi thời gian với mô hình nhỏ | Thường đủ | Tùy dữ liệu và kiến trúc | Thử baseline thống kê và mạng nhỏ trên CPU trước. |
| Huấn luyện GNN | Thích hợp đồ thị nhỏ | Có lợi cho đồ thị lớn tùy phép toán | Kích thước tiểu đồ thị, hàng xóm và sparsity ảnh hưởng hiệu quả. |
| Suy luận một vài mẫu, kiểm thử API | Phù hợp | Không nhất thiết | Quan tâm latency, khởi động và chi phí duy trì thiết bị. |
| Tiền huấn luyện mô hình lớn | Hiếm khi thực tế với CPU phổ thông | Cần tài nguyên chuyên dụng | Phải tính cả bộ nhớ, phân tán, lưu trữ và thời gian, thường ngoài phạm vi phòng máy cơ bản. |

Không nên xem lựa chọn CPU/GPU là tiêu chí chất lượng thuật toán. **Thiết bị chỉ ảnh hưởng việc thực hiện phép tính**, còn độ chính xác phụ thuộc dữ liệu, kiến trúc, hàm mất mát, tối ưu hóa và cách đánh giá. Một GPU nhanh hơn không bảo đảm validation accuracy cao hơn.

## 4. Các cấu hình tham khảo cho phòng thực hành

Các cấu hình dưới đây dùng để **lập phương án và tổ chức lớp**, không phải danh sách mua sắm cố định. Trước khi mua hoặc thuê thiết bị, cần chạy thử ít nhất một workload đại diện và so sánh **chi phí trên mỗi thí nghiệm hoàn thành**.

| Kiểu phòng thực hành | Cấu hình tham khảo cho mỗi vị trí / hệ thống | Tác vụ thích hợp | Giới hạn phải dự liệu |
|---|---|---|---|
| **A — Máy học viên chủ yếu dùng CPU** | CPU khoảng 6–8 nhân, RAM 16–32 GiB, SSD 512 GiB–1 TB; GPU không bắt buộc. | Bài tensor, MLP nhỏ, thống kê, kiểm tra notebook, viết pipeline và đọc metric. | CNN/Transformer lớn có thể quá chậm cho một buổi thực hành. |
| **B — Máy trạm có GPU riêng** | CPU khoảng 8–12 nhân, RAM 32–64 GiB, SSD từ 1 TB, GPU có khoảng 12–24 GiB VRAM cho workload vừa. | Huấn luyện CNN, mô hình chuỗi và fine-tuning mô hình vừa theo giới hạn thực tế. | Chi phí đầu tư, công suất, nhiệt và bảo trì tăng theo số máy. |
| **C — Máy CPU cho học viên + máy chủ GPU dùng chung** | Máy học viên như A; máy chủ có CPU/RAM/SSD đủ cung cấp dữ liệu, 1 hoặc nhiều GPU phù hợp workload, kho dữ liệu và hệ thống đặt lịch. | Lớp đông, bài nặng không chạy đồng thời trên từng máy, dùng notebook/SSH từ xa. | Cần phân quyền, quota GPU/VRAM, quản lý hàng đợi, dữ liệu và lỗi môi trường. |
| **D — Máy CPU + GPU từ xa theo phiên** | Máy học viên để viết mã; tài nguyên GPU cấp qua máy ảo, container hoặc dịch vụ tính toán có kiểm soát. | Bài nặng nhưng không liên tục, nhu cầu GPU tăng theo một số buổi. | Phụ thuộc mạng, chi phí theo thời gian sử dụng, quota, thời gian khởi tạo và chính sách dữ liệu. |

**Giả định cấu hình B:** Các con số khoảng 12–24 GiB VRAM chỉ minh họa cấp thiết bị có thể cân nhắc cho nhiều bài CNN hoặc fine-tuning vừa. Chúng **không đảm bảo** một Transformer cụ thể có chạy được; phải đo mô hình, sequence length, optimizer và batch size thực tế. Đối với các máy có unified memory, cần đánh giá giới hạn bộ nhớ có thể cấp phát cho backend, không đối chiếu trực tiếp tổng RAM với VRAM trên card rời.

### 4.1. Chọn mô hình tổ chức lớp học

**Mỗi học viên một GPU:** Mọi nhóm chạy độc lập, ít phải xếp hàng. Phù hợp khi lớp nhiều buổi huấn luyện nặng và có ngân sách đầu tư/điện năng phù hợp. Nhược điểm là nhiều GPU nhàn rỗi khi học phần lý thuyết hoặc kiểm tra notebook.

**Máy chủ GPU chia sẻ:** Học viên phát triển trên CPU, chỉ gửi các job huấn luyện nặng đến máy chủ. Cách này dễ tập trung giám sát và tăng hiệu suất sử dụng tài nguyên, nhưng cần quy định ai được dùng GPU nào, mức VRAM tối đa và thời gian tối đa của job.

**GPU từ xa linh hoạt:** Có thể cấp tài nguyên theo thời điểm học. Chi phí cần tính cả lúc phiên đang mở nhưng không huấn luyện, lưu trữ, truyền dữ liệu và thời gian tải image/dataset. Cần cách thức sao lưu checkpoint và thu hồi phiên rõ ràng.

### 4.2. Tính nhu cầu theo số nhóm, không chỉ theo số học viên

Giả sử một lớp có **18 học viên**, chia thành **6 nhóm**. Mỗi nhóm cần chạy một phiên CNN tốn gần **12 GiB VRAM**, kéo dài khoảng **25 phút** khi chạy độc lập trên GPU đã được thử nghiệm. Phòng có **2 GPU**, mỗi GPU **16 GiB VRAM**.

Với giả định một job chiếm gần hết bộ nhớ an toàn của một GPU, mỗi GPU phục vụ tối đa một nhóm tại một thời điểm. Do đó:

\[
\text{Số đợt tối thiểu}=
\left\lceil\frac{6\text{ nhóm}}{2\text{ job đồng thời}}\right\rceil
=3\text{ đợt}.
\]

Nếu thực sự mỗi đợt mất 25 phút và không có thời gian chuyển đổi, tổng thời gian tối thiểu khoảng **75 phút**. Trong thực tế cần dự phòng tải dữ liệu, khởi động, lưu checkpoint, phiên chạy thất bại và chênh lệch thời gian các nhóm. **Đây là tính toán minh họa dựa trên giả định, không phải benchmark của một GPU cụ thể.**

Nếu phòng chỉ có một tiết 50 phút, cách thiết kế hoạt động cần thay đổi: giảm workload, chuẩn bị checkpoint, tăng số GPU, chạy theo lịch trước giờ học hoặc tổ chức nhóm luân phiên. Thêm CPU hoặc RAM không tự động rút ba đợt xuống một đợt nếu nút thắt là VRAM của các GPU riêng lẻ.

### 4.3. Thiết bị phụ trợ và vận hành

- **Lưu trữ:** Ước lượng dung lượng cho dataset gốc, dữ liệu đã giải mã/cache, môi trường, nhiều checkpoint, log và kết quả. Dùng SSD/NVMe khi đọc nhiều mẫu nhỏ là nút thắt đã được đo; giữ dữ liệu có tổ chức và đặt chính sách xóa cache.
- **RAM:** Đủ chứa môi trường, hệ điều hành và các tiến trình DataLoader; nhiều worker không có nghĩa lượng RAM sử dụng luôn giữ nguyên.
- **Mạng:** Với máy chủ dùng chung, cân nhắc băng thông nội bộ, cách truyền dataset và lượng dữ liệu giữa người dùng. Dữ liệu lặp lại nhiều lần có thể cần cache cục bộ trên máy chủ.
- **Điện và nhiệt:** Tính tổng công suất thực tế của toàn bộ hệ thống gồm CPU, GPU, SSD, màn hình và các thiết bị mạng; bảo đảm nguồn, thông gió và bảo vệ mất điện theo điều kiện phòng.
- **Tài khoản và dữ liệu:** Mỗi học viên/nhóm cần đường dẫn làm việc, quyền truy cập dataset, quy ước đặt tên thí nghiệm, quota lưu trữ và cách nộp kết quả. Không đưa dữ liệu nhạy cảm lên dịch vụ từ xa khi chưa được phép.
- **Khôi phục:** Có kế hoạch sao lưu mã, cấu hình và checkpoint; một job bị dừng giữa chừng không nên khiến toàn bộ buổi học phải bắt đầu lại.

## 5. Tương thích phần cứng, hệ điều hành và framework

GPU chỉ giúp tăng tốc nếu **runtime, driver, framework và phép toán hỗ trợ nhau**. "Máy có card đồ họa" không đồng nghĩa với "PyTorch hoặc TensorFlow dùng được GPU".

### 5.1. Ba nhóm backend thường gặp

| Nền tảng | Cách tăng tốc phổ biến | Cần kiểm tra |
|---|---|---|
| GPU NVIDIA được framework hỗ trợ | CUDA runtime/backend tương ứng. | Driver, bản build framework, phiên bản runtime và khả năng hỗ trợ các phép toán. |
| GPU AMD được hỗ trợ | ROCm hoặc backend thích hợp cho phần cứng/hệ điều hành. | Danh sách GPU và hệ điều hành được hỗ trợ, bản build cụ thể của framework. |
| Máy Apple Silicon tương thích | Metal Performance Shaders (MPS) hoặc backend tương ứng. | Phiên bản hệ điều hành/framework và mức hỗ trợ từng phép toán. |
| Chỉ có CPU | Backend CPU của framework. | Kiến trúc CPU, tập lệnh hỗ trợ, thư viện số học và lượng RAM. |

**Lưu ý về tên thiết bị:** Trong một số bản build PyTorch hỗ trợ ROCm, lập trình viên vẫn dùng API thiết bị dạng `cuda`. Vì vậy, kết quả `torch.cuda.is_available()` cần được diễn giải theo **backend thực sự của bản cài** thay vì chỉ dựa vào tên API.

Một máy có thể dùng GPU cho game hoặc hiển thị nhưng **không được backend deep learning đang cài hỗ trợ**. Trước buổi học, bộ phận quản trị nên xác nhận tương thích dựa vào tài liệu phiên bản của framework/driver được triển khai, rồi thực hiện kiểm thử chạy thật.

### 5.2. Quy trình chuẩn bị môi trường máy thực hành

1. **Chốt mục tiêu bài học:** Tên mô hình, shape đầu vào, loss, optimizer, số epoch, metric và khối lượng dữ liệu. Chọn **một workload chuẩn** để kiểm tra mọi máy.
2. **Kiểm tra nền tảng:** Hệ điều hành, tên GPU, VRAM khả dụng, driver, RAM, dung lượng trống và giải pháp lưu trữ.
3. **Chọn phiên bản framework:** Khóa các gói Python/driver phù hợp; với GPU, lấy đúng bản phân phối có hỗ trợ backend cần dùng. Không giả định package cài cho CPU sẽ tự chuyển thành bản GPU.
4. **Tạo môi trường độc lập:** Môi trường ảo hoặc container theo cấu hình lớp, kèm tệp khóa phiên bản gói và script khởi tạo có thể chạy lại.
5. **Kiểm tra thiết bị:** Chạy lệnh nhận GPU, tạo tensor trên thiết bị, forward, backward và một bước optimizer. Chỉ nhận diện GPU thành công chưa đủ.
6. **Chạy workload chuẩn:** Ghi peak VRAM, thời gian chạy sau warm-up, chất lượng đầu ra và lỗi phát sinh.
7. **Cố định cấu hình buổi học:** Ghi phiên bản framework, driver, backend, thiết bị, seed, cấu hình mô hình và dataset; không cập nhật tự động giữa buổi học nếu chưa thử lại.

Nếu lớp sử dụng TensorFlow, có thể kiểm tra bước đầu:

~~~python
import tensorflow as tf

print("TensorFlow:", tf.__version__)
print("GPUs recognized:", tf.config.list_physical_devices("GPU"))
~~~

Danh sách GPU hiện ra chỉ chứng minh framework đã **nhận dạng được thiết bị** trong môi trường hiện tại. Vẫn phải chạy workload và kiểm tra đúng phép toán đi qua GPU; khả năng hỗ trợ GPU của TensorFlow thay đổi theo hệ điều hành, backend và phiên bản.

## 6. Thử chọn thiết bị và chạy bài huấn luyện nhỏ với PyTorch

Ví dụ dưới đây tạo một bộ dữ liệu ảnh xám **tổng hợp** để kiểm tra pipeline thực hành. Nhãn được đặt theo dấu của trung bình cường độ ảnh; đây là bài toán giả lập để xác minh đường đi tensor, không phải tập benchmark chứng minh mô hình có chất lượng trong thực tế.

Code có thể chạy trên CPU, GPU được PyTorch nhận qua API `cuda`, hoặc backend `mps` khi khả dụng. Cần cài PyTorch với bản build phù hợp thiết bị. Không cần dataset bên ngoài.

~~~python
import time
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def choose_device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if (
        hasattr(torch.backends, "mps")
        and torch.backends.mps.is_available()
    ):
        return torch.device("mps")
    return torch.device("cpu")


def synchronize_if_needed(device):
    # Các phép tính trên GPU có thể bất đồng bộ với CPU.
    if device.type == "cuda":
        torch.cuda.synchronize()
    elif device.type == "mps" and hasattr(torch, "mps"):
        torch.mps.synchronize()


torch.manual_seed(42)
device = choose_device()

print("PyTorch:", torch.__version__)
print("Selected device:", device)
if device.type == "cuda":
    print("GPU:", torch.cuda.get_device_name(0))

# Dữ liệu giả lập: 1.024 ảnh, 1 kênh, kích thước 28 x 28.
images = torch.randn(1024, 1, 28, 28)
labels = (images.mean(dim=(1, 2, 3)) > 0).long()

loader = DataLoader(
    TensorDataset(images, labels),
    batch_size=64,
    shuffle=True,
    num_workers=0,   # Dễ chạy trên cả máy Windows của lớp học.
    pin_memory=(device.type == "cuda"),
)

model = nn.Sequential(
    nn.Conv2d(1, 8, kernel_size=3, padding=1),
    nn.ReLU(),
    nn.AdaptiveAvgPool2d((1, 1)),
    nn.Flatten(),
    nn.Linear(8, 2),
).to(device)

loss_fn = nn.CrossEntropyLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

if device.type == "cuda":
    torch.cuda.reset_peak_memory_stats()

num_epochs = 3
total_seen = 0
model.train()
synchronize_if_needed(device)
start = time.perf_counter()

for epoch in range(num_epochs):
    total_loss = torch.zeros((), device=device)
    for cpu_images, cpu_labels in loader:
        x = cpu_images.to(device, non_blocking=(device.type == "cuda"))
        y = cpu_labels.to(device, non_blocking=(device.type == "cuda"))

        optimizer.zero_grad(set_to_none=True)
        logits = model(x)
        loss = loss_fn(logits, y)
        loss.backward()
        optimizer.step()

        total_loss += loss.detach() * len(y)
        total_seen += len(y)

    mean_loss = (total_loss / len(images)).item()
    print(f"Epoch {epoch + 1}: mean_train_loss={mean_loss:.4f}")

synchronize_if_needed(device)
elapsed = time.perf_counter() - start
print(f"Elapsed: {elapsed:.2f} s")
print(f"Throughput: {total_seen / elapsed:.1f} samples/s")

if device.type == "cuda":
    peak_mb = torch.cuda.max_memory_allocated() / (1024 ** 2)
    print(f"PyTorch peak allocated GPU memory: {peak_mb:.1f} MiB")
~~~

**Cách đọc kết quả:**

- Nếu thiết bị in ra là `cpu`, có thể máy không có GPU được hỗ trợ hoặc môi trường chưa nhận GPU. Đây **không tự động là lỗi** của bài học.
- Nếu thiết bị in ra là `cuda` hoặc `mps`, mô hình và các tensor đầu vào đã được đưa sang backend đó, và vòng forward/backward được thử.
- Chỉ số `samples/s` trong ví dụ là throughput của **đoạn train gồm cả nạp batch qua DataLoader và cập nhật optimizer** trong lần chạy đó. Không so sánh nó với công bố throughput chỉ đo forward hoặc chỉ đo GPU kernel.
- `torch.cuda.max_memory_allocated()` phản ánh đỉnh bộ nhớ tensor do **PyTorch allocator** theo dõi, **không phải tổng VRAM hệ thống sử dụng** (còn bộ nhớ CUDA context, ứng dụng khác và các phần không do allocator thống kê).
- Thời gian 3 epoch của mạng cực nhỏ dễ chịu ảnh hưởng thời gian khởi tạo và chuẩn bị. Muốn benchmark đúng, cần warm-up, nhiều lần đo và sử dụng mô hình đại diện hơn.

**Vì sao không đặt sẵn một con số tốc độ kỳ vọng?** Tốc độ phụ thuộc CPU, GPU, driver, framework, hệ điều hành, nhiệt độ, giới hạn năng lượng, cache, pipeline và số tiến trình cùng dùng tài nguyên. Các con số nên được ghi từ máy đang dùng, kèm cấu hình đo.

## 7. Đo hiệu năng để ra quyết định

### 7.1. Các thước đo đáng ghi lại

| Thước đo | Đơn vị | Ý nghĩa |
|---|---|---|
| **Thời gian mỗi epoch** | giây/epoch | Bao gồm một lượt qua dữ liệu; phải ghi rõ tính tiền xử lý và checkpoint hay không. |
| **Throughput huấn luyện** | mẫu/giây hoặc token/giây | Lượng dữ liệu xử lý trên một đơn vị thời gian trong điều kiện xác định. |
| **Latency suy luận** | mili giây/yêu cầu | Thời gian cho một đầu vào hoặc batch cụ thể; khác với throughput. |
| **Peak VRAM** | MiB/GiB | Đỉnh sử dụng bộ nhớ thiết bị; ghi rõ chỉ số allocator hay toàn hệ thống. |
| **CPU/RAM utilization** | %, GiB | Cho biết pipeline dữ liệu hoặc RAM có thể là nút thắt. |
| **GPU utilization** | % theo công cụ đo | Dấu hiệu hoạt động; không phải phép đo trực tiếp hiệu quả của thuật toán. |
| **Điện năng/nhiệt độ** | W, °C, nếu được thu thập | Hữu ích cho vận hành liên tục và tránh giảm xung vì nhiệt. |
| **Chất lượng mô hình** | loss, accuracy, F1, WER, MAE... | Xác nhận điều kiện tính toán và thay đổi tối ưu không khiến mục tiêu học tập bị sai lệch. |
| **Số job hoàn thành** | job/buổi hoặc job/giờ | Rất quan trọng khi lập lịch cho nhiều nhóm cùng sử dụng GPU. |

### 7.2. So sánh CPU và GPU thế nào để công bằng?

1. Chọn **cùng kiến trúc, dữ liệu, preprocessing, input shape, optimizer và ngân sách huấn luyện**. Ghi rõ khi phải đổi batch size vì giới hạn VRAM.
2. **Warm-up** vài bước trước khi bắt đầu đo nhằm giảm ảnh hưởng khởi tạo kernel, cache và thư viện.
3. Với GPU, **đồng bộ thiết bị trước và sau vùng đo** để không đo thiếu thời gian do thực thi bất đồng bộ.
4. Đo **nhiều lần**, báo trung vị hoặc trung bình cùng độ biến động và cấu hình máy. Tránh đo khi các job khác đang chiếm CPU/GPU.
5. Phân biệt **thời gian một bước**, **thời gian toàn epoch** và **thời gian đạt metric mục tiêu**. Một hệ thống có throughput cao hơn không nhất thiết đạt độ chính xác mục tiêu sớm hơn nếu cấu hình tối ưu khác.
6. Kiểm tra **giới hạn bộ nhớ** và **chi phí vận hành**, vì tốc độ cao nhưng thường xuyên OOM hoặc không phục vụ được nhiều nhóm vẫn không tối ưu cho phòng học.

Ví dụ bảng báo cáo thí nghiệm cần điền sau khi đo:

| Thiết bị | Batch | Input | Epoch time | Throughput | Peak memory | Ghi chú |
|---|---:|---|---|---|---|---|
| CPU máy A | 32 | Ảnh 128×128 | *đo thực tế* | *đo thực tế* | RAM *đo thực tế* | Cùng một mô hình CNN. |
| GPU máy B | 32 | Ảnh 128×128 | *đo thực tế* | *đo thực tế* | VRAM *đo thực tế* | Warm-up và đồng bộ. |
| GPU máy B | 64 | Ảnh 128×128 | *đo thực tế* | *đo thực tế* | VRAM *đo thực tế* | Thí nghiệm ảnh hưởng batch size, không so trực tiếp như cấu hình hoàn toàn giống nhau. |

Đừng điền các con số "dự kiến" như kết quả đo. Khi công bố speedup, ghi rõ công thức và phạm vi:

\[
\text{Speedup}_{\mathrm{GPU/CPU}}
=\frac{T_{\mathrm{CPU}}}{T_{\mathrm{GPU}}}
\]

với \(T\) là **thời gian chạy cùng một công việc**. Nếu khác số epoch, tập dữ liệu, batch semantics hoặc phạm vi đo, tỷ số này có thể gây hiểu nhầm.

## 8. Kỹ thuật sử dụng tài nguyên hiệu quả

### 8.1. Ưu tiên tối ưu pipeline trước khi tăng cấu hình

Nếu GPU utilization thấp nhưng CPU liên tục bận và dữ liệu đọc chậm, tăng số GPU thường chưa giải quyết được nút thắt. Có thể xem xét:

- Tiền xử lý các bước cố định một lần, cache hợp lý và đo tốc độ đọc.
- Điều chỉnh `DataLoader(num_workers=...)` theo CPU/RAM; trên Windows, ví dụ script đa tiến trình thường cần bảo vệ mã khởi chạy bằng `if __name__ == "__main__":`. Với notebook/lớp học, có thể bắt đầu bằng `num_workers=0` để dễ kiểm tra, rồi mới tăng dần có đo lường.
- Dùng `pin_memory=True` khi hỗ trợ và huấn luyện CUDA để có thể hỗ trợ truyền dữ liệu host→device hiệu quả hơn trong trường hợp phù hợp; lợi ích thực tế phải đo.
- Tránh chuyển từng mẫu một sang GPU trong vòng lặp Python khi có thể chuyển theo batch; hạn chế gọi `.item()` liên tục trong những vòng tính toán nhỏ vì có thể gây đồng bộ CPU–GPU.
- Giảm thao tác Python trên từng token/mẫu nếu có thể xử lý theo tensor hoặc batch.

### 8.2. Giảm nhu cầu bộ nhớ thiết bị

| Biện pháp | Lợi ích thường gặp | Đánh đổi hoặc lưu ý |
|---|---|---|
| Giảm **micro-batch size** | Giảm phần activation/batch trên GPU. | Có thể làm giảm hiệu quả phần cứng và thay đổi động học tối ưu. |
| **Gradient accumulation** | Tăng batch hiệu dụng mà mỗi bước forward dùng ít VRAM. | Nhiều micro-batch và overhead; cần chia/chuẩn hóa loss đúng. |
| **Mixed precision** (float16/bfloat16 khi phần cứng hỗ trợ) | Có thể tăng throughput và giảm bộ nhớ một số tensor. | Khả năng hỗ trợ và độ ổn định số phụ thuộc backend, phép toán; float16 có thể cần loss scaling. |
| **Activation checkpointing** | Lưu ít activation hơn. | Backward phải tính lại, tốn thời gian. |
| **Giảm độ phân giải/độ dài chuỗi** | Giảm kích thước tensor đầu vào và một số activation. | Có thể mất thông tin quan trọng của dữ liệu. |
| **Đóng băng một phần backbone / chỉ fine-tune adapter** | Giảm số gradient và trạng thái optimizer phải huấn luyện. | Thay đổi mục tiêu và mức linh hoạt của thí nghiệm. |
| **Chia mô hình/offload** | Có thể chạy mô hình vượt giới hạn một GPU bằng cấu hình phù hợp. | Tăng phức tạp, truyền dữ liệu, yêu cầu framework/hạ tầng hỗ trợ. |

**Không dùng `torch.cuda.empty_cache()` như cách sửa mặc định cho out-of-memory.** Lệnh này có thể giải phóng các khối đang được allocator giữ lại nhưng không còn thuộc tensor sống; nó **không làm giải phóng bộ nhớ mà mô hình, gradient hoặc activation vẫn cần**.

### 8.3. Dùng nhiều GPU: khi nào thực sự cần?

- **Data parallelism:** Mỗi GPU xử lý một phần mini-batch với bản sao mô hình, sau đó đồng bộ gradient. Thích hợp khi từng GPU **đủ chứa mô hình và trạng thái cần thiết**.
- **Model/tensor/pipeline parallelism:** Chia mô hình hoặc phép tính qua nhiều GPU. Hữu ích cho mô hình quá lớn, nhưng yêu cầu giao tiếp và cấu hình phức tạp.
- **Multi-node:** Nhiều máy cùng tham gia, đòi hỏi kết nối mạng, định tuyến và vận hành có thể ảnh hưởng mạnh đến tốc độ.

**Hai GPU 16 GiB không có nghĩa tự động huấn luyện được mô hình cần 32 GiB trên một thiết bị.** Với data parallel thông thường, mỗi GPU vẫn giữ một bản sao mô hình; các kỹ thuật chia mô hình/trạng thái phải được thiết kế riêng. Với phòng thực hành nhập môn, nhiều GPU dùng để **chạy các job độc lập theo lịch** thường đơn giản hơn đào tạo distributed training ngay từ đầu.

## 9. Chẩn đoán sự cố thường gặp

| Hiện tượng | Kiểm tra nguyên nhân | Hướng xử lý |
|---|---|---|
| Có GPU nhưng PyTorch chọn CPU | Driver, bản build framework, backend hỗ trợ GPU/hệ điều hành, biến môi trường hoặc quyền truy cập thiết bị. | Đối chiếu cấu hình với tài liệu tương thích của phiên bản đang cài, chạy thử phép toán nhỏ. |
| Lỗi tensor/model trên hai device khác nhau | Model đã `.to(device)` nhưng một số input, nhãn hoặc tensor tự tạo vẫn nằm CPU. | Chuyển input, target và các tensor liên quan sang thiết bị đúng; kiểm tra phép toán có hỗ trợ. |
| `CUDA out of memory` / thiếu bộ nhớ thiết bị | Batch, shape, activation, optimizer states, job khác đang dùng VRAM, giữ tensor còn tham chiếu. | Kiểm tra tiến trình và đỉnh bộ nhớ, giảm micro-batch/độ dài đầu vào, mixed precision/checkpointing theo phép đo. |
| GPU báo hoạt động thấp | CPU decode ảnh, tokenization, I/O, batch quá nhỏ, đồng bộ CPU–GPU quá nhiều. | Đo từng giai đoạn, kiểm tra DataLoader, batch, cache và cách chuyển dữ liệu. |
| Càng chạy lâu bộ nhớ càng tăng | Lưu tensor còn computation graph qua từng bước, chẳng hạn giữ `loss` trong list mà không `.detach()`. | Chỉ lưu scalar hoặc tensor đã detach cần thiết; không giữ graph ngoài mục đích. |
| Huấn luyện GPU chậm hơn CPU | Workload nhỏ, overhead chuyển dữ liệu, chưa warm-up hoặc đo thiếu đồng bộ. | Benchmark cùng workload và loại trừ ảnh hưởng khởi tạo; chấp nhận CPU nếu phù hợp hơn. |
| Lỗi `NaN` / `Inf` khi mixed precision | Tràn số float16, loss không ổn định, learning rate quá cao hoặc dữ liệu bất thường. | Kiểm tra dữ liệu, gradient và phép tính; cân nhắc bfloat16 khi hỗ trợ, loss scaling hoặc giữ phép toán nhạy cảm ở float32. |
| Kết quả hai máy khác nhau | Seed, phiên bản, thuật toán không xác định, độ chính xác số học, thứ tự dữ liệu. | Ghi môi trường, seed, preprocessing và mức deterministic phù hợp; so metric có độ biến động thay vì yêu cầu bit-exact giữa mọi thiết bị. |
| Nhiều nhóm cùng OOM khi dùng chung server | GPU bị phân bổ cạnh tranh, job không có quota hoặc không có hàng đợi. | Lập lịch, giám sát GPU/VRAM, giới hạn số job đồng thời và định nghĩa quyền sở hữu tiến trình. |

### 9.1. Quan sát thiết bị mà không nhầm chỉ số

Trên những hệ thống NVIDIA có công cụ quản trị tương ứng, `nvidia-smi` thường giúp xem tên thiết bị, mức dùng VRAM, utilization và tiến trình. Một số nền tảng khác có công cụ riêng; không thể mặc định `nvidia-smi` là lệnh chung cho mọi GPU. Trong PyTorch, `torch.cuda.memory_allocated()` và `torch.cuda.max_memory_allocated()` phản ánh bộ nhớ của các tensor mà allocator của tiến trình quản lý.

Nếu đo hiệu năng chỉ một lần và thấy GPU utilization 0%, điều đó chưa đủ kết luận GPU không hoạt động: biểu đồ lấy mẫu có thể bỏ lỡ kernel ngắn. Nên quan sát nhiều mốc thời gian kết hợp với profiling hoặc benchmark đồng bộ, đặc biệt với bài thực hành nhỏ.

## 10. Thiết kế thí nghiệm chọn cấu hình cho một phòng học

Mục tiêu thực nghiệm là trả lời một câu hỏi cụ thể: **cấu hình nào giúp bao nhiêu nhóm hoàn thành một bài đúng hạn với tài nguyên và độ ổn định chấp nhận được?**

Ví dụ, cần chọn giữa ba phương án:

- **A:** Học viên huấn luyện trực tiếp trên CPU.
- **B:** Mỗi nhóm được phân một GPU trong một lượt thực hành.
- **C:** Học viên viết code trên CPU, dùng hàng đợi chung để chạy GPU theo lịch.

Giả sử bài bắt buộc là phân loại ảnh bằng cùng một CNN. Giữ nguyên cách chia dữ liệu, kích thước ảnh, loss, optimizer, cách ghi checkpoint và tiêu chí dừng. Trên các phương án, đo các đại lượng sau:

| Tiêu chí | Đo như thế nào? | Ý nghĩa khi chọn phương án |
|---|---|---|
| **Chạy được mô hình** | 100% job qua 1 epoch và lưu checkpoint, không OOM. | Điều kiện cần trước khi bàn về tốc độ. |
| **Thời gian hoàn thành của một nhóm** | Từ lúc gửi job đến checkpoint/metric cuối, gồm cả chờ hàng đợi. | Phản ánh trải nghiệm học viên, khác thời gian GPU thuần. |
| **Số nhóm hoàn thành trong một buổi** | Đếm job hợp lệ trong khung giờ thực tế. | Quyết định đáp ứng quy mô lớp. |
| **Peak RAM/VRAM và phần trăm máy bận** | Lấy từ công cụ giám sát, ghi thời điểm và cách đo. | Kiểm tra cấu hình có đủ dự phòng. |
| **Chất lượng học tập** | Metric validation và khả năng chạy lại từ checkpoint. | Đảm bảo tối ưu thiết bị không phá mục tiêu môn học. |
| **Chi phí sử dụng** | Chi phí thiết bị/thuê, điện, bảo trì, lưu trữ, vận hành, công sức hỗ trợ. | So sánh chi phí trên một job hoặc một buổi học hoàn thành. |

**Cách báo cáo:** ghi rõ điều kiện thí nghiệm, số nhóm và số lượt thử; không trộn thời gian xử lý GPU với thời gian chờ hàng đợi. Nếu phương án C có GPU rất nhanh nhưng học viên phải chờ lâu, cần điều chỉnh lịch hoặc số GPU trước khi kết luận nó tốt hơn phương án B.

### 10.1. Tái lập thí nghiệm

Đối với mỗi run, nên lưu tối thiểu: mã phiên bản thí nghiệm, commit/hash mã nếu có, phiên bản framework và driver, loại device, tên thiết bị, chế độ precision, seed, dữ liệu/split, shape, batch size, số epoch, optimizer/learning rate, thời gian train, peak memory, metric và checkpoint. Có thể dùng tệp cấu hình có kiểm soát hoặc công cụ theo dõi thí nghiệm; lưu cả kết quả thất bại OOM để người sau không thử lặp lại cấu hình không khả thi.

Vì các phép tính song song có thể khác nhau giữa CPU và GPU, **seed giống nhau chưa chắc cho kết quả giống từng bit**. Để so sánh phương án, quan trọng hơn là thống nhất giao thức và đo độ biến động với nhiều seed khi khả thi.

## 11. Tình huống thực hành theo loại dữ liệu

| Tình huống học sâu | Quyết định thiết bị cần xem xét | Kiểm tra thực tế trước khi mở lớp |
|---|---|---|
| **Ảnh:** CNN phân loại các ảnh 224×224 | VRAM cho feature maps, batch và augmentation; CPU xử lý ảnh. | Batch tối đa chạy ổn định, images/s, chất lượng validation. |
| **Âm thanh:** Transformer trên spectrogram hoặc chuỗi dài | Độ dài tín hiệu, số frame, batch; CPU decode và resampling. | Thời gian giải mã, peak VRAM trên mẫu dài nhất, WER hoặc metric tác vụ. |
| **Văn bản:** Fine-tuning mô hình ngôn ngữ | Độ dài chuỗi, optimizer states, precision, phương pháp fine-tune. | Token/s, peak VRAM, số token thực sau padding/masking, khả năng khôi phục checkpoint. |
| **Chuỗi thời gian:** Dự báo theo cửa sổ | Số cửa sổ/chân trời, batch, thứ tự theo thời gian và tốc độ DataLoader. | Không lộ tương lai, thời gian mỗi epoch, MAE/RMSE theo horizon. |
| **Đồ thị:** GNN trên đồ thị nhiều nút/cạnh | Dung lượng đặc trưng/cạnh, sampling hàng xóm, kích thước tiểu đồ thị. | Peak memory khi sampling, số nút/giây, split đúng theo nhiệm vụ. |

Không thể suy ra nhu cầu GPU chỉ từ nhãn "ảnh", "văn bản" hay "đồ thị". Một mô hình phân loại văn bản nhỏ có thể chạy tốt trên CPU, còn một ảnh độ phân giải rất cao với mạng sâu có thể khiến GPU nhiều VRAM vẫn thiếu bộ nhớ. **Workload cụ thể mới là đầu vào quyết định cấu hình.**

## 12. Bài tập tự kiểm tra

### Bài 1 — Phân biệt RAM, VRAM và khả năng chạy mô hình

Một máy có 64 GiB RAM và GPU rời 8 GiB VRAM. Khi huấn luyện một mạng với batch 64, chương trình báo GPU out-of-memory. Người học đề xuất tăng RAM lên 128 GiB nhưng không thay đổi cấu hình huấn luyện.

1. Tăng RAM có chắc sửa được lỗi không? Vì sao?
2. Hãy đề xuất ba phép thử có thể làm ngay trên mô hình để giảm hoặc xác định nhu cầu VRAM.
3. Vì sao sử dụng hai GPU 8 GiB bằng data parallel thông thường vẫn có thể bị OOM?

### Bài 2 — Tính sơ bộ trạng thái huấn luyện

Một mạng có 25 triệu tham số, dùng float32 cho trọng số và gradient, optimizer AdamW giữ hai moment float32 cho mỗi tham số.

1. Tính dung lượng thô của trọng số, gradient và moment, theo MB thập phân.
2. Có thể kết luận chỉ cần GPU 400 MB VRAM để chạy không? Vì sao?
3. Kể tên ít nhất ba yếu tố khác làm tăng peak VRAM.

### Bài 3 — Lập lịch cho 12 nhóm

Có 12 nhóm, mỗi job đã đo cần 18 phút khi chạy một mình và tiêu thụ gần 10 GiB VRAM. Máy chủ có ba GPU, mỗi GPU 16 GiB VRAM. Giả sử chỉ chạy tối đa một job trên mỗi GPU và bỏ qua overhead.

1. Tính số đợt tối thiểu và thời gian tổng tối thiểu.
2. Nếu thời gian thực hành chỉ có 60 phút, hãy đề xuất một thay đổi về workload, lịch hoặc tài nguyên.
3. Tại sao phải đo thời gian từ lúc gửi job đến lúc kết thúc, thay vì chỉ thời gian GPU xử lý?

### Bài 4 — Đo CPU và GPU

Một nhóm đo một lần chạy CNN trên CPU, một lần trên GPU. CPU có thời gian 90 giây/epoch, GPU ghi 8 giây/epoch, nhưng nhóm không warm-up và không đồng bộ GPU trước khi kết thúc đo. Đồng thời, batch GPU là 128 còn batch CPU là 16.

1. Có thể báo speedup chính xác là \(90/8\) không?
2. Hãy nêu ít nhất bốn điều kiện cần điều chỉnh hoặc ghi chú trước khi công bố kết quả.

### Bài 5 — Lựa chọn cho phòng thực hành

Một lớp có 24 học viên, chia 8 nhóm. Khóa học gồm 70% bài tensor/MLP nhỏ, 20% CNN vừa và 10% fine-tuning Transformer dài. Mỗi buổi kéo dài 90 phút, ngân sách đầu tư cố định.

Hãy chọn **một cấu trúc phòng** (mỗi máy có GPU, máy chủ GPU dùng chung hoặc CPU + GPU từ xa), giải thích lý do theo tỷ lệ workload và đề xuất ba thước đo cần thử trước khi quyết định. Không có một đáp án phần cứng tuyệt đối; cần đánh giá lập luận và kế hoạch đo.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Không chắc, vì RAM và VRAM card rời thường tách biệt; lỗi xảy ra khi tensor/trạng thái không đủ bộ nhớ thiết bị. Có thể giảm micro-batch, giảm độ phân giải/độ dài chuỗi, thử mixed precision hoặc activation checkpointing theo hỗ trợ. Cần đo peak memory và xem job khác có chiếm VRAM không. Data parallel thường giữ bản sao đầy đủ của mô hình/trạng thái trên mỗi GPU nên không gộp VRAM để chạy một bản mô hình lớn.

**Bài 2.** Trọng số \(25\cdot10^6\times4=100\) MB, gradient 100 MB, hai moment 200 MB; tổng phần cơ bản **400 MB**. Đây chỉ là bộ nhớ trạng thái thô, chưa gồm activation, dữ liệu, workspace, bản sao và overhead. Những yếu tố tăng VRAM gồm batch size, độ phân giải ảnh, độ dài chuỗi, kiến trúc/activation và thao tác optimizer.

**Bài 3.** Số đợt \(\lceil12/3\rceil=4\); thời gian tối thiểu \(4\times18=72\) phút. Với 60 phút, cần giảm workload/thời lượng mỗi job, tăng GPU có thể chạy song song, chuẩn bị checkpoint hoặc chuyển một số job sang buổi/khung giờ khác. Thời gian chờ hàng đợi ảnh hưởng trực tiếp đến khả năng hoàn thành của học viên và phải tính trong trải nghiệm thực tế.

**Bài 4.** Không nên công bố tỷ số \(90/8\) như speedup tin cậy khi điều kiện không tương đương. Cần đồng bộ GPU, warm-up, đo nhiều lần, thống nhất hoặc nêu rõ batch size và phạm vi thời gian, giữ cùng dữ liệu/kiến trúc/optimizer, kiểm tra số mẫu/epoch và xem tài nguyên có bị dùng chung không.

**Bài 5.** Có thể hợp lý khi dùng máy CPU cho đa số buổi và một máy chủ GPU có lịch cho bài CNN/fine-tuning; hoặc dùng GPU từ xa nếu quota và dữ liệu cho phép. Cần đo số nhóm hoàn thành trong 90 phút, peak VRAM trên Transformer dài, tổng thời gian gồm chờ job, cũng như chi phí vận hành. Phương án chỉ hợp lệ sau khi chạy workload đại diện, không dựa vào tỷ lệ số tiết đơn thuần.

</details>

## 13. Checklist trước giờ thực hành

- [ ] Mô hình, dữ liệu, input shape, batch, optimizer và thời gian dự kiến đã được xác định cho từng bài.
- [ ] Mọi máy hoặc phiên từ xa đã chạy thử forward, backward, optimizer step trên device thực tế.
- [ ] Đã kiểm tra RAM, VRAM, SSD trống và khoảng trống an toàn cho checkpoint/cache.
- [ ] Có cách chọn đúng CPU/GPU và cách dự phòng bằng CPU hoặc workload nhỏ hơn khi GPU không sẵn sàng.
- [ ] Môi trường đã chốt phiên bản và có script cài đặt/khôi phục có thể lặp lại.
- [ ] Với GPU dùng chung: có lịch/quota, tên nhóm, chỗ lưu dữ liệu, giám sát và cách xử lý job thất bại.
- [ ] Người học biết cách báo cáo thời gian, throughput, peak memory và metric đúng điều kiện đo.
- [ ] Có một bản benchmark đại diện, chạy nhiều lần, để đánh giá cấu hình trước khi chốt phương án phòng thực hành.

Lựa chọn thiết bị là một bài toán **thiết kế thí nghiệm và tổ chức tài nguyên**: hiểu workload → ước lượng bộ nhớ và thời gian → kiểm tra backend → chạy thử trên thiết bị thật → đo và chọn cấu hình theo số nhóm hoàn thành, chất lượng học tập, độ ổn định và chi phí. Quy trình này giúp các bài thực hành deep learning trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị vừa có thể chạy được, vừa có dữ liệu để so sánh khoa học.
