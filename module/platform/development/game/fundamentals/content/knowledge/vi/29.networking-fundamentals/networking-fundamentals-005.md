# Phân biệt tick mô phỏng, nhịp gửi mạng và tốc độ dựng hình

> **Trọng tâm bài học:** Một lần tiến luật chơi, một cơ hội công bố trạng thái và một lần lấy mẫu để vẽ là ba công việc khác nhau. **Nguyên tắc cốt lõi:** Tăng số lần vẽ không được làm xe trong nhà kính chạy nhanh hơn; tăng số lần gửi cũng không được tự tạo thêm lần tưới cây.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trách nhiệm và nguồn thời gian của mô phỏng, công bố snapshot và trình bày frame.
2. Đổi tần suất thành chu kỳ đúng đơn vị, đồng thời giải thích vì sao nhịp công bố đều không nhất thiết tạo timestamp trạng thái cách đều.
3. Chỉ ra thứ tự tại biên trùng nhau: kết thúc tick trước, chụp trạng thái sau; không lấy thời điểm gửi thay cho thời điểm trạng thái.
4. Nội suy hai trạng thái đã có bằng timestamp nguồn, nhận biết thiếu mẫu, sai epoch và chuyển động gián đoạn mà không tự đoán tương lai.
5. Kiểm tra trạng thái có thẩm quyền không đổi khi thay cách nhóm callback, tần suất gửi hoặc tần suất lấy mẫu vẽ trong miền hợp lệ.
6. Phân biệt ngân sách tick, số cơ hội gửi, số thông điệp thực phát và số frame được đo; không dùng một con số trung bình để đại diện tất cả.

Trong một nguyên mẫu chơi nhiều người, người lập trình thường thấy ba con số cùng mang đơn vị “mỗi giây”: máy chủ mô phỏng 50 tick/s, công bố 20 snapshot/s, còn máy khách dựng khoảng 120 frame/s. Vì chúng cùng nói về tần suất, ta dễ gắn chúng vào một vòng lặp duy nhất. Sai lầm thường chỉ lộ ra khi thiết bị chậm, màn hình nhanh, hoặc một nhóm cập nhật đến cùng lúc.

Bài này xây dựng một mô hình nhà kính nhỏ, chỉ gồm dữ liệu trong bộ nhớ. Một xe tưới di chuyển trên trục ngang; bộ luật có thẩm quyền cập nhật vị trí và số luống đã tưới. Bên xem chỉ lấy mẫu bản sao để trình bày. Mục tiêu không phải viết một giao thức mạng hoàn chỉnh, mà là đặt đúng hợp đồng thời gian trước khi nối vào engine hay transport.

Không có socket, máy chủ ngoài Internet, bộ giả lập điều kiện mạng của hệ điều hành hay đo hiệu năng thật trong ví dụ. Các thời điểm đến là dữ kiện tổng hợp do chương trình tạo. Kết quả chạy xác minh phép đếm, thứ tự và công thức trong miền đã khai báo, không chứng minh độ trễ của một sản phẩm.

## 1. Bối cảnh và điều kiện đầu vào

Cần biết hàm JavaScript, mảng, object, số nguyên, phương trình chuyển động một chiều và ý nghĩa cơ bản của snapshot. Không cần biết API mạng của một engine. Đọc được bất đẳng thức nửa mở và sử dụng timestamp có đơn vị rõ ràng sẽ giúp tránh nhiều lỗi.

Các ví dụ dùng **Hz** cho số công việc logic trong một giây, **ms** cho mili giây, **mm** cho milimét vị trí trong thế giới ảo, và **q** cho đơn vị thời gian tổng hợp của chương trình. Không dùng kích thước pixel màn hình để mô phỏng vị trí trong thế giới.

## 2. Ba tần suất trả lời ba câu hỏi

### 2.1. Tick mô phỏng: luật chơi đã tiến tới đâu?

Tick mô phỏng là một bước chuyển từ trạng thái đã xác nhận sang trạng thái kế tiếp. Ở mỗi bước, nơi có thẩm quyền đọc đầu vào hợp lệ cho bước đó, giải quyết luật và công bố trạng thái mới.

Với tần suất cố định \(f_s\), bước thời gian mô phỏng là:

\[
\Delta_s = \frac{1}{f_s}.
\]

Ở 50 Hz, mỗi tick đại diện 0,02 s, tức 20 ms thời gian mô phỏng. Điều đó không có nghĩa mọi callback thực thi trên CPU đều cách nhau đúng 20 ms. Một engine có thể thực hiện nhiều bước cố định trong một frame để xử lý phần thời gian còn thiếu.

Tài liệu Unity về fixed updates phân biệt rõ bước thời gian logic với thời điểm callback thực sự được chạy và giới hạn bắt kịp. Vì vậy, cần ghi cả **chỉ số tick** lẫn **thời điểm thực thi** khi điều tra quá tải, thay vì suy một đại lượng từ đại lượng kia. [Unity 6.0: Fixed updates](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/fixed-updates)

Trong nhà kính, tick thứ 10 xác nhận tổng số luống đã tưới tăng từ 0 lên 1. Một frame xem lại tick 10 không được tưới lần nữa. Một snapshot gửi lại thông tin “đã tưới 1 luống” cũng không được cộng thêm 1 vào trạng thái thật.

### 2.2. Nhịp gửi: khi nào có cơ hội chia sẻ điều đã biết?

Nhịp gửi là lịch lấy dữ liệu từ trạng thái có thẩm quyền để chuyển sang bên khác. Nó có thể thấp hơn tick rate để giảm số lần đóng gói, hoặc khác nhau giữa loại dữ liệu và nhóm người nhận.

Cần phân biệt:

- **Cơ hội gửi logic:** lịch quy định đến hạn xem có gì cần công bố.
- **Snapshot được tạo:** dữ liệu trạng thái được chụp tại cơ hội đó.
- **Thông điệp được giao cho transport:** có thể gộp, thay thế, giới hạn hay trì hoãn.
- **Datagram/gói thực tế:** do tầng transport và đường truyền quyết định.
- **Dữ liệu phía nhận đã tiếp nhận và dùng được:** còn phụ thuộc đến nơi, thứ tự, xác thực và phiên hiện tại.

20 cơ hội mỗi giây không chứng minh có 20 gói vật lý mỗi giây. Nếu không có thay đổi, chính sách có thể bỏ qua snapshot. Nếu frame phục vụ chậm, nhiều cơ hội đã qua có thể được rút lại thành một trạng thái mới nhất. Nếu một snapshot lớn bị chia nhỏ ở tầng khác, số gói có thể lớn hơn số snapshot.

Tài liệu Netcode for GameObjects tách tick rate và update rate, đồng thời nêu rằng nhịp cập nhật và tải xử lý đều ảnh hưởng trải nghiệm. Bài học ở đây dùng thuật ngữ **nhịp công bố snapshot** cho một tác vụ cụ thể, không giả định mọi thư viện dùng chữ “update rate” hoàn toàn giống nhau. [Unity NGO 2.4: Tick and update rates](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/learn/ticks-and-update-rates.html)

### 2.3. Tốc độ dựng hình: lúc này sẽ trình bày hình gì?

Tốc độ dựng hình là số lần tạo frame cho giao diện và cảnh. Một frame thường lấy trạng thái trình bày, cập nhật camera hoặc hiệu ứng thuần hình ảnh, rồi gửi công việc vẽ. Nó không nhất thiết tạo một bước luật chơi.

Trong Godot, `_process()` và `_physics_process()` có nhịp và vai trò khác nhau. Đây là một điểm tích hợp để giữ hình ảnh và mô phỏng tách biệt; không phải lý do để chạy cùng một thay đổi gameplay ở cả hai callback. [Godot: Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html)

120 frame/s không có nghĩa:

- Đã nhận được 120 trạng thái mới.
- Máy chủ đã xử lý 120 lệnh độc lập.
- Mỗi ảnh thực sự đã được màn hình hiển thị.
- Đầu vào của người chơi có độ trễ nhỏ hơn \(1/120\) s.
- Bộ luật cần đổi sang bước thời gian \(1/120\) s.

Trong trình duyệt, `requestAnimationFrame()` là một yêu cầu callback phục vụ hoạt ảnh theo cơ chế của user agent. Không coi nó như máy phát nhịp 60 Hz được bảo đảm. Không đo số frame chỉ bằng đếm lần gọi hàm hẹn lịch; phải đếm callback đã chạy và khoảng thời gian phù hợp. [WHATWG HTML: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames)

### 2.4. Một bảng để gỡ nhầm lẫn

| Đại lượng | Câu hỏi | Dữ liệu nên ghi | Không dùng để suy trực tiếp |
|---|---|---|---|
| Tick mô phỏng | Bộ luật đã tiến bao nhiêu bước? | Epoch, tick ID, thời gian nguồn, thời gian xử lý | Số frame client |
| Cơ hội gửi | Lịch công bố đã đến bao nhiêu lần? | Send index, deadline, snapshot tick | Gói thật trên dây |
| Thông điệp phát | Transport đã nhận bao nhiêu payload? | Số payload, byte, thời điểm giao | Trạng thái đã tới người xem |
| Snapshot được chấp nhận | Client hiện có lịch sử nào? | Source tick, sequence, arrival, loại bỏ | Tick CPU vừa chạy |
| Frame trình bày | Renderer được yêu cầu vẽ mẫu nào? | Frame timestamp, target timestamp, buffer status | Thời gian luật đã tiến |
| Frame đã hiển thị | Thiết bị thực sự trình bày ra sao? | Công cụ engine/platform phù hợp | Chỉ đếm hàm render |

## 3. Đơn vị, lịch và timestamp: làm toán trước khi chạy vòng lặp

### 3.1. Tần suất không phải độ trễ

Đổi Hz thành chu kỳ danh nghĩa bằng:

\[
T_{\text{ms}} = \frac{1000}{f}.
\]

| Tác vụ trong ví dụ | Tần suất | Chu kỳ danh nghĩa |
|---|---:|---:|
| Mô phỏng | 50 Hz | 20 ms |
| Công bố snapshot | 20 Hz | 50 ms |
| Lấy mẫu vẽ | 120 Hz | Khoảng 8,333 ms |

Đây là khoảng cách của lịch lý tưởng, không phải bảo đảm đầu cuối. Một thao tác có thể chờ đến tick kế tiếp, chờ cơ hội gửi, đi qua transport, chờ buffer và chờ frame trình bày. Việc cộng các số chờ phải dựa trên đường đi thực tế và hợp đồng đồng hồ; không lấy một chu kỳ rồi gọi nó là “ping”.

