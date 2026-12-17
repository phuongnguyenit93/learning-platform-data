# Thiết kế âm thanh không gian 2D và 3D

> **Trọng tâm bài học:** Thiết kế nguồn âm 2D và 3D từ một hợp đồng listener, tọa độ và đơn vị có thể kiểm chứng, rồi tính riêng pan, suy giảm, hướng phát và vật cản. **Nguyên tắc cốt lõi:** Mỗi phép xử lý chỉ có một chủ sở hữu; kiểm thử số học chứng minh công thức của mô hình chứ không thay thế tích hợp backend, nghe thử tự nguyện hoặc thông tin bổ sung cho người không nghe âm thanh.

## Mục tiêu học tập

1. Phân biệt âm thanh không định vị, pan stereo 2D và nguồn âm 3D; chọn cách phù hợp với vai trò của tín hiệu.
2. Viết hợp đồng vị trí, đơn vị, trục và quyền sở hữu listener đủ rõ để camera đổi góc mà không gây đảo trái/phải.
3. Tính khoảng cách, phương tương đối và hệ số hai kênh cho một mô hình đơn giản, kể cả trường hợp nguồn trùng người nghe.
4. Kết hợp suy giảm khoảng cách, hướng phát và độ truyền qua vật cản mà không nhân suy giảm hai lần.
5. Thiết kế cập nhật có làm mượt, giới hạn phạm vi và hysteresis, đồng thời không làm mất tiến độ của âm thanh lặp.
6. Tách kiểm thử toán học khỏi kiểm tra engine, nghe thử, kiểm tra mono và đánh giá khả năng tiếp cận.

Một chuông gió bên lối đi, một vòi tưới phía sau nhà kính và một tiếng xác nhận trong bảng đồ nghề đều có thể dùng cùng định dạng tệp âm thanh. Chúng không nên có cùng cách định vị. Tiếng chuông cần gắn với một vật trong vườn; tiếng vòi tưới phải biến đổi khi người chơi đi quanh; tiếng xác nhận cần dễ nghe dù camera đang nhìn hướng nào. Bài học này xây dựng một hợp đồng rõ ràng giữa sự kiện trò chơi, vị trí người nghe và bộ dựng âm thanh, thay vì thử ngẫu nhiên các thanh trượt cho đến khi “có vẻ đúng”.

Đích đến là một bộ tính tham số không gian có thể kiểm thử độc lập bằng JavaScript và một kế hoạch tích hợp vào engine. Chương trình không tạo âm thanh, không mô phỏng tai người và không thay thế việc nghe thử trên thiết bị thật. Các số liệu của khu vườn là dữ liệu giảng dạy tự xây dựng, không phải kết quả đo một engine hay thiết bị.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết vector ba chiều, tích vô hướng, tích có hướng, hàm lượng giác cơ bản và cách chạy một chương trình Node.js. Không cần biết xử lý tín hiệu số chuyên sâu. “Gain” trong bài là hệ số nhân biên độ tuyến tính, không phải phần trăm cảm nhận âm lượng. Khi nói “nguồn mono”, bài nói tới một tín hiệu một kênh trước khi được phân bố sang đầu ra stereo.

## 2. Không gian âm thanh là một quyết định thiết kế

### 2.1. Ba câu hỏi trước khi đặt nguồn

Với mỗi sự kiện âm thanh, hãy hỏi:

- Người chơi cần biết **điều gì vừa xảy ra**?
- Họ có cần biết **nó xảy ra ở đâu** không?
- Thông tin này có cần còn dùng được khi không nghe rõ, chuyển sang mono hoặc tắt nhạc không?

Tiếng gió rộng khắp không nhất thiết phải phát từ một điểm nhỏ. Tiếng vòi nước cục bộ cần một vị trí hợp lý. Một dòng hướng dẫn quan trọng không nên biến mất chỉ vì nhân vật quay lưng với người nói. Chính sách này phải được ghi trước khi chọn node âm thanh.

| Tín hiệu trong vườn | Vai trò chính | Cách biểu diễn khởi đầu | Kênh thông tin bổ sung |
|---|---|---|---|
| Nhạc nền theo mùa | Tạo bầu không khí | Không định vị theo thế giới | Thanh âm lượng riêng |
| Chuông gió ở cổng | Nhận ra một địa điểm | Nguồn định vị tại cổng | Hình chuông chuyển động |
| Vòi tưới đang chạy | Báo thiết bị hoạt động | Nguồn cục bộ, có suy giảm | Đèn trạng thái và nước hiển thị |
| Bấm nút xác nhận trong túi đồ | Phản hồi thao tác | Không định vị, độ trễ thấp | Trạng thái nút thay đổi |
| Nhân vật hướng dẫn nói | Truyền nội dung | Có thể định vị nhưng ưu tiên rõ lời | Phụ đề có tên người nói |
| Gió bao quanh nhà kính | Phủ môi trường | Lớp ambience hoặc vùng | Không bắt buộc chỉ đúng một điểm |

Đây là các lựa chọn cho ví dụ, không phải quy định rằng mọi nhạc nền phải stereo hay mọi lời thoại phải không gian hóa. Một bài toán có thể dùng nhiều lớp: tiếng máy gốc gắn vào thiết bị, tiếng rung cộng hưởng gắn vào phòng, tín hiệu xác nhận tắt máy đi tới giao diện.

### 2.2. Ba mức độ không gian hóa

**Âm thanh không định vị** không sử dụng vị trí tương đối trong thế giới để quyết định trái/phải và xa/gần. Nó vẫn có thể là stereo. “2D” trong một thanh thiết lập engine đôi khi có nghĩa là không chịu xử lý không gian 3D, không có nghĩa là trò chơi chỉ dùng tọa độ hai chiều.

**Pan stereo 2D** phân bố tín hiệu sang trái/phải theo một quy tắc do dự án chọn. Nó có thể dùng vị trí ngang trên màn hình, tọa độ thế giới hoặc một thanh pan đặt tay. Các quy tắc đó không tương đương khi camera zoom, quay hoặc dịch chuyển.

**Nguồn âm 3D** dùng vị trí và hướng tương đối với người nghe. Một bộ dựng âm thanh có thể sử dụng khoảng cách, phương nguồn, đặc tính hướng phát và thuật toán không gian hóa. Có tọa độ 3D chưa bảo đảm rằng người nghe phân biệt được trước/sau hay cao/thấp trên mọi thiết bị.

Không gian đồ họa và không gian âm thanh vì thế có thể khác nhau có chủ đích. Trò chơi có đồ họa 3D vẫn thường cần âm thanh giao diện không định vị. Trò chơi đi cảnh 2D vẫn có thể dùng khoảng cách hai chiều trong thế giới để quyết định độ suy giảm.

### 2.3. Phạm vi của mô hình học tập

Mô hình dưới đây có:

- một listener cho một bản phối cá nhân;
- nguồn điểm mono;
- suy giảm khoảng cách tự chọn;
- pan hai kênh đơn giản;
- một hệ số truyền qua vật cản do hệ thống khác cung cấp;
- hướng phát hình nón tùy chọn;
- kiểm tra dữ liệu đầu vào và trạng thái biên.

Mô hình không có mô phỏng sóng, phản xạ nhiều bậc, nhiễu xạ qua cửa, độ trễ lan truyền, Doppler, đáp ứng đầu người, âm vang hay bộ giải hình học vật cản. Nó cũng không tự quyết định độ lớn an toàn tại tai. Không suy từ một hệ số số học sang mức áp suất âm thực tế.

## 3. Listener: chọn đúng người nghe trước khi chỉnh nguồn

### 3.1. Listener không đồng nghĩa với camera

Listener cần có ít nhất:

- vị trí trong thế giới;
- hướng trước;
- gợi ý hướng lên;
- danh tính chủ sở hữu và thời điểm cập nhật.

Có ba chính sách thường đáng cân nhắc:

| Chính sách | Điểm mạnh | Vấn đề cần thử |
|---|---|---|
| Theo camera | Hướng nghe phù hợp khung nhìn | Camera lùi xa nhân vật làm tín hiệu gần nhân vật nhỏ đi |
| Theo nhân vật | Khoảng cách phản ánh vị trí hành động | Quay camera có thể khiến hướng nghe không khớp hình |
| Vị trí theo nhân vật, hướng theo camera | Giữ tương quan khoảng cách với hành động và hướng với góc nhìn | Đây là listener lai, không phải tai vật lý; cần hợp đồng rõ và kiểm tra chuyển cảnh |

Trong vườn ở bài này, bản thử 3D dùng vị trí và hướng camera để người học dễ kiểm tra dấu. Khi tích hợp góc nhìn thứ ba, nhóm có thể chọn listener lai, nhưng phải đổi đặc tả chứ không chỉ thay lén một transform.

Nếu chuông đứng yên mà âm thanh nhảy trái/phải khi camera chuyển người điều khiển, hãy kiểm tra quyền sở hữu listener trước. Việc tăng độ suy giảm hay thêm âm vang không sửa được một transform bị hai hệ thống ghi đè.

### 3.2. Một chủ thể cập nhật cho mỗi listener

Một luồng cập nhật hợp lý:

1. Mô phỏng hoàn thành trạng thái trò chơi.
2. Camera dựng tư thế trình bày từ trạng thái đó.
3. Hệ thống listener chọn tư thế theo chính sách.
4. Hệ thống nguồn lấy vị trí tương thích với cùng snapshot.
5. Bộ điều khiển âm thanh tính tham số, sau đó gửi cho backend.

Không lấy nguồn từ trạng thái mô phỏng mới và listener từ camera cũ nếu sự lệch đó làm nguồn rung quanh đầu người nghe. Khi nội suy hình ảnh giữa hai bước vật lý, âm thanh chuyển động cũng cần chính sách nội suy nhất quán. Không nhất thiết phải cập nhật mọi nguồn mỗi lần vẽ, nhưng thời điểm lấy mẫu phải có nghĩa.

