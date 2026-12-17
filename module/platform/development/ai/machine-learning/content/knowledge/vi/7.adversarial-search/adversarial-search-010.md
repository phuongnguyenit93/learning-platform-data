# Đánh giá chiến lược bằng nhiều đối thủ, nhiều seed và ngân sách tương đương

## Mục tiêu học tập

Trong chương **Tìm kiếm đối kháng** của module **AI_MACHINE_LEARNING**, ta không chỉ xây dựng chiến lược bằng minimax, alpha-beta pruning, Monte Carlo Tree Search (MCTS) hay một chính sách dựa trên heuristic; ta còn phải kiểm tra **chiến lược đó thực sự hoạt động tốt đến đâu trước những đối thủ khác nhau**.

Sau bài học, bạn có thể:

1. Thiết kế một **giao thức benchmark** để so sánh chiến lược đối kháng trên cùng luật chơi, trạng thái đầu, cách đổi bên và điều kiện kết thúc.
2. Xây dựng **tập đối thủ đa dạng** nhằm kiểm tra khả năng thích nghi và giảm nguy cơ tối ưu cho một đối thủ duy nhất.
3. Phân biệt **seed tạo kịch bản**, **seed hành vi đối thủ**, **seed tìm kiếm của tác tử** và vai trò của việc lặp nhiều seed.
4. Định nghĩa và kiểm soát **ngân sách tính toán tương đương** theo thời gian, số nút được mở rộng hoặc số lượt mô phỏng, đồng thời ghi nhận giới hạn của từng thước đo.
5. Đọc kết quả thắng–hòa–thua, điểm trung bình, độ dao động và phân tích theo đối thủ; tránh kết luận quá mức từ một tỷ lệ thắng đơn lẻ.
6. Triển khai một bộ đánh giá nhỏ bằng Python có đổi bên, nhiều đối thủ, nhiều seed và giới hạn số lượt rollout; biết cách mở rộng cho một trò chơi thực tế.

Bài học cũng nối với mục tiêu chung của module: **chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; so sánh phương pháp, phân tích sai số và khả năng khái quát hóa**. Trong trò chơi đối kháng, khả năng khái quát hóa có thể hiểu là chiến lược vẫn đáng tin khi thay đổi đối thủ, tình huống xuất phát hoặc nguồn ngẫu nhiên — không chỉ khi gặp đúng đối thủ đã dùng để tinh chỉnh.

## 1. Đánh giá chiến lược là một thực nghiệm có kiểm soát

### 1.1. Vì sao thắng một ván chưa nói lên nhiều điều?

Giả sử có hai tác tử:

- **Chiến lược A:** tìm kiếm minimax với một hàm đánh giá vị trí mới.
- **Chiến lược B:** minimax hoặc MCTS theo một cấu hình baseline đã biết.

A thắng B trong một ván. Kết quả này có thể do A tốt hơn, nhưng cũng có thể do:

- A đi trước trong trò chơi có lợi thế người đi trước.
- Trạng thái khởi đầu thuận lợi cho kiểu chiến thuật của A.
- B ra quyết định ngẫu nhiên kém may mắn.
- A được cấp thời gian hoặc số lượt mô phỏng nhiều hơn.
- B được thiết kế cho một kiểu đối thủ khác.
- Luật tính hòa, timeout hoặc kết thúc ván chưa thống nhất.

**Một ván là một quan sát có điều kiện**, không phải bằng chứng đủ mạnh về chất lượng chiến lược nói chung.

### 1.2. Mô hình đánh giá

Ký hiệu:

- $\pi$: chiến lược đang được đánh giá.
- $\mu_i$: đối thủ thứ $i$ trong tập đối thủ.
- $z$: trạng thái khởi đầu hoặc kịch bản (opening/scenario).
- $s$: seed điều khiển những thành phần ngẫu nhiên.
- $r$: bên hoặc vị trí được giao cho $\pi$ (ví dụ người chơi thứ nhất hoặc thứ hai).
- $B$: ngân sách tính toán được cấp cho một quyết định.
- $R(\pi,\mu_i,z,s,r,B)$: kết quả ván đấu theo một quy tắc điểm đã công bố.

Với trò chơi hai người đối kháng có thể thắng, hòa hoặc thua, đặt:

\[
R=
\begin{cases}
1 & \text{nếu chiến lược đang xét thắng},\\
0.5 & \text{nếu hòa},\\
0 & \text{nếu thua}.
\end{cases}
\]

Điểm trung bình trên $N$ ván là:

\[
\widehat{S}=\frac{1}{N}\sum_{j=1}^{N}R_j
=\frac{W+0.5D}{W+D+L},
\]

trong đó $W,D,L$ lần lượt là số ván thắng, hòa và thua. Khi không có hòa, $\widehat{S}$ chính là tỷ lệ thắng. Với các trò chơi có điểm thưởng/phạt khác, cần công bố rõ hàm thưởng và cách chuẩn hóa thay vì áp công thức này một cách máy móc.

**Điểm số chỉ có nghĩa khi đi kèm giao thức tạo ra các ván đấu.** Hai nghiên cứu cùng báo cáo «thắng 70%» nhưng dùng đối thủ, luật chơi và ngân sách khác nhau không thể được xếp hạng trực tiếp.

## 2. Định nghĩa sân chơi và những yếu tố phải giữ cố định

Trước khi so A với B, cần mô tả rõ điều kiện benchmark.

| Thành phần | Ví dụ cần cố định hoặc ghi lại | Hệ quả nếu thiếu |
| --- | --- | --- |
| **Luật chơi** | Các nước hợp lệ, luân phiên lượt, thắng/hòa/thua, quy tắc lặp trạng thái | Hai tác tử có thể đang chơi hai bài toán khác nhau. |
| **Quan sát** | Thông tin đầy đủ hay không đầy đủ, có lịch sử nước đi không | Một tác tử có thể nhìn thấy thông tin mà tác tử kia không có. |
| **Trạng thái đầu** | Bàn cờ chuẩn, tập opening, số nước đã chơi | Kết quả bị chi phối bởi vài thế cờ thuận lợi. |
| **Bên chơi** | Đi trước/đi sau, màu quân, vị trí đầu | Không kiểm soát được lợi thế đi trước. |
| **Cách chấm điểm** | Thắng = 1, hòa = 0,5, thua = 0; xử lý timeout, nước bất hợp lệ | Bảng xếp hạng có thể thay đổi theo quy tắc chấm. |
| **Đối thủ** | ID, phiên bản, seed, cách lựa chọn nước đi, giới hạn riêng | Không tái dựng được trận đấu. |
| **Ngân sách** | Thời gian mỗi lượt, nodes, rollouts, bộ nhớ, giới hạn ván | Không phân biệt sức mạnh thuật toán và lượng tính toán được cấp. |
| **Môi trường** | Phiên bản mã, thư viện, phần cứng, số luồng, khởi tạo bộ nhớ đệm | Chênh lệch tốc độ hoặc hành vi do môi trường. |
| **Điều kiện kết thúc** | Hết lượt, hòa do lặp, timeout, từ bỏ, bước tối đa | Lựa chọn cách xử lý trường hợp bất thường làm lệch tỷ lệ thắng. |