Một ước lượng cấu trúc hữu ích là:

\[
L_{\text{trình bày}}
=
W_{\text{input}}
+ W_{\text{tick}}
+ W_{\text{công bố}}
+ L_{\text{vận chuyển}}
+ W_{\text{buffer}}
+ W_{\text{frame}}
+ L_{\text{hiển thị}}.
\]

Không phải mọi thành phần luôn độc lập hoặc cùng đạt cực đại. Công thức là danh sách điểm cần quan sát, không phải mô hình thống kê để tùy tiện cộng các trung bình.

### 3.2. 50 Hz và 20 Hz tạo ra timestamp trạng thái 40–60 ms

Giả sử trạng thái tick \(k\) đại diện thời điểm:

\[
t_s(k)=20k\text{ ms}.
\]

Cơ hội công bố thứ \(j\):

\[
t_n(j)=50j\text{ ms}.
\]

Nếu snapshot chụp trạng thái **đã commit gần nhất**, tick được chụp là:

\[
k(j)=\left\lfloor \frac{t_n(j)}{20\text{ ms}}\right\rfloor.
\]

Bốn snapshot đầu có tick ID `2, 5, 7, 10`:

| Cơ hội gửi | Deadline gửi | Tick đã commit | Timestamp trạng thái | Tuổi trạng thái ngay tại deadline |
|---:|---:|---:|---:|---:|
| 1 | 50 ms | 2 | 40 ms | 10 ms |
| 2 | 100 ms | 5 | 100 ms | 0 ms |
| 3 | 150 ms | 7 | 140 ms | 10 ms |
| 4 | 200 ms | 10 | 200 ms | 0 ms |

Khoảng cách giữa timestamp trạng thái lần lượt là 60 ms, 40 ms, 60 ms. Nhịp gửi vẫn là 20 cơ hội/s. Đây không phải jitter đường truyền: sự không đều đã xuất hiện trước khi mô hình cho payload “đi” sang phía nhận.

Nếu ghi `stamp=sendTime` thay cho thời gian trạng thái, bản sao tại tick 2 sẽ bị mô tả như thể nó thuộc 50 ms thay vì 40 ms. Sai lệch này đi vào nội suy và khiến người lập trình đo nhầm độ tươi của dữ liệu.

Không cần bắt buộc mọi dự án dùng bội số nguyên. Các nhịp 50/25 hoặc 60/20 dễ ghép hơn, nhưng vẫn cần định nghĩa rõ thời điểm chụp, độ trễ và ngân sách. Chọn bội số không thay thế việc kiểm tra tính đúng.

### 3.3. Khoảng đếm và thời điểm gốc phải được ghi rõ

Trong một giây có các biên tick `20, 40, …, 1000 ms`, ta đếm 50 bước trong khoảng \(0<t\leq1000\text{ ms}\).

Nếu tính thêm snapshot ban đầu tại thời điểm 0, một bảng có thể có 21 dòng snapshot cho lịch 20 Hz. Không có mâu thuẫn nếu dòng ban đầu là baseline và được tách khỏi 20 lần công bố mới. Mâu thuẫn chỉ xuất hiện khi hai báo cáo dùng các khoảng khác nhau nhưng gọi cùng một tên.

Ví dụ chạy bên dưới **không tự thêm baseline lúc 0**. Nó có 20 snapshot trong khoảng đã khai báo. Vì vậy client phải đi qua giai đoạn chưa đủ mẫu, thay vì giả sử đã có lịch sử hoàn hảo.

### 3.4. Đừng cộng dồn số thực để tạo danh tính tick

Một lịch kiểu `next += 1/60` có thể tích lũy sai số biểu diễn. Nên giữ chỉ số nguyên \(k\), rồi suy thời điểm từ gốc phiên:

\[
t(k)=t_0+\frac{k}{f}.
\]

Nếu đơn vị lưu là số nguyên microsecond hay quantum không chia hết cho chu kỳ, quy tắc làm tròn phải nhất quán. Trong chương trình:

\[
\operatorname{due}(k,f)=\left\lceil\frac{k\cdot6000}{f}\right\rceil.
\]

6000 q bằng một giây tổng hợp. Nhịp 50 Hz tương ứng 120 q; 20 Hz là 300 q; 120 Hz là 50 q. Với 144 frame/s, các khoảng nguyên có thể là 41 hoặc 42 q; chỉ số frame vẫn tăng đúng 144 lần trong một giây. Đây là lượng tử hóa lịch lấy mẫu, không phải đo màn hình 144 Hz thật.

Quy tắc `ceil` nghĩa là không đánh dấu một deadline tới hạn trước thời điểm hữu tỉ của nó. Khi đổi miền số hoặc chạy lâu hơn, phải kiểm soát tràn và độ chính xác. Ví dụ chỉ cho một chân trời ngắn và rate hữu hạn; không phải bộ lập lịch sản xuất chạy vô hạn.

### 3.5. Đồng hồ đơn điệu không tự đồng bộ hai máy