Snapshot nên mang một số thứ tự hoặc thời gian đơn điệu. Nếu công việc kiểm tra vật cản trả về muộn, kết quả phải kèm danh tính nguồn và thế hệ của cảnh để không áp dụng cho một nguồn đã bị hủy rồi tái sử dụng.

### 3.3. Chuyển cảnh, teleport và nhiều người chơi

Đổi camera cắt cảnh không phải chuyển động nhanh thông thường. Có thể cần đặt ngay vị trí listener mới, nhưng làm mượt ngắn các gain do bản phối quyết định. Nội suy listener xuyên qua tường trong một giây có thể tạo cảm giác sai với hình ảnh. Không dùng cùng một hằng số làm mượt cho mọi kiểu thay đổi.

Đối với teleport:

- đặt lại lịch sử vận tốc nếu backend có Doppler;
- xác định nguồn nào tiếp tục, nguồn nào kết thúc;
- không tái phát one-shot chỉ vì listener mới nghe thấy;
- giữ pha của lớp môi trường lặp nếu đặc tả yêu cầu liên tục.

Trên một máy chia màn hình, hai người có thể đứng ở hai vị trí khác nhau nhưng chỉ dùng một cặp loa. Không tự động cộng hai bản phối toàn phần mà không thiết kế giới hạn. Cần quyết định một listener ưu tiên, một bản phối chung hoặc đầu ra riêng nếu nền tảng hỗ trợ. Trong mạng nhiều máy, mỗi máy thường dựng bản phối cho người nghe cục bộ; vị trí và sự kiện có thể được đồng bộ, nhưng dữ liệu PCM đã trộn không phải mặc định cần truyền đi.

## 4. Hợp đồng tọa độ và đơn vị

### 4.1. Quy ước 3D của bài

Bài dùng hệ trục:

- \(+X\): sang phải;
- \(+Y\): lên trên;
- hướng trước mặc định: \(-Z\);
- một đơn vị thế giới tương ứng một mét quy ước của cảnh.

“Mét quy ước” ở đây để thống nhất tỷ lệ của ví dụ, không khẳng định cảnh đã được hiệu chuẩn vật lý. Nếu dự án dùng một đơn vị là một centimét, phải chuyển cả nguồn, listener và khoảng cách tham số, không chỉ chuyển một phía.

Đặt vị trí nguồn là \(S\), vị trí listener là \(L\):

\[
D=S-L,\qquad d=\sqrt{D_x^2+D_y^2+D_z^2}.
\]

Với hướng trước chuẩn hóa \(F\) và vector gợi ý lên \(U_h\), tính:

\[
R=\operatorname{normalize}(F\times U_h),\qquad
U=\operatorname{normalize}(R\times F).
\]

Ở tư thế mặc định \(F=(0,0,-1)\), \(U_h=(0,1,0)\), ta có \(R=(1,0,0)\). Tích có hướng theo thứ tự ngược sẽ đổi dấu phải/trái. Đây là lỗi nên có kiểm thử, không chỉ nghe rồi đoán.

Với \(d>0\), hướng đơn vị từ listener tới nguồn là \(N=D/d\):

\[
x=N\cdot R,\quad y=N\cdot U,\quad z=N\cdot F.
\]

Ở đây \(x\) là thành phần ngang tương đối, \(y\) là thành phần dọc, \(z\) là thành phần trước. Chúng không phải vị trí thế giới mới. Dịch cả nguồn và listener cùng một vector không được làm đổi kết quả tương đối.

### 4.2. Phương vị và cao độ

Mô hình báo thêm hai số để debug:

\[
azimuth=\operatorname{atan2}(x,z),\qquad
elevation=\arcsin(\operatorname{clamp}(y,-1,1)).
\]

Đổi radian sang độ khi trình bày. Góc phương vị dương tương ứng phía phải trong hợp đồng này. Nguồn thẳng trước có phương vị \(0^\circ\), thẳng phải \(90^\circ\), thẳng trái \(-90^\circ\). Nguồn thẳng sau có thể biểu diễn bằng \(180^\circ\) hoặc \(-180^\circ\); khi so sánh góc phải tính đến vòng tròn, không lấy hiệu số thô.

Khi nguồn gần trùng listener trong ngưỡng số học, hướng không xác định. Bài quy ước pan ở giữa và các góc debug bằng không, nhưng trả thêm cờ `coincident`. Không diễn giải góc bằng không này là nguồn thật sự ở phía trước.

Nếu `forward` bằng zero, chứa NaN hoặc song song với `upHint`, không thể dựng cơ sở ổn định. Chương trình từ chối đầu vào. Trong game, cần ghi lỗi có giới hạn tần suất và dùng tư thế listener hợp lệ gần nhất hoặc tắt nguồn lỗi theo chính sách; không đẩy NaN vào backend âm thanh.

### 4.3. Không trộn pixel, mét và tọa độ màn hình

Một tọa độ chuột như \((800,400)\) không cùng đơn vị với vị trí nhân vật \((8,4)\). Việc dùng trực tiếp khoảng cách pixel để suy giảm nguồn 3D có thể làm thay đổi âm lượng theo độ phân giải cửa sổ.

Với trò chơi đi cảnh:

- nếu muốn âm thanh gắn thế giới, chuyển tọa độ pixel thiết kế sang đơn vị thế giới một lần ở biên;
- nếu muốn pan bám vị trí hiển thị, dùng tọa độ trong viewport đúng của người chơi;
- nếu có letterbox, không coi vùng đen là diện tích nội dung;
- nếu zoom thay đổi pan, ghi đó là lựa chọn cảm giác, không để nó phát sinh ngẫu nhiên.

Một phép kiểm tra đơn giản là giữ nguyên nguồn và listener, chỉ đổi kích thước cửa sổ. Với chính sách thế giới của bài, khoảng cách, gain và pan không đổi. Với chính sách màn hình, pan có thể đổi nếu bố cục hiển thị đổi, nhưng sự đổi đó phải khớp đặc tả.

## 5. Pan stereo cho không gian 2D

### 5.1. Chọn chiều ngang mà người chơi hiểu

Trong ví dụ 2D, thế giới có \(X\) sang phải và \(Y\) lên trên. Góc \(\theta\) là góc của trục phải listener đo từ \(+X\). Thành phần ngang:

\[
h=(S_x-L_x)\cos\theta+(S_y-L_y)\sin\theta.
\]

Chọn \(w>0\) là nửa bề rộng pan theo đơn vị thế giới:

\[
p=\operatorname{clamp}(h/w,-1,1).
\]

Nguồn ở ngay giữa có \(p=0\); nguồn cách ngang \(w\) đơn vị đạt pan phải hoàn toàn; xa hơn tiếp tục bị chặn ở 1. Khoảng cách suy giảm vẫn tính bằng \(\sqrt{dx^2+dy^2}\), không chỉ lấy \(|h|\).

Lấy \(S=(3,4)\), \(L=(0,0)\), \(\theta=0\), \(w=6\):

- khoảng cách \(d=5\);
- độ lệch ngang \(h=3\);
- pan \(p=0.5\).

Nếu quay trục phải listener thành hướng \(+Y\), \(\theta=\pi/2\), ta có \(h=4\), \(p=2/3\). Công thức không biết camera quay hay nhân vật quay; người viết adapter phải cung cấp đúng góc đã chọn.

### 5.2. Hệ số hai kênh cho nguồn mono

Một đường pan đơn giản dùng:

\[
a=(p+1)\pi/4,\quad
g_L=g\cos a,\quad g_R=g\sin a.
\]

Với \(p=-1\), nguồn chỉ vào kênh trái; \(p=1\), chỉ vào kênh phải; \(p=0\), mỗi kênh nhận \(g/\sqrt{2}\). Ta có:

\[
g_L^2+g_R^2=g^2.
\]

Đây là bất biến số học của mô hình hệ số hai kênh, không phải chứng minh rằng người nghe cảm nhận âm lượng không đổi. Tổng mono của hai kênh tương quan, cách thiết bị downmix và bản thân nội dung âm thanh vẫn ảnh hưởng kết quả. Không cộng hai hệ số rồi gọi đó là “năng lượng”.

Pan stereo đơn giản có ích khi đồ họa 2D, camera ít xoay và tín hiệu chỉ cần định hướng ngang. Không nên hứa rằng nó mô tả được khoảng cách hay trước/sau nếu chỉ có hai hệ số này.

### 5.3. Tách điều khiển pan và suy giảm

Nguồn rất xa phía phải có thể đạt pan 1 nhưng gain gần zero. Nguồn ngay cạnh phía phải có thể cùng pan nhưng gain lớn. Vì thế log debug nên hiển thị riêng:

- khoảng cách;
- pan trước và sau clamp;
- gain nguồn và gain bus;
- suy giảm khoảng cách;
- hệ số vật cản;
- gain cuối.

Nếu chỉ log `volume=0.03`, người sửa lỗi không biết nguyên nhân từ vị trí, mixer, vật cản hay master. Giữ từng nhân tử độc lập còn giúp kiểm thử tác động của mỗi tính năng bằng cách thay đúng một biến.

## 6. Mô hình 3D: khoảng cách, phương và hướng phát

### 6.1. Một pan số học có giới hạn rõ

Trong chương trình, pan 3D đơn giản là \(p=x=N\cdot R\). Nó cho kiểm thử dễ hiểu nhưng không phải thuật toán đầy đủ của bất kỳ engine nào.

Với listener ở gốc, nhìn \(-Z\), hai nguồn \(S_1=(3,0,-4)\) và \(S_2=(3,0,4)\) đều có khoảng cách 5 và pan 0.6. Phương vị của chúng khác nhau: khoảng \(36.87^\circ\) và \(143.13^\circ\). Hệ số stereo đơn giản không dùng sự khác biệt đó, nên không phân biệt trước/sau.