Một số trò chơi không có tính đối xứng giữa các bên. Khi đó, việc hoán đổi bên vẫn quan trọng nhưng **không đủ** để loại bỏ mọi khác biệt về trạng thái khởi đầu; cần thêm nhiều trạng thái thử và cân bằng theo nhóm kịch bản.

### 2.1. Không đánh đồng «hòa» với «không chạy xong»

Một ván hòa hợp lệ theo luật được tính $0{,}5$ điểm theo quy ước trên. Nhưng chương trình bị lỗi, vượt thời gian hoặc trả nước không hợp lệ cần một chính sách riêng, chẳng hạn **xử thua do lỗi**, và phải ghi lại nguyên nhân. Không được âm thầm bỏ các trận lỗi khỏi mẫu nếu lỗi xảy ra thường xuyên ở một chiến lược: cách bỏ chọn lọc có thể khiến chiến lược không ổn định có vẻ mạnh hơn thực tế.

Nếu có giới hạn số lượt để kiểm soát benchmark, cần quyết định trước việc quá giới hạn được xử lý bằng **hòa theo luật benchmark**, điểm theo đánh giá trạng thái, hay lỗi/không xác định. Không thay đổi quy tắc sau khi thấy kết quả.

## 3. Đánh giá trước nhiều kiểu đối thủ

### 3.1. Vì sao cần một tập đối thủ?

Một chiến lược có thể thắng tốt một đối thủ nhưng dễ bị khai thác bởi đối thủ khác. Ví dụ:

- Chính sách tấn công nhanh có thể thắng một đối thủ ngẫu nhiên.
- Một đối thủ phòng thủ có thể làm chính sách đó mất lợi thế.
- Đối thủ có tìm kiếm sâu có thể nhận ra những bẫy mà đối thủ đơn giản bỏ qua.

Việc chỉ tối ưu để thắng một đối thủ cố định tạo nguy cơ **overfitting theo đối thủ**. Trong bài toán đối kháng, sự vượt trội có thể **không bắc cầu**: A thắng B, B thắng C nhưng C vẫn có thể thắng A (tương tự cấu trúc kéo–búa–bao). Vì vậy, một tỷ lệ thắng cao với đối thủ yếu không chứng minh chiến lược ổn định trước mọi đối thủ.

### 3.2. Thiết kế tập đối thủ theo vai trò

| Nhóm đối thủ | Ví dụ | Điều muốn kiểm tra |
| --- | --- | --- |
| **Random hợp lệ** | Chọn ngẫu nhiên trong các nước đi hợp lệ | Mức baseline rất đơn giản; phát hiện tác tử yếu hoặc lỗi luật chơi. |
| **Greedy/myopic** | Chọn lợi ích tức thời lớn nhất | Khả năng tránh bẫy ngắn hạn và khai thác lỗi tham lam. |
| **Rule-based/tactical** | Dùng quy tắc phòng thủ, ưu tiên cơ hội thắng ngay | Khả năng đối phó chiến thuật có cấu trúc. |
| **Search-based** | Minimax/alpha-beta với các mức độ sâu | Khả năng chống đối thủ dự đoán được hậu quả dài hạn. |
| **Sampling-based** | MCTS với số rollout được quy định | Hiệu năng trước đối thủ có quyết định phụ thuộc mô phỏng. |
| **Các phiên bản trước** | Baseline, mô hình/chính sách cũ đã lưu | Theo dõi tiến bộ qua phiên bản. |
| **Đối thủ mới hoặc bị giữ riêng** | Được chọn sau khi chốt chiến lược, không dùng để tinh chỉnh | Đánh giá khả năng tổng quát hóa trước kiểu hành vi chưa thấy. |

Không cần dùng đủ mọi nhóm nếu trò chơi không phù hợp. Tập đánh giá phải **phù hợp với quần thể đối thủ sẽ gặp** và thể hiện rõ mục tiêu: kiểm tra chiến lược trung bình, kiểm tra điểm yếu trước đối thủ mạnh hay chuẩn bị tham gia một giải đấu cụ thể.

**Lưu ý:** «Random» là một baseline cần thiết trong nhiều trò chơi, nhưng thắng random không đủ chứng minh chiến lược mạnh. Ngược lại, chỉ đánh với một đối thủ quá mạnh có thể tạo kết quả gần như toàn thua, khó phân biệt cải tiến nhỏ giữa các ứng viên.

### 3.3. Giữ cố định và tách đối thủ dùng để chọn mô hình

Nên phân biệt:

- **Development opponents:** được dùng nhiều lần trong quá trình phát triển để thử heuristic, độ sâu, trọng số đánh giá hoặc tham số MCTS.
- **Evaluation opponents:** một phần đối thủ/phiên bản/kiểu chơi được giữ riêng để đánh giá sau khi chốt cấu hình.

Nếu cứ thay đổi A cho đến khi thắng tốt toàn bộ đối thủ trong bài kiểm tra cuối rồi mới công bố cùng điểm đó, ta đã dùng tập kiểm tra như tập huấn luyện. Cách làm này tương tự việc dùng **test set để chọn siêu tham số trong học máy**.

Một chiến lược đáng tin cần được xem xét cả **kết quả trung bình** lẫn **đối thủ yếu điểm**. Nếu mục tiêu là chống đối thủ có khả năng khai thác sai sót, có thể quan tâm điểm thấp nhất hoặc các nhóm đối thủ khó thay vì chỉ điểm bình quân.

### 3.4. Không gộp tùy tiện các kết quả từ nhiều đối thủ

Với $K$ đối thủ và điểm trung bình $\widehat{S}_i$ trước đối thủ $i$, một điểm chung có thể định nghĩa:

\[
\widehat{S}_{\mathrm{pool}}
=\sum_{i=1}^{K}w_i\widehat{S}_i,
\qquad
w_i\ge 0,\quad\sum_i w_i=1.
\]

Nếu mỗi đối thủ có trọng số như nhau, $w_i=1/K$. Nếu cần phản ánh tần suất gặp đối thủ ngoài thực tế, có thể chọn trọng số tương ứng, nhưng **phải quyết định trước khi xem kết quả** và công bố trọng số. Không nên thay đổi tỷ trọng đối thủ sau khi nhìn bảng thắng–thua để làm điểm số đẹp hơn.

Một thước đo bổ sung là:

\[
\widehat{S}_{\min}=\min_i\widehat{S}_i.
\]

Giá trị này nêu điểm yếu trước đối thủ khó nhất **trong tập đã thử**, không đồng nghĩa bảo đảm chiến lược an toàn trước mọi đối thủ có thể tồn tại. Đặc biệt, chiến lược có điểm trung bình cao nhưng thua rõ rệt trước một kiểu đối thủ có thể không phù hợp với một hệ thống cần chống bị khai thác.

