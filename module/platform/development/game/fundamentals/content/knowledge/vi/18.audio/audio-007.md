# Chuyển nhạc, crossfade và âm nhạc theo diễn biến

> **Trọng tâm bài học:** Chuyển ý định gameplay thành kế hoạch chuyển nhạc và phối stem trên một timeline âm thanh có mốc, lead và quyền sở hữu rõ ràng. **Nguyên tắc cốt lõi:** Giữ riêng desired, pending, committed và đường bao đang chạy; khi ngắt fade phải nối từ vector tại đúng mốc ngắt, không khởi động lại profile cũ hay coi receipt mô phỏng là bằng chứng đã phát đúng trên thiết bị.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chuyển sang đoạn nhạc khác với tăng, giảm các lớp của cùng một bản phối.
2. Chuyển yêu cầu từ gameplay thành một thời điểm tương lai trên lưới beat hoặc ô nhịp của đồng hồ âm thanh.
3. Tính gain của crossfade tuyến tính và equal-power, đồng thời giải thích điều kiện mà mỗi đường cong phù hợp.
4. Tiếp tục một chuyển tiếp bị ngắt từ đúng vector gain hiện tại, thay vì kéo bài cũ trở lại toàn âm lượng.
5. Thiết kế chính sách thay yêu cầu đang chờ, thiếu tài nguyên, gửi lệnh trễ và từ chối từ backend.
6. Kiểm chứng mô hình điều khiển bằng mã chạy độc lập, sau đó xác định phần nào vẫn cần kiểm tra trên engine, thiết bị và bằng nghe thực tế.

## 1. Bối cảnh và kiến thức đầu vào

Âm nhạc tương tác cần phản hồi việc đang xảy ra mà vẫn giữ được câu nhạc, nhịp và khoảng trống cho những âm thanh quan trọng khác. Một khu vườn có thể đổi từ nền yên tĩnh sang tiết tấu chăm cây, rồi thêm giai điệu khi hoàn thành một khu trồng. Nếu mỗi thay đổi nhỏ đều khởi động lại bài nhạc, người chơi sẽ nghe thấy hệ thống điều khiển nhiều hơn là nghe một bản phối có chủ đích.

Kiến thức cần có: vòng lặp cập nhật, thời gian tính bằng giây, mảng và hàm JavaScript, vòng đời tài nguyên âm thanh, gain tuyến tính và bus âm thanh. Không cần đọc bản nhạc để chạy ví dụ; bài quy ước rõ đơn vị beat khi dùng công thức.

Phạm vi ở đây là nhạc nền cho trò chơi. Mã thực hành mô phỏng quyết định và đường bao gain; nó không tạo mẫu PCM, không phát nhạc, không chứng minh độ trễ của thiết bị và không thay thế một bộ phát âm thanh thực.

## 2. Ba cách làm nhạc thay đổi theo trò chơi

### 2.1. Chuyển ngang giữa các đoạn nhạc

**Chuyển ngang** là chọn một đoạn thay cho đoạn hiện tại: đoạn khám phá, đoạn giải đố, đoạn hoàn thành khu vườn. Mỗi đoạn có thể có intro, vùng lặp, điểm thoát, điểm vào hoặc đoạn nối riêng.

Điều cần quyết định không chỉ là tên bài mới:

- Rời đoạn cũ ở beat tiếp theo, ô nhịp tiếp theo hay cuối một câu nhạc?
- Đoạn mới vào từ đầu, từ marker đã soạn hay từ pha tương ứng?
- Có chồng hai đoạn hay phải đi qua một đoạn nối?
- Nhịp độ và hòa âm có tương thích không?
- Đuôi vang của đoạn cũ còn ngân trên bus nào?

Một crossfade dài không tự sửa được hòa âm xung đột hoặc câu nhạc bị cắt sai chỗ. Quy tắc chuyển đoạn là một phần của thiết kế nội dung âm nhạc.

### 2.2. Trộn dọc bằng các stem

**Stem** là một lớp âm nhạc được xuất riêng nhưng có quan hệ thời gian với các lớp khác, chẳng hạn nền hòa âm, bộ gõ và giai điệu. Khi các stem cùng chạy trên một transport, ta thay đổi mật độ phối khí bằng gain của từng lớp.

Ví dụ:

| Trạng thái mong muốn | Nền hòa âm | Bộ gõ | Giai điệu |
| --- | ---: | ---: | ---: |
| QUIET: quan sát khu vườn | 1,0 | 0,0 | 0,0 |
| WORK: đang chăm cây | 0,8 | 0,7 | 0,0 |
| CELEBRATE: khu trồng hoàn tất | 0,6 | 0,4 | 1,0 |

Các số là hệ số gain của stem, chưa nhân Music bus và âm lượng người dùng. Tổng một hàng không bắt buộc bằng 1. Stem là các tín hiệu riêng đã được phối; ép tổng gain bằng 1 có thể làm nền hòa âm nhỏ đi vô lý khi thêm bộ gõ.

Nếu tăng gain một stem đang chạy im lặng, ta làm lộ pha hiện tại của nó. Nếu mỗi lần bật stem lại phát từ đầu, ta tạo ra một phép chuyển đoạn mới và phải giải quyết đồng bộ từ đầu. Hai cách có chi phí và hợp đồng khác nhau.

### 2.3. Điểm nhấn ngắn và đoạn nối

Một đoạn nhạc ngắn báo hoàn thành có thể được phát chồng hoặc nối vào nhạc nền. Nó cần chính sách riêng: một lần cho mỗi sự kiện, có hoặc không chờ beat, không lặp vô hạn khi trạng thái giữ nguyên.

Trong ví dụ chính, CELEBRATE là một **trạng thái phối stem**, không phải một đoạn nhấn phát một lần. Đổi tên trạng thái không biến nó thành one-shot. Nếu cần một câu nhạc chúc mừng phát đúng một lần, hãy thêm kênh lệnh có định danh sự kiện và quy tắc kết thúc riêng.

### 2.4. Tách ý định khỏi lệnh phát

Gameplay nên nói “phối khí mong muốn là WORK”, thay vì trực tiếp gọi tăng gain của ba stem. Music Director chuyển ý định thành kế hoạch; backend mới lập lịch phát hoặc automation.

| Tầng | Dữ liệu sở hữu | Không nên tự làm |
| --- | --- | --- |
| Gameplay | Sự kiện, trạng thái, mức tiến triển | Tự đặt gain từng stem mỗi frame |
| Music policy | Trạng thái mong muốn, ưu tiên, thời gian giữ | Coi callback khung hình là đồng hồ phát nhạc |
| Transport và scheduler | Mốc gốc, lưới nhịp, kế hoạch đã chấp nhận | Tự quyết luật hoàn thành khu trồng |
| Backend | Voice, gain automation, thời điểm thực thi | Đánh dấu gameplay thành công chỉ vì đã nghe nhạc |
| Music bus | Âm lượng người dùng, mute, phối với bus khác | Reset transport khi người dùng kéo thanh âm lượng |

Một nguồn ghi cho mỗi tham số giúp tránh tình huống animation, UI và Music Director cùng sửa gain. Khi cần nhiều ảnh hưởng, kết hợp chúng thành các tầng rõ ràng thay vì tranh ghi cùng một biến.

## 3. Chuẩn bị tài nguyên để việc lập lịch có ý nghĩa

### 3.1. Hợp đồng tối thiểu của một bộ nhạc

Một bộ nhạc tương tác cần metadata do người làm âm nhạc và người tích hợp cùng xác nhận:

- Mã bộ nhạc và phiên bản tài nguyên.
- BPM và đơn vị beat, chẳng hạn một beat là một nốt đen.
- Số beat trong một ô nhịp theo đúng đơn vị đó.
- Mốc vào, mốc bắt đầu lặp, mốc kết thúc lặp và điểm thoát.
- Số mẫu hoặc thời gian chính xác của marker trong dữ liệu đã giải mã.
- Những stem phải đồng bộ và quan hệ pha dự kiến.
- Đoạn nào được phép chồng; đuôi vang nằm trong clip hay trong hiệu ứng.
- Cách xử lý khi thiếu một stem, chưa giải mã xong hoặc stream không kịp.
- Thông tin quyền sử dụng tài nguyên cho dự án.

BPM không mô tả toàn bộ cấu trúc. Hai đoạn cùng 120 BPM vẫn có thể khác cách nhấn, độ dài câu nhạc hoặc hòa âm. Một bản nhạc có pickup trước phách đầu cũng không nên bị gán “mẫu đầu tiên = đầu ô nhịp” nếu điều đó không đúng.

### 3.2. Stem đồng bộ phải có mốc tham chiếu chung

Với ví dụ cố định 120 BPM, 4 beat mỗi ô nhịp, một ô nhịp kéo dài 2 giây. Một vòng 8 ô nhịp dài 16 giây. Ở 48.000 mẫu/giây, nó tương ứng 768.000 mẫu. Đây là dữ kiện do bài chọn, không phải độ dài mọi loop phải tuân theo.

Khi xuất stem:

1. Cùng điểm bắt đầu và cùng độ dài vùng lặp theo mẫu.
2. Cùng định nghĩa beat đầu tiên; không tự cắt phần im lặng đầu ở từng stem khác nhau.
3. Kiểm tra tài nguyên **sau khi import và giải mã**, không chỉ tên file hoặc timeline của phần mềm soạn nhạc.
4. Chốt cách giữ đuôi vang khi loop. Không cắt đuôi tùy tiện rồi trông chờ gain ramp che hết.
5. Kiểm tra từng stem một mình và mọi tổ hợp được phép dùng.

Nếu mẫu đầu cuối không khớp, loop có thể click. Nếu marker lệch, hệ thống có thể lập lịch đúng theo metadata nhưng âm nhạc vẫn sai. Scheduler không thể suy ra ý đồ của người soạn từ tên file.

Với tempo khiến độ dài lý thuyết theo giây không khớp một số nguyên mẫu, dùng marker mẫu của asset làm dữ liệu có thẩm quyền và xác định rõ cách quy đổi sang lưới nhạc. Không làm tròn thời lượng mỗi vòng độc lập rồi cộng dồn sai số mãi.