Tương tự, đưa nguồn lên cao làm thay đổi thành phần ngang chuẩn hóa nhưng không tạo ra tín hiệu cao độ cảm nhận đúng nghĩa. Muốn đánh giá không gian 3D có cảm nhận trước/sau hoặc cao/thấp, cần thuật toán dựng âm thanh và kiểm tra phù hợp với thiết bị. HRTF là một hướng triển khai, không phải cam kết rằng mọi người nghe đều xác định đúng hướng.

### 6.2. Suy giảm khoảng cách có vùng tham chiếu

Để tránh chia cho zero và tránh khuếch đại vô hạn gần nguồn, chọn:

\[
g_d(d)=\frac{r}{r+k(\max(d,r)-r)},
\quad r>0,\quad k\geq0.
\]

Trong bài: \(r=2\) đơn vị, \(k=1\).

- \(d\leq2\): gain khoảng cách bằng 1.
- \(d=4\): gain bằng 0.5.
- \(d=5\): gain bằng 0.4.
- \(d=16\): gain bằng 0.125.

Đây là đường cong điều khiển biên độ của ví dụ. Không gọi nó là phép đo độ lớn cảm nhận; cũng không nhầm suy giảm biên độ với suy giảm cường độ âm. Thay \(k\) làm thay đổi đường cong. Với \(k=0\), phần nghịch đảo không suy giảm, nhưng lớp fade hữu hạn bên dưới vẫn có hiệu lực.

Khoảng cách tham chiếu không phải bán kính va chạm của vật. Một vật lớn như thác nước có thể cần nhiều nguồn, một emitter vùng hoặc quy tắc khoảng cách tới bề mặt. Đặt một nguồn điểm ở tâm của vật rất lớn có thể gây âm thanh nhỏ bất hợp lý khi nhân vật đứng sát mép.

### 6.3. Fade về zero và cắt phạm vi là hai việc khác nhau

Một đường nghịch đảo không tự về zero tại một khoảng cách hữu hạn. Bài thêm lớp fade riêng từ \(a=16\) tới \(b=20\):

\[
t=\operatorname{clamp}\left(\frac{d-a}{b-a},0,1\right),
\quad f=1-t^2(3-2t),
\quad g_{distance}=g_d(d)f.
\]

Các điều kiện là \(a\geq r\), \(b>a\). Ở \(d=18\), \(t=0.5\), \(f=0.5\), nên gain tổng khoảng cách là \(2/18\times0.5=1/18\), xấp xỉ 0.055556. Ở \(d\geq20\), gain bằng zero.

Lớp fade này là đặc tả riêng của bài. Một thuộc tính tên `maxDistance` trong API khác không mặc nhiên có cùng nghĩa. Không sao chép số 20 sang mọi engine rồi cho rằng nguồn sẽ hoàn toàn tắt tại đó.

Sau khi gain về zero, runtime có thể tiếp tục giữ một voice để tránh tái tạo quá thường xuyên. Chính sách culling dùng hai ngưỡng:

- nguồn đang không hoạt động được mở lại khi \(d\leq18.5\);
- nguồn đang hoạt động chỉ được đóng khi \(d\geq20.5\).

Vùng giữa hai ngưỡng là hysteresis. Nguồn hoạt động ở \(d=20\) có gain zero trong mô hình nhưng chưa bị giải phóng. Một nguồn không hoạt động ở \(d=19\) vẫn chưa được mở. Không dùng trạng thái voice thay cho phép tính gain và không dùng gain zero để kết luận rằng sự kiện chưa từng xảy ra.

### 6.4. Hướng phát của nguồn

Chuông gió có thể xem là phát tương đối đều. Một chiếc loa hướng dẫn bên cửa có thể cần ưu tiên hướng trước. Hướng phát thuộc về **nguồn**, khác với hướng trước của listener.

Cho \(E\) là vector hướng phát chuẩn hóa, \(V\) là hướng từ nguồn đến listener:

\[
\phi=\arccos(\operatorname{clamp}(E\cdot V,-1,1)).
\]

Bài khai báo góc trong và góc ngoài là **toàn bộ góc mở**. Vì vậy so sánh \(\phi\) với nửa góc đó. Ví dụ góc trong \(60^\circ\), ngoài \(120^\circ\), gain ngoài 0.25:

- \(\phi\leq30^\circ\): gain bằng 1;
- \(\phi\geq60^\circ\): gain bằng 0.25;
- khoảng giữa: nội suy tuyến tính.

Ở \(\phi=45^\circ\), gain là 0.625. Quên chia đôi góc mở sẽ tạo vùng phát rộng gấp đôi ý định. Nếu nguồn trùng listener, hướng nguồn–người nghe không xác định; bài chọn gain cone bằng 1 và ghi rõ đây là chính sách.

Đừng dùng cone để che lỗi xoay trục của emitter. Một mesh loa có trục trước \(+Z\) trong công cụ dựng hình nhưng adapter hiểu là \(-Z\) sẽ hướng âm thanh ngược. Hãy vẽ vector debug hướng phát và thử listener tại trước, cạnh, sau nguồn.

### 6.5. Vật cản không tự xuất hiện từ tọa độ

Hai điểm cách nhau 5 đơn vị có thể ở cùng phòng hoặc bị ngăn bởi một vách. Tính khoảng cách không phát hiện vách. Trong mô hình, hệ số `transmission` từ 0 tới 1 do hệ thống khác cung cấp, độc lập với gain khoảng cách.

Một lớp vật cản đơn giản của dự án có thể:

1. lấy mẫu hình học có chọn lọc từ nguồn tới listener;
2. phân loại vật liệu hoặc vùng;
3. chuyển kết quả thành gain truyền qua và tham số lọc;
4. làm mượt trước khi gửi tới backend;
5. giữ kết quả có thời hạn, không query không giới hạn cho mọi voice.

Không nhân 0.25 cho từng tia bị chặn rồi vô tình thu được suy giảm theo số tia thay vì theo vật liệu. Không gọi một raycast nhị phân là mô phỏng truyền âm. Cửa mở, lối đi vòng và vật cản mỏng thường cần mô hình giàu hơn. Khi chưa có giải pháp, ưu tiên thông tin dễ hiểu và log giới hạn thay vì khẳng định “âm thanh vật lý chính xác”.

## 7. Chuỗi gain, cập nhật thời gian và ngân sách

### 7.1. Mỗi nhân tử có một chủ sở hữu

Bài dùng:

\[
g=g_{source}\,g_{bus}\,g_{distance}\,g_{cone}\,g_{transmission}.
\]

Các giá trị đều trong \([0,1]\) trong chương trình để bộ kiểm thử đơn giản. Engine thật có thể cho gain vượt 1 hoặc sử dụng dB. Adapter phải chuyển đơn vị một lần và có chính sách headroom riêng.

Nếu backend đã thực hiện suy giảm khoảng cách, không áp dụng lại `g_distance` của bài. Có hai lựa chọn hợp lệ:

- **Backend sở hữu khoảng cách:** gửi vị trí, đường cong và gain thiết kế; không nhân bản sao gain khoảng cách.
- **Game sở hữu khoảng cách:** backend chỉ làm nhiệm vụ không gian hóa đã chọn, phần suy giảm tự động tương ứng được vô hiệu hóa hoặc cấu hình trung tính theo đúng API.

Ví dụ tại \(d=5\), gain khoảng cách là 0.4. Nếu game và backend cùng nhân 0.4 thì chỉ còn 0.16 trước các nhân tử khác. Đó không phải “tối ưu nghe xa”, mà thường là một hợp đồng bị lặp.

Nếu dùng dB cho phần điều khiển biên độ, \(g=10^{dB/20}\). Cộng hai mức dB tương ứng nhân hai hệ số tuyến tính của **chuỗi gain**; không dùng phép cộng đó để cộng trực tiếp hai nguồn âm độc lập. Tổng nhiều nguồn cần xét tín hiệu và giới hạn của mixer.

### 7.2. Làm mượt tham số mà không bám cứng số khung hình

Đặt \(h\) là thời gian bán rã của sai số, tính bằng giây:

\[
\alpha=1-2^{-\Delta t/h},\qquad
v_{next}=v+(target-v)\alpha.
\]

Nếu đích không đổi, sau \(h\) giây sai số còn một nửa. Chương trình dùng `expm1` để tính ổn định hơn khi bước thời gian nhỏ. \(h=0\) là chế độ đặt ngay; \(\Delta t=0\) giữ nguyên giá trị. Thời gian âm bị từ chối.

Đặc tính chia nhỏ bước chỉ đúng với cùng mục tiêu cố định. Khi nguồn đổi hướng liên tục, quỹ đạo lấy mẫu khác nhau có thể cho kết quả khác. Đừng gọi hàm này là bằng chứng rằng mọi cập nhật âm thanh không phụ thuộc tốc độ khung hình.

Nên làm mượt tham số liên tục như gain vật cản hoặc pan đơn giản. Cần cân nhắc riêng:

- one-shot vừa bắt đầu: không làm ramp dài đến mức mất âm đầu;
- nguồn teleport: không để cảm giác vị trí kéo lê trái với hình;
- chuyển vùng ambience: crossfade có chủ đích;
- tạm dừng: phân biệt đồng hồ mô phỏng và đồng hồ âm thanh;
- tham số audio-rate: để backend thực hiện nội suy phù hợp, không viết gain dạng bậc thang trên luồng điều khiển.

### 7.3. Hạn chế chi phí mà giữ ý nghĩa

Không phải mọi nguồn cần query vật cản hoặc cập nhật hướng ở cùng tần suất. Có thể phân tầng theo khoảng cách, ưu tiên, chuyển động và mức ảnh hưởng tới gameplay. Tuy nhiên:

- giảm tần suất tính vật cản không có nghĩa giảm tần suất lấy mẫu âm thanh;
- ngừng cập nhật một voice không có nghĩa ngừng đồng hồ logic của âm thanh lặp;
- culling không được làm phát lại âm xác nhận đã hết;
- nguồn vừa trở lại cần đồng bộ đúng trạng thái hiện tại;
- ưu tiên chỉ dựa vào gain có thể làm mất lời thoại nhỏ nhưng quan trọng.

Ngân sách cần đo trên engine và thiết bị mục tiêu. Chương trình JavaScript dưới đây chỉ đếm các phép kiểm tra và kiểm chứng đầu ra; thời gian chạy của nó không đại diện CPU của backend âm thanh, HRTF hay bộ giải vật cản.

## 8. Ví dụ hoàn chỉnh: tham số âm thanh của khu vườn

### 8.1. Đầu vào cố định

Dùng một cảnh tối giản, không có hiệu ứng phòng hay Doppler:

| Thành phần | Giá trị |
|---|---|
| Listener ban đầu | Vị trí \((0,0,0)\), trước \((0,0,-1)\), lên \((0,1,0)\) |
| Chuông cổng | Nguồn mono tại \((3,0,-4)\) |
| Nguồn đối chứng phía sau | \((3,0,4)\), chỉ dùng để kiểm tra giới hạn của pan đơn giản |
| Gain nguồn và bus ban đầu | Đều bằng 1 |
| Khoảng cách | `reference=2`, `rolloff=1`, `fadeStart=16`, `fadeEnd=20` |
| Vật cản ban đầu | `transmission=1`, nghĩa là mô hình không giảm do vật cản |
| Hướng phát | Tắt cone cho chuông |
| Đơn vị | Một đơn vị thế giới là một mét quy ước; thời gian tính bằng giây |

Đầu ra cần nộp là bản tính tham số, không phải bản thu âm: khoảng cách, pan, gain tổng, hệ số trái/phải; thêm log khi xoay listener và đưa nguồn qua vùng fade. Khi đưa vào engine, nộp riêng phiên bản backend, thiết bị đầu ra và biên bản nghe thử. Không gộp hai loại bằng chứng.

### 8.2. Kết quả phải giải thích được

Với chuông:

\[
d=5,\quad p=3/5=0.6,\quad g=2/5=0.4.
\]

Góc pan nội bộ là \(0.4\pi\), nên:

\[
g_L\approx0.123607,\qquad g_R\approx0.380423.
\]

Nếu listener giữ nguyên vị trí nhưng quay trước sang \(+X\), trục phải trở thành \(+Z\). Chuông có \(z=-4\), vì vậy pan mới là \(-4/5=-0.8\), không phải \(+0.8\). Khoảng cách và gain đẳng hướng vẫn giữ nguyên.

Nếu giảm `sourceGain` còn 0.5, bus còn 0.8 và truyền qua vật cản còn 0.25:

\[
g=0.5\times0.8\times0.25\times0.4=0.04.
\]

Mỗi sự thay đổi có một nguyên nhân riêng trong log. Khi bỏ lớp vật cản, gain phải quay về 0.16 với cùng hai gain thiết kế, không tự quay về 0.4.

### 8.3. Vì sao chọn thiết kế này?

**Nguồn mono:** dễ kiểm tra hệ số trái/phải của một emitter điểm. Không mang sẵn hình stereo rộng vào mô hình rồi nhầm nó với vị trí nguồn.

**Một listener và một quy ước trục:** cô lập lỗi hình học. Bản thử chia màn hình là bài toán bản phối khác, không được vô tình phát sinh từ hai camera đang hoạt động.

**Gain có tham chiếu và fade hữu hạn:** giữ gần nguồn không tăng vô hạn, đồng thời cho vùng tắt rõ ràng để thử culling. Đây là lựa chọn điều khiển của cảnh, không phải dự đoán âm học.

**Tách bộ tính khỏi backend:** có thể chạy hàng nghìn kiểm tra số mà không cần thiết bị âm thanh. Đổi backend không buộc thay bảng dữ kiện của cảnh, nhưng vẫn phải kiểm tra adapter và nghe thử.

**Hysteresis tách khỏi fade:** tránh liên tục mở/đóng voice khi người chơi đi qua ranh giới. Vùng im lặng có thể vẫn giữ trạng thái logic và pha của vòng lặp.

**Không thêm phòng hay vật cản tự động:** giúp lỗi trái/phải và tỷ lệ đơn vị lộ rõ. Chỉ thêm một lớp hiệu ứng sau khi bản cơ sở đã giải thích được.

### 8.4. Nhánh lỗi cần giữ rõ

- Listener suy biến: không dựng cơ sở, không phát các tham số NaN; báo đầu vào sai.
- Nguồn trùng listener: pan giữa, gain khoảng cách bị chặn; không chia cho zero.
- Nguồn vượt 20 đơn vị: gain fade bằng zero, nhưng quyết định giải phóng voice theo hysteresis riêng.
- Query vật cản về muộn: không áp dụng cho thế hệ nguồn khác; giữ hoặc bỏ kết quả theo hạn sử dụng.
- Không có backend hoặc tệp âm thanh: các kiểm thử số vẫn chạy, nhưng không được báo nghe thử thành công.
- Tín hiệu quan trọng không định vị được: phải có kênh hiển thị hoặc phản hồi khác, không giải quyết bằng cách tăng âm lượng vô hạn.

Luồng dữ liệu khái niệm:

```mermaid
flowchart TD
    A["Snapshot mô phỏng và camera"] --> B["Chọn chủ sở hữu listener"]
    B --> C{"Trục và đơn vị hợp lệ?"}
    C -- "Không" --> D["Báo lỗi có giới hạn và dùng chính sách dự phòng"]
    C -- "Có" --> E["Tính khoảng cách và phương tương đối"]
    E --> F["Pan 2D hoặc bộ không gian hóa 3D"]
    E --> G["Gain khoảng cách và fade"]
    H["Kết quả vật cản có danh tính và thời hạn"] --> I["Gain truyền qua"]
    G --> J["Chuỗi gain có đúng một chủ sở hữu mỗi lớp"]
    I --> J
    K["Hướng phát của nguồn"] --> J
    J --> L["Làm mượt và quyết định giữ voice"]
    F --> M["Adapter backend"]
    L --> M
    M --> N["Đo engine và nghe thử riêng"]
```

## 9. Chương trình số học tự chứa bằng JavaScript

Lưu khối mã dưới tên `spatial-audio-demo.js`, chạy `node spatial-audio-demo.js`. Chương trình dùng thư viện chuẩn của JavaScript, không tải tệp, không truy cập mạng và không mở thiết bị âm thanh.

Các hàm `geometry2D`, `geometry3D`, `distanceGain`, `coneGain` và `stereoCoefficients` tách biệt để có thể thay từng chính sách. `spatial3D` chỉ kết hợp chúng. Các giá trị `left` và `right` là hệ số của mô hình, không phải mẫu PCM hay mức đo của loa.