## 4. Nhiều seed: tái lập và đo độ dao động

### 4.1. Seed đang điều khiển điều gì?

Trong một trận có yếu tố ngẫu nhiên, các nguồn biến thiên có thể bao gồm:

1. **Seed khởi tạo thế trận:** cách chọn bản đồ, bộ bài, vị trí vật cản hoặc opening.
2. **Seed môi trường:** sự kiện ngẫu nhiên, xúc xắc hoặc phần thông tin ẩn được sinh ra.
3. **Seed hành vi đối thủ:** cách đối thủ random chọn nước hoặc phá hòa giữa nhiều nước bằng điểm.
4. **Seed chiến lược được thử:** chọn mô phỏng, rollout, tie-breaking hoặc khởi tạo cây tìm kiếm của MCTS.
5. **Seed của phép lấy mẫu các trận benchmark:** cách chọn tập tình huống để đánh giá.

Không phải trò nào cũng có đủ năm nguồn. Nếu luật và các tác tử hoàn toàn xác định, chạy đi chạy lại cùng một vị trí, cùng bên và cùng ngân sách sẽ cho cùng ván đấu; **đổi seed không tự tạo thêm đa dạng**. Lúc đó nên thay thế hoặc bổ sung bằng tập vị trí đầu, cách đổi bên hay đối thủ khác nhau.

### 4.2. Dùng chung bộ kịch bản khi so sánh hai chiến lược

Để so A và B, ta có thể lập một **danh sách kịch bản cố định**:

\[
\mathcal{D}
=\{(\mu_i,z_j,s_j,r):\ i=1,\ldots,K;\ j=1,\ldots,M;\ r\in\{0,1\}\}.
\]

Cùng danh sách này được dùng cho cả A và B, giúp các chênh lệch bớt bị nhiễu bởi việc một bên tình cờ gặp nhiều kịch bản khó hơn. Có thể dùng **common random numbers** (nguồn ngẫu nhiên chung) cho những sự kiện tương ứng, nhưng cần hiểu giới hạn: nếu chiến lược A và B chọn nước khác nhau, các nhánh trận khác nhau thì **cùng seed không bảo đảm các sự kiện ngẫu nhiên xuất hiện giống hệt nhau từ đầu đến cuối**.

Với một trò có yếu tố ngẫu nhiên phụ thuộc trạng thái, có thể dùng seed dẫn xuất theo tên sự kiện, lượt và trạng thái nếu luật chơi cho phép, nhằm làm rõ nguồn biến thiên. Phải tránh cho tác tử nhìn thấy trước các kết quả ngẫu nhiên tương lai.

### 4.3. Đổi bên để giảm lệch vị trí

Với mỗi bộ $(\mu_i,z_j,s_j)$, chạy:

- Trận 1: A đi bên 0, $\mu_i$ đi bên 1.
- Trận 2: $\mu_i$ đi bên 0, A đi bên 1.

Làm tương tự với B. Từ đó, cả A và B đều được đo ở hai vai trò. Nếu opening không bất biến khi đổi bên, cần định nghĩa **phép hoán đổi trạng thái hợp lệ** hoặc lựa chọn cặp opening tương ứng; chỉ đổi nhãn bên trên một trạng thái không hợp lệ có thể tạo sai lệch mới.

Đối với môi trường có lợi thế đi trước rõ rệt, nên **báo cáo điểm riêng theo bên** ngoài điểm gộp. Một chiến lược chỉ tốt khi đi trước có thể khác xa chiến lược ổn định ở cả hai bên.

### 4.4. Seed không phải bằng chứng thống kê tự thân

Đặt 20 seed rồi chạy 2 bên và 3 đối thủ tạo ra tối đa $20\times2\times3=120$ trận cho **mỗi chiến lược** nếu mọi tổ hợp đều được chạy. Nhưng 120 kết quả này không nhất thiết là **120 quan sát độc lập**: các trận dùng cùng opening, seed, đối thủ hoặc phiên bản tác tử có thể có tương quan.

Nếu chỉ thay seed của tác tử mà không thay tình huống, số seed lớn chưa chắc giúp khái quát đến những trạng thái mới. Nếu kết quả thay đổi mạnh theo seed, hãy báo cáo độ phân tán và phân tích nguyên nhân thay vì chỉ giữ seed tốt nhất.

## 5. Ngân sách tương đương: so sánh công bằng khả năng tìm kiếm

Trong tìm kiếm đối kháng, **sức mạnh của tác tử phụ thuộc lượng tính toán được cấp**. Một thuật toán chạy sâu hơn thường có lợi thế so với chính nó ở ngân sách thấp hơn, dù tăng ngân sách không bảo đảm từng nước đi luôn tốt hơn.

### 5.1. Những cách đo ngân sách

| Đơn vị ngân sách | Ý nghĩa | Phù hợp và giới hạn |
| --- | --- | --- |
| **Thời gian thực mỗi quyết định** | Mỗi tác tử có tối đa, ví dụ, 100 ms để chọn nước | Gần với triển khai thực; phụ thuộc CPU/GPU, tải máy, ngôn ngữ, warmup và mức song song. |
| **Số node được mở rộng** | Giới hạn số trạng thái đưa ra để sinh các trạng thái kế tiếp | Dễ đếm với minimax/alpha-beta; chi phí mỗi node có thể khác rất lớn. |
| **Số lần đánh giá lá** | Giới hạn số lần gọi hàm đánh giá trạng thái | Có ích khi đánh giá lá tốn kém; không phản ánh toàn bộ chi phí duyệt cây. |
| **Số simulation/rollout** | Giới hạn số lần chạy mô phỏng của MCTS | Thuận tiện cho các biến thể MCTS; rollout dài/ngắn và chính sách rollout có chi phí khác nhau. |
| **Số trạng thái được truy cập hoặc truy vấn** | Giới hạn truy cập mô hình, bảng băm hoặc engine mô phỏng | Có thể phù hợp bài toán cụ thể; cần định nghĩa chính xác một lượt truy cập. |
| **Bộ nhớ** | Giới hạn RAM, kích thước cây hoặc cache | Tác động tới thuật toán có cây tìm kiếm và transposition table lớn. |

**Không có phép quy đổi phổ quát** giữa «1000 node alpha-beta» và «1000 rollout MCTS». Một rollout có thể duyệt nhiều bước và một node có thể đòi tính heuristic rất tốn kém. Vì vậy khi so **thuật toán khác họ**, ngân sách **thời gian trên cùng phần cứng và cùng quy định số luồng** thường gần công bằng hơn về năng lực triển khai, đồng thời cần **ghi thêm** node/rollout, thời gian, bộ nhớ và số lần gọi hàm đánh giá.