### 3.3. Hai chiến lược chạy stem

**Chạy tất cả stem, giảm gain các stem chưa cần** giúp giữ chung pha. Cái giá là tài nguyên giải mã, xử lý, bộ nhớ hoặc số voice có thể vẫn bị sử dụng dù tai không nghe thấy stem đó.

**Khởi động stem khi cần** có thể tiết kiệm tài nguyên, nhưng phải bắt đầu đúng thời điểm và đúng offset trên transport. Nếu tài nguyên là stream khó seek hoặc chưa sẵn sàng, việc này có thể không đáp ứng được mốc gần nhất.

Không mặc định “gain bằng 0 = engine chắc chắn không tốn CPU”. Nếu engine có virtualization hoặc culling, phải kiểm tra khi voice được khôi phục nó giữ pha, seek lại hay khởi động lại. Với một prototype nhỏ gồm ba stem, chạy liên tục thường dễ kiểm chứng hơn; với nhiều bộ nhạc dài, cần đo chi phí thực tế và chọn chiến lược theo nền tảng.

Ví dụ mã ở bài giả định **ba stem đã sẵn sàng, cùng chạy và cùng pha**. Đối tượng readiness vẫn có mặt để thể hiện điểm kiểm soát tài nguyên; mô hình không mô phỏng việc tải file hoặc tạo voice.

## 4. Đồng hồ, beat và ô nhịp

### 4.1. Một trục thời gian để ra lệnh

Đồng hồ gameplay trả lời “trò chơi đã mô phỏng tới đâu”. Đồng hồ âm thanh trả lời “lệnh này cần thực thi tại đâu trên timeline âm thanh”. Thời gian thực ngoài đời và bộ đếm frame lại phục vụ mục đích khác.

Chọn một mốc \(t_0\) theo **giây của đồng hồ âm thanh** để định nghĩa beat số 0. Với tempo cố định \(B\) BPM:

\[
T_{\text{beat}}=\frac{60}{B}
\]

Nếu mỗi ô nhịp có \(m\) beat cùng đơn vị:

\[
T_{\text{bar}}=m\,T_{\text{beat}}
\]

Trong nhịp 4/4 của ví dụ, ta chọn một beat là một nốt đen và \(m=4\). Với nhịp khác, phải xác định lại đơn vị; chỉ ghi “6/8” rồi dùng \(m=6\) với mọi kiểu đếm BPM có thể cho kết quả sai.