```javascript
"use strict";

// Node.js: node spatial-audio-demo.js
// Pure numerical control model, no AudioContext and no sound output.
const EPS = 1e-10;
let checks = 0;
function ok(value, label) {
  checks++;
  if (!value) throw new Error("FAIL: " + label);
}
function near(actual, expected, label, tol = 1e-9) {
  ok(Number.isFinite(actual) && Math.abs(actual - expected) <= tol,
     label + ": " + actual + " versus " + expected);
}
function throws(fn, label) {
  let failed = false;
  try { fn(); } catch (_) { failed = true; }
  ok(failed, label);
}
function finite(x, label) {
  if (!Number.isFinite(x)) throw new TypeError(label + " must be finite");
  return x;
}
function range(x, lo, hi, label) {
  finite(x, label);
  if (x < lo || x > hi) throw new RangeError(label + " out of range");
  return x;
}
function positive(x, label) {
  finite(x, label);
  if (!(x > 0)) throw new RangeError(label + " must be positive");
  return x;
}
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
function vec(v, label) {
  if (!Array.isArray(v) || v.length !== 3) {
    throw new TypeError(label + " must contain three numbers");
  }
  v.forEach((x, i) => finite(x, label + "[" + i + "]"));
  return v;
}
const add = (a, b) => a.map((x, i) => x + b[i]);
const sub = (a, b) => a.map((x, i) => x - b[i]);
const scale = (v, k) => v.map(x => x * k);
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const length = v => Math.hypot(...v);
const cross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0]
];
function normalized(v, label) {
  vec(v, label);
  const n = length(v);
  if (!Number.isFinite(n) || n < EPS) {
    throw new RangeError(label + " is degenerate");
  }
  return scale(v, 1 / n);
}
function listenerBasis(forward, upHint) {
  const f = normalized(forward, "forward");
  const uHint = normalized(upHint, "upHint");
  const r = normalized(cross(f, uHint), "forward cross upHint");
  const u = normalized(cross(r, f), "corrected up");
  return { f, r, u };
}
function geometry3D(source, listener) {
  vec(source, "source");
  vec(listener.position, "listener.position");
  const basis = listenerBasis(listener.forward, listener.up);
  const delta = sub(source, listener.position);
  const d = length(delta);
  finite(d, "distance");
  if (d < EPS) {
    return { distance: d, pan: 0, azimuthDeg: 0, elevationDeg: 0,
             coincident: true };
  }
  const dir = scale(delta, 1 / d);
  const x = dot(dir, basis.r);
  const y = dot(dir, basis.u);
  const z = dot(dir, basis.f);
  return {
    distance: d,
    pan: clamp(x, -1, 1),
    azimuthDeg: Math.atan2(x, z) * 180 / Math.PI,
    elevationDeg: Math.asin(clamp(y, -1, 1)) * 180 / Math.PI,
    coincident: false
  };
}
function geometry2D(source, listener, panHalfWidth) {
  positive(panHalfWidth, "panHalfWidth");
  for (const [v, name] of [[source, "source2D"], [listener.position, "listener2D"]]) {
    if (!Array.isArray(v) || v.length !== 2) throw new TypeError(name);
    v.forEach(x => finite(x, name));
  }
  finite(listener.angleRad, "listener.angleRad");
  const dx = source[0] - listener.position[0];
  const dy = source[1] - listener.position[1];
  const lateral = dx * Math.cos(listener.angleRad) +
                  dy * Math.sin(listener.angleRad);
  return {
    distance: finite(Math.hypot(dx, dy), "distance2D"),
    pan: clamp(lateral / panHalfWidth, -1, 1)
  };
}
const distanceConfig = Object.freeze({
  reference: 2, rolloff: 1, fadeStart: 16, fadeEnd: 20
});
function distanceGain(d, c = distanceConfig) {
  range(d, 0, Number.MAX_VALUE, "distance");
  positive(c.reference, "reference");
  range(c.rolloff, 0, Number.MAX_VALUE, "rolloff");
  finite(c.fadeStart, "fadeStart");
  finite(c.fadeEnd, "fadeEnd");
  if (!(c.fadeStart >= c.reference && c.fadeEnd > c.fadeStart)) {
    throw new RangeError("invalid fade interval");
  }
  const inv = c.reference /
    (c.reference + c.rolloff * (Math.max(d, c.reference) - c.reference));
  const t = clamp((d - c.fadeStart) / (c.fadeEnd - c.fadeStart), 0, 1);
  const fade = 1 - t * t * (3 - 2 * t);
  return inv * fade;
}
function coneGain(source, listenerPosition, cone = null) {
  if (cone === null) return 1;
  vec(source, "cone source");
  vec(listenerPosition, "cone listener");
  range(cone.innerDeg, 0, 360, "innerDeg");
  range(cone.outerDeg, 0, 360, "outerDeg");
  range(cone.outerGain, 0, 1, "outerGain");
  if (cone.outerDeg < cone.innerDeg) throw new RangeError("cone order");
  const f = normalized(cone.forward, "cone forward");
  const toListener = sub(listenerPosition, source);
  const d = length(toListener);
  finite(d, "cone distance");
  if (d < EPS) return 1; // Deliberate application policy.
  const angle = Math.acos(clamp(dot(f, scale(toListener, 1 / d)), -1, 1)) *
                180 / Math.PI;
  const inner = cone.innerDeg / 2;
  const outer = cone.outerDeg / 2;
  if (angle <= inner) return 1;
  if (angle >= outer) return cone.outerGain;
  const t = (angle - inner) / (outer - inner);
  return (1 - t) + cone.outerGain * t;
}
function stereoCoefficients(pan, gain) {
  range(pan, -1, 1, "pan");
  range(gain, 0, 1, "gain");
  const a = (pan + 1) * Math.PI / 4;
  return { left: gain * Math.cos(a), right: gain * Math.sin(a) };
}
function spatial3D(source, listener, options = {}) {
  const g = geometry3D(source, listener);
  const sourceGain = options.sourceGain ?? 1;
  const busGain = options.busGain ?? 1;
  const transmission = options.transmission ?? 1;
  for (const [x, name] of [[sourceGain, "sourceGain"], [busGain, "busGain"],
                            [transmission, "transmission"]]) range(x, 0, 1, name);
  const attenuation = distanceGain(g.distance, options.distance ?? distanceConfig);
  const cone = coneGain(source, listener.position, options.cone ?? null);
  const gain = sourceGain * busGain * transmission * attenuation * cone;
  return { ...g, attenuation, cone, gain,
           ...stereoCoefficients(g.pan, gain) };
}
function smoothScalar(current, target, dt, halfLife) {
  finite(current, "current");
  finite(target, "target");
  range(dt, 0, Number.MAX_VALUE, "dt");
  range(halfLife, 0, Number.MAX_VALUE, "halfLife");
  if (dt === 0) return current;
  if (halfLife === 0) return target;
  const alpha = -Math.expm1(-Math.LN2 * dt / halfLife);
  return current + (target - current) * alpha;
}
function nextVoiceActive(wasActive, distance, enter = 18.5, leave = 20.5) {
  if (typeof wasActive !== "boolean") throw new TypeError("wasActive");
  range(distance, 0, Number.MAX_VALUE, "distance");
  range(enter, 0, Number.MAX_VALUE, "enter");
  positive(leave, "leave");
  if (!(leave > enter)) throw new RangeError("invalid hysteresis");
  return wasActive ? distance < leave : distance <= enter;
}

const listener = {
  position: [0, 0, 0], forward: [0, 0, -1], up: [0, 1, 0]
};
const bell = spatial3D([3, 0, -4], listener);
near(bell.distance, 5, "bell distance");
near(bell.pan, 0.6, "bell pan");
near(bell.gain, 0.4, "bell gain");
near(bell.azimuthDeg, 36.86989764584402, "bell azimuth");
near(bell.left, 0.123606797749979, "bell left");
near(bell.right, 0.3804226065180614, "bell right");
const behind = spatial3D([3, 0, 4], listener);
near(behind.pan, bell.pan, "simple stereo front/back ambiguity");
near(behind.azimuthDeg, 143.13010235415598, "behind azimuth");
const turned = spatial3D([3, 0, -4], {
  ...listener, forward: [1, 0, 0]
});
near(turned.pan, -0.8, "turned listener pan");
near(turned.distance, bell.distance, "turn leaves distance unchanged");
near(turned.gain, bell.gain, "turn leaves isotropic gain unchanged");
near(geometry2D([3, 4], { position: [0, 0], angleRad: 0 }, 6).pan,
     0.5, "2D world-unit pan");
near(geometry2D([3, 4], { position: [0, 0], angleRad: Math.PI / 2 }, 6).pan,
     2 / 3, "2D rotated listener");
near(geometry2D([30, 4], { position: [0, 0], angleRad: 0 }, 6).pan,
     1, "2D pan clamp");
near(distanceGain(0), 1, "coincident bounded");
near(distanceGain(2), 1, "reference");
near(distanceGain(4), 0.5, "double distance");
near(distanceGain(16), 0.125, "fade begins");
near(distanceGain(18), 1 / 18, "halfway fade");
near(distanceGain(20), 0, "cutoff");
near(distanceGain(100), 0, "outside cutoff");
const muffled = spatial3D([3, 0, -4], listener, {
  sourceGain: 0.5, busGain: 0.8, transmission: 0.25
});
near(muffled.gain, 0.04, "independent gain factors");
const c = { forward: [0, 0, -1], innerDeg: 60, outerDeg: 120, outerGain: 0.25 };
near(coneGain([0, 0, 0], [0, 0, -3], c), 1, "cone front");
near(coneGain([0, 0, 0], [3, 0, 0], c), 0.25, "cone side");
near(coneGain([0, 0, 0], [1, 0, -1], c), 0.625, "cone blend");
near(coneGain([0, 0, 0], [0, 0, 0], c), 1, "cone coincident policy");
near(spatial3D([0, 0, 0], listener).pan, 0, "coincident center");
near(smoothScalar(0, 1, 0.1, 0.1), 0.5, "half-life");
near(smoothScalar(0, 1, 0, 0), 0, "zero elapsed time");
near(smoothScalar(0, 1, 0.1, 0), 1, "zero half-life snaps");
near(smoothScalar(smoothScalar(0, 1, 0.04, 0.1), 1, 0.06, 0.1),
     smoothScalar(0, 1, 0.1, 0.1), "constant-target subdivision");
ok(nextVoiceActive(false, 18.5), "enter inclusive");
ok(nextVoiceActive(true, 20), "active but silent fade end");
ok(!nextVoiceActive(true, 20.5), "leave exclusive");
ok(!nextVoiceActive(false, 19), "inactive remains inactive");
for (let i = 0; i <= 1000; i++) {
  const p = -1 + 2 * i / 1000;
  const v = stereoCoefficients(p, 0.7);
  near(v.left * v.left + v.right * v.right, 0.49, "channel energy");
  const d = i / 25;
  const a = distanceGain(d);
  ok(a >= 0 && a <= 1, "attenuation bounded");
  if (i > 0) ok(a <= distanceGain((i - 1) / 25) + 1e-12, "nonincreasing");
  const theta = i / 1000 * Math.PI * 2;
  const src = [5 * Math.cos(theta), 0, 5 * Math.sin(theta)];
  const out = spatial3D(src, listener);
  near(out.distance, 5, "circle distance");
  near(out.gain, 0.4, "circle gain");
  const offset = [100, -20, 30];
  const moved = spatial3D(add(src, offset), {
    ...listener, position: offset
  });
  near(moved.pan, out.pan, "translation invariance", 1e-8);
  near(moved.gain, out.gain, "translation gain", 1e-8);
}
throws(() => geometry3D([0, 0, 1], { ...listener, forward: [0, 0, 0] }),
       "reject zero forward");
throws(() => geometry3D([0, 0, 1], { ...listener, up: [0, 0, 1] }),
       "reject parallel axes");
throws(() => spatial3D([NaN, 0, 1], listener), "reject NaN source");
throws(() => distanceGain(-1), "reject negative distance");
throws(() => distanceGain(2, { ...distanceConfig, reference: 0 }),
       "reject zero reference");
throws(() => distanceGain(2, { ...distanceConfig, fadeEnd: 16 }),
       "reject empty fade");
throws(() => smoothScalar(0, 1, -0.01, 0.1), "reject negative dt");
throws(() => nextVoiceActive(false, 10, 20, 19), "reject reversed hysteresis");
throws(() => coneGain([0, 0, 0], [1, 0, 0], { ...c, outerDeg: 30 }),
       "reject cone order");
throws(() => geometry2D([1, 0], { position: [0, 0], angleRad: 0 }, 0),
       "reject zero pan width");
throws(() => spatial3D([1, 0, 0], listener, { transmission: 2 }),
       "reject transmission boost");
const rounded = x => Number(x.toFixed(6));
console.log(JSON.stringify({
  checks,
  bell: {
    distance: rounded(bell.distance), pan: rounded(bell.pan),
    gain: rounded(bell.gain), left: rounded(bell.left), right: rounded(bell.right)
  },
  turnedPan: rounded(turned.pan),
  fadeAt18: rounded(distanceGain(18)),
  transmittedGain: rounded(muffled.gain)
}, null, 2));

```