Khi nghiên cứu **hai biến thể cùng họ**, ngân sách đếm thao tác như số rollout có thể giúp cô lập ảnh hưởng của thay đổi thuật toán. Nhưng vẫn nên báo cáo thời gian thực để tránh việc một biến thể dùng cùng số rollout mà tốn gấp nhiều thời gian.

### 5.2. Quy tắc tính chi phí phải được công bố

Ví dụ nếu ngân sách là **24 rollout cho mỗi quyết định**:

- Mỗi lần gọi mô phỏng một chuỗi hành động hoàn chỉnh được tính là **1 rollout**.
- Số 24 là **giới hạn trên mỗi lần tác tử cần quyết định**, không phải tổng số rollout của cả ván.
- Khi chỉ có **một nước hợp lệ**, tác tử có thể đi ngay, không cần dùng hết 24 rollout; phải ghi số rollout thực dùng.
- Việc sinh nước, xử lý luật, quản lý cây hoặc tính heuristic khác vẫn tiêu tốn CPU; số rollout **không bảo đảm cùng thời gian**.
- Đối thủ cố định trong benchmark có chính sách và ngân sách riêng đã định trước; không để một ứng viên tự ý thay ngân sách của đối thủ.

Nếu dùng thời gian thực, cần nói rõ đồng hồ tính từ khi nào đến khi nào, có tính khởi tạo mô hình không, có cho warmup/cache không, cách xử lý timeout, và dùng một hay nhiều luồng. Với tác tử dùng dịch vụ ngoài, có thể cần phân biệt **độ trễ đầu-cuối** với **thời gian CPU/GPU**.

### 5.3. So theo đường cong ngân sách, không chỉ một điểm

Một bảng kết quả ở duy nhất ngân sách $B=100$ ms có thể cho biết ứng viên nào tốt nhất **tại** 100 ms, nhưng không cho thấy khả năng mở rộng. Nên xem một vài mức ngân sách đã chốt trước, chẳng hạn:

\[
B\in\{20,\ 50,\ 100,\ 200\}\ \text{ms/quyết định}.
\]

Ở mỗi mức, giữ cùng bộ kịch bản và tập đối thủ. Một chiến lược có thể thắng khi có 200 ms nhưng thua khi chỉ có 20 ms vì chi phí khởi tạo hoặc cấu trúc tìm kiếm. Khi đưa vào hệ thống thực tế, **ngân sách gắn với giới hạn vận hành** mới là tiêu chí chính.

Thời gian và bộ nhớ phải được đo trong điều kiện tương đương, nên xem cả **phân vị độ trễ** (ví dụ p50, p95) và tỷ lệ timeout; chỉ số trung bình có thể che giấu một số quyết định cực chậm.

## 6. Thiết kế giải đấu benchmark có thể lặp lại

Một giao thức đơn giản nhưng hữu ích:

1. Chốt **luật chơi, phiên bản engine, hàm thưởng, giới hạn ván**.
2. Chọn **hai hoặc nhiều chiến lược ứng viên** (baseline và phiên bản muốn so sánh).
3. Chọn **tập đối thủ**, với ít nhất một đối thủ đơn giản, một đối thủ theo chiến thuật và một đối thủ mạnh hơn hoặc có kiểu chơi khác.
4. Chọn **seed/điểm khởi đầu** trước khi xem kết quả; phân tách bộ dùng điều chỉnh với bộ đánh giá cuối.
5. Định nghĩa ngân sách: **thời gian thực** hoặc **số thao tác đếm được**, có cách kiểm tra vượt giới hạn.
6. Tạo mọi kết hợp $(\text{ứng viên},\text{đối thủ},\text{seed},\text{bên})$ trong phạm vi kế hoạch.
7. Ghi **từng trận** cùng ID và lý do kết thúc, sau đó tổng hợp theo đối thủ, bên, seed và mức ngân sách.
8. So sánh theo **cặp kịch bản tương ứng** và đánh giá độ bất định, ưu tiên các nhóm trường hợp xấu.
9. Sau khi chọn cấu hình, chạy đánh giá cuối với **đối thủ và seed được giữ riêng**.
10. Công bố cả **hiệu năng** lẫn **giới hạn áp dụng**: các đối thủ chưa thử, tình huống hiếm, timeout và số mẫu.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A["Định nghĩa luật, phần thưởng và giới hạn"] --> B["Chốt ứng viên và opponent pool"]
    B --> C["Lập bộ seed, opening và hai bên chơi"]
    C --> D["Chọn ngân sách so sánh và phần cứng"]
    D --> E["Chạy từng tổ hợp, ghi log từng trận"]
    E --> F{"Lỗi, timeout hoặc dữ liệu thiếu?"}
    F -- "Có" --> G["Xử lý theo quy tắc đã công bố, giữ log"]
    F -- "Không" --> H["Tổng hợp W/D/L, điểm, latency và work"]
    G --> H
    H --> I["Phân tích theo đối thủ, bên, seed và ngân sách"]
    I --> J["So với baseline, khoảng bất định, kiểm tra điểm yếu"]
    J --> K["Chốt cấu hình, đánh giá holdout và báo cáo"]