Trong tích hợp Web Audio, các thời điểm lập lịch dùng cùng trục với AudioContext.currentTime; đây là thời gian của hệ thống âm thanh, không phải số frame trò chơi. Các sự kiện automation cũng có thời điểm riêng trên trục đó. Xem [đặc tả Web Audio](https://www.w3.org/TR/webaudio-1.0/) khi nối mô hình vào backend.

### 4.2. Tìm boundary đủ sớm để chuẩn bị

Giả sử:

- Hiện tại là \(t\).
- Backend cần tối thiểu \(L\) giây để chuẩn bị.
- Khoảng giữa các boundary là \(Q\), ví dụ độ dài một ô nhịp.
- Các boundary là \(t_0+nQ\), với \(n\) nguyên không âm.

Chọn:

\[
n=\max\left(0,\left\lceil\frac{t+L-t_0}{Q}\right\rceil\right)
\qquad
t_{\text{start}}=t_0+nQ
\]

Bài dùng quy tắc “boundary tại hoặc sau thời điểm đủ lead”. Nếu \(t+L\) đúng bằng một boundary thì boundary đó được phép dùng. Một thiết kế yêu cầu **sau nghiêm ngặt** sẽ có kết quả khác và phải ghi rõ.

Ví dụ \(t_0=10\), \(Q=2\), \(L=0,15\), yêu cầu đến lúc \(t=10,3\):

- Thời điểm sớm nhất đủ lead là 10,45.
- Boundary hợp lệ đầu tiên là 12.
- Độ trễ phản hồi của riêng phép lượng tử hóa có thể gần một ô nhịp, cộng lead cần thiết.

Không nên luôn lượng tử hóa mọi hiệu ứng đến cuối một câu dài. Độ nhạy cần thiết của từng tín hiệu quyết định boundary: thay stem có thể chờ ô nhịp; phản hồi UI thường cần chính sách khác.

### 4.3. Lookahead không phải timer đúng beat

Scheduler được gọi tương đối thường xuyên, nhưng nó **gửi lệnh cho một mốc tương lai**. Bài chọn:

- Lead tối thiểu: 0,15 giây.
- Cửa sổ nhìn trước: 0,35 giây.
- Khi boundary nằm trong cửa sổ và vẫn đủ lead, gửi kế hoạch cho backend.

Các giá trị này chỉ là tham số minh họa. Chúng không phải khuyến nghị độ trễ cho mọi thiết bị và không được suy ra từ benchmark.

Timer dùng để thức dậy và bổ sung lịch, không phải để phát chính xác bằng callback tại beat. Nếu game thread đứng quá lâu và thức dậy khi mốc 12 đã không còn đủ lead, mô hình dời sang 14. Nó không gọi phát ngay rồi tuyên bố vẫn đúng ô nhịp.

Giảm FPS có thể không làm sai kết quả **lấy mẫu đường bao theo thời gian**, nhưng vẫn làm scheduler bỏ lỡ cửa sổ gửi lệnh. Phải phân biệt hai tính chất này.

### 4.4. Đổi tempo, pause và thay thiết bị

Mã chính giữ tempo cố định. Đổi từ 120 sang 100 BPM trong khi vẫn dùng mốc gốc cũ cần một tempo map hoặc một transport epoch mới tại marker đã thỏa thuận; không chỉ thay bpm giữa hai lần tính.

Pause cũng cần chính sách rõ:

- Nhạc tiếp tục khi mở menu: giữ transport; thay phối khí hoặc duck trên một tầng riêng nếu cần.
- Cả audio context bị suspend: không giả định đồng hồ âm thanh tiếp tục giống đồng hồ ngoài đời.
- Khi resume hoặc đổi thiết bị: đọc lại trạng thái backend, hủy hoặc tái dựng các kế hoạch chưa còn hợp lệ theo khả năng API.
- Không replay hàng loạt mọi ý định phát sinh trong lúc không có âm thanh. Thường chỉ phối khí mong muốn mới nhất còn hữu ích.

Mô hình không tự xử lý suspend, đổi sample rate hay thay output device. Nó từ chối thời gian đi lùi. Trong sản phẩm, lớp tích hợp phải tạo lại transport hoặc ánh xạ epoch khi đồng hồ thay đổi.

## 5. Crossfade: chọn đường cong theo tín hiệu

### 5.1. Crossfade tuyến tính

Với tiến độ chuẩn hóa \(u\) từ 0 đến 1:

\[
g_A(u)=1-u,\qquad g_B(u)=u
\]

Và tín hiệu trộn:

\[
y(t)=g_A(u)x_A(t)+g_B(u)x_B(t)
\]

Ở giữa, mỗi đoạn có gain 0,5. Nếu hai tín hiệu giống hệt và cùng pha, tổng trở lại tín hiệu gốc. Nếu chúng không tương quan và có cùng công suất, công suất trung bình ở giữa chỉ còn một nửa trường hợp một tín hiệu phát toàn gain.

“Có thể hụt ở giữa” là một dự đoán dưới điều kiện đó, không phải kết luận nghe cho mọi cặp bài. Đặc tính phổ, nhịp, phối khí và mức nguồn đều ảnh hưởng cảm nhận.

### 5.2. Equal-power và điều kiện của nó

Một cặp gain thường dùng:

\[
g_A(u)=\cos\left(\frac{\pi u}{2}\right),\qquad
g_B(u)=\sin\left(\frac{\pi u}{2}\right)
\]

Ta có \(g_A^2+g_B^2=1\). Với hai tín hiệu không tương quan, cùng công suất, điều này giữ tổng công suất kỳ vọng trong mô hình đơn giản.

Nhưng nếu hệ số tương quan là \(\rho\), và mỗi tín hiệu được chuẩn hóa cùng công suất \(P\):

\[
P_y=P\left(g_A^2+g_B^2+2\rho g_Ag_B\right)
\]

Hệ quả ở giữa đường chuyển:

- \(\rho=0\): equal-power giữ \(P_y=P\).
- \(\rho=1\): equal-power cho \(P_y=2P\), lớn hơn khoảng 3,01 dB.
- \(\rho=-1\): có thể triệt tiêu, dù tên đường cong vẫn là equal-power.

Đây là suy luận đại số cho mô hình hai tín hiệu, không phải phép đo loudness của bản nhạc. Không đổi từ linear sang equal-power chỉ vì tên thứ hai nghe “chuyên nghiệp” hơn.

### 5.3. Vì sao ví dụ stem dùng nội suy tuyến tính cả vector

Các profile stem ở bài đã được thiết kế như các trạng thái phối có chủ đích. Ta nội suy từng thành phần:

\[
\mathbf{w}(u)=(1-u)\mathbf{w}_{\text{from}}+
u\mathbf{w}_{\text{to}}
\]

Mục đích là giữ mọi trọng số trên đoạn thẳng giữa hai profile và tạo ra một giới hạn peak bảo thủ dễ chứng minh. Đây không phải equal-power crossfade giữa hai bản master độc lập.

Cũng không nên nhân toàn bộ profile cũ với cosine và profile mới với sine mà không xét stem nào chung nhau. Nếu stem nền xuất hiện trong cả hai profile nhưng chỉ có một voice nền, cách làm đó có thể vô tình tăng gain nó ở giữa. Nếu dùng hai voice phát cùng stem cùng pha, tổng biên độ lại có thể tăng vì tương quan mạnh.

Tách rõ các bài toán:

1. Chuyển giữa hai voice đoạn nhạc độc lập.
2. Thay gain của các stem đang chạy chung transport.
3. Phối hai snapshot bus có thành phần chồng nhau.

Chúng có thể dùng các đường cong khác nhau.

### 5.4. Headroom cần được tính cho lúc chồng, không chỉ điểm cuối

Nếu stem thứ \(i\) có peak tuyệt đối bị chặn bởi \(p_i\), gain không âm \(w_i\), và Music bus có gain \(M\), thì theo bất đẳng thức tam giác:

\[
|y|\le M\sum_i w_i p_i
\]

Giới hạn này giả định \(p_i\) thực sự chặn mẫu tín hiệu tại điểm đang cộng. Nó không tự bao phủ overshoot sau resampling, hiệu ứng phía sau, limiter, true-peak giữa các mẫu hoặc loudness cảm nhận.

Với:

- \(p=[0,8;\ 0,6;\ 0,5]\).
- \(M=0,5\).
- Ba profile ở bảng đầu bài.

Ta có:

| Profile | Tổng \(w_ip_i\) | Giới hạn sau Music bus |
| --- | ---: | ---: |
| QUIET | 0,80 | 0,400 |
| WORK | 1,06 | 0,530 |
| CELEBRATE | 1,22 | 0,610 |

Do nội suy vector tuyến tính tạo tổ hợp lồi, giới hạn ở mọi điểm trên một fade không lớn hơn giới hạn lớn nhất của hai đầu. Khi ngắt fade và bắt đầu từ giá trị đang có, tính chất này tiếp tục đúng nếu profile mới cũng thuộc tập đã kiểm tra.

Con số 0,61 không chứng minh nhạc “to vừa đủ”, không thay thế đo peak/loudness của asset và không áp dụng cho một bus đang có thêm tín hiệu ngoài ba stem. Nó là một bất biến của ví dụ số học.

### 5.5. Click, đuôi vang và mức 0

Thay gain đột ngột giữa lúc tín hiệu khác 0 có thể tạo gián đoạn. Gain ramp giúp giảm loại gián đoạn này, nhưng không sửa mọi lỗi loop hoặc giải mã.

Khi dùng đường cong có điều kiện đầu vào chặt, không mặc định mọi kiểu ramp đều cho phép đi tới gain 0 theo cùng cách. Có thể fade tới một ngưỡng nhỏ rồi đặt 0 đúng theo hợp đồng API, hoặc dùng dạng automation có hỗ trợ endpoint 0. Cần tra chính API đang dùng.

Đuôi reverb nằm sau gain của voice có thể tiếp tục ngân sau khi voice đã giảm về 0. Chọn giữ đuôi, fade cả return bus hay xóa effect state theo ý đồ nghệ thuật. Đừng coi mọi âm còn nghe sau thời điểm stop là lỗi scheduler.

## 6. Yêu cầu mới đến khi yêu cầu cũ chưa xong

### 6.1. Bốn khái niệm phải được nhìn thấy riêng

Giả sử người chơi chuyển QUIET → WORK → CELEBRATE rất nhanh:

- **Desired:** trạng thái mới nhất gameplay muốn.
- **Pending:** yêu cầu còn được thay thế trước khi backend nhận.
- **Committed:** kế hoạch tương lai đã được backend chấp nhận.
- **Rendering:** đường bao đang tác động theo đồng hồ âm thanh.

Desired và âm thanh đang nghe không cần luôn giống nhau trong từng mili giây. Mục tiêu là độ trễ có chính sách, không phải một biến tên currentMusic che cả bốn nghĩa.

Ví dụ mã coalesce pending theo “mới nhất thắng”. Nó không duy trì một FIFO mọi yêu cầu trạng thái, vì phát lần lượt WORK, QUIET, WORK đã lỗi thời thường tạo ra nhạc nhấp nháy.

### 6.2. Cửa sổ đã commit có giới hạn

Mô hình cho phép tối đa một kế hoạch tương lai đã commit. Khi kế hoạch đó chưa bắt đầu, yêu cầu mới được xếp ở boundary sau nó. Mô hình **không hủy lệnh đã được backend chấp nhận**.

Đây là lựa chọn để giữ hợp đồng dễ kiểm chứng, không phải hạn chế bắt buộc của mọi engine. Một backend có thể hỗ trợ hủy lịch, nhưng khi đó cần xác minh nó hủy cả:

- Lịch automation cũ.
- Voice dự định bắt đầu.
- Lệnh dừng hoặc giải phóng cũ.
- Callback hay công việc bất đồng bộ có thể gửi lại kết quả cũ.

Một revision token chỉ giúp nhận ra kết quả cũ trong mã điều khiển. Nó không tự thu hồi lệnh đã đi vào hệ thống âm thanh. Chỉ “bỏ qua callback” mà không hủy automation có thể khiến âm thanh thật đi một đường, model đi một đường.

### 6.3. Ngắt fade từ giá trị nào?

Fade từ QUIET sang CELEBRATE chạy từ giây 12 tới 16. Tại giây 14, vector đang là:

\[
[0,8;\ 0,2;\ 0,5]
\]

Nếu cần chuyển sang WORK từ giây 14 tới 18, dùng vector đó làm điểm đầu. Không reset QUIET về \([1;0;0]\), không đặt CELEBRATE thành \([0,6;0,4;1]\) rồi mới fade.

Một lịch mới tại tương lai cũng không được xóa diễn biến đang xảy ra **trước** thời điểm lịch mới bắt đầu. Nếu đang ở 13,7 và muốn ngắt tại 14, đường cũ phải tiếp tục từ 13,7 tới 14. Mã bên dưới giữ tối đa một đoạn đang chạy và một đoạn tương lai; khi đồng hồ tiến lên, nó rút gọn lịch mà vẫn giữ đường thẳng tương đương.

Đây là chỗ một đối tượng đơn giản chỉ có from, to, start dễ sai: gán ngay from bằng giá trị ở 14 khi đồng hồ còn ở 13,7 làm gain nhảy sớm 0,3 giây.

### 6.4. Không có asset mới thì giữ nhạc cũ

Nếu bộ nhạc chưa sẵn sàng khi tới cửa sổ gửi lệnh:

1. Không công bố đã chuyển thành công.
2. Giữ bộ nhạc cũ.
3. Dời pending tới boundary sau.
4. Chỉ gửi kế hoạch khi tài nguyên và backend cùng đáp ứng hợp đồng.

Mã giả định callback commit(plan) đồng bộ, không gọi ngược vào Director, trả true nếu nhận toàn bộ kế hoạch. false nghĩa là **chưa lập lịch bất kỳ phần nào**. Nếu một backend có thể nhận một nửa các stem rồi mới lỗi, nó không đáp ứng hợp đồng đó. Lớp tích hợp phải có quy trình phục hồi riêng, chẳng hạn cô lập bus và dựng lại graph, chứ không trả false như thể chưa có gì xảy ra.

Không retry hàng nghìn lần trong cùng một frame. Ví dụ dời một ô nhịp khi thiếu readiness hoặc bị từ chối trong cửa sổ commit.

### 6.5. Giảm dao động từ dữ liệu gameplay

Chính sách âm nhạc có thể cần:

- Ngưỡng vào và ra khác nhau cho mức tiến triển.
- Thời gian tối thiểu trước khi rời một trạng thái.
- Thời gian giảm cường độ dài hơn thời gian tăng.
- Ưu tiên riêng cho menu, cutscene hay quyền điều khiển người dùng.
- Mức độ ảnh hưởng có giới hạn; một cây được tưới lại không reset toàn bộ bài nhạc.

Các cơ chế này nằm **trước** scheduler trong ví dụ. Chương trình không triển khai hysteresis hay dwell time cho gameplay. Nó nhận các yêu cầu trạng thái đã được quyết định.

### 6.6. Luồng quyết định trước một boundary

```mermaid
flowchart TD
    A["Gameplay gửi trạng thái mong muốn"] --> B["Music policy lọc dao động"]
    B --> C["Thay pending bằng ý định mới nhất"]
    C --> D["Tính boundary theo đồng hồ audio và lead"]
    D --> E{"Mốc đã vào cửa sổ gửi?"}
    E -->|"Chưa"| F["Giữ pending và tiếp tục nhạc cũ"]
    F --> D
    E -->|"Đã tới"| G{"Còn đủ lead và tài nguyên sẵn sàng?"}
    G -->|"Không"| H["Dời boundary; không báo thành công"]
    H --> D
    G -->|"Có"| I["Lấy vector tại mốc bắt đầu"]
    I --> J{"Backend nhận trọn kế hoạch?"}
    J -->|"Không"| H
    J -->|"Có"| K["Ghi committed; giữ đoạn cũ trước mốc"]
    K --> L["Render fade theo timeline âm thanh"]
    L --> M["Thu gọn lịch và kiểm tra vòng đời"]
```

Sơ đồ biểu diễn hợp đồng điều khiển, không biểu diễn một audio thread thực. Nếu có một mốc tương lai đã committed, thay đổi mới phải tuân thủ chính sách không hủy của backend minh họa.

## 7. Ví dụ hoàn chỉnh: phối nhạc cho khu vườn

### 7.1. Dữ kiện và đầu ra

Ba stem cùng chạy, cùng pha, không đổi pitch và không đổi BPM:

- pad: lớp nền, peak chặn 0,8.
- pulse: tiết tấu, peak chặn 0,6.
- melody: giai điệu, peak chặn 0,5.
- Music bus \(M=0,5\); ba profile như mục 2.
- \(t_0=10\) giây, 120 BPM, 4 beat/ô nhịp.
- Boundary là đầu ô nhịp; fade dài 8 beat = 4 giây.
- Lead 0,15 giây; horizon 0,35 giây.
- Backend mô phỏng sẵn sàng và nhận toàn bộ kế hoạch.

Chuỗi yêu cầu chính:

| Thời điểm âm thanh | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| 10,1 | Muốn WORK | Pending ở 12 |
| 10,3 | Muốn CELEBRATE | Thay pending WORK; vẫn ở 12 |
| 11,7 | Scheduler cập nhật | Commit fade bắt đầu 12, kết thúc 16 |
| 12,3 | Muốn WORK | Pending mới ở 14 |
| 13,7 | Scheduler cập nhật | Commit ngắt fade tại 14, hoàn tất WORK ở 18 |

Đầu ra cần có là receipt có thời điểm, vector bắt đầu đúng khi ngắt, vector kết thúc, số kiểm tra và giới hạn peak của các profile. Không cần file nhạc để kiểm chứng phần này.

### 7.2. Vì sao chọn các quyết định này?

**Giữ stem chạy chung transport** để bài tập tập trung vào phối và thời điểm, không trộn thêm bài toán giải mã/seek. Đổi lại, ví dụ không đại diện cho chi phí nhiều stream nhạc trên thiết bị yếu.

**Lượng tử hóa theo ô nhịp** để thay phối có điểm tựa nghe được. Độ trễ có thể gần 2 giây hoặc hơn khi cộng lead; nếu trải nghiệm yêu cầu phản hồi nhanh hơn, cần chọn beat hoặc một kênh nhấn khác thay vì nói model sai.

**Fade dài 4 giây** để có thể quan sát một fade bị ngắt ở giữa. Đây là quyết định giảng dạy, không phải fade tối ưu cho mọi nhạc.

**Nội suy tuyến tính các stem** để giữ profile thành tổ hợp lồi và tính được giới hạn peak bảo thủ. Không dùng kết quả này để khẳng định loudness ổn định.

**Mới nhất thắng cho pending** để không replay ý định đã lỗi thời. Riêng committed giữ nguyên theo hợp đồng backend của bài.

**Tách Music bus** để âm lượng người dùng không sửa gain tương đối, beat hoặc offset của stem.

### 7.3. Nhánh biên phải dự kiến

- Yêu cầu tới quá sát boundary: dời mốc, không phát muộn dưới nhãn “đúng nhịp”.
- Stem chưa sẵn sàng: giữ profile cũ, pending đi tới ô nhịp sau.
- Backend từ chối: không đổi model thành thành công.
- Tên trạng thái không tồn tại, BPM không dương hoặc trọng số không hữu hạn: báo lỗi trước khi phát lệnh hợp lệ.
- Thời gian đi lùi: báo lỗi, yêu cầu lớp tích hợp xử lý epoch.
- Yêu cầu cùng pending lặp lại: không tăng revision hay reset lịch.
- Yêu cầu quay về target hiện hữu khi chưa commit thay đổi khác: xóa pending lỗi thời.
- Yêu cầu thay một kế hoạch đã commit nhưng chưa tới mốc: giữ kế hoạch đó; đặt thay đổi mới ở boundary sau.

## 8. Ví dụ JavaScript chạy độc lập

Có thể lưu khối sau thành một file JavaScript trong môi trường học của bạn và chạy bằng Node.js, hoặc chạy qua stdin. Không cần package ngoài.

Các lớp chỉ mô tả timeline gain và quyết định scheduler. Callback commit trong ca chính chỉ lưu receipt vào một mảng kiểm thử. Nó không điều khiển loa, không phát sinh buffer audio và không kiểm tra sample-accurate playback.

Mỗi lần touch() tiến đồng hồ sẽ bỏ lịch sử cũ. sample(t) chỉ cho phép truy vấn từ thời gian còn giữ trở đi; đây là thiết kế lưu trữ có giới hạn, không phải bộ ghi lại toàn bộ session. Mảng receipts chỉ dùng cho ca kiểm thử hữu hạn, không phải mẫu log không giới hạn cho sản phẩm.

```javascript
"use strict";
let checks = 0;
function ok(condition, label) {
  checks++;
  if (!condition) throw new Error("CHECK: " + label);
}
function near(a, b, label, eps = 1e-9) {
  ok(Number.isFinite(a) && Math.abs(a - b) <= eps, label);
}
function same(a, b, eps = 1e-9) {
  return a.length === b.length &&
    a.every((v, i) => Math.abs(v - b[i]) <= eps);
}
function rejects(fn, label) {
  let thrown = false;
  try { fn(); } catch (_) { thrown = true; }
  ok(thrown, label);
}
function finite(x, name) {
  if (!Number.isFinite(x)) throw new RangeError(name);
  return x;
}
function positive(x, name) {
  finite(x, name);
  if (x <= 0) throw new RangeError(name);
  return x;
}
function vector(a, size) {
  if (!Array.isArray(a) || a.length !== size ||
      a.some(v => !Number.isFinite(v) || v < 0 || v > 1)) {
    throw new RangeError("weight vector");
  }
  return a.slice();
}
function mix(a, b, u) {
  const x = Math.max(0, Math.min(1, u));
  return a.map((v, i) => v + (b[i] - v) * x);
}
function gridAtOrAfter(t, origin, step) {
  finite(t, "time"); finite(origin, "origin");
  positive(step, "step");
  const index = Math.max(0, Math.ceil((t - origin) / step));
  if (!Number.isSafeInteger(index)) throw new RangeError("grid index");
  let at = origin + index * step;
  if (at < t) at = origin + (index + 1) * step;
  if (!Number.isFinite(at) || at < t) throw new RangeError("grid precision");
  return at;
}
function pairGains(u, mode) {
  finite(u, "progress");
  if (u < 0 || u > 1) throw new RangeError("progress");
  if (mode === "linear") return [1 - u, u];
  if (mode === "equalPower") {
    return [Math.cos(u * Math.PI / 2), Math.sin(u * Math.PI / 2)];
  }
  throw new RangeError("curve");
}
function peakBound(weights, peaks, master) {
  vector(weights, peaks.length); vector(peaks, peaks.length);
  if (!Number.isFinite(master) || master < 0 || master > 1) {
    throw new RangeError("master");
  }
  return master * weights.reduce((s, w, i) => s + w * peaks[i], 0);
}
class LinearMix {
  constructor(initial, origin) {
    this.size = initial.length;
    this.base = vector(initial, this.size);
    this.floor = finite(origin, "origin");
    this.segments = [];
  }
  sample(t) {
    finite(t, "sample time");
    if (t < this.floor) throw new RangeError("history discarded");
    let result = this.base.slice();
    for (const s of this.segments) {
      if (t < s.at) break;
      result = mix(s.from, s.to, (t - s.at) / s.duration);
    }
    return result;
  }
  target() {
    const last = this.segments[this.segments.length - 1];
    return (last ? last.to : this.base).slice();
  }
  advance(t) {
    const value = this.sample(t);
    const past = this.segments.filter(s => s.at <= t);
    const latest = past[past.length - 1];
    const next = this.segments.filter(s => s.at > t);
    const active = latest && t < latest.at + latest.duration;
    this.base = value;
    this.floor = t;
    this.segments = active
      ? [{
          at: t, duration: latest.at + latest.duration - t,
          from: value.slice(), to: latest.to.slice()
        }, ...next]
      : next;
  }
  schedule(at, to, duration) {
    positive(duration, "duration");
    const target = vector(to, this.size);
    const from = this.sample(at);
    const end = at + duration;
    if (!Number.isFinite(end) || end <= at) throw new RangeError("end");
    const before = this.segments.filter(s => s.at < at);
    if (before.length >= 2) throw new Error("too many committed segments");
    this.segments = [...before, {
      at, duration, from, to: target
    }];
  }
}
class MusicDirector {
  constructor({
    states, initial = "QUIET", origin = 10, bpm = 120,
    beatsPerBar = 4, fadeBeats = 8, lead = 0.15,
    horizon = 0.35, ready = () => true, commit = () => true
  }) {
    this.origin = finite(origin, "origin");
    this.beat = 60 / positive(bpm, "bpm");
    if (!Number.isInteger(beatsPerBar) || beatsPerBar < 1) {
      throw new RangeError("beatsPerBar");
    }
    this.bar = this.beat * beatsPerBar;
    this.fade = this.beat * positive(fadeBeats, "fadeBeats");
    this.lead = positive(lead, "lead");
    this.horizon = positive(horizon, "horizon");
    if (horizon < lead) throw new RangeError("horizon < lead");
    if (typeof ready !== "function" || typeof commit !== "function") {
      throw new TypeError("callbacks");
    }
    this.states = new Map(Object.entries(states));
    if (!this.states.has(initial)) throw new RangeError("initial");
    const size = this.states.get(initial).length;
    if (size === 0) throw new RangeError("empty stems");
    for (const [name, weights] of this.states) {
      this.states.set(name, vector(weights, size));
    }
    this.mix = new LinearMix(this.states.get(initial), origin);
    this.now = origin;
    this.ready = ready;
    this.commit = commit;
    this.pending = null;
    this.locked = null;
    this.revision = 0;
  }
  touch(now) {
    finite(now, "now");
    if (now < this.now) throw new RangeError("clock moved backwards");
    this.mix.advance(now);
    this.now = now;
    if (this.locked && now >= this.locked.at) this.locked = null;
  }
  boundary(now) {
    const earliest = Math.max(
      now + this.lead,
      this.locked ? this.locked.at + this.bar : this.origin
    );
    return gridAtOrAfter(earliest, this.origin, this.bar);
  }
  want(name, now) {
    if (!this.states.has(name)) throw new RangeError("unknown state");
    this.touch(now);
    if (this.pending && this.pending.name === name) return "duplicate";
    if (same(this.states.get(name), this.mix.target())) {
      this.pending = null;
      return "already-target";
    }
    this.pending = {
      name, revision: ++this.revision, at: this.boundary(now)
    };
    return "queued";
  }
  postpone() {
    this.pending.at = gridAtOrAfter(
      Math.max(this.pending.at + this.bar, this.now + this.lead),
      this.origin, this.bar
    );
  }
  tick(now) {
    this.touch(now);
    if (!this.pending) return "idle";
    if (this.pending.at < now + this.lead) {
      this.pending.at = this.boundary(now);
    }
    if (this.pending.at > now + this.horizon) return "queued";
    if (this.locked) return "locked";
    if (!this.ready(this.pending.name)) {
      this.postpone();
      return "not-ready";
    }
    const p = this.pending;
    const from = this.mix.sample(p.at);
    const to = this.states.get(p.name).slice();
    const plan = Object.freeze({
      revision: p.revision, name: p.name, at: p.at,
      duration: this.fade,
      from: Object.freeze(from.slice()), to: Object.freeze(to.slice())
    });
    // Contract: synchronous, no reentry; false means NOTHING was scheduled.
    if (this.commit(plan) !== true) {
      this.postpone();
      return "backend-refused";
    }
    this.mix.schedule(p.at, to, this.fade);
    this.locked = { at: p.at, revision: p.revision };
    this.pending = null;
    return "committed";
  }
}
const states = {
  QUIET: [1, 0, 0],
  WORK: [0.8, 0.7, 0],
  CELEBRATE: [0.6, 0.4, 1]
};
const peaks = [0.8, 0.6, 0.5];
const master = 0.5;
const receipts = []; // Test-only collection, not a production log.
const director = new MusicDirector({
  states,
  commit: plan => { receipts.push(plan); return true; }
});
ok(director.want("WORK", 10.1) === "queued", "first intent");
ok(director.want("CELEBRATE", 10.3) === "queued", "latest pending wins");
near(director.pending.at, 12, "first bar");
ok(director.tick(11.7) === "committed", "prepare before boundary");
ok(receipts.length === 1 && receipts[0].name === "CELEBRATE", "one receipt");
const beforeFirst = director.mix.sample(11.9);
const atFirst = director.mix.sample(12);
const beforeInterrupt = director.mix.sample(14);
ok(same(beforeFirst, states.QUIET), "future plan does not start early");
ok(same(atFirst, states.QUIET), "continuous first start");
ok(same(beforeInterrupt, [0.8, 0.2, 0.5]), "first fade midpoint");
ok(director.want("WORK", 12.3) === "queued", "new intent during fade");
near(director.pending.at, 14, "next bar for interrupt");
ok(director.tick(13.7) === "committed", "commit interrupt");
ok(same(receipts[1].from, beforeInterrupt), "sample actual vector");
ok(same(director.mix.sample(14), beforeInterrupt), "no reset on interrupt");
ok(same(director.mix.sample(16), [0.8, 0.45, 0.25]), "new midpoint");
ok(same(director.mix.sample(18), states.WORK), "new endpoint");
let maximumBound = 0;
for (let i = 0; i <= 2000; i++) {
  const t = 13.7 + i * (4.3 / 2000);
  const w = director.mix.sample(t);
  ok(w.every(x => x >= 0 && x <= 1), "bounded weights");
  const bound = peakBound(w, peaks, master);
  maximumBound = Math.max(maximumBound, bound);
  ok(bound <= 0.61 + 1e-9, "conservative peak cap");
}
director.tick(18);
ok(director.mix.segments.length <= 2, "bounded segment storage");
rejects(() => director.tick(17), "backward clock rejected");
rejects(() => director.want("MISSING", 18), "unknown state rejected");
rejects(() => new MusicDirector({ states, bpm: 0 }), "invalid bpm");
rejects(() => new MusicDirector({ states, horizon: 0.1 }), "bad horizon");
rejects(() => new MusicDirector({
  states: { QUIET: [1, NaN] }
}), "invalid weights");
rejects(() => peakBound([1], [1], 2), "invalid master");
rejects(() => gridAtOrAfter(1, 0, 0), "invalid grid");
for (let i = 0; i <= 1000; i++) {
  const t = 10 + i * 0.0137;
  const q = gridAtOrAfter(t, 10, 2);
  ok(q >= t, "not before requested time");
  near((q - 10) / 2, Math.round((q - 10) / 2), "on grid");
  ok(q - t < 2 + 1e-9, "nearest eligible grid point");
}
const l = pairGains(0.5, "linear");
const e = pairGains(0.5, "equalPower");
near(l[0] + l[1], 1, "linear gain sum");
near(e[0] ** 2 + e[1] ** 2, 1, "equal power squared sum");
near((e[0] + e[1]) ** 2, 2, "correlated equal-power boost");
rejects(() => pairGains(2, "linear"), "bad progress");
const late = new MusicDirector({ states });
late.want("WORK", 10.1);
ok(late.tick(11.95) === "queued", "late call cannot rescue missed bar");
near(late.pending.at, 14, "late request deferred");
let available = false;
const loading = new MusicDirector({
  states, ready: () => available
});
loading.want("WORK", 10.1);
ok(loading.tick(11.7) === "not-ready", "unready plan not committed");
ok(same(loading.mix.sample(12), states.QUIET), "old music stays");
near(loading.pending.at, 14, "not-ready moves one bar");
available = true;
ok(loading.tick(13.7) === "committed", "ready at next boundary");
let accepted = false;
const refusing = new MusicDirector({
  states, commit: () => accepted
});
refusing.want("WORK", 10.1);
ok(refusing.tick(11.7) === "backend-refused", "backend refusal");
ok(refusing.locked === null && same(refusing.mix.target(), states.QUIET),
  "no local success after refusal");
accepted = true;
ok(refusing.tick(13.7) === "committed", "retry next bar");
const locked = new MusicDirector({ states });
locked.want("CELEBRATE", 10.1);
locked.tick(11.7);
locked.want("WORK", 11.8);
near(locked.pending.at, 14, "cannot cancel committed boundary");
ok(locked.tick(11.8) === "queued", "one future committed command only");
const cancelPending = new MusicDirector({ states });
cancelPending.want("WORK", 10.1);
ok(cancelPending.want("QUIET", 10.2) === "already-target", "cancel pending");
ok(cancelPending.pending === null, "pending gone");
const duplicates = new MusicDirector({ states });
duplicates.want("WORK", 10.1);
const rev = duplicates.pending.revision;
ok(duplicates.want("WORK", 10.2) === "duplicate", "same pending no reset");
ok(duplicates.pending.revision === rev, "revision stable");
const compact = new MusicDirector({ states });
compact.want("CELEBRATE", 10.1);
compact.tick(11.7);
for (let i = 0; i <= 1000; i++) {
  const t = 11.7 + i * (4.3 / 1000);
  compact.tick(t);
  const u = Math.max(0, Math.min(1, (t - 12) / 4));
  ok(same(compact.mix.sample(t), mix(states.QUIET, states.CELEBRATE, u)),
    "compaction preserves linear curve");
  ok(compact.mix.segments.length <= 2, "bounded storage after every tick");
}
console.log(JSON.stringify({
  checks,
  firstStart: receipts[0].at,
  interruptStart: receipts[1].at,
  interruptFrom: receipts[1].from.map(x => +x.toFixed(4)),
  finalWeights: director.mix.sample(18).map(x => +x.toFixed(4)),
  sampledPeakBound: +maximumBound.toFixed(4),
  profilePeakCap: Math.max(...Object.values(states).map(
    w => peakBound(w, peaks, master)
  ))
}, null, 2));
```

### 8.1. Kết quả thực thi và cách đọc

Kết quả của chương trình:

```json
{
  "checks": 9049,
  "firstStart": 12,
  "interruptStart": 14,
  "interruptFrom": [0.8, 0.2, 0.5],
  "finalWeights": [0.8, 0.7, 0],
  "sampledPeakBound": 0.53,
  "profilePeakCap": 0.61
}
```

- **firstStart** và **interruptStart** là mốc trong receipt mô phỏng, không phải thời điểm âm thanh đo được từ loa.
- **interruptFrom** chứng minh điểm đầu của lần ngắt lấy từ đường bao đang chạy tại giây 14.
- **finalWeights** là WORK, không bị điểm cuối CELEBRATE cũ tại giây 16 ghi đè trở lại.
- **sampledPeakBound** là giá trị lớn nhất của công thức chặn peak trên các điểm đã lấy mẫu từ 13,7 tới 18; nó không phải peak đo của một file nhạc.
- **profilePeakCap** là giới hạn 0,61 trên toàn bộ profile được phép. Ca chính bị ngắt trước khi đạt CELEBRATE nên không cần chạm 0,61.
- **checks** đếm các lời gọi kiểm tra thực thi, không phải số trường hợp người dùng hay số thiết bị đã thử.

Chương trình còn kiểm tra boundary, thời gian đi lùi, dữ liệu sai, thiếu readiness, backend từ chối, pending trùng, hủy pending lỗi thời và kích thước lịch có giới hạn. Nhiều điểm lấy mẫu giúp phát hiện lỗi triển khai, nhưng chứng minh tổ hợp lồi ở mục 5 mới giải thích tại sao giới hạn peak đúng cho cả đoạn thẳng, không chỉ vài điểm kiểm thử.

### 8.2. Hợp đồng và giới hạn của các lớp

**MusicDirector** nhận thời gian đơn điệu; mọi lần want hoặc tick đều tiến thời gian quan sát. Truy vấn sample trong tương lai không tiến đồng hồ, nhờ đó có thể dự đoán vector ở mốc commit.

**LinearMix** dùng các đoạn tuyến tính. Khi advance rút ngắn phần đã qua của đoạn đang chạy, điểm đầu mới là giá trị tại thời điểm rút ngắn và thời lượng còn lại giữ nguyên điểm cuối. Điều đó bảo toàn đường thẳng trong sai số số học dấu phẩy động của ca học tập.

**gridAtOrAfter** chọn bảo thủ: nếu làm tròn số tạo ra một mốc nhỏ hơn yêu cầu, nó tiến sang boundary sau. Gần sát một boundary, sai số biểu diễn có thể dẫn tới chọn ô nhịp muộn hơn. Sản phẩm cần chính sách dung sai theo mẫu và miền thời gian đã kiểm chứng, không tùy tiện trừ một epsilon lớn khiến lịch đi vào quá khứ.

**commit** phải tuân thủ hợp đồng đồng bộ và không reentry. Mã không xử lý callback ném lỗi sau khi backend đã thực thi một phần, ứng dụng khác sửa timeline, clock reset hoặc tài nguyên bị thu hồi giữa readiness và thực thi. Các trường hợp đó thuộc hợp đồng tích hợp cần kiểm tra riêng.

Các cấu hình trong demo là hữu hạn, có số stem nhỏ và tempo không đổi. Hàm kiểm tra đầu vào minh họa một số lỗi thông dụng; nó không được quảng cáo là thư viện transport bao phủ mọi giá trị số học cực đoan hoặc mọi định dạng metadata.

## 9. Ánh xạ vào engine mà không đánh mất hợp đồng

### 9.1. Ranh giới tích hợp trước khi chọn API

Backend cần nhận đủ: revision, tên bộ nhạc, thời điểm bắt đầu, thời lượng fade, vector đầu/cuối và phạm vi sở hữu session. Nó phải xác định xem asset có sẵn, voice có đúng pha và timeline cũ có thể được nối tiếp đúng không.

Tối thiểu phải trả lời:

1. Thời gian plan.at đang thuộc đồng hồ nào?
2. Backend có đủ lead tại lúc nhận không?
3. Một kế hoạch cho nhiều stem có thể thất bại một phần không?
4. Đường bao cũ trước plan.at có được giữ nguyên khi thay lịch sau mốc đó không?
5. Khi scene kết thúc, ai hủy lịch, dừng voice và giải phóng tham chiếu?
6. Lệnh cũ có thể quay lại từ một callback tải bất đồng bộ không?

Đừng dùng một phép gán volume trong Update làm bằng chứng rằng hệ thống đã triển khai cùng semantics với chương trình. Mô hình dự đoán gain theo timeline; engine cần cơ chế có độ phân giải và hợp đồng phù hợp.

### 9.2. Web Audio

Một cách ánh xạ là mỗi stem qua một GainNode, rồi vào Music bus. Dùng automation của AudioParam để mô tả ramp theo timeline âm thanh. Khi ngắt, cần giữ giá trị dự kiến tại mốc ngắt trước khi đặt ramp mới; cancelAndHoldAtTime có semantics giữ giá trị, khác với chỉ xóa các sự kiện đã lập lịch. Kiểm tra hỗ trợ API trên môi trường mục tiêu và không giả định fallback giữ nguyên đường cũ. Đây là điểm tích hợp cần thử, không phải adapter hoàn chỉnh đi kèm bài. [Đặc tả AudioParam](https://www.w3.org/TR/webaudio-1.0/#AudioParam)

Trong mô hình “stem đã chạy”, tăng gain không cần tạo lại voice. Nếu chọn dừng voice để tiết kiệm tài nguyên, backend phải bổ sung hợp đồng offset và tạo voice mới thích hợp. Các vấn đề autoplay, quyền bắt đầu audio từ tương tác người dùng và trạng thái context phải được xử lý trước khi nhận plan thành công.

### 9.3. Unity

Dùng đồng hồ âm thanh làm tham chiếu, thay vì tích lũy Time.deltaTime để đếm bài nhạc. AudioSettings.dspTime cung cấp thời gian của hệ thống audio; việc ứng dụng pause/suspend cần được xét theo hành vi được mô tả cho phiên bản dùng trong dự án. [AudioSettings.dspTime](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosettings/dsptime)

AudioSource.PlayScheduled cho phép đặt mốc phát trên timeline đó, phù hợp với việc chuẩn bị trước các đoạn cần nối theo thời gian. Lệnh phát có lịch và automation gain là hai vấn đề riêng: đặt đúng mốc phát chưa chứng minh ramp volume được render ở cùng độ chính xác. Cần thiết kế và kiểm tra đường điều khiển gain của backend, không suy ra điều đó từ tên PlayScheduled. [AudioSource.PlayScheduled](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/playscheduled)

### 9.4. Godot

AudioStreamInteractive tổ chức clip và bảng quy tắc chuyển, bao gồm cách chọn mốc rời, mốc vào và fade. Nó phù hợp để biểu diễn những quy tắc chuyển ngang đã được soạn sẵn. Trước khi tự xây một hệ thống tương đương, kiểm tra liệu cấu trúc tài nguyên này đã đáp ứng nhu cầu của bộ nhạc chưa. [AudioStreamInteractive](https://docs.godotengine.org/en/stable/classes/class_audiostreaminteractive.html)

AudioStreamSynchronized chứa các sub-stream được bắt đầu đồng bộ và có điều khiển volume từng stream. Đây là điểm liên hệ cho cách phối stem, nhưng việc tài nguyên cùng khởi động không tự xác nhận marker, loop hoặc dữ liệu xuất đã khớp. [AudioStreamSynchronized](https://docs.godotengine.org/en/stable/classes/class_audiostreamsynchronized.html)

### 9.5. Unreal Engine

Quartz cung cấp lập lịch theo giá trị thời gian hoặc nhạc và giải quyết lệch giữa game thread với audio rendering. Có thể dùng nó làm phần transport/lập lịch cho nhạc tương tác. Giữ sự phân biệt giữa một lệnh được render đúng mốc âm thanh và callback gameplay nhận thông báo sau đó; chúng không biến mọi hoạt ảnh hay hình ảnh thành sample-accurate. [Quartz Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-quartz-in-unreal-engine)

### 9.6. Chốt phiên bản và kiểm tra theo phạm vi thực sự dùng

Tên API, khả năng hủy lịch và cách import audio có thể khác theo phiên bản hoặc nền tảng. Tài liệu engine giúp tìm đúng cơ chế; nó không chứng nhận số liệu peak, profile, độ trễ hay chính sách của ví dụ này. Khi chuyển sang engine, ghi phiên bản, nền tảng, đường phát và cấu hình import trong biên bản thử.

Một hệ thống đơn giản với hai đoạn loop và quy tắc rõ thường tốt hơn một bộ chuyển nhạc tổng quát chưa thể quan sát. Chỉ thêm tempo map, nhiều cue đồng thời hoặc thay transport giữa scene khi thiết kế thực sự cần.

## 10. Kiểm thử từ số học tới nghe thực tế

### 10.1. Kiểm thử mô hình điều khiển

Có thể tự động hóa mà chưa phát âm thanh:

- Yêu cầu không bao giờ được đặt trước thời điểm đủ lead.
- Mốc được chọn thuộc lưới đã khai báo.
- Pending mới thay pending cũ theo đúng chính sách.
- Kế hoạch đã commit không tự biến mất khi desired đổi.
- Vector không nhảy tại mốc ngắt.
- Điểm cuối cũ không kéo gain trở lại sau khi đã có fade mới.
- Khi asset hoặc backend từ chối, không có trạng thái thành công giả.
- Lịch nội bộ và bộ đệm chẩn đoán có giới hạn.

Đưa cả thời điểm ngay trước, đúng tại và ngay sau boundary vào bộ thử. Đừng chỉ thử những số đẹp như 12,0 và 14,0. Đồng thời ghi rõ quy tắc chọn tại hoặc sau boundary; nếu đề thử dùng quy tắc khác, kết quả có thể khác dù mỗi bên đều tính đúng theo hợp đồng riêng.

### 10.2. Kiểm thử backend bằng tín hiệu được phép dùng

Trong một project thử riêng, dùng asset do bạn tạo hoặc có quyền sử dụng, với marker dễ xác định. Ghi lại timeline render hoặc dữ liệu offline nếu engine hỗ trợ. Đối chiếu mẫu bắt đầu từng stem với cùng mốc tham chiếu.

Kiểm tra các ca sau:

| Ca | Điều cần quan sát | Không được kết luận chỉ từ log gameplay |
| --- | --- | --- |
| Khởi động ba stem | Offset tương đối tại điểm đầu, sau nhiều loop | Ba lời gọi trong cùng frame chắc chắn đồng bộ |
| Ngắt fade trước khi hoàn tất | Gain cũ tiếp tục tới mốc ngắt, rồi nối từ giá trị đúng | Receipt bằng true là không có click |
| Lỡ cửa sổ vì hitch | Dời tới boundary mới; không phát muộn ở boundary cũ | Scheduler chậm nhưng tai “chắc không nhận ra” |
| Scene unload | Voice và lịch thuộc scene không quay lại | UI đã đóng thì mọi sound đã dừng |
| Resume audio | Timeline và pending được tái xác nhận | Đồng hồ ngoài đời tiến bao nhiêu thì audio tiến bấy nhiêu |
| Import hoặc đổi nền tảng | Marker loop và pha của dữ liệu thực tế | File cùng tên và cùng thời lượng hiển thị là đủ |

Nếu không có công cụ lấy tín hiệu render, hãy ghi giới hạn đó. Có thể kiểm tra receipt và nghe để tìm lỗi, nhưng không gọi kết quả là chứng minh độ chính xác tới từng mẫu.

### 10.3. Nghe có mục đích

Nghe riêng các điểm sau ở mức âm lượng thoải mái:

1. Chuyển đoạn có cắt câu hoặc đổi hòa âm bất hợp lý không?
2. Ở giữa crossfade, cảm nhận âm lượng có tụt hoặc phình ra không?
3. Stem mới có tạo cảm giác lệch nhịp, flam hoặc nền bị nhân đôi không?
4. Tiếng nói, âm thanh nhiệm vụ và UI có còn rõ khi nhạc dày nhất không?
5. Khi người dùng giảm Music bus hoặc mute nhạc, trải nghiệm và điều khiển có còn đầy đủ không?
6. Loop có lộ đường nối sau nhiều lần lặp không?

Dừng nếu khó chịu; không yêu cầu người thử tăng âm lượng để nghe “rõ lỗi”. Mục tiêu là chất lượng trải nghiệm, không phải đánh giá sức khỏe hay khả năng nghe.

### 10.4. Tối ưu phải giữ cấu trúc âm nhạc

Trước khi giảm tài nguyên, đo xem chi phí nằm ở giải mã, stream, voice, hiệu ứng, bộ nhớ hay mã điều khiển. Những số đếm trong chương trình không là số liệu CPU của engine.

Một thứ tự có thể cân nhắc:

- Dùng số stem đủ để tạo khác biệt có ý nghĩa, thay vì nhiều lớp gần như giống nhau.
- Chọn giữ sẵn những asset chuyển tới thường xuyên; nạp trước các nhánh có khả năng cần.
- Giới hạn số bộ nhạc cùng tồn tại và có chính sách giải phóng sau fade.
- Chỉ dùng chiến lược dừng stem im lặng khi backend có thể khôi phục đúng pha.
- Hạn chế log từng mẫu; lưu các thay đổi quyết định trong ring buffer hữu hạn.
- Đo lại trên nền tảng mục tiêu và nghe lại các chuyển tiếp sau tối ưu.

Không tối ưu bằng cách bỏ qua mọi cập nhật trong vài giây rồi kỳ vọng một lịch gần đã bỏ lỡ vẫn đúng. Có thể tăng khoảng thức dậy nếu lookahead, lead và hành vi khi trễ cùng được thiết kế lại và đo.

## 11. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể kiểm chứng | Cách kiểm tra và sửa |
| --- | --- | --- |
| Stem vào lệch nhịp | Khởi động từ offset 0 thay vì pha transport | So marker render; chạy chung hoặc seek theo offset có hợp đồng |
| Chuyển nhạc khác nhau theo FPS | Phát trực tiếp trong callback frame | Lưu receipt theo đồng hồ audio, gửi lịch tương lai và thử hitch |
| Gửi đúng beat nhưng âm thanh vẫn trễ | Lệnh gửi sát hoặc sau hạn backend | Đo lead thực tế, dời boundary khi không đủ chuẩn bị |
| Tăng rồi giảm cường độ liên tục | Dữ liệu gameplay nhiễu hoặc nhiều nơi phát lệnh | Log nguồn ý định, thêm policy hysteresis/dwell trước scheduler |
| Ngắt fade làm stem cũ to trở lại | Reset từ profile danh nghĩa | Lấy vector tại mốc ngắt, kiểm tra tính liên tục cả trước mốc đó |
| Mốc cuối cũ xuất hiện trở lại | Automation cũ chưa hủy đúng | So model với timeline backend; thay lịch theo khả năng API |
| Nhạc phình ở giữa crossfade | Equal-power trên tín hiệu tương quan hoặc stem chung bị cộng hai lần | Thử riêng hai nguồn, kiểm tra số voice và chọn gain law phù hợp |
| Nhạc hụt giữa chuyển | Gain law không phù hợp nguồn hoặc mức asset chênh | So loudness/đặc tính nguồn, thử đường cong và phối lại có nghe đối chứng |
| Có click dù đã fade | Điểm loop/import/stop không khớp, hoặc thay gain tức thời ở nơi khác | Cô lập asset, tắt lớp ghi gain thứ hai, kiểm tra waveform và lịch |
| CPU không giảm khi mute stem | Voice/decoder vẫn chạy | Đo chi phí thực tế; không suy ra từ gain bằng 0 |
| UI nói đã chuyển nhưng vẫn nhạc cũ | Cập nhật model trước khi backend chấp nhận | Tách desired/pending/committed, xử lý refusal không thành công giả |
| Scene cũ phát nhạc trở lại | Callback nạp trễ hoặc lệnh scheduled còn sở hữu scene cũ | Dùng session token và hủy thật tài nguyên/lịch theo phạm vi |
| Lặp lại cùng intent làm mốc cứ trôi | Mỗi frame reset pending và thời gian giữ | Coalesce intent trùng; chỉ tăng revision khi ý định thực sự đổi |
| Mute làm mất tiến độ bài nhạc | Mute bằng restart/stop transport không có chính sách | Giữ âm lượng người dùng ở Music bus hoặc ghi rõ cách resume |
| Test số học PASS nhưng bản build vẫn lỗi | Chưa kiểm tra asset, backend, import, thiết bị hoặc listening | Chia biên bản theo tầng; bổ sung ca engine trước khi kết luận |

Một log hữu ích gồm: session, revision, desired, pending.at, thời điểm gửi, plan.at, readiness, kết quả nhận lệnh và lý do dời mốc. Không cần lưu thông tin cá nhân để chẩn đoán đường bao gain. Giữ log hữu hạn và tách log thử nghiệm khỏi telemetry của sản phẩm.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập; không mang trạng thái cuối của bài trước sang bài sau. Ghi phép tính, giả định và đầu ra trước khi mở phần đối chiếu.

### Bài 1. Đổi tempo cố định cho một ca mới

Cho \(t_0=10\) giây, 100 BPM, một beat là nốt đen, 4 beat/ô nhịp, lead 0,2 giây, horizon 0,5 giây. Mọi asset đã sẵn sàng.

Yêu cầu WORK đến lúc 13,55. Tính độ dài beat, ô nhịp, boundary hợp lệ và thời lượng fade 4 beat. Sau đó giả sử scheduler chỉ được gọi lại lúc 14,7: boundary cũ có còn đủ lead không, mốc mới là gì?

Đầu ra: bốn đại lượng thời gian và lý do giữ hoặc dời boundary. Không giả định tempo thay đổi giữa ca.

### Bài 2. Chọn crossfade theo tương quan

Hai nguồn có cùng công suất \(P=1\), tiến độ \(u=0,5\). Tính gain và công suất tổng của linear và equal-power trong hai ca độc lập:

- Hai nguồn không tương quan, \(\rho=0\).
- Hai nguồn giống hệt, cùng pha, \(\rho=1\).

Với ca cùng pha, nếu giá trị mẫu tại thời điểm xét của mỗi nguồn là 0,8, tính tổng mẫu trước bus và sau bus gain 0,5. Kết luận vì sao equal-power không đồng nghĩa “không thể quá mức”.

Đầu ra: bảng công suất và bốn giá trị mẫu; nêu rõ công suất chuẩn hóa không phải phép đo loudness.

### Bài 3. Ngắt một fade đang chạy

Ca độc lập có ba profile QUIET = [1; 0; 0], WORK = [0,8; 0,7; 0] và CELEBRATE = [0,6; 0,4; 1]; peak chặn của ba stem là [0,8; 0,6; 0,5], Music bus bằng 0,5. Fade tuyến tính QUIET → CELEBRATE bắt đầu 12, kéo dài 4 giây. Tại 14 bắt đầu fade mới sang WORK, cũng dài 4 giây. Mọi thời điểm đều thuộc cùng đồng hồ; không mang trạng thái từ bài khác sang.

Tính vector tại 14, 15, 16 và 18; tính giới hạn peak sau bus 0,5 ở giây 15. Nêu một lỗi nếu implementation vẫn áp dụng điểm cuối CELEBRATE cũ tại 16.

Đầu ra: bảng vector và một giá trị bound. Không dùng cosine/sine cho nội suy stem của bài này.

### Bài 4. Theo vết pending, readiness và committed

Khởi tạo mới với mặc định của chương trình: origin 10, 120 BPM, 4 beat/ô nhịp, lead 0,15, horizon 0,35, fade 8 beat; trạng thái đầu QUIET. Backend chấp nhận toàn bộ khi được gọi.

Thực hiện đúng thứ tự:

| Thời điểm | Sự kiện |
| --- | --- |
| 10,1 | want WORK |
| 11,7 | tick; readiness của WORK là false |
| 12,4 | want CELEBRATE |
| 13,9 | tick; CELEBRATE đã sẵn sàng |
| 15,7 | tick; CELEBRATE vẫn sẵn sàng |
| 15,8 | want WORK |
| 17,7 | tick; WORK sẵn sàng |

Ghi pending.at sau mỗi thay đổi có ý nghĩa, các receipt thực sự được tạo và vector đầu của lần ngắt cuối. Phân biệt “asset đã sẵn sàng” với “còn đủ thời gian để gửi”.

### Bài 5. Mở rộng profile và dự phòng peak

Vẫn dùng peak chặn \([0,8;0,6;0,5]\). Thêm profile FULL bằng \([1;1;1]\). Không đổi gain từng stem ngoài các profile này.

1. Với Music bus 0,5, tính giới hạn peak mới.
2. Nếu yêu cầu thiết kế là bound sau bus không vượt 0,5 cho mọi profile, bus tối đa là bao nhiêu?
3. Chọn bus 0,26 có đạt giới hạn đó không?
4. Điều gì còn phải kiểm tra nếu sau bus thêm một hiệu ứng có thể tăng mức?

Đầu ra: ba con số và giới hạn của chứng minh. Không chuẩn hóa trọng số FULL về tổng bằng 1.

### Bài 6. Thiết kế phép thử tích hợp thật

Bạn có ba stem được cấp quyền dùng, chung vòng 16 giây ở 120 BPM. Cần xác nhận backend nối đúng đường bao khi ngắt ở giữa fade và xử lý scene unload. Bạn chưa đo latency thiết bị.

Viết một bảng ít nhất sáu ca thử, có input, thời điểm mong muốn, bằng chứng thu, tiêu chí đạt và giới hạn kết luận. Bắt buộc có:

- Khởi động đồng bộ.
- Pending bị thay trước commit.
- Ngắt fade sau commit.
- Thiếu stem.
- Hitch làm lỡ cửa sổ.
- Scene unload trước một mốc scheduled.

Đầu ra không được chỉ là “nghe thấy ổn”. Có thể kết hợp log, render offline, waveform và nghe, nhưng chỉ rõ phần nào công cụ thực tế của bạn thu được.

<details>
<summary>Đối chiếu và giải thích bài tập</summary>

**Bài 1.** Beat dài 0,6 giây; ô nhịp dài 2,4 giây. Các boundary là 10; 12,4; 14,8; 17,2; … Thời điểm đủ lead đầu là 13,75, nên chọn 14,8. Fade 4 beat dài 2,4 giây. Khi tick ở 14,7, mốc sớm nhất đủ lead là 14,9: 14,8 đã quá gần, phải dời sang 17,2. Asset sẵn sàng không cứu được lead đã mất.

**Bài 2.**

| Đường cong tại giữa | Gain A; B | Công suất khi \(\rho=0\) | Công suất khi \(\rho=1\) |
| --- | --- | ---: | ---: |
| Linear | 0,5; 0,5 | 0,5 | 1 |
| Equal-power | \(1/\sqrt{2};1/\sqrt{2}\) | 1 | 2 |

Với mẫu 0,8 ở cả hai nguồn cùng pha:

- Linear trước bus: 0,8; sau bus: 0,4.
- Equal-power trước bus: \(0,8\sqrt{2}\approx1,131371\); sau bus: khoảng 0,565685.

Công suất equal-power tăng khoảng 3,01 dB trong ca tương quan hoàn toàn. Mẫu trước bus còn có thể vượt 1 dù mỗi nguồn riêng dưới 1. Phải xét đường tín hiệu, headroom và đo thực tế; bảng không nói hai bài nhạc bất kỳ có loudness bằng nhau.

**Bài 3.**

| Thời điểm | Vector gain |
| --- | --- |
| 14 | [0,8; 0,2; 0,5] |
| 15 | [0,8; 0,325; 0,375] |
| 16 | [0,8; 0,45; 0,25] |
| 18 | [0,8; 0,7; 0] |

Ở 15, bound là \(0,5(0,8\cdot0,8+0,325\cdot0,6+0,375\cdot0,5)=0,51125\). Điểm cuối CELEBRATE cũ tại 16 không còn có thẩm quyền. Nếu vẫn áp dụng nó, vector sẽ nhảy khỏi đường mới, có thể làm gain đổi gấp và vi phạm kỳ vọng rằng hành trình sang WORK đang tiếp tục.

**Bài 4.**

| Sự kiện | Pending hoặc receipt |
| --- | --- |
| want WORK ở 10,1 | Pending WORK tại 12 |
| tick 11,7, thiếu readiness | Không receipt; pending WORK dời 14 |
| want CELEBRATE ở 12,4 | Thay pending bằng CELEBRATE tại 14 |
| tick 13,9 | Không đủ lead cho 14; pending dời 16 |
| tick 15,7 | Receipt CELEBRATE: bắt đầu 16, fade tới 20 |
| want WORK ở 15,8 | Kế hoạch 16 đã commit; pending WORK ở 18 |
| tick 17,7 | Receipt WORK: bắt đầu 18, fade tới 22 |

Tại 18, fade đầu đã đi một nửa, nên vector đầu kế hoạch WORK là [0,8; 0,2; 0,5]. Không có receipt ở 14; cả thiếu readiness lẫn trễ thời hạn đều có thể khiến một boundary không được sử dụng.

**Bài 5.** Tổng peak chặn của FULL là 1,9. Với bus 0,5, bound là 0,95. Để mọi profile có bound không vượt 0,5, cần \(M\le0,5/1,9\approx0,263157895\). Chọn 0,26 cho bound \(1,9\cdot0,26=0,494\), đạt điều kiện số học. Hiệu ứng tăng mức phía sau không nằm trong chứng minh này; cần đưa mức tăng vào giới hạn mới và đo đường tín hiệu thực. Bound 0,95 của bus cũ không có nghĩa chắc chắn clipping, nhưng đã không đạt yêu cầu bound 0,5.

**Bài 6.** Một bảng đạt yêu cầu có thể như sau:

| Ca | Input và mốc | Bằng chứng, tiêu chí và giới hạn |
| --- | --- | --- |
| Đồng bộ stem | Cho cả ba bắt đầu ở cùng mốc audio tương lai | So marker của tín hiệu render; offset tương đối trong dung sai mẫu đã công bố. Không suy ra latency loa từ offset nội bộ |
| Thay pending | WORK rồi CELEBRATE trước cửa sổ commit | Log chỉ một receipt CELEBRATE cho boundary; không có lệnh WORK ẩn. Cần kiểm thêm backend không nhận lệnh ngoài log |
| Ngắt fade | Lịch 12→16 bị thay từ 14→18 | Log vector đầu [0,8;0,2;0,5], quan sát ramp nối tại 14; nghe tìm click. Receipt một mình không chứng minh waveform liên tục |
| Thiếu stem | Readiness false khi sắp commit | Không lệnh chuyển một phần; profile cũ còn; pending sang boundary sau. Không gọi giữ một bản nhạc thiếu lớp là thành công đầy đủ |
| Hitch | Chỉ tick lại khi lead cũ đã mất | Receipt dời boundary và ghi lý do; không phát muộn ở mốc cũ. Không cần giả lập latency thiết bị để thử quyết định này |
| Unload | Hủy session trước mốc scheduled | Không voice/lịch thuộc session phát lại sau mốc; callback nạp trễ bị vô hiệu và tài nguyên giải phóng theo backend. Nếu công cụ không nhìn được scheduler nội bộ, ghi rõ giới hạn quan sát |

Bổ sung ca mute/resume, nhiều vòng lặp và đổi thiết bị theo nền tảng. Không tuyên bố đã đo latency end-to-end khi chưa có phương pháp đo tương ứng.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao hai đoạn cùng BPM vẫn có thể cần một đoạn nối thay vì crossfade trực tiếp?
2. Một stem có gain 0 đang chạy khác gì với một stem đã bị stop?
3. Vì sao gọi hàm phát đúng lúc callback game báo đầu ô nhịp không tương đương gửi một lịch tương lai?
4. Khi nào equal-power ở giữa tạo tổng công suất lớn gấp đôi một nguồn?
5. Revision token giúp loại kết quả cũ ở đâu, và không tự hủy được điều gì?
6. Vì sao phải giữ đoạn automation cũ trước mốc ngắt tương lai?
7. Bound 0,61 trong ví dụ chứng minh điều gì, và không chứng minh điều gì?
8. Vì sao backend không được trả false sau khi đã lập lịch thành công một số stem theo hợp đồng của chương trình?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. BPM chỉ mô tả nhịp độ theo một đơn vị beat. Hòa âm, vị trí câu, pickup, nhấn nhịp và điểm thoát vẫn có thể xung đột. Đoạn nối hoặc marker đã soạn giúp tạo quan hệ âm nhạc phù hợp.
2. Stem im lặng có thể vẫn duy trì pha và tốn tài nguyên. Stem stop có thể cần voice mới, offset mới và lead khi khởi động lại. Không thay chiến lược mà giữ nguyên giả định về đồng bộ.
3. Callback có jitter và có thể tới khi audio đã render phần thời gian đó. Gửi mốc tương lai cho backend có đủ lead tách thời điểm game thread thức dậy khỏi thời điểm thực thi.
4. Với hai nguồn cùng công suất và tương quan hoàn toàn cùng pha, ở giữa mỗi gain bằng \(1/\sqrt2\), nên tổng biên độ bằng \(\sqrt2\) lần và công suất bằng 2 lần. Kết quả phụ thuộc điều kiện tương quan.
5. Token giúp lớp điều khiển bỏ qua một kết quả nạp hoặc callback thuộc phiên cũ. Nó không tự xóa automation, voice hay lịch stop đã được backend nhận.
6. Nếu đang ở 13,7 mà kế hoạch mới bắt đầu ở 14, âm thanh vẫn phải đi theo đường cũ trong khoảng đó. Thay ngay gain bằng giá trị dự đoán ở 14 làm một thay đổi xảy ra sớm.
7. Với peak chặn và tuyến tính đúng như giả định, độ lớn mẫu tổng sau Music bus không vượt giới hạn đó trong mô hình. Nó không đo loudness, không xác nhận true-peak, không bao phủ hiệu ứng ngoài đường tính và không chứng minh chất lượng nghe.
8. Director giữ nguyên model khi nhận false. Nếu backend đã đổi một phần, model và âm thanh thật sẽ lệch. Cần một adapter có hợp đồng nguyên khối hoặc một quy trình phục hồi thất bại một phần được biểu diễn rõ.

</details>

## 14. Checklist nghiệm thu

- [ ] Ghi đơn vị beat, BPM, số beat/ô nhịp và mốc audio của transport.
- [ ] Xác minh marker và độ dài vòng lặp của dữ liệu đã import.
- [ ] Chọn rõ chuyển ngang, trộn stem hay điểm nhấn một lần cho từng yêu cầu.
- [ ] Phân biệt desired, pending, committed và đường bao đang render.
- [ ] Ghi chính sách boundary, lead, lookahead và xử lý khi trễ.
- [ ] Kiểm tra ngắt fade liên tục tại mốc ngắt, không thay gain sớm.
- [ ] Giữ âm lượng người dùng ở tầng riêng và thử trường hợp mute nhạc.
- [ ] Xác minh thiếu tài nguyên hoặc backend refusal không tạo thành công giả.
- [ ] Có cơ chế thu hồi voice, automation và callback theo session khi scene kết thúc.
- [ ] Tính headroom cho mọi tổ hợp chồng được phép, rồi đo lại trên đường audio thật.
- [ ] Tách kết quả kiểm thử số học khỏi render, listening và latency thiết bị.
- [ ] Thử các ca nhiều loop, hitch, resume và nền tảng mục tiêu trước khi coi hệ thống đã sẵn sàng.

## 15. Tài liệu tham khảo

Các nguồn chính thức sau được đối chiếu khi soạn bài ngày 17-12-2026. Chọn tài liệu đúng phiên bản dự án. Công thức suy luận, dữ liệu khu vườn, code và bài tập trong bài là mô hình giảng dạy tự xây dựng, không phải benchmark hay bản sao của một engine.

1. [W3C — Web Audio API 1.0](https://www.w3.org/TR/webaudio-1.0/): đồng hồ audio, AudioParam và semantics automation.
2. [Unity 6000.0 — AudioSettings.dspTime](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosettings/dsptime): trục thời gian hệ thống âm thanh.
3. [Unity 6000.0 — AudioSource.PlayScheduled](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/audiosource/playscheduled): đặt mốc phát tương lai.
4. [Godot — AudioStreamInteractive](https://docs.godotengine.org/en/stable/classes/class_audiostreaminteractive.html): clip và quy tắc chuyển nhạc tương tác.
5. [Godot — AudioStreamSynchronized](https://docs.godotengine.org/en/stable/classes/class_audiostreamsynchronized.html): nhóm sub-stream đồng bộ.
6. [Epic Games — Quartz Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-quartz-in-unreal-engine): lập lịch nhạc theo thời gian/nhịp tách khỏi game thread.