Đầu ra khi chạy bản mã này:

```json
{
  "checks": 7052,
  "bell": {
    "distance": 5,
    "pan": 0.6,
    "gain": 0.4,
    "left": 0.123607,
    "right": 0.380423
  },
  "turnedPan": -0.8,
  "fadeAt18": 0.055556,
  "transmittedGain": 0.04
}
```

Bộ kiểm tra bao gồm tính bất biến khi tịnh tiến toàn cảnh, gain không tăng theo khoảng cách của cấu hình đã chọn, bảo toàn tổng bình phương hệ số hai kênh, hành vi tại ngưỡng fade, cờ voice có hysteresis và việc từ chối đầu vào sai. Nó không kiểm tra bộ giải vật cản, HRTF, đường audio của hệ điều hành hay cảm nhận của người nghe.

Một giới hạn số học có chủ đích: ngưỡng `EPS` phục vụ cảnh có kích thước vừa phải của bài. Không coi các hàm này là thư viện hình học chính xác cho tọa độ cực lớn. Dự án thế giới rộng cần kiểm soát origin, tỷ lệ, độ chính xác và dữ liệu hợp lệ trước khi tới lớp âm thanh. Đầu vào NaN hoặc cấu hình vô nghĩa nên bị chặn ở biên, không để chúng lan qua mixer.

## 10. Từ bộ tính sang backend thật

### 10.1. Viết adapter, không sao chép cùng lúc hai hệ thống

Adapter chuyển từ hợp đồng trò chơi sang API cụ thể. Trước khi viết, điền bảng:

| Quyết định | Ví dụ lựa chọn hợp lệ | Bằng chứng cần có |
|---|---|---|
| Đơn vị | Chuyển centimét mô phỏng sang đơn vị âm thanh tại một chỗ | Nguồn 500 cm cho khoảng cách 5 đơn vị |
| Trục trước | Engine và audio có thể khác dấu trục | Thử nguồn trước/phải/trái/sau |
| Khoảng cách | Game hoặc backend sở hữu, không cả hai | Gain tại một mốc đã biết |
| Hướng phát | Chuyển đúng toàn góc hoặc nửa góc theo API | Đoạn thử trước/cạnh/sau emitter |
| Vật cản | Hệ riêng trả về hệ số hoặc tham số lọc | Kết quả có source ID và thế hệ |
| Đồng hồ | Điều khiển lấy snapshot; backend nội suy âm thanh | Không trộn mili giây với giây |
| Kênh đầu vào | Nguồn mono cho emitter điểm của bài | Kiểm tra metadata tệp |
| Giải phóng | Một chủ thể dừng, trả voice, hủy handle | Không còn callback lên nguồn đã hủy |

Không cần backend cho ra đúng hệ số pan số học của bài nếu nó dùng một thuật toán khác. Khi đó so sánh **hợp đồng** như dấu trái/phải, tính ổn định của khoảng cách và sở hữu suy giảm, không ép waveform khác thuật toán phải trùng từng mẫu.

### 10.2. Ánh xạ tối thiểu trong Web Audio