```

### 6.1. Dạng dữ liệu từng trận

Nên có ít nhất các trường sau:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `match_id` | `exp01-seed007-seat1-vs-greedy` | Định danh duy nhất trận. |
| `candidate_id` | `mcts-v2` | Phiên bản chiến lược đang thử. |
| `opponent_id` | `greedy-v1` | Phiên bản đối thủ cố định. |
| `opening_id` | `position-17` | Trạng thái đầu dùng trong trận. |
| `seed` và seed từng thành phần | `107` | Tái lập các nguồn ngẫu nhiên. |
| `candidate_seat` | `0` hoặc `1` | Phân tích lợi thế đi trước. |
| `budget_type` / `budget_limit` | `rollouts` / `24` | So điều kiện tính toán. |
| `actual_work` | `240 rollouts` trên cả ván | Ghi lượng công việc thực, có thể nhỏ/lớn tùy độ dài trận. |
| `time_ms` / `peak_memory` | Kết quả đo thực tế | So hiệu quả hệ thống, xác định timeout. |
| `outcome` | `win`, `draw`, `loss`, `timeout`, `invalid_move` | Không lẫn thua theo luật với lỗi chạy. |
| `moves` / `termination_reason` | 19 nước, hết lượt hợp lệ | Truy tìm ví dụ sai và tái dựng trận. |
| `code_version` / `engine_version` | Commit hoặc version | Bảo đảm hai lần đo dùng cùng triển khai. |

**Một bản ghi tổng hợp không thay thế bản ghi từng trận.** Khi thấy một ứng viên có tỷ lệ thắng bất thường với một nhóm, log từng trận cho phép kiểm tra lại các trạng thái và quyết định gây ra kết quả.

## 7. Ví dụ số: không nhìn mỗi điểm gộp

Giả sử **hai chiến lược A và B**, mỗi chiến lược đấu với **ba đối thủ** trên cùng 20 seed và cả hai bên chơi. Mỗi đối thủ tạo $20\times2=40$ trận cho một chiến lược; tổng cộng mỗi chiến lược có $120$ trận.

Bảng sau là **dữ liệu giả định để tập cách đọc**, không phải kết quả chạy mã Python trong bài. Giả định trò chơi có thể hòa.

| Đối thủ | Ứng viên | Thắng ($W$) | Hòa ($D$) | Thua ($L$) | Điểm trung bình |
| --- | --- | ---: | ---: | ---: | ---: |
| Random | A | 29 | 5 | 6 | $(29+0{,}5\times5)/40=78{,}75\%$ |
| Random | B | 27 | 4 | 9 | $72{,}50\%$ |
| Greedy | A | 22 | 8 | 10 | $65{,}00\%$ |
| Greedy | B | 20 | 6 | 14 | $57{,}50\%$ |
| Search-based | A | 14 | 12 | 14 | $50{,}00\%$ |
| Search-based | B | 17 | 10 | 13 | $55{,}00\%$ |

Với trọng số ba đối thủ bằng nhau:

- **A:** $W=65$, $D=25$, $L=30$; điểm $(65+0{,}5\times25)/120=64{,}58\%$.
- **B:** $W=64$, $D=20$, $L=36$; điểm $(64+0{,}5\times20)/120=61{,}67\%$.
- Chênh lệch **A − B** xấp xỉ **+2,92 điểm phần trăm** trên tập benchmark này.

Có thể nói A **có điểm quan sát được cao hơn** B trên tập đối thủ và kịch bản giả định, nhưng chưa thể nói A chắc chắn vượt trội trong mọi bối cảnh:

- A thắng nhiều hơn với random và greedy, nhưng **B thắng nhiều hơn với search-based**.
- Chênh lệch gộp có thể biến động khi đổi seed, opening hoặc trọng số đối thủ.
- Không có thông tin về độ bất định và tương quan giữa các trận theo seed.
- Nếu A tốn gấp nhiều lần thời gian, lợi thế điểm chưa chắc đáng đổi trong môi trường có giới hạn thời gian.

Đây là lý do cần báo cáo **theo từng đối thủ và từng ngân sách**, ngoài điểm tổng hợp.

## 8. Độ bất định: khi nào chênh lệch có thể đáng tin?

### 8.1. Không đánh đồng số trận với số đơn vị độc lập

Nếu một seed tạo ra nhiều trận đổi bên và nhiều đối thủ, các trận trong cùng seed có thể chia sẻ độ khó của opening hoặc chuỗi ngẫu nhiên. Không nên mặc định mọi trận là các mẫu độc lập để tính khoảng tin cậy.

Đối với hai chiến lược A/B được kiểm tra trên **cùng danh sách kịch bản**, có thể tính **chênh lệch điểm theo kịch bản**:

\[
d_j=R_{A,j}-R_{B,j},
\quad
\overline{d}=\frac{1}{N}\sum_{j=1}^{N}d_j.
\]

Lợi ích của phép so cặp là giảm biến thiên do kịch bản dễ/khó chung, khi thiết kế ghép cặp hợp lý. Chênh lệch vẫn có thể chịu ảnh hưởng bởi quỹ đạo trận đấu khác nhau.

### 8.2. Ước lượng khoảng bất định

Một lựa chọn thực hành là **bootstrap theo cụm**:

1. Chọn đơn vị cụm phù hợp, ví dụ **seed + opening**, và giữ nguyên bên chơi/đối thủ nằm trong cụm; nếu các opening chia sẻ một seed gốc, có thể cần gom ở mức seed gốc.
2. Lặp lại việc **lấy mẫu có hoàn lại các cụm**; mỗi lần lấy cả kết quả A/B tương ứng trong cụm.
3. Tính lại điểm/chênh lệch điểm cho từng mẫu bootstrap theo đúng trọng số đối thủ đã công bố.
4. Dùng phân vị của phân bố bootstrap để mô tả khoảng bất định; báo cáo số cụm và các giả định.

Bootstrap không bảo đảm phản ánh mọi nguồn bất định, nhất là khi chỉ có rất ít cụm độc lập hoặc tập đối thủ không đại diện. Nếu các trận được thiết kế độc lập và không hòa, khoảng tin cậy nhị thức (như Wilson) có thể hữu ích cho một tỷ lệ thắng; nhưng với hòa, cặp kịch bản hoặc seed lặp lại, cần chọn phương pháp phù hợp với thiết kế.

**Không kết luận «thắng chắc» từ một chênh lệch nhỏ mà không xem sai số, quy mô mẫu, sự ổn định và mục tiêu sử dụng.** Việc thử quá nhiều chiến lược và chỉ công bố chiến lược có điểm cao nhất còn tạo ra **selection bias**; nên có tập đánh giá cuối được giữ riêng.

### 8.3. Những phép đo bổ sung đáng ghi

- **Win/draw/loss theo đối thủ và bên** để phát hiện kiểu đối thủ khó hoặc lợi thế vị trí.
- **Điểm trung bình và độ phân tán theo seed/opening**.
- **Tỷ lệ timeout, nước bất hợp lệ, thất bại của engine**.
- **Số node/rollout mỗi lượt** và **thời gian mỗi lượt**; p50/p95 khi phù hợp.
- **Độ dài ván**, tỷ lệ kết thúc sớm và tỷ lệ vượt giới hạn.
- **Điểm thấp nhất theo nhóm quan trọng** (ví dụ đối thủ tìm kiếm mạnh hoặc những opening khó).
- **Sự ổn định qua ngân sách**, để biết một chiến lược có cần nhiều tài nguyên mới hoạt động tốt không.

Các xếp hạng như Elo hoặc mô hình Bradley–Terry có thể hữu ích trong giải đấu lớn **khi giả định và thiết kế trận phù hợp**, nhưng một con số xếp hạng đơn lẻ có thể che giấu **tính không bắc cầu** giữa chiến lược. Nếu cần đánh giá mức độ bị khai thác trong trò chơi tổng bằng không, có thể cân nhắc **exploitability** hoặc phương pháp phân tích trò chơi, nhưng việc tính đúng best response có thể khó hoặc không khả thi ở trò chơi lớn.

## 9. Ví dụ Python: đánh giá hai chính sách bằng nhiều đối thủ và seed

Ví dụ sau mô phỏng trò **lấy sỏi** đơn giản, không cần thư viện bên ngoài:

- Có từ **13 đến 17 viên sỏi** ban đầu.
- Hai người luân phiên lấy **1 hoặc 2 viên**.
- **Ai lấy viên cuối cùng thì thắng**; không có hòa.
- Ứng viên dùng số lượt **rollout để chọn nước đi**, tối đa **24 rollout cho mỗi quyết định có hai nước hợp lệ**.
- Hai ứng viên dùng hai chính sách trong mô phỏng: `random_rollout` (mô phỏng nước ngẫu nhiên) và `tactical_rollout` (mô phỏng ưu tiên để lại số sỏi chia hết cho 3).
- Ba đối thủ dùng hành động `random`, `greedy` (ưu tiên lấy 2) và `tactical`.
- Mỗi ứng viên gặp mọi đối thủ với **40 seed**, **ở cả hai bên**.

Đây là **trò chơi đồ chơi để minh họa quy trình đánh giá**, không phải phép so sánh minimax với MCTS hay bằng chứng về chất lượng một engine cờ thực tế. Hai chính sách rollout có thể khác chi phí CPU trên mỗi lượt mô phỏng; ngân sách 24 rollout chỉ tương đương **về số lượt mô phỏng tối đa**, chưa chứng minh tương đương về thời gian.

### 9.1. Mã có thể đọc và chạy độc lập

```python
import hashlib
import random