Khoảng thời gian nên đo bằng một nguồn đơn điệu trong cùng miền thời gian. Timestamp lịch dùng cho người đọc như “20:30 hôm nay” có nhiệm vụ khác. W3C High Resolution Time mô tả nguồn thời gian đơn điệu và giới hạn so sánh giữa các clock/context; tài liệu đang là bản nháp tại thời điểm đối chiếu. Một số nền tảng cũng giảm độ phân giải được lộ ra. [W3C High Resolution Time](https://www.w3.org/TR/hr-time-3/)

`performance.now()` trên máy A không tự có chung mốc với `performance.now()` trên máy B. Muốn vẽ trên timeline máy chủ, client cần một ánh xạ được quản lý:

\[
\widehat{t_{\text{server}}}
=
a\cdot t_{\text{client}}+b.
\]

Trong đó \(b\) là chênh mốc ước lượng, \(a\) xử lý sai khác tốc độ clock nếu hệ thống hỗ trợ. Sai số và cách làm mượt ánh xạ phải được quan sát; không lấy “RTT/2” làm độ trễ một chiều đã biết chính xác trong mọi điều kiện.

Chương trình cố ý dùng **một đồng hồ tổng hợp chung**. Không có bộ ước lượng \(a,b\). Đây là một giả định giáo khoa để kiểm tra nội suy, không phải giải pháp đồng bộ thời gian giữa hai máy.

## 4. Quyền ghi trạng thái và thứ tự công việc

### 4.1. Một nơi tiến luật; nhiều nơi có thể đọc

Dùng bốn lớp dữ liệu riêng:

1. **Trạng thái có thẩm quyền:** tick, vị trí thật trong mô hình, số luống đã tưới.
2. **Snapshot bất biến:** một phép chiếu đã lượng tử hóa của trạng thái ở timestamp nguồn.
3. **Lịch sử phía xem:** tập snapshot đã chấp nhận của đúng phiên.
4. **Pose trình bày:** kết quả lấy mẫu tại một target time; chỉ dùng để vẽ.

Nếu pose trình bày được ghi ngược vào body có thẩm quyền, lần mô phỏng kế tiếp có thể xuất phát từ vị trí đã làm mượt thay vì vị trí theo luật. Nếu thay pixel scale của cửa sổ làm thay đổi khoảng cách logic, ranh giới đơn vị cũng đã bị phá vỡ.

Trong engine, thường cần một node/body cho mô phỏng và một nhánh hiển thị hoặc hệ interpolation có quyền sở hữu rõ. Tuy nhiên không được áp dụng hai lớp làm mượt cùng một transform mà không tính tổng độ trễ.

### 4.2. Biên trùng nhau cần quy tắc, không dựa callback may rủi

Ở 100 ms, cả tick 5 và cơ hội gửi 2 cùng đến hạn. Bài này chọn:

1. Commit tick 5.
2. Chụp snapshot có `tick=5`.
3. Giao snapshot cho mô hình chuyển phát.
4. Ở phía nhận, nếu arrival bằng frame timestamp thì nhận trước khi lấy mẫu frame đó.

Nếu đổi hai bước đầu, snapshot tại 100 ms có thể chỉ chứa tick 4. Cả hai cách đều có thể được thiết kế, nhưng chỉ một cách khớp bảng dữ liệu đang dùng. Kiểm thử phải cố định quy tắc.

Với input, cũng cần hợp đồng riêng: lệnh thuộc tick nào, đã đến trước deadline nào, và xử lý lệnh tới muộn ra sao. Bài này dùng một hàm hướng di chuyển đã định nghĩa theo tick; không triển khai gán input thực tế từ một thiết bị hoặc gói mạng.

### 4.3. Một sơ đồ luồng dữ liệu

`mermaid` chỉ mô tả luồng thiết kế; chạy JavaScript không đồng nghĩa đã render sơ đồ này.

```mermaid
flowchart TD
    A["Đồng hồ và epoch hợp lệ"] --> B["Các biên tick tới hạn"]
    B --> C["Kiểm tra ngân sách bắt kịp"]
    C -->|Đủ| D["Tiến luật đúng bước cố định"]
    C -->|Thiếu| X["HALTED / OVERLOAD rõ ràng"]
    D --> E["Trạng thái có thẩm quyền"]
    E --> F["Đến cơ hội công bố?"]
    F --> G["Chụp tick và timestamp nguồn"]
    G --> H["Lượng tử hóa bản sao"]
    H --> I["Chuyển phát tổng hợp hoặc adapter thật"]
    I --> J["Kiểm tra epoch / dữ liệu / trùng"]
    J --> K["Lịch sử có giới hạn, sắp theo timestamp"]
    K --> L["Target time trên timeline nguồn"]
    L --> M["Đủ hai mốc cùng đoạn?"]
    M -->|Có| N["Nội suy pose trình bày"]
    M -->|Không| O["Giữ mẫu / chờ / báo thiếu"]
    N --> P["Frame chỉ đọc, không tưới thêm"]
    O --> P
```

Một mũi tên từ frame quay ngược về bộ luật chỉ nên xuất hiện nếu đó là **input được gửi qua hợp đồng đầu vào**, không phải tác dụng phụ của việc vẽ.

## 5. Nội suy lịch sử khác dự đoán tương lai

### 5.1. Lấy mẫu giữa hai timestamp nguồn

Với hai snapshot cùng đoạn liên tục:

- \(S_a=(t_a,x_a)\)
- \(S_b=(t_b,x_b)\)
- \(t_a\leq t_r\leq t_b\), \(t_b>t_a\)

ta tính:

\[
\alpha=\frac{t_r-t_a}{t_b-t_a},
\qquad
x_r=x_a+(x_b-x_a)\alpha.
\]

Mẫu số phải là khoảng thời gian **thực giữa hai snapshot**, không phải hằng số \(1/f_{\text{send}}\). Lịch 50/20 vừa cho thấy các khoảng 40–60 ms. Khi mất một snapshot, khoảng còn có thể lớn hơn.

Không dùng `lerp(current,target,0.1)` mỗi frame như thể nó tương đương lấy mẫu lịch sử. Cách đó là một bộ lọc phụ thuộc nhịp frame nếu không hiệu chỉnh theo thời gian; nó không xác định rõ đang vẽ trạng thái ở thời điểm nguồn nào.

Godot giới thiệu interpolation giữa hai trạng thái physics và lưu ý việc đó trình bày một thời điểm trong quá khứ. Tài liệu cũng chỉ ra dữ liệu multiplayer có thể cần interpolation riêng do không cùng nhịp physics cục bộ. [Godot: Introduction to physics interpolation](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html)

### 5.2. Target time là lựa chọn độ trễ có chủ đích

Mô hình dùng:

\[
t_r=\widehat{t_{\text{server}}}-D,
\]

với \(D=150\text{ ms}\). Ta chủ động vẽ quá khứ để tăng cơ hội đã có hai mốc bao quanh. \(D\) không phải độ trễ đường truyền đo được.

Đặt \(D\) quá nhỏ dễ thiếu mẫu phải giữ hình. Đặt quá lớn làm chuyển động xa hiện tại hơn. Không có một giá trị phù hợp mọi trò chơi và đường truyền. Muốn điều chỉnh động cần chiến lược thay đổi target liên tục, giới hạn tốc độ đuổi timeline và số liệu đủ; thay đổi \(D\) đột ngột có thể làm target lùi và hình ảnh chạy ngược.

Bài này không tự động thay \(D\), không dự đoán input cục bộ và không triển khai reconciliation. Một xe từ xa trong mô hình không đại diện cho cách trình bày nhân vật do chính người chơi đang điều khiển.

### 5.3. Các trường hợp không có phép nội suy hợp lệ

| Tình huống | Chính sách ví dụ | Vì sao không tự “cứ vẽ mượt” |
|---|---|---|
| Chưa có mẫu hoặc target âm | `STARTUP`, không có vị trí | Chưa có bằng chứng lịch sử |
| Target trước mẫu đầu | `PREROLL`, giữ mẫu đầu | Không dựng phần quá khứ chưa biết |
| Target đúng timestamp mẫu | `EXACT` | Không cần chia cho khoảng bằng 0 |
| Target giữa hai mốc cùng segment | `LERP` | Có miền nội suy hợp lệ |
| Target mới hơn mẫu cuối | `STARVED`, giữ mẫu cuối | Ngoại suy cần hợp đồng khác |
| Hai mốc khác segment | Giữ mốc trái cho tới biên phải | Không kéo xe xuyên một lần teleport/reset |
| Epoch sai | Không nhận mẫu | Tick ID có thể đã được dùng lại ở phiên mới |
| Timestamp không hợp lệ | Không nhận mẫu | Không để dữ liệu sai làm lệch timeline |

“Giữ” không có nghĩa che giấu tình trạng mãi mãi. Một adapter hoàn chỉnh cần hiển thị/ghi nhận gián đoạn phù hợp, timeout, hoặc yêu cầu baseline mới. Chương trình nhỏ chỉ trả status để người học thấy nhánh quyết định.

### 5.4. Không nội suy mọi trường

Vị trí có thể nội suy trong đoạn liên tục. Số luống đã tưới, trạng thái nhiệm vụ và quyền sở hữu vật phẩm không nên biến thành giá trị lẻ giữa hai tick.

Nếu snapshot trái có `watered=1`, phải có quy tắc về thời điểm nào UI được thấy 2. Không vẽ `watered=1.4`, rồi dùng nó để mở khóa phần thưởng. Nếu muốn hiệu ứng thanh chạy tới giá trị mới, đó là trường trình bày riêng của một sự thật đã commit.

Cũng không suy ra “đã có hai lần tưới” chỉ bằng việc nhận hai snapshot. Chúng có thể cùng chứa tổng tuyệt đối giống nhau. Các sự kiện một lần cần danh tính và chính sách lặp riêng; chúng không được thay thế bằng đếm callback nhận snapshot.

## 6. Bắt kịp, gộp gửi và bảo vệ khỏi quá tải

### 6.1. Bước cố định không có nghĩa được lặp vô hạn

Một vòng accumulator thường cộng thời gian đã trôi và thực hiện nhiều tick tới hạn. Khi số bước nợ lớn hơn ngân sách xử lý, có các lựa chọn khác nhau:

- Giữ nợ và dành các lượt xử lý tiếp theo để bắt kịp.
- Giảm công việc không cốt lõi hoặc hạ chất lượng phần trình bày.
- Dừng có lý do rồi đồng bộ lại từ nguồn có thẩm quyền.
- Trong một thiết kế cho phép, làm chậm nhịp thời gian mô phỏng và thể hiện đúng điều đó.

Không được âm thầm bỏ các bước luật nhưng vẫn tăng tick ID như thể đã chạy đủ, nhất là khi điểm, tài nguyên hay deadline phụ thuộc chúng.

Ví dụ chọn chính sách giáo khoa **halt trước khi sửa trạng thái** nếu một lần `advance()` cần hơn `maxTicks`. Nó không phải chiến lược engine tối ưu, nhưng có kết quả rõ: biết bộ luật đang dừng, không gửi lịch sử giả đã xử lý. Việc phục hồi sau `HALTED` không được triển khai.

### 6.2. Không “bù” snapshot cũ bằng một đợt phát dồn mù quáng

Ở nhịp phục vụ 15 Hz, trong một giây có thể đi qua đủ 20 cơ hội công bố 20 Hz. Nếu mỗi lần phục vụ phát hết mọi snapshot cũ cùng lúc, phía nhận vẫn không có 20 thời điểm đến trải đều.

Chương trình lưu hai danh sách:

- `logical`: lịch snapshot lý tưởng theo deadline, để kiểm tra đúng thời gian nguồn.
- `emitted`: mỗi lần phục vụ chỉ chọn snapshot mới nhất trong batch đó.

Khi phục vụ 15 lần/s, ví dụ có 20 dòng logic nhưng 15 dòng phát. Phép gộp này chỉ áp dụng cho **trạng thái tuyệt đối có thể thay thế**. Không dùng nó để bỏ sự kiện mua vật phẩm ảo, xác nhận nhiệm vụ hoặc thao tác cần xử lý đủ theo thứ tự.

Một nhánh kiểm thử so sánh lịch logic giữa nhiều cách nhóm callback. Nó **không** chứng minh arrival ở client giống nhau sau gộp. Đường nhận–nội suy mẫu sử dụng lịch logic lý tưởng với thời điểm đến tổng hợp riêng; đầu ra phải được đọc theo giả định đó.

### 6.3. Ngân sách cần theo dõi đúng công việc

Tần suất tăng gấp đôi không bảo đảm CPU gấp đôi và cũng không bảo đảm độ trễ giảm một nửa. Công việc có thể gồm phần cố định, phần theo số entity, phần theo người nhận, serialization, nén và cache.

Những số cần đo riêng trong build thật:

- Tick wall duration, số bước catch-up, nợ tick và số lần quá ngân sách.
- Snapshot tạo, snapshot bỏ/gộp, payload giao transport, byte đã mã hóa.
- Arrival gap, tuổi snapshot nguồn và số frame `STARVED`.
- Render CPU/GPU theo công cụ phù hợp, số frame trễ và phân bố frame time.
- Độ trễ từ một input xác định tới xác nhận luật và tới phản hồi hiển thị.

Không cộng CPU time và GPU time như hai công việc chắc chắn nối tiếp. Không lấy kích thước object JavaScript nhân tần suất rồi gọi là băng thông thật. Mô hình không có wire format, header, retransmission hay encryption overhead.

## 7. Lượng tử hóa không gian và sai số trình bày

Gửi một giá trị chính xác hơn mức trải nghiệm cần có thể tốn thêm dung lượng; làm tròn quá thô lại tạo bậc chuyển động. Đây là quyết định biểu diễn, không phải đổi tần suất.

Với bước lượng tử \(b\), ví dụ dùng:

\[
Q_b(x)=b\cdot\operatorname{round}(x/b).
\]

Trong miền hợp lệ, sai số tuyệt đối không quá \(b/2\). Với \(b=7\text{ mm}\), sai số tối đa là 3,5 mm. Trạng thái thật không bị làm tròn; chỉ snapshot chịu lượng tử hóa.

Nếu hai đầu mút có sai số trong \([-b/2,b/2]\), một tổ hợp nội suy tuyến tính với \(0\leq\alpha\leq1\) giữ sai số do riêng lượng tử hóa trong cùng khoảng so với đoạn nối hai đầu thật. Điều này không bao gồm sai số do quỹ đạo cong, sự kiện đổi hướng chưa lấy mẫu, timestamp sai hoặc buffer starvation.

Không vì có bound 3,5 mm mà kết luận hình đã dễ đọc. Một pixel tương ứng bao nhiêu mm còn tùy camera, zoom, nội suy, animation và thiết bị. Không vì pose nhìn mượt mà thay đổi collider của mô phỏng theo pose đó.

Ví dụ có chủ ý kết thúc đoạn tiến tại mốc tick 20 và đoạn đứng tại mốc tick 30; cả hai mốc đều được lịch 20 Hz chụp. Nếu đổi thời điểm rẽ sang một tick không được chụp, đoạn nội suy có thể cắt qua góc. Đó là bài kiểm thử cần thêm, không phải lỗi có thể giải bằng cách tăng FPS đơn thuần.

## 8. Ví dụ hoàn chỉnh: xe tưới cây trong nhà kính

### 8.1. Hợp đồng dữ liệu trước khi đọc code

Một xe đồ chơi chạy dọc luống cây, tiến 10 mm mỗi tick khi lệnh bằng `+1`, đứng khi bằng `0`, lùi 10 mm mỗi tick khi bằng `-1`. Lệnh đã biết trước, không đọc bàn phím hay nhận lệnh qua mạng:

| Đại lượng | Quy ước của mô hình |
|---|---|
| Thời gian | Số nguyên `q`, 6.000 q bằng 1 giây tổng hợp; 6 q bằng 1 ms |
| Khoảng quan sát | `0 < t <= 1 giây`; không tính snapshot ban đầu |
| Mô phỏng | Cố định 50 Hz, bước 120 q = 20 ms |
| Lệnh | Tick 1–20 tiến; 21–30 đứng; 31–50 lùi |
| Luật tưới | Mỗi tick chia hết cho 10 tăng bộ đếm `watered` thêm 1 |
| Cơ hội snapshot | Mặc định 20 Hz, cách 300 q = 50 ms |
| Gói trạng thái đồ chơi | Một object JavaScript, không phải datagram hay giao thức thực |
| Lượng tử hóa | Chỉ `xMM` của snapshot, ô 7 mm, làm tròn gần nhất |
| Thứ tự cùng biên | Commit tick trước, sau đó chụp snapshot |
| Trình bày | Lùi 900 q = 150 ms trên cùng trục thời gian tổng hợp |
| Bộ đệm | Mặc định 32 bản ghi; cấu hình được trong khoảng 2–64 |
| Quá tải | Cần quá 8 tick trong một lần phục vụ thì dừng mô hình, không bịa lịch sử |

Quãng đường tiến là `20 × 10 = 200 mm`; đoạn đứng kéo dài 10 tick; quãng đường lùi là `20 × 10 = 200 mm`. Sau một giây, trạng thái thẩm quyền phải là `{tick: 50, xMM: 0, watered: 5}`. Đây là kết quả luật chơi, không phải số frame đã vẽ.

**Tính xác định ở đây có phạm vi nhỏ:** cùng cấu hình, cùng danh sách lệnh và cùng lịch tổng hợp cho kết quả kiểm thử lặp lại. Điều đó không chứng minh vật lý khác engine, hệ điều hành hay bản build sẽ xác định từng bit.

**Sản phẩm bàn giao và tiêu chí chấp nhận:** một chương trình Node.js tự chứa, nhận bộ tham số và lịch lệnh cố định trong bảng, rồi in JSON kết quả cùng số assertion đã đạt. Đầu ra đầy đủ nằm ngay sau mã nguồn; cần đối chiếu cả trạng thái thẩm quyền, các tick đầu snapshot, hai số đếm công bố/phát và pose tại 500 ms, không chỉ kiểm tra chương trình không ném lỗi.

Các lựa chọn thiết kế có lý do riêng:

- **Dùng thời gian nguyên `q`:** các biên 50 Hz, 20 Hz và 120 Hz của ca chuẩn biểu diễn chính xác trên cùng lưới; nhờ vậy phép so deadline không cần epsilon số thực. Đây là đồng hồ tổng hợp, không phải cơ chế đồng bộ máy thật.
- **Tách ba danh sách và quyền ghi:** `logical` dùng để so lịch, `emitted` cho thấy tác động gộp, còn lịch đến baseline phục vụ nội suy riêng. Chỉ `step()` tiến luật, nên thay nhịp phục vụ hoặc đọc pose không thể tự tăng số luống đã tưới.
- **Giữ cả `stampQ` và `sendQ`:** nhịp 50/20 không có tỉ lệ nguyên; timestamp trạng thái mới cho đúng mẫu số nội suy, trong khi deadline gửi dùng để kiểm tra lịch công bố.
- **Giới hạn lịch sử và lượng tử hóa bản sao:** buffer hữu hạn ngăn tích lũy vô hạn, còn làm tròn sau khi chụp giữ sai số biểu diễn không phản hồi vào chuyển động có thẩm quyền.

**Nhánh ngoại lệ phải quan sát được:** nếu một lượt cần hơn 8 tick, trả `OVERLOAD` trước khi đổi trạng thái, rồi giữ `HALTED`; nếu chưa có hai mẫu kẹp target, giữ pose theo trạng thái buffer thay vì ngoại suy. Bản ghi sai epoch bị từ chối, còn hai mẫu khác segment tạo `DISCONTINUITY` và giữ phía trái tới mốc phải. Các nhánh này được kiểm thử trong chương trình, không phải cơ chế tự phục hồi kết nối.

### 8.2. Ba danh sách không được đánh đồng

- `logical`: mọi snapshot mà lịch lý tưởng yêu cầu. Nó là vết kiểm thử toán học, giữ tối đa 50 bản ghi trong các cấu hình của ca này.
- `emitted`: mỗi lần phục vụ, chỉ giữ snapshot mới nhất của lô đến hạn. `atQ` là lúc phục vụ; `record.sendQ` là deadline lý tưởng. Chúng có thể khác nhau.
- `baselinePackets`: biến **`logical` của lịch chuẩn** thành các lượt đến trong bộ nhớ bằng độ trễ lặp `[10, 25, 5, 15] ms`. Không nối nó với `emitted` rồi tuyên bố đã đo tác động gộp gửi.

Vì vậy, thí nghiệm phục vụ 15 Hz chứng minh quy tắc gộp và tính bất biến của luật. Thí nghiệm nội suy dùng một lịch đến riêng đã khai báo. Muốn đánh giá hình ảnh của chính chiến lược gộp, phải dựng lịch đến từ `emitted.atQ`, chạy lại và báo riêng; ví dụ chưa thực hiện bước đó.

### 8.3. Snapshot có hai mốc và một đoạn chuyển động

`tick` và `stampQ` định danh **thời điểm trạng thái nguồn**; `seq` định danh cơ hội snapshot; `sendQ` ghi deadline snapshot lý tưởng. Với `50/20 Hz`, `seq = 1` lấy tick 2 ở 40 ms, dù deadline gửi là 50 ms.

`epoch = 1` là phiên cố định của ca học. Bộ đệm này từ chối epoch khác; nó chưa cài thao tác đổi phiên. `segment` đánh dấu đoạn cho phép nội suy. Khi xe được đặt lại vị trí tức thời, có thể bắt đầu segment mới và giữ bên trái cho tới timestamp bên phải, thay vì vẽ xe trượt qua cả luống cây.

`validSnapshot()` chỉ kiểm tra một số trường, khoảng và quan hệ thời gian của object trong bộ nhớ. Nó **không** xác thực nguồn, không gắn danh tính kết nối, không giải quyết truyền tải, không kiểm chứng toàn bộ luật `watered`, cũng không làm object tùy ý trở nên an toàn để đưa vào hệ thống thực.

### 8.4. Chạy chương trình

Đặt toàn bộ khối JavaScript sau vào một file do bạn tạo để học, rồi chạy bằng Node.js có hỗ trợ `Array.prototype.at` (ví dụ Node.js 20 trở lên). Chương trình không cần package, socket, trình duyệt, timer, renderer hay quyền mạng. Dữ liệu chỉ nằm trong RAM; không ghi file.

Các hàm assertion ở cuối là một phần của ví dụ. Khi một điều kiện sai, chương trình ném lỗi thay vì tiếp tục in một “kết quả tốt”. Các tần suất frame dưới đây là lịch thăm dò được tạo bằng số nguyên, **không phải FPS đo từ thiết bị**.

```javascript
"use strict";
// Model only: no socket, timer, renderer or engine.
const Q = 6000; // exact integer quanta per synthetic second
const H = Q;    // inspect the closed endpoint: 0 < t <= H
let checks = 0;
function ok(v, label = "assert") {
  checks++;
  if (!v) throw new Error(label);
}
function eq(a, b, label = "equal") {
  ok(JSON.stringify(a) === JSON.stringify(b), label);
}
function near(a, b, eps = 1e-9) {
  ok(Math.abs(a - b) <= eps, "near");
}
function integer(v, lo, hi, label) {
  if (!Number.isSafeInteger(v) || v < lo || v > hi)
    throw new Error(label);
  return v;
}
function rate(v, label) { return integer(v, 1, 240, label); }
function due(i, hz) { return Math.ceil(i * Q / hz); }
function frames(hz, horizon = H) {
  rate(hz, "frame rate"); integer(horizon, 1, H, "horizon");
  const a = [];
  for (let i = 1; due(i, hz) <= horizon; i++) a.push(due(i, hz));
  if (a.at(-1) !== horizon) a.push(horizon);
  return a;
}
function command(tick) {
  return tick <= 20 ? 1 : tick <= 30 ? 0 : -1;
}
function initial() { return {tick: 0, xMM: 0, watered: 0}; }
function step(s) {
  const tick = s.tick + 1;
  return {
    tick, xMM: s.xMM + 10 * command(tick),
    watered: s.watered + (tick % 10 === 0 ? 1 : 0)
  };
}
function quantizeMM(x, binMM) { return Math.round(x / binMM) * binMM; }

class ServerPlan {
  constructor(simHz = 50, sendHz = 20, binMM = 7) {
    rate(simHz, "simHz"); rate(sendHz, "sendHz");
    if (simHz !== 50) throw new Error("this toy's motion contract is 50 Hz");
    if (sendHz > simHz) throw new Error("sendHz must not exceed simHz here");
    integer(binMM, 1, 100, "binMM");
    this.simHz = simHz; this.sendHz = sendHz; this.binMM = binMM;
    this.nowQ = 0; this.tick = 0; this.sendIndex = 1;
    this.state = initial(); this.logical = [];
    this.emitted = []; this.halted = false;
  }
  advance(nowQ, maxTicks = 8) {
    integer(nowQ, this.nowQ, H, "monotonic nowQ");
    integer(maxTicks, 1, 1000, "maxTicks");
    if (this.halted) return {status: "HALTED"};
    const ticksDue = Math.floor(nowQ * this.simHz / Q) - this.tick;
    if (ticksDue > maxTicks) {
      this.halted = true;
      return {status: "OVERLOAD", ticksDue};
    }
    const batch = [];
    while (true) {
      const tq = due(this.tick + 1, this.simHz);
      const sq = due(this.sendIndex, this.sendHz);
      const nextQ = Math.min(tq, sq);
      if (nextQ > nowQ) break;
      // Tie: commit tick before capturing that boundary's snapshot.
      if (tq <= sq) {
        this.state = step(this.state);
        this.tick++;
      } else {
        const s = this.state;
        const record = Object.freeze({
          epoch: 1, seq: this.sendIndex, simHz: this.simHz,
          tick: s.tick, stampQ: due(s.tick, this.simHz),
          sendQ: sq, xMM: quantizeMM(s.xMM, this.binMM),
          watered: s.watered, segment: 1
        });
        this.logical.push(record); batch.push(record);
        this.sendIndex++;
      }
    }
    // This is an explicit newest-state policy, not replay of all old sends.
    if (batch.length)
      this.emitted.push(Object.freeze({atQ: nowQ, record: batch.at(-1)}));
    this.nowQ = nowQ;
    return {status: "OK", logicalDue: batch.length, ticksDue};
  }
}
function runPlan(boundaries, sendHz = 20) {
  const p = new ServerPlan(50, sendHz);
  for (const q of boundaries) {
    const r = p.advance(q);
    if (r.status !== "OK") throw new Error(r.status);
  }
  return p;
}
function baselinePackets(plan) {
  // Consume the ideal logical plan, not the coalesced emitted list.
  // All stamps/arrival/frame times intentionally share one synthetic clock.
  const jitter = [60, 150, 30, 90]; // 10, 25, 5, 15 ms
  return plan.logical.map((s, i) => Object.freeze({
    atQ: s.sendQ + jitter[i % jitter.length], s
  })).sort((a, b) => a.atQ - b.atQ || a.s.seq - b.s.seq);
}
function validSnapshot(s) {
  if (!s || s.epoch !== 1 || s.simHz !== 50) return false;
  for (const k of ["seq", "tick", "stampQ", "sendQ", "watered", "segment"])
    if (!Number.isSafeInteger(s[k]) || s[k] < 0) return false;
  return s.seq <= 1000 && s.tick <= 50 && s.segment >= 1 &&
    s.stampQ === due(s.tick, 50) &&
    s.sendQ >= s.stampQ && s.sendQ <= H &&
    Number.isSafeInteger(s.xMM) && Math.abs(s.xMM) <= 10000 &&
    s.watered <= 5;
}
class SnapshotBuffer {
  constructor(capacity = 32) {
    integer(capacity, 2, 64, "capacity");
    this.capacity = capacity; this.items = [];
  }
  receive(s) {
    if (!validSnapshot(s)) return "INVALID";
    const sameSeq = this.items.find(v => v.seq === s.seq);
    if (sameSeq)
      return JSON.stringify(sameSeq) === JSON.stringify(s) ? "DUP" : "CONFLICT";
    const sameStamp = this.items.find(v => v.stampQ === s.stampQ);
    if (sameStamp) return "CONFLICT";
    if (this.items.length === this.capacity && s.stampQ < this.items[0].stampQ)
      return "TOO_OLD";
    const copy = Object.freeze({...s}); // caller cannot mutate accepted history
    const next = [...this.items, copy].sort((a, b) => a.stampQ - b.stampQ);
    if (next.length > this.capacity) next.shift();
    this.items = next;
    return "OK";
  }
  sample(targetQ) {
    if (!Number.isSafeInteger(targetQ)) throw new Error("integer target");
    const a = this.items;
    if (!a.length || targetQ < 0) return {status: "STARTUP", xMM: null};
    const first = a[0], last = a.at(-1);
    if (targetQ < first.stampQ)
      return {status: "PREROLL", xMM: first.xMM, from: first.tick};
    if (targetQ > last.stampQ)
      return {status: "STARVED", xMM: last.xMM, from: last.tick};
    const exact = a.find(s => s.stampQ === targetQ);
    if (exact) return {status: "EXACT", xMM: exact.xMM, from: exact.tick};
    for (let i = 1; i < a.length; i++) {
      const left = a[i - 1], right = a[i];
      if (left.stampQ < targetQ && targetQ < right.stampQ) {
        if (left.segment !== right.segment)
          return {status: "DISCONTINUITY", xMM: left.xMM, from: left.tick};
        const alpha = (targetQ - left.stampQ) / (right.stampQ - left.stampQ);
        return {status: "LERP",
          xMM: left.xMM + (right.xMM - left.xMM) * alpha,
          from: left.tick, to: right.tick, alpha};
      }
    }
    throw new Error("unreachable sample branch");
  }
}
function view(plan, frameQs, delayQ = 900) {
  integer(delayQ, 0, H, "delayQ");
  const packets = baselinePackets(plan), b = new SnapshotBuffer();
  let i = 0; const samples = [];
  for (const frameQ of frameQs) {
    while (i < packets.length && packets[i].atQ <= frameQ) {
      if (b.receive(packets[i++].s) !== "OK") throw new Error("receive");
    }
    const sample = b.sample(frameQ - delayQ);
    samples.push({frameQ, ...sample});
  }
  return {samples, bufferSize: b.items.length, received: i};
}
function stats(samples) {
  const c = {};
  for (const s of samples) c[s.status] = (c[s.status] || 0) + 1;
  return c;
}

// One second, with a micro-schedule that never coalesces two logical sends.
const base = runPlan(Array.from({length: H}, (_, i) => i + 1));
eq(base.state, {tick: 50, xMM: 0, watered: 5}, "authority");
eq(base.logical.length, 20); eq(base.emitted.length, 20);
eq(base.logical.slice(0, 4).map(s => s.tick), [2, 5, 7, 10]);
eq(base.logical.slice(0, 4).map(s => s.stampQ), [240, 600, 840, 1200]);
eq(base.logical.slice(0, 4).map(s => s.sendQ), [300, 600, 900, 1200]);

// Service-frame grouping changes emission batching, not the logical history.
for (const hz of [15, 24, 30, 50, 60, 75, 90, 120, 144, 240]) {
  const p = runPlan(frames(hz));
  eq(p.state, base.state, "same authority");
  eq(p.logical, base.logical, "same logical plan");
  ok(p.emitted.length <= p.logical.length, "coalesced bound");
}
const slow = runPlan(frames(15));
eq(slow.emitted.length, 15);
const overloaded = new ServerPlan();
const before = JSON.stringify(overloaded.state);
eq(overloaded.advance(1200, 8), {status: "OVERLOAD", ticksDue: 10});
eq(JSON.stringify(overloaded.state), before);
eq(overloaded.logical.length, 0);
eq(overloaded.advance(1200), {status: "HALTED"});

// Changing send rate does not alter the 50-tick state.
for (const hz of [10, 20, 25, 30, 40, 50]) {
  const p = runPlan(frames(120), hz);
  eq(p.state, base.state);
  eq(p.logical.length, hz);
  for (const s of p.logical) {
    ok(s.stampQ <= s.sendQ);
    ok(s.sendQ - s.stampQ < Q / 50);
  }
}
for (let x = -999; x <= 999; x++) {
  ok(Math.abs(quantizeMM(x, 7) - x) <= 3.5, "quantization bound");
}

// Reordered arrivals, duplicates, invalid data and mutation isolation.
const b = new SnapshotBuffer(3);
eq(b.receive(base.logical[2]), "OK");
eq(b.receive(base.logical[0]), "OK");
eq(b.receive(base.logical[1]), "OK");
eq(b.items.map(s => s.tick), [2, 5, 7]);
eq(b.receive(base.logical[1]), "DUP");
const saved = JSON.stringify(b.items);
eq(b.receive({...base.logical[1], xMM: 999}), "CONFLICT");
eq(b.receive({...base.logical[3], epoch: 2}), "INVALID");
eq(b.receive({...base.logical[3], stampQ: 1}), "INVALID");
eq(JSON.stringify(b.items), saved, "rejections atomic");
eq(b.receive(base.logical[3]), "OK");
eq(b.items.map(s => s.tick), [5, 7, 10]);
eq(b.receive(base.logical[0]), "TOO_OLD");
eq(b.sample(600), {status: "EXACT", xMM: 49, from: 5});
const mid = b.sample(720);
eq(mid.status, "LERP"); near(mid.alpha, 0.5); near(mid.xMM, 59.5);
eq(b.sample(1300).status, "STARVED");
eq(b.sample(0).status, "PREROLL");
eq(b.sample(-1).status, "STARTUP");
const isolated = new SnapshotBuffer();
const mutable = {...base.logical[0]};
eq(isolated.receive(mutable), "OK"); mutable.xMM = 999;
eq(isolated.items[0].xMM, 21);
const cut = new SnapshotBuffer();
eq(cut.receive(base.logical[0]), "OK");
eq(cut.receive({...base.logical[1], segment: 2}), "OK");
eq(cut.sample(420).status, "DISCONTINUITY");
eq(cut.sample(600).status, "EXACT");

// Same observation timestamp yields same presentation despite frame frequency.
for (const hz of [30, 60, 75, 120, 144]) {
  const dense = frames(hz);
  const common = [...new Set([...dense, 3000])].sort((a, b) => a - b);
  const r = view(base, common);
  const one = view(base, [3000]);
  eq(r.samples.find(s => s.frameQ === 3000), one.samples[0]);
  eq(r.received, 19); ok(r.bufferSize <= 32);
}
const rendered = view(base, frames(120));
eq(rendered.samples.length, 120);
const output = {
  unit: "6000 synthetic quanta/second",
  authority: base.state,
  firstSnapshotTicks: base.logical.slice(0, 4).map(s => s.tick),
  logicalSends: base.logical.length,
  emittedAt15ServiceHz: slow.emitted.length,
  render120: stats(rendered.samples),
  at500ms: rendered.samples.find(s => s.frameQ === 3000),
  bufferAt1s: {received: rendered.received, size: rendered.bufferSize},
  checks
};
console.log(JSON.stringify(output, null, 2));

```

Đầu ra khi mọi assertion đạt:

```json
{
  "unit": "6000 synthetic quanta/second",
  "authority": {
    "tick": 50,
    "xMM": 0,
    "watered": 5
  },
  "firstSnapshotTicks": [
    2,
    5,
    7,
    10
  ],
  "logicalSends": 20,
  "emittedAt15ServiceHz": 15,
  "render120": {
    "STARTUP": 17,
    "PREROLL": 5,
    "LERP": 90,
    "EXACT": 8
  },
  "at500ms": {
    "frameQ": 3000,
    "status": "LERP",
    "xMM": 173.83333333333334,
    "from": 17,
    "to": 20,
    "alpha": 0.16666666666666666
  },
  "bufferAt1s": {
    "received": 19,
    "size": 19
  },
  "checks": 2443
}
```

### 8.5. Đọc kết quả mà không kết luận quá mức

Các số quan trọng:

1. `authority.tick = 50`, `watered = 5` xác nhận luật đã chạy đúng 50 bước, không bị render chạy thêm.
2. `firstSnapshotTicks = [2, 5, 7, 10]` xác nhận hai lịch không cần có cùng tần suất hay tỉ lệ nguyên.
3. `logicalSends = 20`, còn `emittedAt15ServiceHz = 15`: 20 cơ hội lý tưởng không bắt buộc trở thành 20 lượt phát khi callback thực tế được nhóm và chính sách chỉ chọn mới nhất.
4. `STARTUP + PREROLL + LERP + EXACT = 17 + 5 + 90 + 8 = 120` đếm các lần lấy pose trên lịch 120 Hz. Nó không đo frame GPU hay màn hình.
5. Tại frame 500 ms, target là 350 ms. Hai trạng thái nguồn là tick 17 tại 340 ms và tick 20 tại 400 ms. Sau lượng tử hóa, chúng là 168 mm và 203 mm:

\[
\alpha=\frac{350-340}{400-340}=\frac16,
\qquad x=168+(203-168)\frac16=173{,}833\ldots\text{ mm}.
\]

Tại thời gian nguồn 500 ms, authority đang đứng ở 200 mm. Pose 173,833 mm không phải authority bị lùi hay mất lệnh: nó trình bày quá khứ đã chọn, kèm lượng tử hóa. Khi so sai số, phải so các giá trị ở **cùng thời điểm nguồn**, không so hai mốc khác nhau rồi gán toàn bộ chênh lệch cho mạng.

Snapshot cuối cùng có deadline 1.000 ms, độ trễ tổng hợp 15 ms nên đến lúc 1.015 ms. Khoảng quan sát dừng ở 1.000 ms mới nhận 19 bản ghi. Đây là bản ghi **chưa đến**, không phải bằng chứng thất lạc. Baseline không có nhánh mất bản ghi.

### 8.6. Các kiểm thử bảo vệ điều gì?

| Nhóm kiểm thử có trong code | Điều kiện được bảo vệ | Không chứng minh |
|---|---|---|
| Phục vụ theo 15, 24, 30, 50, 60, 75, 90, 120, 144, 240 Hz | Cùng authority và lịch `logical` trong một giây, nếu không quá tải | Callback engine thực có lịch tương tự |
| Gửi 10, 20, 25, 30, 40, 50 Hz | Thay nhịp snapshot không đổi luật 50 tick | Mọi cấu hình đều có cùng độ mượt hoặc băng thông |
| Lấy pose ở 30, 60, 75, 120, 144 Hz | Cùng timestamp quan sát, cùng lịch sử khả dụng thì cùng pose | Các chuỗi frame có cùng số mẫu hoặc cùng ảnh trên màn hình |
| Đến theo thứ tự 3, 1, 2 | Bộ đệm xếp theo timestamp nguồn, không theo lần đến | Baseline jitter tự tạo ra đảo thứ tự |
| Trùng, xung đột, sai epoch, sai timestamp | Nhánh từ chối không đổi lịch sử đang giữ | Có cơ chế xác thực hay chống gian lận |
| Sửa object sau `receive()` | Bản sao đã chấp nhận không bị sửa theo object đầu vào | Mọi cấu trúc lồng nhau đều được deep-copy |
| Quét tọa độ nguyên −999 đến 999 mm | Làm tròn ô 7 mm không vượt 3,5 mm trong tập kiểm tra; có lập luận bound riêng | Sai số hình ảnh tổng cộng luôn dưới 3,5 mm |
| Quá tải 200 ms, giới hạn 8 tick | Báo cần 10 tick, giữ nguyên trạng thái và không tạo lịch sử giả | Mô hình đã có cơ chế phục hồi |
| Thiếu mẫu tương lai và đổi segment | Không ngoại suy; không nội suy xuyên gián đoạn | Chính sách giữ pose phù hợp mọi trò chơi |

`checks = 2443` là số assertion đã thực hiện trong lần chạy khối code này. Nhiều assertion thuộc quét lượng tử hóa. Số lượng assertion không thay thế độ phủ tình huống, kiểm chứng engine hay thử trải nghiệm chơi.

### 8.7. Giới hạn có chủ ý của cấu trúc dữ liệu

Các lớp là bộ khung giảng dạy, không phải thư viện mạng:

- `ServerPlan` giữ vết `logical` và `emitted` của một giây để so sánh. Một phiên dài cần giới hạn hoặc ghi số liệu theo cửa sổ, không nối mảng vô hạn.
- `view()` nhận danh sách frame tăng dần do chính hàm tạo lịch của bài cung cấp. Nó chưa cung cấp API nhập timestamp tùy ý, reset timeline hoặc phát lại ngược.
- Kiểm tra trùng dùng biểu diễn JSON trong cửa sổ còn giữ. Hai object có cùng ý nghĩa nhưng thứ tự khóa khác có thể bị xem là xung đột. Nếu thiết kế schema thực, hãy so các trường chuẩn hóa cần thiết và quy định rõ danh tính.
- Bản sao snapshot hiện chỉ chứa trường vô hướng. Nếu bổ sung mảng hay object con, sao chép nông không đủ để bảo đảm lịch sử bất biến.
- Sau khi bản ghi cũ bị loại, không còn lịch sử đầy đủ để chứng minh “đã thấy đúng một lần”. Bộ đệm không có tập dedup tăng vô hạn và không đưa ra bảo đảm exactly-once.
- Trường `epoch` chỉ nhận giá trị 1. Chuyển phiên phải là thao tác rõ ràng, xóa lịch sử và tái thiết lập ánh xạ thời gian; không lặng lẽ sửa epoch của bản ghi cũ.
- `sendHz <= simHz` là ràng buộc của ví dụ. Một hệ thống khác có thể gửi heartbeat nhanh hơn tick, nhưng không được giả vờ heartbeat chứa trạng thái mô phỏng mới.
- Không đổi `simHz` thành 60 bằng cách xóa guard. Luật `10 mm/tick` và lệnh theo tick đang được định nghĩa cho 50 Hz. Muốn so tốc độ mô phỏng khác, phải định nghĩa vận tốc theo giây, lịch lệnh theo thời gian và kiểm tra lại luật.

## 9. Đưa ý tưởng vào vòng lặp engine mà không chạy hai mô phỏng

Tách **vị trí dữ liệu** trước khi chọn callback:

1. Một owner ghi trạng thái luật ở bước mô phỏng được chọn.
2. Nhánh chuẩn bị snapshot chỉ đọc bản commit hoàn chỉnh, chép thành record có tick và timestamp nguồn.
3. Nhánh nhận dữ liệu chỉ bổ sung lịch sử trình bày sau kiểm tra; không chạy lại luật tưới.
4. Nhánh frame lấy pose từ lịch sử và ghi vào đối tượng hiển thị riêng. Không trả pose đã lượng tử hóa về authority.
5. Khi pause, mất trọng tâm cửa sổ, đổi cảnh hoặc tiếp tục sau hitch, áp dụng chính sách timeline đã khai báo; không tự coi thời gian đã trôi là mọi tick đều đã hoàn tất.
6. Đo từng nhánh bằng dữ liệu của build và nền tảng mục tiêu, rồi thay tham số dựa trên số liệu đó.

Trong Godot, tài liệu phân biệt `_process(delta)` theo frame và `_physics_process(delta)` theo bước vật lý. Nếu dùng nội suy vật lý sẵn có, phải xác định dữ liệu nào đã được engine nội suy, tránh lọc thêm một lần chỉ vì nhìn thấy hai callback. Đây là cách đối chiếu trách nhiệm, không phải chỉ dẫn cài đồng thời hai vòng mô phỏng. [Godot: Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html), [Godot: Physics Interpolation Introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html).

Trong Unity, `FixedUpdate` và network tick của một package không đồng nghĩa mặc định với nhau. Với Netcode for GameObjects 2.4, tài liệu mô tả network tick là lúc thu thập thay đổi `NetworkVariable` để gửi, và có sự kiện tick riêng. Cần kiểm tra phiên bản, cấu hình và thứ tự cập nhật của dự án, chứ không nối một lệnh tiến luật vào cả hai callback. [Unity NGO 2.4: NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/advanced-topics/networktime-ticks.html).

Trên web, callback `requestAnimationFrame` cung cấp thời điểm để tính trình bày; không lấy số lần callback làm số tick authority. Lớp lịch logic phải biết đã commit tick nào và giới hạn bắt kịp ra sao, thay vì kỳ vọng callback luôn đúng 8,333 ms. [WHATWG HTML: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames).

Đo latency trong một hệ thống thật còn cần giải quyết đồng hồ và định nghĩa mốc. Đồng hồ đơn điệu cục bộ giúp đo khoảng thời gian trên cùng timeline, không tự cho phép lấy `now` máy A trừ `now` máy B. Ca học cố ý loại bỏ bài toán đồng bộ đồng hồ để bạn nhìn rõ ba nhịp trước.

## Lỗi thường gặp và cách sửa

| Dấu hiệu hoặc lựa chọn sai | Nguyên nhân | Cách khắc phục và phép kiểm tra |
|---|---|---|
| Xe đi nhanh hơn trên màn hình 120 Hz | Tiến luật mỗi frame, mỗi lần cộng một quãng cố định | Chỉ một bước mô phỏng được quyền ghi luật; đổi lịch frame 30/120 Hz và so trạng thái cuối |
| Chạy luật 50 lần rồi lại 20 lần khi gửi | Nhầm callback mạng là owner mô phỏng thứ hai | Nhánh gửi chỉ chụp bản commit; đếm số lần `step()` đúng 50 |
| Gắn timestamp 50 ms cho trạng thái tick 2 | Dùng deadline gửi thay timestamp nguồn 40 ms | Ghi riêng `stampQ`, `sendQ`, thời điểm phục vụ và đến; kiểm tra `stampQ <= sendQ` |
| Nội suy 50/20 Hz theo khoảng 50 ms cố định | Bỏ qua timestamp nguồn 40–100–140–200 ms | Tìm cặp kẹp target và chia cho khoảng timestamp thực của cặp đó |
| Tăng FPS rồi chờ bản tin đến nhiều hơn | Trộn số lần lấy mẫu với số lần lịch sử được cập nhật | Ghi hai bộ đếm riêng; giữ cùng lịch đến khi so render |
| Lấy `lerp(current, newest, 0.1)` mỗi frame | Hệ số theo frame làm kết quả phụ thuộc số lần gọi | Dùng target time và hai timestamp; kiểm tra cùng mốc 500 ms ở nhiều lịch frame |
| Gửi dồn mọi snapshot sau hitch | Không có chính sách bỏ snapshot trạng thái đã cũ | Chọn gộp mới nhất nếu ngữ nghĩa cho phép; ghi số snapshot bị gộp, không áp dụng cho sự kiện bắt buộc |
| Tăng tick bằng số bước cần chạy dù không tính luật | Cố làm bộ đếm trông “bắt kịp” | Giữ tick cuối đã commit; báo overload và chọn phục hồi riêng |
| Nhãn `STARVED` nhưng vẫn tính alpha lớn hơn 1 | Ngoại suy vô tình | Tách nhánh hết cặp; mẫu này giữ cuối và báo trạng thái, không dự đoán |
| Xe trượt ngang cảnh sau đặt lại vị trí | Nội suy xuyên hai trạng thái không liên tục | Tách segment/teleport; chỉ chuyển hẳn khi tới mốc mới theo chính sách |
| Số lượt tưới thành 2,4 | Nội suy một trường rời rạc như tọa độ | Chọn trạng thái rời rạc theo mốc/ngữ nghĩa, không dùng lerp cho bộ đếm |
| Authority lệch dần sau nhiều lần gửi | Ghi giá trị lượng tử hóa quay lại luật | Lượng tử hóa bản sao; so authority khi đổi ô lượng tử hóa |
| Mảng lịch sử tăng liên tục | Không có giới hạn phiên/cửa sổ | Chọn capacity hữu hạn, kiểm tra loại cũ; không giữ mọi seq mãi |
| Thấy 19 bản ghi rồi báo mất 1 | Chưa xét thời hạn quan sát và lịch đến | Đối chiếu bản cuối đến 1.015 ms trong ca chỉ quan sát tới 1.000 ms |
| Báo “20 Hz = 20 packet/giây” | Nhầm cơ hội ứng dụng với đơn vị truyền tải | Gọi đúng tên counter; packet/byte thật phải đo ở lớp thực sự quản lý chúng |

Tăng mọi tần suất là cách sửa có chi phí nhưng không chắc đúng nguyên nhân. Hãy chỉ ra mốc hoặc owner sai, tạo ca tối thiểu làm lỗi lộ ra, rồi mới đổi tham số.

## Bài thực hành

Mỗi bài có đủ dữ kiện riêng, không cộng kết quả bài trước vào bài sau. Viết dự đoán trước khi mở phần đối chiếu. Nếu viết kiểm thử, ưu tiên kiểm tra trạng thái và bất biến thay vì chỉ so dòng log.

### Bài 1. Lập lịch trước, đếm sau

**Dữ kiện:** mô phỏng 50 Hz; cơ hội snapshot 20 Hz; cả hai bắt đầu từ gốc 0 nhưng không có snapshot tại 0. Tại biên trùng nhau, mô phỏng được commit trước snapshot. Xét `0 < t <= 200 ms`. Snapshot chỉ dùng tick hoàn tất gần nhất.

**Yêu cầu:**

1. Lập bảng bốn cơ hội snapshot với deadline gửi, số tick nguồn, timestamp nguồn và tuổi nguồn ở deadline.
2. Tính ba khoảng liên tiếp giữa timestamp nguồn.
3. Giải thích vì sao không thể luôn lấy mẫu nội suy bằng mẫu số 50 ms.

<details>
<summary>Tự đối chiếu bài 1</summary>

Bước mô phỏng là 20 ms, bước snapshot là 50 ms:

| Deadline | Tick nguồn | Timestamp nguồn | Tuổi nguồn tại deadline |
|---:|---:|---:|---:|
| 50 ms | 2 | 40 ms | 10 ms |
| 100 ms | 5 | 100 ms | 0 ms |
| 150 ms | 7 | 140 ms | 10 ms |
| 200 ms | 10 | 200 ms | 0 ms |

Có 10 tick mô phỏng và 4 snapshot trong khoảng đếm. Khoảng timestamp nguồn là 60, 40, 60 ms. Nhịp gửi đều 50 ms không làm thời gian trạng thái nguồn cách đều 50 ms. Với hai endpoint nguồn 40 và 100 ms, target 70 ms có `alpha = (70−40)/(100−40) = 0,5`, không phải 0,6.

Lỗi thiếu tick 5 tại mốc 100 ms thường cho thấy thứ tự cùng biên đang là chụp trước rồi mới commit, khác hợp đồng đề bài.

</details>

### Bài 2. Frame phục vụ chậm khác mô phỏng chạy chậm như thế nào?

**Dữ kiện:** xe bắt đầu `tick=0, x=0 mm, watered=0`; mô phỏng 50 Hz, mỗi tick tiến hoặc lùi 10 mm; tick 1–20 tiến, 21–30 đứng, 31–50 lùi; mỗi tick chia hết cho 10 tăng `watered` một đơn vị. Có 20 cơ hội snapshot trong `0 < t <= 1 s`. Lịch phục vụ có 15 biên `ceil(i × 6000 / 15)` q, `i=1..15`. Mỗi lần phục vụ giữ tối đa snapshot mới nhất của lô và cho phép bắt kịp tối đa 8 tick.

**Yêu cầu:**

1. Nêu trạng thái cuối, số snapshot `logical` và số lượt `emitted`.
2. Thay lịch dựng pose từ 30 thành 120 mẫu/giây có làm thay ba số trên không?
3. Trong một ca **mới độc lập**, lần phục vụ đầu tiên diễn ra tại 200 ms. Theo chính sách overload của bài, trạng thái và lịch snapshot phải ra sao?

<details>
<summary>Tự đối chiếu bài 2</summary>

Sau một giây, `{tick:50, xMM:0, watered:5}`; có 20 cơ hội logic. Mỗi khoảng phục vụ dài khoảng 66,667 ms chứa ít nhất một cơ hội 50 ms, nên cả 15 lần đều phát đúng một record mới nhất: `emitted.length = 15`.

Thay lịch dựng pose không thay authority, `logical` hay `emitted`, vì nhánh trình bày không tiến luật hoặc phục vụ server.

Ca mới tại 200 ms cần 10 tick. Vì `10 > 8`, lần gọi trả `OVERLOAD`, `ticksDue=10`, giữ `{tick:0, xMM:0, watered:0}` và hai lịch vẫn rỗng. Đối tượng chuyển sang `halted`; gọi lại không tự chạy bù. Thực hiện 8 tick rồi tự nhảy số tick lên 10 là sai hợp đồng này. Một hệ thống khác có thể chọn chính sách khác, nhưng phải khai báo và kiểm tra riêng.

</details>

### Bài 3. Nội suy, đói mẫu và gián đoạn

**Dữ kiện:** một buffer có hai snapshot hợp lệ, cùng phiên và cùng segment:

| Snapshot | Tick | Timestamp nguồn | `xMM` |
|---|---:|---:|---:|
| A | 5 | 600 q = 100 ms | 49 |
| B | 7 | 840 q = 140 ms | 70 |

Quy tắc là nội suy khi target nằm giữa hai mốc; giữ cuối nếu target mới hơn cuối; giữ trái nếu cặp khác segment.

**Yêu cầu:** tính kết quả và nhãn trạng thái khi target lần lượt là 720 q, 900 q. Sau đó xét riêng ca B mang segment mới: target 720 q và 840 q cho kết quả gì?

<details>
<summary>Tự đối chiếu bài 3</summary>

- 720 q nằm giữa 600 và 840. `alpha=(720−600)/(840−600)=0,5`, `x=49+(70−49)×0,5=59,5 mm`, nhãn `LERP`.
- 900 q mới hơn 840 q. Nhãn `STARVED`, giữ 70 mm; không tính alpha 1,25 để đi tiếp.
- Khi A và B khác segment, target 720 q trả `DISCONTINUITY`, giữ 49 mm.
- Đúng 840 q trả `EXACT`, lấy 70 mm. Tới chính mốc bên phải thì không còn phép nội suy xuyên đoạn.

Không có câu nào cho phép tiến luật tưới hay sửa tọa độ authority.

</details>

### Bài 4. Sai số lượng tử hóa có được cộng vào luật không?

**Dữ kiện:** chỉ bản sao tọa độ được mã hóa bằng `q(x)=round(x/7)×7`, đơn vị mm. Xét tọa độ nguyên `−10, 10, 11`. Xét thêm hai endpoint nguồn chưa lượng tử hóa là 10 và 30 mm; cần nội suy tại `alpha=0,25`. Không có gián đoạn chuyển động.

**Yêu cầu:**

1. Tính tọa độ đã lượng tử hóa và sai số có dấu của ba giá trị.
2. So nội suy trước lượng tử hóa với nội suy hai endpoint đã lượng tử hóa.
3. Cho bound sai số do **riêng bước lượng tử hóa endpoint** và nêu điều gì xảy ra nếu đổi ô thành 14 mm.
4. Có nên chép tọa độ đã lượng tử hóa về authority để “hai bên giống nhau” không?

<details>
<summary>Tự đối chiếu bài 4</summary>

| Tọa độ thật | Sau làm tròn ô 7 mm | Sai số có dấu |
|---:|---:|---:|
| −10 | −7 | +3 mm |
| 10 | 7 | −3 mm |
| 11 | 14 | +3 mm |

Nội suy nguồn: `10+(30−10)×0,25=15 mm`.

Hai endpoint đã làm tròn là 7 và 28 mm. Nội suy chúng: `7+(28−7)×0,25=12,25 mm`. Sai số là `−2,75 mm`.

Với alpha trong `[0,1]`, sai số kết hợp là `(1−alpha)eA+alpha eB`; mỗi endpoint không quá 3,5 mm nên trị tuyệt đối kết hợp cũng không quá 3,5 mm. Đổi ô thành 14 mm cho bound 7 mm. Đây không phải bound cho cắt góc, trễ trình bày hay sai ánh xạ đồng hồ.

Không ghi ngược. Authority phải giữ tọa độ theo luật gốc; việc biểu diễn bản sao không phải một bước luật chơi.

</details>

### Bài 5. Hai mốc “350 ms” có thể làm phép tính sai

**Dữ kiện:** ở frame 500 ms, client chọn độ lùi 150 ms trên cùng đồng hồ tổng hợp. Hai snapshot đã có trong lịch sử:

| Snapshot | Timestamp nguồn | Deadline gửi | `xMM` đã lượng tử hóa |
|---|---:|---:|---:|
| A | 340 ms | 350 ms | 168 |
| B | 400 ms | 400 ms | 203 |

Tại 500 ms, tọa độ authority hiện tại là 200 mm. Không có snapshot khác kẹp target.

**Yêu cầu:**

1. Tính target, alpha đúng và pose.
2. Nếu lấy deadline gửi làm timestamp nguồn, phép tính trả gì?
3. Một client lấy pose 30 lần/giây và client khác 120 lần/giây, cùng lịch sử tại mốc 500 ms, có nhất thiết trả pose khác không?
4. Pose khác 200 mm có đủ chứng minh luật mô phỏng sai không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Target là `500−150=350 ms`. Timestamp nguồn cho `alpha=(350−340)/(400−340)=1/6`. Pose là `168+35/6 = 173,833333… mm`.

Nếu dùng deadline gửi, target trùng nhầm mốc A là 350 ms, alpha bằng 0, trả 168 mm. Đã sai 5,833333… mm so với phép nội suy đúng của cùng hai endpoint, trước khi bàn tới các sai số khác.

Cùng target và lịch sử thì hai nhịp frame trả cùng pose. Chuỗi mẫu giữa các mốc có thể khác vì số frame khác.

Không thể dùng chênh lệch với 200 mm để kết luận mô phỏng sai: 200 mm thuộc thời gian nguồn 500 ms, còn pose cố ý biểu diễn thời gian nguồn 350 ms. Phải so cùng mốc và tách tác động lượng tử hóa.

</details>

### Bài 6. Lịch sử đến muộn và giới hạn cửa sổ

**Dữ kiện:** buffer capacity 3, nhận object hợp lệ cùng `epoch=1`, `simHz=50`, `segment=1`. Bốn bản ghi có dữ liệu:

| Tên | `seq` | `tick` | `stampQ` | `sendQ` | `xMM` | `watered` |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | 2 | 240 | 300 | 21 | 0 |
| B | 2 | 5 | 600 | 600 | 49 | 0 |
| C | 3 | 7 | 840 | 900 | 70 | 0 |
| D | 4 | 10 | 1200 | 1200 | 98 | 1 |

Nhận lần lượt C, A, B, rồi một bản sao B giữ nguyên thứ tự khóa; sau đó D, rồi A. Một ca xung đột riêng gửi B cùng `seq` nhưng `xMM=999`, khi B vẫn còn trong cửa sổ.

**Yêu cầu:**

1. Nêu thứ tự tick sau ba lần nhận đầu và sau khi nhận D.
2. Nêu kết quả cho B lặp, A đến lại quá cũ, B xung đột; các nhánh bị từ chối có được đổi buffer không?
3. Tại sao loại theo timestamp nguồn chứ không theo thứ tự callback?
4. Có thể dùng cấu trúc này để tuyên bố mọi sự kiện được thực hiện đúng một lần không?

<details>
<summary>Tự đối chiếu bài 6</summary>

Sau C, A, B, thứ tự tick là `[2,5,7]`. B lặp trả `DUP`, không thêm record. Sau D, buffer giữ `[5,7,10]`; A bị loại vì cũ nhất.

A đến lại lúc buffer đầy và mới nhất cửa sổ đã đi qua nó sẽ trả `TOO_OLD`. B sửa tọa độ trả `CONFLICT`. Cả hai không được thay lịch sử đang giữ. Việc nhận muộn không biến nguồn cũ thành trạng thái mới, nên dùng timestamp nguồn để sắp và giới hạn cửa sổ.

Không có bảo đảm exactly-once. Các bản ghi đã loại không còn trong danh sách dedup; đây cũng chỉ là trạng thái phục vụ hình ảnh, không phải cơ chế giao sự kiện luật. Việc gọi `sample()` nhiều lần không được tăng `watered` hoặc thực hiện lại tưới cây.

Một bài kiểm tra có giá trị là chụp trạng thái authority trước 20 lần `sample()`, gọi 20 lần rồi đối chiếu nguyên trạng. Không chỉ kiểm tra pose “trông có vẻ hợp lý”.

</details>

## Câu hỏi tự kiểm tra

Không cần chạy code để trả lời:

1. Màn hình 144 Hz có bắt buộc máy chủ mô phỏng 144 tick/s không?
2. Snapshot được chuẩn bị ở deadline 150 ms chứa tick 7 của mô phỏng 50 Hz. Timestamp nguồn là bao nhiêu?
3. Hai snapshot nguồn cách 60 ms, nhưng hai deadline gửi cách 50 ms. Alpha nên dùng khoảng nào?
4. Buffer có một bản ghi cuối ở 400 ms, target là 410 ms. Trong chính sách bài này có nội suy hợp lệ không?
5. Tăng buffer delay từ 100 lên 150 ms có thể đánh đổi điều gì?
6. Vì sao đếm object `logical` không đủ tính chi phí byte hoặc số packet?
7. Giới hạn 8 tick bắt kịp có cho phép tăng tick lên 10 mà chỉ chạy 8 lần luật không?
8. Một lần nhận snapshot có nên tăng lại số luống đã tưới không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Dựng hình chỉ lấy mẫu trình bày; tick là hợp đồng tiến luật và ngân sách riêng.
2. `7 × 20 = 140 ms`; 150 ms là deadline snapshot, không phải thời điểm trạng thái nguồn.
3. Khoảng timestamp nguồn 60 ms. Vị trí endpoint được định nghĩa ở hai mốc đó.
4. Không có cặp kẹp target; trả `STARVED` và giữ pose cuối, không ngoại suy trong ca này.
5. Có thêm thời gian chờ endpoint tương lai, nhưng hình biểu diễn quá khứ xa hơn. Không có bảo đảm hết đói mẫu; phải đánh giá lịch đến và trải nghiệm thực.
6. Object là vết logic trong RAM; chưa có serializer, header, gộp/phân mảnh hay transport. Chi phí thật nằm ngoài mô hình.
7. Không. Tick phải phản ánh bước luật đã commit; ca này dừng rõ ràng trước khi cập nhật.
8. Không. Snapshot mang bản sao kết quả, không phải lệnh thực thi lại sự kiện tưới.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị thời gian, gốc thời gian, epoch và khoảng đếm có bao gồm mốc 0 hay không.
- [ ] Chỉ một nhánh có quyền tiến luật; render và chuẩn bị snapshot chỉ đọc hoặc tạo bản sao.
- [ ] Tách timestamp nguồn, deadline lý tưởng, thời điểm phục vụ, thời điểm đến và frame timestamp.
- [ ] Có quy tắc khi tick/snapshot trùng biên; kiểm thử mốc 100 ms thay vì dựa thứ tự callback tình cờ.
- [ ] Không giả định tần suất gửi chia hết tần suất mô phỏng; tính alpha bằng timestamp nguồn thực.
- [ ] Giới hạn bắt kịp, bộ đệm và dữ liệu chẩn đoán; khai báo cách xử lý khi vượt giới hạn.
- [ ] Nêu rõ gộp mới nhất áp dụng cho trạng thái nào và không thay thế sự kiện nào.
- [ ] Tách `STARTUP`, `PREROLL`, `EXACT`, `LERP`, `STARVED` và gián đoạn.
- [ ] Không nội suy bộ đếm luật, định danh hoặc trạng thái rời rạc một cách máy móc.
- [ ] Chỉ lượng tử hóa bản sao, có bound và phép so ở cùng thời điểm nguồn.
- [ ] Thử đảo thứ tự, trùng, xung đột, đổi segment, quá tải, và bản ghi đến ngoài thời hạn quan sát.
- [ ] Kiểm tra cùng một mốc quan sát ở các lịch frame khác nhau cho cùng pose, cùng luật cho cùng trạng thái cuối.
- [ ] Không coi đồng hồ đơn điệu trên một máy là đồng hồ đã đồng bộ giữa nhiều máy.
- [ ] Khi chuyển engine hoặc phiên bản package, kiểm tra lại owner, callback, nội suy có sẵn và đơn vị cấu hình.
- [ ] Ghi rõ điều đã kiểm thử trong mô hình và điều chưa đo trên sản phẩm, thiết bị hoặc kết nối thật.

**Kết luận:** mô phỏng quyết định thế giới đã thay đổi ra sao; nhịp gửi quyết định lúc nào có cơ hội chia sẻ trạng thái đã có; dựng hình quyết định lấy mẫu lịch sử nào để trình bày. Ba nhịp có thể phối hợp nhưng không được thay nhau làm nhiệm vụ.

## Tài liệu tham khảo

Các tài liệu dưới đây hỗ trợ khái niệm và cách gọi của engine/API. Tham số nhà kính, lịch 6.000 q/s, ngưỡng 8 tick, ô 7 mm, delay 150 ms và toàn bộ kết quả số là lựa chọn của bài, **không** phải khuyến nghị cấu hình phổ quát từ các nguồn.

1. [Unity Netcode for GameObjects 2.4: Ticks and update rates](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/learn/ticks-and-update-rates.html). Đối chiếu sự khác biệt giữa tick mô phỏng, nhịp cập nhật trạng thái và chi phí khi đổi tần suất. Liên kết cố định nhánh package 2.4, không mặc định là bản mới nhất.
2. [Unity Netcode for GameObjects 2.4: NetworkTime and ticks](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/advanced-topics/networktime-ticks.html). Đối chiếu network time, server/local time và sự kiện network tick của package.
3. [Unity 6.0 Manual: Fixed updates](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-time-and-frame-rate/fixed-updates). Đối chiếu bước cố định, việc callback cố định được xử lý trong frame thực và giới hạn bắt kịp.
4. [Godot stable: Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html). Đối chiếu `_process`, `_physics_process` và `delta`. Nhánh `stable` có thể thay đổi theo phiên bản phát hành.
5. [Godot stable: Physics Interpolation Introduction](https://docs.godotengine.org/en/stable/tutorials/physics/interpolation/physics_interpolation_introduction.html). Đối chiếu cách hiển thị giữa các trạng thái vật lý; không đánh đồng nội suy vật lý trong máy với mọi thiết kế snapshot mạng.
6. [WHATWG HTML Living Standard: Animation frames](https://html.spec.whatwg.org/multipage/imagebitmap-and-animations.html#animation-frames). Đối chiếu callback animation frame và timestamp trên web; không suy ra một tần suất authority cố định từ API trình bày.
7. [W3C High Resolution Time Level 3](https://www.w3.org/TR/hr-time-3/). Đối chiếu monotonic clock và time origin. Trang được đối chiếu là bản Working Draft, không dùng sự tồn tại của đồng hồ cục bộ làm bằng chứng đồng bộ hai máy.

Khi đọc nguồn hoặc áp dụng vào dự án, giữ đúng phiên bản tài liệu cùng phiên bản engine/package đang dùng. Bài này không cài transport, đồng bộ đồng hồ, dự đoán client, reconciliation hay bảo đảm giao sự kiện.