`StereoPannerNode` điều khiển ảnh stereo bằng tham số pan. `PannerNode` và `AudioListener` dùng vị trí/hướng cho trường hợp 3D; lựa chọn `equalpower` và `HRTF` không cùng thuật toán. Không nối thêm pan số học của bài trước một panner 3D mà không có chủ đích, vì có thể xử lý hướng hai lần. Đối chiếu hợp đồng node và tự động hóa tham số trong [Web Audio API](https://www.w3.org/TR/2021/REC-webaudio-20210617/).

Ở tầng ứng dụng, thiết kế đồ thị trước: nguồn dùng một lần hoặc nguồn lặp, lớp gain thiết kế, lớp không gian hóa, bus và đầu ra. Sau đó quyết định lớp nào sở hữu suy giảm. Kiểm tra quyền phát của trình duyệt, trạng thái context, khả năng hỗ trợ API và thao tác bắt đầu âm thanh qua giao diện. Việc `node` trong terminal chạy thành công không kiểm tra được những điều này.

Không chạy vòng lặp tạo lại toàn bộ graph mỗi khung hình. Giữ handle có vòng đời, cập nhật tham số hợp lệ và dọn kết nối theo chính sách. Các sự kiện đã hết không được phát lại chỉ vì trang vừa có quyền âm thanh, trừ khi thiết kế đã nói rõ về hàng đợi và thời hạn.

### 10.3. Các điểm đối chiếu trong Godot

`AudioStreamPlayer2D` là node định vị hai chiều; vị trí nghe mặc định gắn với tâm màn hình, có thể thay bằng `AudioListener2D`. Vì vậy gắn node vào nhân vật không tự chứng minh rằng khoảng cách đang đo từ nhân vật. Xem [Godot 4.5: AudioStreamPlayer2D](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer2d.html).

Trong 3D, các thiết lập suy giảm, `unit_size` và `max_distance` có vai trò riêng. Không áp đường fade của bài rồi cho rằng một `max_distance` giống tên sẽ trung tính. Kiểm tra từng thuộc tính ở đúng phiên bản, như [AudioStreamPlayer3D 4.5](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer3d.html).

Nếu cần vị trí nghe khác camera, xem `AudioListener3D.make_current()`; node này cho phép thay vị trí nghe hiện hành. Tách việc chọn listener khỏi mã điều khiển camera để dễ kiểm tra bàn giao. Tham khảo [AudioListener3D 4.5](https://docs.godotengine.org/en/4.5/classes/class_audiolistener3d.html).

Các dẫn chiếu trên để tìm đúng điểm tích hợp, không xác nhận rằng chương trình JavaScript đã chạy bên trong Godot. Cần ghi phiên bản engine và tái hiện ca vườn trong một cảnh thực tế trước khi nghiệm thu.

### 10.4. Các điểm đối chiếu trong Unity

`AudioSource.spatialBlend` chuyển mức ảnh hưởng của xử lý không gian 3D từ không gian hóa 2D tới 3D. Đừng diễn giải giá trị ở giữa là cùng công thức nội suy gain mà bài tự định nghĩa. Tham khảo [Unity 6.0: spatialBlend](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/spatialblend).

Nếu dự án dùng spatializer bổ sung, thuật toán thực tế có thể khác panner cơ sở. [Audio Spatializer SDK](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer-native-audio-plugin/spatializer-sdk) mô tả điểm mở rộng; bài không yêu cầu viết plug-in native. Điều cần làm trước là xác định spatializer nào đang hoạt động rồi tránh áp một lớp suy giảm hoặc hướng phát trùng chức năng.

Trong mọi backend, một preset “3D” không thay cho đặc tả listener, tỷ lệ thế giới, dữ liệu nguồn và kênh thông tin dự phòng.

## 11. Kiểm tra tích hợp và nghe thử có kiểm soát

### 11.1. Tách ba lớp bằng chứng

**Lớp số học:** chạy chương trình tự chứa. Nó trả lời câu hỏi mô hình có đúng với chính công thức đã công bố không. Bất biến về dấu, đơn vị, gain và giới hạn phải được kiểm tra trước khi chỉnh cảm giác.

**Lớp tích hợp:** tái hiện cảnh trong engine. Log cùng dữ liệu đầu vào và kiểm tra output/thuộc tính backend. Kiểm tra đổi scene, pause, resume, hủy nguồn, thay camera, đổi độ phân giải và trở lại phạm vi nghe.

**Lớp trình bày:** nghe tự nguyện trên thiết bị mục tiêu, thử stereo/mono và kiểm tra thông tin bổ sung. Không dùng lớp này thay cho chứng cứ toán học, cũng không dùng kiểm thử số để thay lời khẳng định rằng “nghe đúng”.

Một biên bản nên ghi rõ lớp nào đã chạy, lớp nào chưa. “7.052 kiểm tra số pass, chưa chạy engine” chính xác hơn “âm thanh không gian đã hoàn thiện”.

### 11.2. Tuyến đường thử tối thiểu

Dùng âm lượng thoải mái do người thử kiểm soát, không cố gây khó chịu và luôn cho phép dừng:

1. Đứng yên, nguồn lần lượt ở trước, phải, trái, sau cùng khoảng cách.
2. Giữ nguồn cố định, xoay listener; kiểm tra dấu và điểm bàn giao quanh sau lưng.
3. Đi trên vòng tròn bán kính 5; trong mô hình đẳng hướng, gain khoảng cách phải giữ 0.4.
4. Đi thẳng qua các mốc 2, 4, 16, 18, 20 và quay lại; so log với bảng.
5. Bật/tắt lớp vật cản thử nghiệm mà không đổi vị trí; kiểm tra độ mượt và nguyên nhân gain.
6. Teleport listener và đổi scene; nghe xem có âm cũ kéo lê, phát lại hoặc rò voice không.
7. Chuyển mono hoặc chế độ đầu ra hỗ trợ khác; xác nhận nhiệm vụ vẫn có thể hoàn thành.
8. Giảm riêng SFX, nhạc và ambience; không để tín hiệu quan trọng phụ thuộc vào một lớp không thể kiểm soát.

Không yêu cầu người thử tăng âm lượng để “nghe được nguồn rất xa”. Nếu thông tin bị mất, sửa thiết kế khoảng cách, bản phối hoặc tín hiệu thay thế. Một con số gain không thể cho biết mức phát thực tế ở tai vì còn phụ thuộc master, tệp, thiết bị và thiết lập hệ điều hành.

### 11.3. Đo hiệu năng mà không tự đánh lừa

Chuẩn bị cùng một tuyến đi, cùng số nguồn và cùng nội dung. Thay đúng một yếu tố: thuật toán không gian hóa, tần suất query vật cản hoặc ngân sách voice. Tách chi phí điều khiển game khỏi chi phí audio thread nếu công cụ cho phép.

Ghi ít nhất:

- phiên bản engine, nền tảng và cấu hình đầu ra;
- số nguồn đang phát, số voice ảo nếu backend có khái niệm đó;
- số query và tần suất cập nhật;
- dấu hiệu underrun/glitch nếu có công cụ đo phù hợp;
- phương pháp đo, thời lượng và các lần lặp;
- những tình huống chưa thử như thiết bị Bluetooth hoặc chuyển thiết bị khi đang chạy.

Không suy ra “HRTF tốn hơn chính xác N lần” từ chương trình chỉ tính gain số học. Không trộn kết quả từ máy khác với cùng một biểu đồ mà không ghi nhãn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ | Phép thử hoặc cách sửa cụ thể |
|---|---|---|
| Nguồn ở phải nhưng nghe trái | Đảo thứ tự tích có hướng hoặc đổi dấu trục ở adapter | Đặt nguồn tại \(+X\) với listener chuẩn; assert pan dương trước khi qua backend |
| Âm nhỏ đi khi camera lùi, dù nhân vật đứng sát nguồn | Listener theo camera nhưng thiết kế mong vị trí nhân vật | Ghi lại chủ sở hữu listener; thử đặc tả lai có vị trí/hướng rõ |
| Đổi kích thước cửa sổ làm suy giảm khác | Trộn pixel với đơn vị thế giới | Chạy lại cùng snapshot thế giới với hai viewport; kiểm tra điểm chuyển đổi đơn vị |
| Nguồn gần phát quá lớn hoặc NaN | Chia cho khoảng cách zero, thiếu vùng tham chiếu | Thử nguồn trùng listener và kiểm tra gain vẫn hữu hạn |
| Nguồn ở d=5 chỉ còn gain 0.16 thay vì 0.4 | Áp suy giảm hai lần | Tắt một chủ thể suy giảm, đo lại từng nhân tử |
| Tiếng bật/tắt liên tục ở rìa | Cùng một ngưỡng culling cho vào/ra | Dùng hai ngưỡng có thứ tự và test quãng đi qua lại |
| Âm lặp quay lại từ đầu mỗi khi tới gần | Voice vật lý sở hữu luôn đồng hồ logic | Giữ thời điểm/pha logic; backend trở lại theo chính sách đồng bộ, không tạo sự kiện mới |
| Không phân biệt được trước/sau | Dùng hai hệ số pan đơn giản nhưng mong thông tin 3D đầy đủ | Thử cặp nguồn \((3,0,-4)\), \((3,0,4)\); chọn thuật toán/đầu ra phù hợp và thêm tín hiệu khác |
| Cone hướng ngược mesh | Trục hướng phát của asset khác adapter | Vẽ vector hướng phát, thử listener tại ba vị trí trước/cạnh/sau |
| Vật cản lúc có lúc không làm tiếng rung nhanh | Query nhị phân thiếu ổn định hoặc dùng kết quả cũ | Giới hạn tuổi kết quả, làm mượt có chủ đích và kiểm tra source generation |
| Âm giao diện lệch hẳn một tai khi quay camera | Tín hiệu không định vị bị đưa qua nguồn thế giới | Tách đường UI và xác nhận độc lập với transform |
| Chuyển scene còn âm cũ hoặc callback sai nguồn | Không quản lý vòng đời/handle hoặc tái dùng ID | Dừng/dọn theo chủ sở hữu; gắn thế hệ và bỏ kết quả bất đồng bộ không còn hợp lệ |
| Hai nguồn đồng thời gây méo dù từng nguồn bình thường | Thiếu headroom, tổng tín hiệu vượt giới hạn | Đo mixer với tình huống đồng thời, sửa gain staging thay vì clamp từng mẫu tùy tiện |
| Người chơi không nghe stereo không biết thiết bị nào hoạt động | Thông tin nhiệm vụ chỉ nằm ở hướng âm thanh | Thêm trạng thái hiển thị, phụ đề môi trường hoặc chỉ báo phù hợp với thiết kế |

Các nguyên nhân trong bảng là giả thuyết kiểm tra, không phải kết luận tự động. Thay một biến, ghi đầu vào/đầu ra và quay lại ca tối giản trước khi chỉnh cả bản phối.

## 13. Bài thực hành

Dùng công thức và cấu hình của bài trừ khi đề nói khác. Mỗi bài độc lập, không lấy kết quả gain đã sửa ở bài trước làm đầu vào bài sau. Tính số thực với sai số \(10^{-6}\) khi làm tròn. Nộp phép tính và điều kiện biên, không chỉ số cuối.

### Bài 1 — Chuông đối xứng

Listener ở gốc, trước \(-Z\), lên \(+Y\). Hai chuông mono ở \((3,0,-4)\) và \((-3,0,-4)\), gain nguồn/bus/truyền qua đều 1, không cone.

Tính khoảng cách, pan, gain cuối và hai hệ số kênh cho mỗi chuông. Nêu đại lượng nào phải giữ nguyên, đại lượng nào hoán đổi. Nếu dịch đồng thời tất cả vị trí thêm \((100,-20,30)\), kết quả nào được phép thay đổi?

### Bài 2 — Listener 2D không dùng pixel

Nguồn tại \((3,4)\), listener tại \((0,0)\), nửa bề rộng pan \(w=6\). Khoảng cách dùng cấu hình chung. Không cone, không vật cản, gain thiết kế đều 1.

Tính pan và hệ số hai kênh khi góc trục phải \(\theta=0\), sau đó khi \(\theta=\pi/2\). Khoảng cách và gain có đổi không? Nếu cửa sổ tăng gấp đôi kích thước nhưng tọa độ thế giới giữ nguyên, mô hình thế giới này có đổi pan không?

### Bài 3 — Vùng fade không đồng nghĩa giải phóng voice

Nguồn cách listener 18 đơn vị. Gain nguồn 0.5, bus 0.8, truyền qua 0.25, không cone. Tính gain khoảng cách trước/sau fade và gain cuối.

Sau đó dùng đúng một chuỗi trạng thái voice: bắt đầu `false` ở khoảng cách 19, lần lượt lấy mẫu tại 18.5, 20, 20.5, 19, 18.5. Ghi trạng thái sau mỗi mẫu với ngưỡng vào 18.5, ra 20.5. Ở khoảng cách 20, nguồn có thể còn active mà gain bằng zero không?

### Bài 4 — Cone thuộc về nguồn

Nguồn loa ở gốc, hướng phát \((0,0,-1)\); toàn góc trong \(60^\circ\), ngoài \(120^\circ\), gain ngoài 0.25. Gain nguồn 0.8, bus 0.5, truyền qua 1.

Xét riêng hai vị trí listener: \(A=(1,0,-1)\), \(B=(3,0,0)\). Tính góc lệch so với hướng phát, gain cone, gain khoảng cách và gain cuối. Chỉ xét các gain, không cần tính pan. Giải thích vì sao không đem hướng trước của listener thay cho hướng phát của loa.

### Bài 5 — Bán rã và cập nhật

Gain hiện tại là 1, target cố định là 0.4, half-life bằng 0.1 giây. Tính giá trị sau 0.1 giây và sau thêm 0.1 giây nữa. So sánh một bước 0.1 giây với hai bước 0.04 rồi 0.06 giây.

Nêu kết quả khi \(\Delta t=0\), khi half-life bằng zero nhưng \(\Delta t>0\), và khi \(\Delta t<0\). Giải thích vì sao tính tương đương chia nhỏ ở trên không phải chứng minh cho mọi quỹ đạo mục tiêu chuyển động.

### Bài 6 — Sửa một adapter bị lặp quyền sở hữu

Một cảnh mô phỏng dùng centimét. Nguồn ở \((300,0,-400)\) cm, listener ở gốc. Adapter chuyển nguyên số 300 và -400 cho mô hình dùng đơn vị mét quy ước; đồng thời cả game lẫn backend cùng áp đường suy giảm \(r=2,k=1\). Các gain khác đều 1.

1. Chỉ ra lỗi tỷ lệ đơn vị và kết quả gain khi mô hình nhầm khoảng cách thành 500.
2. Sau khi chuyển đơn vị đúng, tính khoảng cách và gain mong đợi.
3. Nếu vẫn nhân cùng suy giảm hai lần tại khoảng cách đúng, gain cuối là bao nhiêu?
4. Đề xuất hai cách phân quyền hợp lệ để không lặp suy giảm.
5. Nêu ba phép kiểm tra tích hợp cần chạy trước khi kết luận đã sửa, trong đó có một kiểm tra không dựa vào tai nghe stereo.

## 14. Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và các điểm cần giải thích</summary>

### Bài 1

Cả hai khoảng cách bằng 5, gain cuối bằng 0.4. Chuông phải có pan 0.6, hệ số trái/phải khoảng \((0.123607,0.380423)\). Chuông trái có pan -0.6, hệ số \((0.380423,0.123607)\).

Khoảng cách, gain và tổng bình phương hệ số kênh giữ nguyên; hai kênh hoán đổi. Dịch cùng nguồn và listener không được làm đổi các kết quả tương đối. Chỉ tọa độ tuyệt đối được đổi. Nếu bài làm đổi gain sau tịnh tiến, rất có thể nó đang tính độ dài của vị trí nguồn thay vì hiệu nguồn–listener.

### Bài 2

Khoảng cách luôn là 5 và gain khoảng cách 0.4.

- Với \(\theta=0\): \(h=3\), pan 0.5, góc hệ số \(3\pi/8\), trái khoảng 0.153073, phải khoảng 0.369552.
- Với \(\theta=\pi/2\): \(h=4\), pan \(2/3\), góc hệ số \(5\pi/12\), trái khoảng 0.103528, phải khoảng 0.386370.

Đổi kích thước cửa sổ không đổi pan trong hợp đồng thế giới này. Một thiết kế bám vị trí trên viewport có thể khác, nhưng phải thay đặc tả và thêm phép chuyển đổi đúng viewport; không trộn hai cách trong cùng hàm.

### Bài 3

Gain nghịch đảo trước fade là \(2/18=1/9\). Fade tại 18 bằng 0.5; gain khoảng cách sau fade là \(1/18\). Ba gain còn lại có tích \(0.5\times0.8\times0.25=0.1\), do đó gain cuối \(1/180\approx0.005556\).

Chuỗi:

| Khoảng cách | Trạng thái sau mẫu |
|---|---|
| 19, khởi đầu không hoạt động | false |
| 18.5 | true |
| 20 | true |
| 20.5 | false |
| 19 | false |
| 18.5 | true |

Ở 20, fade bằng zero nhưng voice vẫn active. Chính sách này dành một vùng im lặng để tránh churn. Runtime phải quyết định giữ pha và thời điểm logical của loop; active không tự bảo đảm việc đó.

### Bài 4

Với \(A\), hướng từ nguồn tới listener tạo góc \(45^\circ\) với hướng loa. Góc nằm giữa \(30^\circ\) và \(60^\circ\), cone bằng 0.625. Khoảng cách \(\sqrt2<2\), gain khoảng cách bằng 1. Gain cuối \(0.8\times0.5\times0.625=0.25\).

Với \(B\), góc \(90^\circ\), cone bằng 0.25. Khoảng cách 3, gain khoảng cách \(2/3\). Gain cuối \(0.8\times0.5\times0.25\times2/3=1/15\approx0.066667\).

Hướng trước của listener quyết định khung nghe; hướng phát của loa quyết định năng lượng tương đối được gửi về phía người nghe trong mô hình. Xoay đầu người nghe không được tự xoay loa. Chúng là hai chủ thể khác nhau.

### Bài 5

Sau một half-life: \(0.4+(1-0.4)/2=0.7\). Sau thêm một half-life: \(0.4+(0.7-0.4)/2=0.55\). Hai bước 0.04 và 0.06 với cùng target cho cùng kết quả 0.7 trong sai số số thực.

\(\Delta t=0\) giữ giá trị hiện tại; half-life bằng zero với thời gian dương đặt ngay target; thời gian âm bị từ chối. Nếu target đổi giữa hai bước, các đoạn của phương trình có target khác nhau, nên không thể thay bằng một bước chỉ dùng target cuối rồi khẳng định giống nhau.

### Bài 6

Adapter đã bỏ qua tỷ lệ 100 cm trên một đơn vị của mô hình. Khoảng cách bị hiểu là 500, vượt fadeEnd=20 nên gain bằng zero.

Đúng ra phải chuyển vị trí nguồn thành \((3,0,-4)\), hoặc chuyển toàn bộ cấu hình sang centimét một cách nhất quán. Chuyển tại biên thường dễ kiểm tra hơn. Khoảng cách đúng là 5, gain mong đợi 0.4. Nếu cùng áp suy giảm hai lần, gain còn \(0.4^2=0.16\).

Hai phân quyền hợp lệ:

- Game chỉ gửi tọa độ đã chuyển và gain thiết kế, backend sở hữu suy giảm theo cấu hình đã xác nhận.
- Game tính đường gain khoảng cách, backend chỉ thực hiện chức năng không gian hóa còn lại với phần suy giảm tương ứng được cấu hình trung tính theo API.

Các kiểm tra có thể gồm: log nguồn/listener và khoảng cách đúng ở đơn vị backend; đặt nguồn bên phải/trái để xác nhận dấu; so gain tại 2, 4, 5, 18, 20; kiểm tra chuyển cảnh và hủy nguồn; thử mono cùng chỉ báo hiển thị để xác nhận nhiệm vụ vẫn dùng được. Chỉ nghe “to hơn trước” chưa chứng minh đã hết lỗi lặp quyền sở hữu.

</details>

## 15. Câu hỏi tự kiểm tra

1. Một trò chơi 2D có bắt buộc mọi nguồn đều dùng vị trí trên màn hình không?
2. Vì sao một hệ số pan không đủ diễn tả đầy đủ trước/sau trong chương trình này?
3. Chọn listener theo nhân vật nhưng hướng theo camera có phải luôn sai không?
4. Tổng bình phương hai hệ số không đổi có chứng minh âm lượng cảm nhận không đổi không?
5. Có thể dùng kết quả query vật cản của cảnh cũ cho nguồn mới trùng ID không?
6. Gain bằng zero có đủ để kết luận nên phát lại one-shot khi người chơi tới gần không?
7. Vì sao không được coi `maxDistance` có cùng nghĩa ở mọi backend?
8. Chương trình Node pass có xác nhận HRTF, loa, tai nghe và phụ đề đã hoạt động đúng không?

<details>
<summary>Mở gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Không. Có thể dùng không gian thế giới, không gian viewport hoặc tín hiệu không định vị; chọn theo vai trò và viết hợp đồng rõ.
2. Hai nguồn trước/phải và sau/phải có thể có cùng thành phần ngang chuẩn hóa, nên cùng pan và gain dù phương vị khác nhau.
3. Không. Listener lai có thể phù hợp góc nhìn thứ ba, nhưng phải ghi rõ vị trí, hướng, chủ sở hữu và cách chuyển cảnh.
4. Không. Đó là một bất biến hệ số của mô hình. Nội dung, downmix và thiết bị còn ảnh hưởng cảm nhận và mức tổng.
5. Không. Cần đối chiếu danh tính cùng thế hệ và tuổi kết quả. ID tái sử dụng không chứng minh đó là cùng emitter.
6. Không. One-shot có vòng đời sự kiện; không nghe thấy không có nghĩa sự kiện chưa diễn ra. Có thể nó đã hết hạn.
7. Vì API có thể dùng nó để chặn đường cong, thêm fade, tối ưu voice hoặc một nghĩa khác. Cần đọc đúng phiên bản và thử ở mốc biết trước.
8. Không. Nó chỉ kiểm tra logic số học đã viết. Tích hợp, đầu ra âm thanh và khả năng tiếp cận cần các bước riêng.

</details>

## 16. Checklist nghiệm thu

- [ ] Mỗi nhóm tín hiệu có lý do dùng không định vị, pan 2D hoặc nguồn 3D.
- [ ] Listener có một chủ sở hữu; vị trí, hướng, đơn vị và thời điểm snapshot được ghi rõ.
- [ ] Thử trước/phải/trái/sau cho đúng dấu ở adapter.
- [ ] Nguồn trùng listener và cơ sở listener suy biến có hành vi xác định.
- [ ] Khoảng cách 2, 4, 5, 18, 20 cho kết quả phù hợp cấu hình đã chọn.
- [ ] Chỉ một lớp sở hữu từng dạng suy giảm và hướng phát.
- [ ] Vật cản có nguồn dữ liệu, thời hạn và chính sách làm mượt rõ ràng.
- [ ] Ngưỡng culling vào/ra không đảo và không làm loop tự phát lại từ đầu ngoài ý muốn.
- [ ] Teleport, đổi camera, pause/resume và đổi scene không rò voice hay dùng callback cũ.
- [ ] Nhiều nguồn đồng thời đã được kiểm tra headroom trong backend thật.
- [ ] Tín hiệu nhiệm vụ vẫn có thể hiểu bằng kênh bổ sung khi mono hoặc không nghe âm thanh.
- [ ] Báo cáo phân biệt kiểm thử số, kiểm tra engine, đo hiệu năng và nghe thử; phần chưa chạy được ghi rõ.

## 17. Tài liệu tham khảo

Các liên kết dưới đây được đối chiếu khi soạn bài. Chọn đúng phiên bản tài liệu theo dự án. Công thức pan đơn giản, đường fade, dữ kiện vườn, chương trình và bài tập là mô hình giảng dạy của bài, không phải khẳng định rằng các backend có cùng triển khai.

1. [W3C: Web Audio API — Recommendation ngày 17/6/2021](https://www.w3.org/TR/2021/REC-webaudio-20210617/): hợp đồng AudioListener, PannerNode, StereoPannerNode và tham số âm thanh.
2. [Godot 4.5: AudioStreamPlayer2D](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer2d.html): định vị hai chiều và listener mặc định.
3. [Godot 4.5: AudioStreamPlayer3D](https://docs.godotengine.org/en/4.5/classes/class_audiostreamplayer3d.html): các thiết lập suy giảm và hướng phát cần đối chiếu riêng.
4. [Godot 4.5: AudioListener3D](https://docs.godotengine.org/en/4.5/classes/class_audiolistener3d.html): chọn vị trí nghe khác camera.
5. [Unity 6.0: AudioSource.spatialBlend](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/spatialblend): ý nghĩa mức tác động 2D/3D trong API.
6. [Unity 6.0: Audio Spatializer SDK](https://docs.unity.com/en-us/engine/6000.0/manual/audio/mixer-native-audio-plugin/spatializer-sdk): phân biệt panner cơ sở với điểm mở rộng thuật toán không gian hóa.