# Ngan sach toi da cho moi lan ung vien phai quyet dinh.
BUDGET_ROLLOUTS = 24
SEEDS = range(40)
OPPONENTS = ("random", "greedy", "tactical")
CANDIDATES = ("random_rollout", "tactical_rollout")


def stable_seed(*items):
    # Khong dung hash() cua Python: co the thay doi giua tien trinh.
    payload = "|".join(str(item) for item in items).encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big")


def legal_moves(stones):
    return tuple(range(1, min(2, stones) + 1))


def tactical_move(stones, rng):
    moves = legal_moves(stones)
    winning = [move for move in moves if (stones - move) % 3 == 0]
    # Neu khong co nuoc duoc uu tien, chon ngau nhien hop le.
    return winning[0] if winning else rng.choice(moves)


def opponent_move(stones, opponent, rng):
    moves = legal_moves(stones)
    if opponent == "random":
        return rng.choice(moves)
    if opponent == "greedy":
        return max(moves)
    if opponent == "tactical":
        return tactical_move(stones, rng)
    raise ValueError(f"Unknown opponent: {opponent}")


def rollout_move(stones, rollout_policy, rng):
    if rollout_policy == "random_rollout":
        return rng.choice(legal_moves(stones))
    if rollout_policy == "tactical_rollout":
        return tactical_move(stones, rng)
    raise ValueError(f"Unknown candidate: {rollout_policy}")


def simulated_win(stones, to_move, agent_seat, rollout_policy, rng):
    # Sau nuoc goc, mo phong den het van.
    while stones > 0:
        move = rollout_move(stones, rollout_policy, rng)
        stones -= move
        if stones == 0:
            return int(to_move == agent_seat)
        to_move = 1 - to_move
    raise RuntimeError("Unexpected end of rollout")


def candidate_move(stones, agent_seat, rollout_policy, rng, budget):
    moves = legal_moves(stones)

    if len(moves) == 1:
        return moves[0], 0  # Nuoc duy nhat: khong can mo phong.
    if budget < len(moves):
        raise ValueError("Budget too small for all legal root moves")

    win_counts = {move: 0 for move in moves}
    visit_counts = {move: 0 for move in moves}

    # Cap luot mo phong luan phien cho cac nuoc goc.
    for iteration in range(budget):
        move = moves[iteration % len(moves)]
        remaining = stones - move

        if remaining == 0:
            simulated_result = 1
        else:
            simulated_result = simulated_win(
                remaining,
                1 - agent_seat,
                agent_seat,
                rollout_policy,
                rng,
            )

        visit_counts[move] += 1
        win_counts[move] += simulated_result

    # Hoa diem: uu tien nuoc lay it soi hon, de lap lai ket qua.
    selected = max(
        moves,
        key=lambda move: (
            win_counts[move] / visit_counts[move], -move
        ),
    )
    return selected, budget


def play_game(candidate, opponent, seed, agent_seat, budget):
    stones = 13 + (seed % 5)
    to_move = 0
    used_rollouts = 0
    agent_decisions = 0

    # Giu cung nguon seed theo scenario cho A va B.
    # Duong di khac nhau co the khien so lan rut random khac nhau.
    agent_rng = random.Random(
        stable_seed("agent", opponent, seed, agent_seat)
    )
    opponent_rng = random.Random(
        stable_seed("opponent", opponent, seed, agent_seat)
    )

    while stones > 0:
        if to_move == agent_seat:
            move, spent = candidate_move(
                stones, agent_seat, candidate, agent_rng, budget
            )
            used_rollouts += spent
            agent_decisions += 1
        else:
            move = opponent_move(stones, opponent, opponent_rng)

        stones -= move
        if stones == 0:
            return {
                "win": int(to_move == agent_seat),
                "rollouts": used_rollouts,
                "agent_decisions": agent_decisions,
            }
        to_move = 1 - to_move

    raise RuntimeError("Game ended without a winner")


def benchmark():
    # Moi cap (opponent, seed, seat) la mot scenario.
    # Chay ca hai ung vien tren cung danh sach scenario.
    results = {}
    for opponent in OPPONENTS:
        for seed in SEEDS:
            for seat in (0, 1):
                scenario = (opponent, seed, seat)
                for candidate in CANDIDATES:
                    results[(candidate, scenario)] = play_game(
                        candidate, opponent, seed, seat,
                        BUDGET_ROLLOUTS,
                    )

    for candidate in CANDIDATES:
        print(f"\nCandidate: {candidate}")
        total_wins = 0
        total_games = 0
        total_rollouts = 0
        total_decisions = 0

        for opponent in OPPONENTS:
            subset = [
                results[(candidate, (opponent, seed, seat))]
                for seed in SEEDS
                for seat in (0, 1)
            ]
            wins = sum(row["win"] for row in subset)
            games = len(subset)
            rollouts = sum(row["rollouts"] for row in subset)
            decisions = sum(row["agent_decisions"] for row in subset)

            total_wins += wins
            total_games += games
            total_rollouts += rollouts
            total_decisions += decisions

            print(
                f"  vs {opponent:8s}: "
                f"{wins}/{games} wins = {wins / games:.1%}, "
                f"rollouts/decision = {rollouts / decisions:.2f}"
            )

        print(f"  TOTAL: {total_wins}/{total_games}"
              f" = {total_wins / total_games:.1%}")
        print("  Overall rollouts/decision:",
              round(total_rollouts / total_decisions, 2))

    paired_differences = []
    for opponent in OPPONENTS:
        for seed in SEEDS:
            for seat in (0, 1):
                scenario = (opponent, seed, seat)
                improved = results[("tactical_rollout", scenario)]["win"]
                baseline = results[("random_rollout", scenario)]["win"]
                paired_differences.append(improved - baseline)

    mean_difference = sum(paired_differences) / len(paired_differences)
    print("\nPaired score difference (tactical - random):",
          f"{mean_difference:+.1%}")


if __name__ == "__main__":
    benchmark()
```

### 9.2. Đọc đúng kết quả của ví dụ

Chương trình có:

\[
2\ \text{ứng viên}\times3\ \text{đối thủ}
\times40\ \text{seed}\times2\ \text{bên}
=\boxed{480\ \text{ván}}.
\]

Mỗi ứng viên chơi **240 ván**, mỗi đối thủ có **80 ván trên một ứng viên**. Đây là các con số **suy ra từ thiết kế vòng lặp**, không phải đo sau khi thực thi.

Mã in tỷ lệ thắng và **số rollout trung bình trên một quyết định**. Vì trò không có hòa, điểm trận chính là 0 hoặc 1. Không thể dự đoán trước chính xác tỷ lệ thắng của hai chính sách chỉ từ mô tả; hãy chạy mã trong môi trường của người học để có số liệu thật.

Những điểm cần chú ý:

- **Cùng kịch bản:** A và B gặp cùng tên đối thủ, cùng số sỏi ban đầu, cùng seed và cùng vị trí đi trước/đi sau.
- **Cấp budget thật:** khi có 2 nước hợp lệ, vòng lặp thực hiện đúng 24 rollout; khi chỉ có 1 nước, trả ngay mà không cần mô phỏng.
- **Seed có thể kiểm chứng:** dùng SHA-256 tạo seed xác định từ các thành phần của kịch bản, tránh dùng `hash()` có thể bị ngẫu nhiên hóa qua tiến trình.
- **Hai luồng ngẫu nhiên riêng:** đối thủ và tác tử dùng generator riêng để tránh việc một lời gọi rollout thay đổi trực tiếp generator của đối thủ.
- **Giới hạn ghép cặp:** cùng seed không khiến hai chiến lược nhận cùng một chuỗi sự kiện nếu chúng đi vào các trạng thái khác nhau.
- **Ngân sách tương đương có giới hạn:** 24 rollout không có nghĩa thời gian CPU bằng nhau; nếu dùng để công bố benchmark thật, bổ sung đo thời gian thực, độ trễ từng quyết định, chi phí mô phỏng và tỷ lệ lỗi.
- **Không có rò rỉ đối thủ:** bộ kịch bản ở đây phục vụ **minh họa**, nên nếu dùng kết quả để tinh chỉnh chính sách rồi đánh giá lại trên cùng seed, cần tạo bộ seed/đối thủ kiểm tra cuối riêng.

Phép chênh lệch `paired score difference` ở cuối tính trung bình của:

\[
R(\text{tactical\_rollout})-R(\text{random\_rollout})
\]

trên các kịch bản tương ứng. Vì đang dùng nhiều trận chung seed, đây là một **ước lượng điểm trên tập benchmark**, không phải kiểm định ý nghĩa thống kê hay khoảng tin cậy. Muốn suy luận độ bất định, có thể bootstrap ở cấp seed/kịch bản phù hợp như phần 8.

### 9.3. Mở rộng sang minimax, alpha-beta hoặc MCTS

Giữ nguyên **bộ điều phối trận đấu** và chỉ thay hàm chọn hành động. Mỗi ứng viên mới nên có một giao diện tương đương:

```python
def choose_move(state, legal_actions, rng, budget, context):
    """
    Tra ve: action, so_don_vi_ngan_sach_da_dung, thong_tin_do.
    budget phai duoc dinh nghia ro: time_ms, nodes hay rollouts.
    """
    raise NotImplementedError
```

Với minimax/alpha-beta, có thể giới hạn số lần **đánh giá nút lá** hoặc **node expansion** qua một bộ đếm; với MCTS, giới hạn số simulation. Nếu muốn kết luận thuật toán nào tốt hơn khi cùng **tài nguyên vận hành**, nên chạy riêng một benchmark giới hạn **thời gian tính toán như nhau** trên cùng máy, có quy định warmup, số luồng và xử lý timeout.

Trong mỗi lượt, lưu cả số node/rollout và thời gian thực. Nếu một thuật toán trả nước mà chưa dùng hết ngân sách (chẳng hạn thấy nước thắng ngay), đó là hành vi hợp lệ; không bắt thuật toán làm thêm công việc vô ích chỉ để đạt đúng số đếm.

## 10. Những sai lầm đánh giá thường gặp

| Sai lầm | Vì sao làm kết luận yếu đi? | Cách sửa |
| --- | --- | --- |
| Chỉ đánh với một đối thủ | Dễ overfit theo phong cách đối thủ đó | Dùng opponent pool đa dạng và đối thủ holdout. |
| Chỉ chạy một seed | Không biết độ biến động do khởi tạo/ngẫu nhiên | Chốt nhiều seed, công bố từng nhóm và mức dao động. |
| Không đổi bên | Lợi thế đi trước bị tính thành sức mạnh chiến lược | Chơi cả hai bên và báo cáo theo bên. |
| A có 1 giây, B có 0,1 giây | Đang so cả phần tính toán được cấp | Chuẩn hóa ngân sách và ghi actual work. |
| Coi 1 rollout bằng 1 node alpha-beta | Chi phí phép đo không tương đương | Đặt ngân sách thời gian chung và ghi thêm thao tác. |
| Chỉ báo cáo điểm tổng | Che giấu đối thủ hoặc opening khiến tác tử thất bại | Công bố bảng theo đối thủ, bên, seed, ngân sách. |
| Chọn seed cho kết quả cao nhất | Biến lựa chọn seed thành một dạng tối ưu trên test | Công bố danh sách seed trước và báo cáo toàn bộ. |
| Dùng cùng đối thủ để tinh chỉnh và kết luận cuối | Overfit theo tập đánh giá | Tách development và holdout opponents/scenarios. |
| Bỏ các ván timeout hoặc crash | Làm đẹp điểm của tác tử thiếu ổn định | Ghi lỗi theo quy tắc xử lý đã định trước. |
| Gộp mọi trận thành mẫu độc lập | Có thể đánh giá thấp độ bất định | Xem xét cấu trúc cụm và cặp kịch bản. |
| Không ghi phiên bản mã/engine | Không thể tái dựng trận hoặc điều tra thay đổi | Lưu run ID, code version, seed, config và log trận. |
| Đổi trọng số đối thủ sau khi xem điểm | Tạo ra thiên lệch chọn thước đo | Chốt trọng số và tiêu chí chọn mô hình trước. |

## 11. Bài tập tự kiểm tra

### Bài tập 1. Đếm số trận

Có **3 ứng viên**, **4 đối thủ**, **25 seed** và mỗi ứng viên đánh **2 bên** ở mọi tổ hợp. Giả định không có trận lặp ngoài kế hoạch và không có seed bị lỗi.

**Câu hỏi:** Tổng bao nhiêu trận? Mỗi ứng viên đánh bao nhiêu trận?

**Tự đối chiếu:** Tổng $3\times4\times25\times2=\boxed{600}$ trận. Mỗi ứng viên có $4\times25\times2=\boxed{200}$ trận. Không được nhầm số trận của một ứng viên với tổng số trận toàn giải đấu.

### Bài tập 2. Tính điểm khi có hòa

Một chiến lược đánh 50 trận, thắng 25, hòa 15, thua 10.

**Câu hỏi:** Điểm trung bình theo quy ước thắng = 1, hòa = 0,5, thua = 0 là bao nhiêu?

**Tự đối chiếu:**

\[
\widehat{S}=\frac{25+0.5\times15}{50}
=\frac{32.5}{50}=0.65=65\%.
\]

Nếu chỉ nói «thắng 50%» thì đúng về tỷ lệ thắng thô $25/50$, nhưng **khác** với điểm trung bình có tính hòa.

### Bài tập 3. Ngân sách nào công bằng?

A chạy alpha-beta có **500 lần đánh giá lá** trong 80 ms; B chạy MCTS có **500 rollout** trong 200 ms. Một bài viết kết luận «cùng ngân sách vì đều dùng 500 lượt».

**Câu hỏi:** Kết luận đã đủ căn cứ chưa?

**Tự đối chiếu:** Chưa. Một lần đánh giá lá và một rollout có chi phí và ý nghĩa khác nhau. Nếu mục tiêu là năng lực trên cùng tài nguyên triển khai, nên giới hạn **thời gian như nhau trên cùng phần cứng** và ghi node/rollout, bộ nhớ, timeout. Nếu mục tiêu là so hai biến thể cùng thuật toán theo số lượt thao tác, phải định nghĩa một đơn vị thao tác thật sự tương ứng.

### Bài tập 4. Đổi bên và đối thủ

Một chiến lược thắng 90% khi đi trước nhưng chỉ thắng 30% khi đi sau trước cùng đối thủ và cùng loại opening.

**Câu hỏi:** Có nên chỉ báo cáo điểm gộp 60%?

**Tự đối chiếu:** Không nên chỉ báo cáo gộp. Điểm 60% (nếu số trận hai bên bằng nhau và không hòa) che giấu độ nhạy lớn với vị trí. Báo cáo riêng cả hai bên, kiểm tra cách chọn opening và mục tiêu sử dụng.

### Bài tập 5. Giới hạn của seed

Nhóm chạy 100 seed nhưng trò chơi và mọi chiến lược đều hoàn toàn xác định; vị trí đầu và bên chơi không đổi, hầu hết seed cho cùng một trận.

**Câu hỏi:** 100 seed có cung cấp 100 tình huống độc lập không?

**Tự đối chiếu:** Không. Nếu seed không điều khiển nguồn ngẫu nhiên nào có tác động, thay seed không tạo tình huống mới. Nên đa dạng hóa opening, đối thủ, vai trò hoặc điều kiện có liên quan và báo cáo đơn vị thực nghiệm đúng.

### Bài tập 6. Đọc bảng thắng–thua nhiều đối thủ

Từ bảng minh họa ở phần 7, A đạt điểm gộp khoảng 64,58%, B đạt 61,67%, nhưng B đạt 55% trước đối thủ search-based còn A chỉ 50%.

**Câu hỏi:** Chọn A hay B khi hệ thống sẽ thường gặp đối thủ search-based?

**Tự đối chiếu:** Không thể chọn chỉ dựa trên điểm gộp với trọng số bằng nhau. Cần cân nhắc phân bố đối thủ thực tế, chi phí sai, ngân sách, độ bất định và mục tiêu chống khai thác. Nếu search-based là đối thủ quan trọng nhất, kết quả theo nhóm này có thể được ưu tiên; nhưng chênh lệch 5 điểm phần trăm trên 40 trận vẫn cần thêm bằng chứng.

### Bài tập 7. Thiết kế đánh giá cuối

Một nhóm đã điều chỉnh chiến lược sau khi xem kết quả trên 30 seed và 5 đối thủ. Họ muốn công bố chính bảng đó làm bằng chứng khả năng khái quát hóa.

**Câu hỏi:** Nên làm gì trước khi đưa ra kết luận cuối?

**Tự đối chiếu:** Cần chốt chiến lược và chạy trên **seed, opening hoặc đối thủ được giữ riêng**, với ngân sách và luật chơi thống nhất. Công bố cả các đối thủ từng dùng để điều chỉnh, nhưng phân biệt rõ **development** với **evaluation**. Với nhiều lần thử nghiệm, không dùng kết quả tốt nhất đã được tối ưu trên cùng benchmark như ước lượng không thiên lệch của hiệu năng tương lai.

## 12. Checklist cho báo cáo benchmark đối kháng

- [ ] Luật chơi, trạng thái đầu, cách tính thắng/hòa/thua và giới hạn trận được mô tả rõ.
- [ ] Có baseline và tập đối thủ đủ đa dạng cho mục tiêu đánh giá.
- [ ] Có nhiều seed/điểm xuất phát có ý nghĩa và thử cả hai bên khi phù hợp.
- [ ] Seed và chính sách ngẫu nhiên được ghi nhận; kết quả có thể đối chiếu bằng run ID.
- [ ] Ngân sách mỗi quyết định được định nghĩa, thực sự thực thi và báo cáo actual work.
- [ ] Nếu so thuật toán khác họ, đã xem xét cả **thời gian**, số node/rollout, bộ nhớ và timeout.
- [ ] Đã lưu log từng trận, mã nguồn/phiên bản engine, ID đối thủ và lý do kết thúc.
- [ ] Bảng kết quả gồm thắng–hòa–thua, điểm, số trận và phân tích theo đối thủ/bên/seed.
- [ ] Chênh lệch điểm được đọc cùng độ bất định và cấu trúc ghép cặp/cụm.
- [ ] Đã tách đối thủ/seed dùng để tinh chỉnh khỏi tập kiểm tra cuối.
- [ ] Báo cáo trình bày rõ các nhóm đối thủ và tình huống chưa được kiểm chứng.
- [ ] Kết luận «tốt hơn» luôn gắn với **tập kịch bản, ngân sách và mục tiêu được công bố**.

## Ghi nhớ

Đánh giá chiến lược đối kháng cần **nhiều đối thủ** để nhìn thấy các điểm mạnh và điểm yếu theo lối chơi, **nhiều seed và trạng thái khởi đầu** để kiểm soát biến thiên, và **ngân sách tính toán tương đương** để so sánh công bằng. Đổi bên, ghi log từng trận và tách benchmark phát triển khỏi benchmark cuối là những bước quan trọng.

Một con số thắng cao chỉ là kết quả trên **phân phối đối thủ và điều kiện đã thử**. Để quyết định chiến lược nào phù hợp, hãy đọc bảng theo từng đối thủ, theo ngân sách, xem độ ổn định và chi phí vận hành, rồi kiểm chứng trên những tình huống được giữ riêng. Cách đánh giá này cũng chính là tư duy thực nghiệm cần có khi so sánh thuật toán tìm kiếm, suy luận và mô hình học máy trong thực tế.

