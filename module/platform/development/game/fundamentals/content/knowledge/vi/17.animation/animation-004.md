# Trộn hoạt ảnh theo hướng, tốc độ và trạng thái

> **Trọng tâm bài học:** Trộn hoạt ảnh theo hướng, tốc độ và trạng thái bằng một hợp đồng tách biệt dữ liệu chuyển động, trọng số và thời gian clip. **Nguyên tắc cốt lõi:** Trọng số không âm và tổng bằng một chỉ là điều kiện số học; gameplay vẫn sở hữu hành vi, còn pha, tài nguyên tương thích và một nguồn chuyển vị gốc quyết định chất lượng chuyển động.

## Mục tiêu học tập

- Đổi vận tốc thế giới sang vận tốc cục bộ của nhân vật và giải thích đơn vị, dấu của từng trục.
- Tạo trọng số không âm, tổng bằng một cho đứng yên, đi bộ, chạy và các hướng chuyển động.
- Phân biệt blend theo tham số liên tục với chuyển trạng thái rời rạc; thiết kế cách ngắt một chuyển tiếp đang diễn ra.
- Đồng bộ pha của các clip di chuyển trước khi đánh giá chất lượng chân, hông và tiếp đất.
- Chọn một nơi duy nhất điều khiển chuyển vị gốc, phân biệt override với additive và kiểm soát mặt nạ xương.
- Kiểm thử số học độc lập với engine, rồi đặt ra các kiểm tra hình ảnh mà số học không chứng minh được.

## 1. Bối cảnh và kiến thức chuẩn bị

Một nhân vật giao cây trong khu vườn có thể đi chậm, đi nhanh, bước ngang và ôm một chậu hoa. Nếu chỉ chọn một clip gần nhất, chân đổi nhịp đột ngột khi tốc độ vượt ngưỡng; nếu trộn tất cả clip cùng lúc, nhân vật có thể vừa đi vừa làm động tác ăn mừng không phù hợp với luật chơi. Bài học này xây dựng một hợp đồng rõ ràng giữa chuyển động thật, tham số blend, thời gian clip và quyền sở hữu trạng thái. Mục đích là tạo chuyển tiếp dễ kiểm soát, không phải che mọi lỗi tài nguyên bằng một thanh “blend time”.

Cần biết vector 2D/3D, phép nội suy tuyến tính, thời gian theo giây, clip và tư thế bộ xương. Không cần biết một engine cụ thể để chạy ví dụ JavaScript. Trong bài, “chạy” chỉ là một dáng di chuyển trong trò chơi chăm sóc vườn; không có tình huống đối kháng.

Một thuật ngữ dùng xuyên suốt là **pose**: tập biến đổi cục bộ của các xương hoặc thuộc tính tạo nên tư thế tại một thời điểm. Clip là nguồn để lấy mẫu pose. Blend là phép kết hợp các pose đã được lấy mẫu, không phải phép nối tên clip.

## 2. Ba câu hỏi độc lập trong một khung cập nhật

Hệ thống cần trả lời ba câu hỏi, theo thứ tự phụ thuộc chứ không nhất thiết bằng ba lớp phần mềm riêng biệt:

| Câu hỏi | Dữ liệu trả lời | Ví dụ trong vườn |
|---|---|---|
| Cơ thể thực sự đang đi đâu, nhanh đến đâu? | Vận tốc sau xử lý chuyển động, đơn vị m/s | Đang bước chéo phải ở 3 m/s |
| Đang thực hiện nhóm hành vi nào? | Trạng thái hợp lệ do gameplay quyết định | Đi bình thường hay ôm chậu |
| Các clip được lấy mẫu tại thời điểm nào? | Pha chu kỳ hoặc thời gian one-shot | Pha 0,25 của chu kỳ chân; 0,4 s của động tác ăn mừng |

Hai câu đầu không thay thế nhau. Một nhân vật có trạng thái “ôm chậu” vẫn có thể đứng yên, đi bộ hoặc đi chéo. Tạo một trạng thái cho từng tổ hợp hướng–tốc độ sẽ làm đồ thị tăng nhanh và khó xác định điều kiện ưu tiên. Ngược lại, một blend space liên tục không quyết định giúp gameplay xem người chơi có được ăn mừng khi đang bước lên bậc thềm hay không.

Đường đi dữ liệu được dùng trong bài:

```mermaid
flowchart TD
    A["Kết quả chuyển động sau vật lý"] --> B["Đổi vận tốc sang hệ cục bộ"]
    B --> C["Lọc tham số và kiểm tra đơn vị"]
    C --> D["Tính hướng và tốc độ blend"]
    D --> E["Trọng số idle, walk, run"]
    F["Gameplay chọn trạng thái hợp lệ"] --> G["Crossfade có chính sách ngắt"]
    E --> H["Nhân trọng số trạng thái và clip"]
    G --> H
    I["Pha di chuyển và thời gian one-shot"] --> J["Lấy mẫu các pose tương thích"]
    H --> J
    J --> K["Layer, mặt nạ và hiệu chỉnh tiếp xúc"]
    K --> L["Pose hiển thị; không tự ghi lại gameplay"]
```

Việc dùng vận tốc **sau** xử lý chuyển động là lựa chọn của nguyên mẫu in-place trong bài. Nếu người chơi giữ nút đi nhưng nhân vật bị một hàng rào chặn hoàn toàn, chân không nên tiếp tục chạy hết tốc lực chỉ vì input còn bằng một. Một số trò chơi có chủ ý tạo động tác đẩy vật cản; khi ấy cần trạng thái/clip riêng, không giả vờ rằng vận tốc mong muốn luôn là vận tốc đã đạt được.

Ở chiều ngược lại, vận tốc do băng chuyền mang nhân vật đi không nhất thiết có nghĩa nhân vật phải bước chân. Tách vận tốc **tự di chuyển** khỏi vận tốc nền, lực đẩy hoặc dịch chuyển đặc biệt trước khi chọn tham số locomotion. Bài dùng mặt đất đứng yên và không có vận tốc nền để giữ hợp đồng ví dụ ngắn.

## 3. Hợp đồng tọa độ, tốc độ và tài nguyên

### 3.1. Đừng đưa tọa độ thế giới vào một đồ thị cục bộ

Quy ước của mô hình:

- Mặt đất là mặt phẳng XZ; Y là hướng lên.
- Trong hệ cục bộ của nhân vật, X dương là phải và Z dương là trước.
- Góc yaw bằng 0 nhìn về Z thế giới dương; yaw tăng quay hướng trước về X thế giới dương.
- Vận tốc dùng m/s; góc dùng radian; khoảng thời gian dùng giây.
- Quy ước này là của bài, không phải tuyên bố rằng mọi engine dùng cùng hướng trước.

Với yaw \(\psi\), đặt hai vector đơn vị trên mặt đất:

\[
R=(\cos\psi,-\sin\psi),\qquad F=(\sin\psi,\cos\psi).
\]

Cho vận tốc thế giới phẳng \(v=(v_X,v_Z)\):

\[
v_{\text{right}}=v\cdot R,\qquad
v_{\text{forward}}=v\cdot F.
\]

Ví dụ nhân vật quay yaw \(90^\circ\), đi theo X thế giới dương với vận tốc 2 m/s. Kết quả cục bộ gần \((0,2)\): đang đi thẳng về phía trước, không phải bước phải. Sai số cỡ \(10^{-16}\) do lượng giác không phải một chuyển động ngang thực.

Nếu engine coi trước là \(-Z\), đổi adapter tọa độ ở biên hệ thống. Không rải các dấu trừ tùy tiện vào từng clip, từng shader và từng script. Nếu đối tượng có scale không đều, đừng lấy inverse transform của vector rồi mặc nhiên coi độ dài vẫn là m/s; hãy dùng basis quay đã chuẩn hóa hoặc một phép đổi hướng phù hợp với API engine.

### 3.2. Thống nhất loại nhân vật trước khi sắp mẫu

Có hai mô hình thường bị trộn lẫn:

1. **Quay thân theo hướng di chuyển:** nhân vật gần như luôn đi về phía trước cục bộ. Một tham số tốc độ cộng với độ gấp khúc quay có thể đã đủ.
2. **Giữ một hướng thân độc lập với hướng bước:** nhân vật có thể bước ngang, bước lùi và đi chéo. Khi ấy cần clip đa hướng hoặc một giải pháp biến dạng/chuyển hướng được thiết kế riêng.

Bài chọn mô hình thứ hai để minh họa hướng và tốc độ. Nhân vật có thể giữ mặt về luống hoa khi bước sang bên, không có bất kỳ hệ thống nhắm hay đối kháng nào. Không nên mua hoặc xuất tám clip chỉ vì ví dụ có tám hướng nếu trò chơi thật luôn quay thân theo vận tốc.

### 3.3. Một bảng tài nguyên có thể kiểm tra được

Nguyên mẫu giả định các bộ clip sau:

| Bộ | Clip cần có | Đặc điểm được giả định |
|---|---|---|
| Free | idle; walk và run ở 8 hướng | Tay tự nhiên; chân cùng nhịp tiếp xúc |
| Carry | idle; walk và run ở 8 hướng | Hai tay giữ chậu; chân tương thích với bộ Free |
| Celebrate | Một clip ăn mừng toàn thân | Chỉ được gameplay cho phép khi đứng yên, không lặp vô hạn |
| Tất cả bộ xương | Cùng rig và cùng quy ước transform | Cùng rest pose, scale và tên track cần thiết |

Tám hướng là trước, chéo trước phải, phải, chéo sau phải, sau, chéo sau trái, trái, chéo trước trái. Với hai bộ locomotion, mỗi bộ cần \(1+8+8=17\) clip. Đây là chi phí thực của lựa chọn minh họa, không phải yêu cầu tối thiểu phổ quát.

Các thông số tác giả của ví dụ:

- Walk có tốc độ danh nghĩa 2 m/s và chiều dài một chu kỳ chuyển động danh nghĩa 2 m.
- Run có tốc độ danh nghĩa 4 m/s và chiều dài chu kỳ danh nghĩa 3 m.
- Mốc pha 0 là cùng một sự kiện chân trái chạm đất; pha 0,5 là mốc chân phải tương ứng.
- Các clip đã được xử lý thành in-place. Gameplay điều khiển vị trí gốc.

Tốc độ và chiều dài chu kỳ là hai đại lượng khác nhau. Walk 2 m mỗi chu kỳ ở 2 m/s tương ứng một chu kỳ mỗi giây; run 3 m mỗi chu kỳ ở 4 m/s tương ứng \(4/3\) chu kỳ mỗi giây. Các con số này là dữ liệu dạy học, không phải số đo của một bộ tài nguyên có sẵn.

Không thể xác nhận “cùng pha” chỉ bằng việc ép mọi clip dài một giây. Nếu clip A bắt đầu khi chân trái chạm đất còn clip B bắt đầu khi chân phải chạm đất, cùng thời gian chuẩn hóa vẫn trộn sai tiếp xúc.

## 4. Trọng số blend: bất biến trước, hình ảnh sau

Với các pose tương thích \(P_i\), cách nói ngắn gọn \(P=\sum_i w_iP_i\) giúp hiểu sự đóng góp, nhưng **không có nghĩa cộng trực tiếp mọi thành phần của ma trận hoặc quaternion**. Bộ kết hợp pose phải xử lý từng loại thuộc tính bằng phép nội suy phù hợp.

Đối với một nhóm override thông thường, các trọng số cần thỏa:

\[
w_i\ge 0,\qquad \sum_i w_i=1.
\]

Bất biến này tránh việc “nửa tổng pose” hoặc khuếch đại ngoài ý muốn do cả nhóm cùng có trọng số một. Nó không chứng minh pose đẹp, chân không trượt hoặc đầu gối không gập sai.

### 4.1. Blend theo tốc độ một chiều

Đặt \(s\) là tốc độ phẳng đã clamp vào \([0,4]\).

Khi \(0\le s\le2\):

\[
w_\text{idle}=1-s/2,\quad w_\text{walk}=s/2,\quad w_\text{run}=0.
\]

Khi \(2<s\le4\):

\[
w_\text{idle}=0,\quad
w_\text{walk}=(4-s)/2,\quad
w_\text{run}=(s-2)/2.
\]

Một vài điểm kiểm chứng:

| Tốc độ | Idle | Walk | Run |
|---:|---:|---:|---:|
| 0 m/s | 1 | 0 | 0 |
| 1 m/s | 0,5 | 0,5 | 0 |
| 2 m/s | 0 | 1 | 0 |
| 3 m/s | 0 | 0,5 | 0,5 |
| 4 m/s hoặc hơn | 0 | 0 | 1 |

Dữ liệu 6 m/s vẫn cho run bằng một trong mô hình này. Điều đó chỉ ngăn trọng số vượt miền, không làm động tác chạy ở 4 m/s bỗng phù hợp với chuyển động 6 m/s. Hệ thống thật cần giới hạn tốc độ gameplay, tài nguyên chạy nhanh hơn, điều chỉnh playback hợp lý hoặc báo ra ngoài miền. Ví dụ trả cả tốc độ gốc và tốc độ blend để không che mất thông tin đó.

Khi bắt đầu đi chậm, idle–walk blend thường làm giảm biên độ chuyển động chân. Nó không tương đương một clip bước rất chậm đã được tác giả chỉnh tiếp xúc. Nếu yêu cầu chân bám đất cao, hãy bổ sung mẫu tốc độ thấp và đánh giá lại cách điều chỉnh nhịp.

### 4.2. Theo hướng: góc có đường nối vòng

Với \((x,z)\ne(0,0)\), tính góc:

\[
\theta=\operatorname{atan2}(x,z)\pmod {2\pi}.
\]

Lưu ý thứ tự đối số: ở đây góc 0 là phía trước \(+Z\), không phải \(+X\). Đặt \(\Delta=\pi/4\), \(u=\theta/\Delta\), \(k=\lfloor u\rfloor\) và \(t=u-k\). Hai mẫu gần nhau trên vòng tám hướng có trọng số:

\[
d_k=1-t,\qquad d_{(k+1)\bmod8}=t.
\]

Ví dụ góc \(22,5^\circ\) nằm giữa trước và chéo trước phải: mỗi hướng bằng 0,5. Góc \(45^\circ\) đặt toàn bộ vào chéo trước phải. Góc ngay dưới \(360^\circ\) phải trộn chéo trước trái với trước, không nhảy sang một đầu không liên quan.

Đây là **nội suy theo cung góc giữa hai mẫu lân cận**, không phải thuật toán triangulation tổng quát và không phải bản sao bất kỳ blend space thương mại nào. Vector trung bình của hai hướng có thể có độ dài nhỏ hơn một. Không lấy vector trung bình đó điều khiển tốc độ gameplay và không tuyên bố nó tái tạo chính xác mọi vector vận tốc.

Tại tốc độ gần 0, góc không có ý nghĩa ổn định. Mô hình dùng idle và không cần truy vấn hướng. Ứng dụng có sprite đứng theo nhiều hướng có thể lưu hướng cuối cùng, nhưng không được chuẩn hóa vector 0 rồi để NaN đi vào đồ thị.

### 4.3. Nhân trọng số hướng với trọng số gait

Đối với mỗi hướng \(j\):

\[
w_{\text{walk},j}=w_\text{walk}d_j,\qquad
w_{\text{run},j}=w_\text{run}d_j.
\]

Idle là một mẫu riêng, không nhân thành tám idle chỉ để khớp bảng. Vì \(\sum_jd_j=1\), tổng cuối vẫn là một.

Với vận tốc 3 m/s theo chéo trước phải:

- Idle: 0.
- Walk chéo trước phải: 0,5.
- Run chéo trước phải: 0,5.
- Các hướng khác: 0.

Với vận tốc 3 m/s ở góc \(22,5^\circ\), có bốn đóng góp: walk trước, walk chéo trước phải, run trước, run chéo trước phải; mỗi đóng góp bằng 0,25.

Không phải mọi tổ hợp tài nguyên đều nên blend liên tục. Với pixel art, trộn màu hai sprite có thể tạo bóng ma thay vì hình trung gian. Khi ấy hệ thống vẫn có thể dùng tham số liên tục nhưng chọn khung/hướng theo quy tắc rời rạc, có hysteresis ở ranh giới, thay vì giả rằng phép blend pose bộ xương phù hợp với ảnh điểm.

## 5. Từ vận tốc thô đến tham số ổn định

Nếu chuyển động sau vật lý thay đổi nhẹ quanh một ngưỡng, hướng hoặc gait có thể dao động. Cần phân biệt ba vị trí có thể làm mượt:

1. Làm mượt **chuyển động gameplay**: đổi cách nhân vật tăng tốc thật.
2. Làm mượt **tham số hoạt ảnh**: vị trí thật không đổi, pose theo sau.
3. Làm mượt **trọng số trạng thái**: chuyển từ một nhóm hành vi sang nhóm khác.

Đặt cả ba bộ lọc dài mà không đo sẽ tạo cảm giác nhân vật “bơi” sau điều khiển. Bài chỉ cung cấp một bộ lọc tham số tùy chọn, rồi một crossfade trạng thái có thời lượng hữu hạn.

Với giá trị hiện tại \(p\), đích không đổi \(q\), thời gian \(dt\) và thời gian giảm nửa sai số \(h>0\):

\[
\alpha=1-2^{-dt/h},\qquad p'=p+\alpha(q-p).
\]

Bộ lọc áp dụng cho hai thành phần vận tốc cục bộ. Sau đó mới tính tốc độ và hướng; không lọc góc tuyến tính xuyên qua ranh giới \(359^\circ\)–\(1^\circ\). Khi đích không đổi và dùng cùng \(h\), hai bước \(dt/2\) cho kết quả gần bằng một bước \(dt\), trong sai số số thực.

Thuộc tính đó **không** có nghĩa toàn bộ hoạt ảnh và sự kiện bất biến với mọi cách chia khung. Input đổi giữa hai bước, lấy mẫu pha, va chạm và crossfade có thể làm kết quả khác. Muốn so sánh công bằng, cần cùng lịch input và cùng thời điểm lấy mẫu.

Các chính sách biên phải nói rõ:

- \(dt=0\): không tiến thời gian và không thay giá trị.
- \(h=0\), \(dt>0\): bám đích ngay.
- \(dt<0\), NaN hoặc vô hạn: từ chối dữ liệu.
- Sau teleport, đổi rig hoặc tải cảnh: thường reset tham số về kết quả chuyển động mới, không kéo từ dữ liệu cũ.
- Sau một khung treo dài: bộ lọc có thể bám gần đích; lịch sự kiện one-shot vẫn cần xử lý riêng.

Nếu lọc vận tốc cục bộ trước rồi nhân vật quay thân nhanh, dữ liệu quá khứ đang nằm trong một basis cũ. Hệ thống có thể lọc vận tốc thế giới rồi đổi sang basis hiện tại, hoặc xoay trạng thái bộ lọc khi đổi basis. Chỉ cần một lựa chọn nhất quán và kiểm thử góc quay lớn. Ví dụ dưới đây kiểm thử bộ lọc độc lập, không tự giấu quyết định đó vào một controller tổng hợp.

Không nên làm mượt tín hiệu “đã chạm đất” thành 0,53 rồi giả đó là một trạng thái vật lý. Boolean gameplay và trọng số trình diễn có thể liên quan nhưng thuộc hai hợp đồng khác nhau.

## 6. Blend không chỉ là trọng số: còn phải chung thời gian

### 6.1. Lấy mẫu pha chung cho nhóm đi bộ và chạy

Pha \(\phi\in[0,1)\) biểu thị vị trí trong chu kỳ locomotion:

\[
\phi'=\operatorname{fract}(\phi+f\,dt).
\]

Mỗi clip trong nhóm được lấy mẫu tại cùng pha có ý nghĩa tiếp xúc tương ứng. Nếu clip dài \(T_i\), thời gian lấy mẫu đơn giản là \(t_i=\phi T_i\), sau khi đã xử lý mốc khởi đầu của clip. Cùng pha chuẩn hóa không tự bù được các mốc chân lệch nhau; phải sửa mốc hoặc dùng marker đồng bộ của engine.

Mô hình dạy học ước lượng chiều dài chu kỳ đang trộn:

\[
L=\frac{2w_\text{walk}+3w_\text{run}}
        {w_\text{walk}+w_\text{run}},
\qquad
f=s/L,
\]

khi có trọng số locomotion; khi idle hoàn toàn, đặt \(f=0\). Với \(s=3\), hai gait đều 0,5 nên \(L=2,5\) m và \(f=1,2\) chu kỳ/s. Pha 0,2 sau 0,1 s trở thành 0,32.

Đây là heuristic để nhịp chân tăng theo tốc độ, **không phải chứng minh chân không trượt**. Chiều dài chuyển động của pose blend không nhất thiết bằng trung bình chiều dài tác giả. Ở tốc độ thấp, idle–walk blend còn thay biên độ chân. Đánh giá thật cần quan sát tiếp xúc trên mặt đất, profile tốc độ trong từng clip và cách engine xử lý root motion.

### 6.2. Đừng reset tất cả clip mỗi khi trọng số đổi

Nếu mỗi lần chuyển hướng đều phát lại clip từ đầu, nhân vật dễ khựng hoặc liên tục chạm cùng một chân. Một nhóm locomotion nên duy trì thời gian/pha theo chính sách chung trong khi trọng số thay đổi. Clip đang có trọng số 0 có thể cần tiếp tục đồng hồ hoặc được lấy mẫu trực tiếp theo pha chung khi quay lại.

Thuộc tính có tên “sync” ở hai phiên bản engine có thể không cùng nghĩa: có nơi liên quan việc tiến thời gian ở trọng số 0, có nơi đồng bộ chu kỳ hoặc marker. Không suy ra hành vi chỉ từ tên nút. Hãy xem đúng tài liệu của phiên bản và ghi trace pha thực khi chuyển mẫu.

### 6.3. One-shot không dùng chung đồng hồ với locomotion

Clip ăn mừng có thời gian riêng, không nên tự quay về đầu khi pha bước chân vòng qua 1. Trạng thái mới có thể dùng thời gian bắt đầu bằng 0, hoặc kế thừa một mốc nếu thiết kế yêu cầu. Thời điểm hoàn tất và sự kiện cần một nguồn quyền hạn rõ ràng.

Nếu âm thanh bước chân được gắn ở cả walk và run, blend 0,5–0,5 có thể phát hai tiếng cho một tiếp xúc. Có thể để một nguồn leader phát sự kiện, hoặc phát từ đồng hồ tiếp xúc riêng có ID chu kỳ/chân. Không dùng “clip có weight > 0” làm điều kiện duy nhất cho sự kiện gameplay.

Hàm tiến pha trong ví dụ chỉ tính pha cuối. Nó không liệt kê mọi lần đi qua marker, không phát âm thanh và không xử lý bỏ qua nhiều chu kỳ. Điều này được giới hạn công khai để người học không nhầm một phép modulo với bộ lập lịch sự kiện hoàn chỉnh.

## 7. Blend theo trạng thái và cách ngắt chuyển tiếp

### 7.1. Trạng thái bao ngoài một nhóm chuyển động

Bài dùng ba trọng số trạng thái:

- Free: nhóm locomotion tay tự nhiên.
- Carry: nhóm locomotion ôm chậu.
- Celebrate: một pose/clip toàn thân ăn mừng.

Nếu Free bằng 0,4 và Carry bằng 0,6, mỗi nhóm nhận cùng vận tốc và pha locomotion nhưng dùng bộ clip khác nhau. Với trọng số clip bên trong \(b_j\), đóng góp cuối là:

\[
W_{\text{free},j}=S_\text{free}b_j,\qquad
W_{\text{carry},j}=S_\text{carry}b_j,\qquad
W_\text{celebrate}=S_\text{celebrate}.
\]

Khi \(S\) và \(b\) đều chuẩn hóa, \(W\) cũng chuẩn hóa. Trạng thái gameplay có thể đã chuyển sang Carry, trong khi pose hiển thị còn Free 0,4 trong vài khung. Quyền nhặt chậu, đặt chậu hay hoàn tất nhiệm vụ không được suy ra bằng cách làm tròn các trọng số pose này.

### 7.2. Chuyển tiếp hữu hạn với snapshot nguồn

Một crossfade tuyến tính có thời lượng \(D>0\):

\[
S(t)=(1-a)S_\text{from}+aS_\text{target},
\quad a=\operatorname{clamp}(t/D,0,1).
\]

Khi đang từ Free sang Carry và nhận một đích hợp lệ mới, cần quyết định nguồn của chuyển tiếp tiếp theo. Mô hình chụp **vector trọng số hiện tại**, không quay lại one-hot của trạng thái cũ.

Ví dụ:

1. Từ Free 1 sang Carry trong 0,2 s.
2. Sau 0,05 s: Free 0,75; Carry 0,25.
3. Ngắt bằng Celebrate, thời lượng mới 0,3 s.
4. Ngay lúc nhận yêu cầu: vẫn 0,75–0,25–0, không nhảy.
5. Sau thêm 0,15 s: Free 0,375; Carry 0,125; Celebrate 0,5.
6. Hết 0,3 s mới: Celebrate 1.

Tính liên tục ở đây là liên tục của **trọng số**. Nếu clip Celebrate vừa reset về một pose khác xa hoặc bộ xương không tương thích, hình ảnh vẫn có thể giật. Snapshot trọng số không bằng snapshot pose. Nếu cần giữ đúng pose đang hiển thị làm nguồn, engine phải hỗ trợ pose snapshot hoặc một cơ chế tương đương; hãy xem xét chi phí và việc tiến thời gian của nguồn.

Ví dụ dùng nội suy tuyến tính nên đạo hàm trọng số có thể đổi đột ngột tại lúc bắt đầu/ngắt. Có thể dùng đường cong ease có giới hạn \([0,1]\) nếu mục tiêu là mềm vận tốc, nhưng vẫn cần kiểm tra độ trễ và độ dài chuyển tiếp. Không dùng đường cong overshoot cho một nhóm trọng số override mà không xử lý trọng số âm.

### 7.3. Yêu cầu lặp không được làm đồng hồ bắt đầu lại

Nhiều game gửi “muốn Carry” mỗi khung trong khi người chơi đang cầm chậu. Nếu mỗi tin đều tạo một crossfade 0,2 s mới từ trạng thái hiện tại, quá trình có thể kéo dài vô tận. Lớp ví dụ coi yêu cầu trùng **đích hiện tại** là idempotent: không reset elapsed.

Một yêu cầu khác đích mới bắt đầu một lần chuyển. Thời lượng bằng 0 nghĩa là cắt ngay. Đích không biết hoặc thời lượng âm bị từ chối trước khi thay đổi dữ liệu.

Lớp crossfade là cơ chế trình diễn cấp thấp. Gameplay vẫn phải kiểm tra “đứng yên và đã đặt chậu” trước khi yêu cầu Celebrate. Nếu thiếu điều kiện đó, trọng số đúng về toán vẫn có thể tạo animation sai luật chơi.

### 7.4. Chống dao động trạng thái bằng điều kiện, không chỉ bằng blend time

Đừng dùng “tốc độ > 2 thì Run state, còn lại Walk state” nếu mục tiêu chỉ là thay dáng theo tốc độ; blend liên tục vốn đã xử lý vùng đó. Nếu thật sự có chế độ gameplay rời rạc, dùng ngưỡng vào/ra khác nhau hoặc điều kiện duy trì rõ ràng.

Ví dụ chế độ thao tác chăm cây chỉ được vào khi tốc độ dưới 0,1 m/s, nhưng chỉ bị thoát do chuyển động khi vượt 0,2 m/s. Khoảng đệm là hysteresis. Giá trị minh họa không phải chân lý cảm giác; phải thử với scale, input và nhiễu thực tế.

## 8. Pose, root motion và layer không được giẫm quyền nhau

### 8.1. Pose tương thích là điều kiện đầu vào

Trước khi đổ lỗi cho blend tree, kiểm tra:

- Hai clip có cùng rig, rest pose và scale không?
- Track nào bị thiếu ở một clip; engine lấy giá trị mặc định nào?
- Trục trước và hướng quay gốc có nhất quán không?
- Mốc chân của các hướng có thật sự tương ứng không?
- Một clip có giữ ngón tay ôm chậu trong khi clip kia vô tình ghi lại bàn tay mở không?
- Có track dịch chuyển gốc còn sót trong bộ in-place không?

Với vị trí và scale thông thường, nội suy tuyến tính theo thành phần có thể phù hợp. Với quaternion quay, cần xử lý cùng bán cầu và chuẩn hóa; hai quaternion đối dấu có thể biểu diễn cùng một góc quay. Không cộng chúng rồi chia đôi một cách mù quáng. Phép nội suy giữa hai mẫu và cách trộn nhiều mẫu cũng phải nhất quán với runtime; không giả nêu một công thức scalar đã mô tả toàn bộ hệ pose.

Không lấy trung bình trực tiếp các ma trận skinning để thay thế cho phối hợp local transform của rig nếu chưa hiểu hệ quả. Vấn đề bóp thể tích của skinning là một tầng khác với trọng số lựa chọn clip; sửa trọng số clip không tự sửa mọi biến dạng lưới.

### 8.2. Chọn một nguồn chuyển vị gốc

Bài dùng **in-place, gameplay-driven**:

- Controller/gameplay quyết định quãng đường thật và va chạm.
- Animation nhận vận tốc đạt được để chọn clip và nhịp.
- Track gốc của clip không được cộng thêm lần nữa vào vị trí nhân vật.

Nếu dùng **root-motion-driven**, kiến trúc đổi:

- Animation cung cấp delta root theo thời gian.
- Controller giải quyết va chạm và ràng buộc thế giới.
- Vận tốc đạt được, phản hồi sau va chạm và tham số kế tiếp phải được định nghĩa để tránh vòng phản hồi khó hiểu.

Không vừa dịch nhân vật theo vận tốc 3 m/s vừa cộng delta root tương đương 3 m/s rồi gọi 6 m/s là lỗi blend. Cũng không mặc nhiên cho rằng blend hai root motion sẽ tạo đúng tốc độ trung bình của hai clip; cần đo dữ liệu và hành vi engine.

Tách chuyển động thang máy, dịch chuyển tức thời và thay parent khỏi quãng đường do chân tạo ra. Với trò chơi nhiều người, quyền quyết định vị trí và quyền trình diễn animation còn có thể thuộc các bản sao khác nhau; bài chỉ dừng ở nguyên mẫu cục bộ và không mô tả giao thức mạng.

### 8.3. Override và additive có hợp đồng khác nhau

Một layer override cho thân trên có thể thay pose tay để ôm chậu trong khi chân dùng locomotion. Một layer additive thường cộng **độ lệch so với pose tham chiếu**, không cộng nguyên pose tuyệt đối như thể đó là delta.

Ví dụ động tác thở nhẹ được tạo tương đối với pose tham chiếu. Nếu dùng sai reference pose, cổ/vai có thể lệch dần dù trọng số layer chỉ 0,2. Mặt nạ xương phải xác định có gồm hông, root, bàn tay và vật đang cầm hay không. Mặt nạ không rõ khiến layer “thân trên” vô tình đổi trọng tâm toàn thân.

Hai chiến lược Carry cần cân nhắc:

| Chiến lược | Lợi ích | Giá phải trả |
|---|---|---|
| Bộ locomotion Carry toàn thân | Tác giả kiểm soát tư thế nghiêng người, trọng lượng và bàn chân | Nhiều clip; đồng bộ và chuyển bộ cần kỹ |
| Layer tay/thân trên trên locomotion chung | Ít clip hơn, tái sử dụng chân | Có thể thiếu chuyển trọng lượng; cần mask và hiệu chỉnh tay |
| Kết hợp có chủ đích | Giữ dáng toàn thân cần thiết và điều chỉnh nhỏ | Đồ thị phức tạp hơn; phải tránh hai nơi cùng sửa cùng xương |

Ví dụ code chọn bộ toàn thân để phép nhân trạng thái dễ thấy. Nó không khẳng định chiến lược đó rẻ nhất hoặc đẹp nhất trong mọi trò chơi.

Hiệu chỉnh chân tiếp xúc hoặc tay đặt trên chậu nên có vị trí rõ trong pipeline và giới hạn ảnh hưởng. Nó có thể sửa sai lệch nhỏ; không nên dùng như lý do bỏ qua pha clip lệch nửa chu kỳ. Quan sát riêng trước và sau hiệu chỉnh để tránh che lỗi đầu vào.

## 9. Sản phẩm mẫu: nhân vật giao chậu trong nhà kính

### 9.1. Dữ kiện và yêu cầu

Nhà kính dùng mét và giây, mặt đất phẳng, không có băng chuyền. Người chơi điều khiển chuyển động in-place; vận tốc dùng cho hoạt ảnh là vận tốc tự di chuyển sau xử lý va chạm. Rig có hai bộ Free/Carry đã căn pha như mục 3.

Một thời điểm cần tính:

- Vận tốc cục bộ \(x=z=3/\sqrt2\) m/s: tốc độ 3 m/s, góc \(45^\circ\).
- Free đang chuyển sang Carry trong 0,2 s và đã đi được 0,1 s.
- Pha locomotion ban đầu 0,2; tiến tiếp 0,1 s với tốc độ không đổi để minh họa đồng hồ.
- Walk có chiều dài chu kỳ 2 m; run có chiều dài 3 m.

Kết quả mong đợi:

1. Nhóm locomotion: walk-FR 0,5 và run-FR 0,5.
2. Nhóm trạng thái: Free 0,5 và Carry 0,5.
3. Đóng góp cuối: bốn clip Free/Carry nhân Walk/Run hướng FR, mỗi clip 0,25.
4. Ước lượng nhịp 1,2 chu kỳ/s; pha cuối 0,32.
5. Tổng trọng số một; không có clip khác hoặc số không hữu hạn.

Mốc thời gian của crossfade và bước minh họa pha là hai phép tính được đưa cùng một bảng kết quả. Không hiểu nhầm thành hai lần dịch nhân vật thêm 0,1 s.

**Sản phẩm đầu-cuối cần bàn giao:** chương trình JavaScript tự chứa ở mục 10 nhận đúng dữ kiện trên, chạy các kiểm thử, rồi in đối tượng sample chứa bốn trọng số 0,25, phaseRate 1,2 và phase 0,32. Người nhận có thể chạy lại không cần engine; để nghiệm thu hình ảnh, phải bổ sung rig/clip thật và thực hiện bảng thử ở mục 11.4.

### 9.2. Vì sao thiết kế như vậy?

**Chọn vận tốc đạt được thay vì input:** nhân vật bị chặn không tiếp tục chạy tại chỗ hết tốc độ. Đổi lại, bộ lọc và tách vận tốc nền cần được quyết định rõ.

**Chọn vòng tám hướng cùng một pha:** minh họa đầy đủ bước chéo và đường nối góc. Đổi lại, cần nhiều clip thật sự tương thích; không thể chứng minh pose tốt chỉ bằng việc đặt tên FR.

**Chọn hai vòng walk/run với nội suy tốc độ tách biệt:** trọng số dễ suy ra, kiểm thử và giải thích. Đổi lại, đây không phải một lưới blend tùy ý với mọi tốc độ tác giả; nội suy có thể không bảo toàn tiếp xúc.

**Chọn snapshot vector trạng thái khi bị ngắt:** không làm trọng số nhảy về một state one-hot. Đổi lại, chưa đảm bảo liên tục của pose nếu các nguồn đang đổi thời gian hoặc one-shot reset.

**Chọn gameplay-driven in-place:** ví dụ số không cần bộ giải va chạm hay engine. Đổi lại, độ khớp chân với quãng đường phải được đánh giá riêng; code không có hình ảnh để kết luận đẹp.

### 9.3. Những nhánh không được bỏ qua

- Vận tốc 0: idle, không tính hướng từ vector chuẩn hóa 0.
- Vận tốc vượt 4 m/s: giữ thông tin tốc độ gốc, clamp riêng miền blend; báo để xử lý chứ không giấu.
- Góc đi qua trước từ trái sang phải: trọng số liên tục quanh đường nối vòng.
- Yêu cầu Carry mỗi khung: không khởi động lại crossfade.
- Đang crossfade mà đổi đích: chụp đóng góp hiện tại, không hồi về state cũ.
- Đích state lạ, NaN, thời gian âm: từ chối mà không làm hỏng trạng thái.
- Tốc độ thật khác tốc độ được lọc: có thể tạo trễ pose; đo và chọn reset/bộ lọc phù hợp.
- Dừng ở sát tường: cần xem tốc độ đạt được, không chỉ tốc độ định đi.
- Đổi scene hoặc rig: reset pose/clock/transition theo chính sách vòng đời, không giữ tham chiếu clip đã mất.

## 10. Ví dụ JavaScript tự chứa và các bất biến có thể chạy

Sao chép toàn bộ khối sau vào một môi trường JavaScript có console, chẳng hạn Node.js hiện đại. Không cần thư viện, tài nguyên hình ảnh hoặc engine. Chương trình chỉ tạo trọng số, đồng hồ pha và kiểm thử số học; nó **không** đọc file, tải mạng, dựng bộ xương hay render.

Mã cố tình chia các cơ chế nhỏ thay vì tạo một controller “làm tất cả”. Lớp StateFade không kiểm tra quyền gameplay vào Celebrate. Hàm smooth2 là một lựa chọn lọc tham số được kiểm thử riêng; ca số cuối không dùng bộ lọc để kết quả có thể tính tay.

```javascript
"use strict";

const TAU = 2 * Math.PI;
const STEP = TAU / 8;
const DIRS = ["F", "FR", "R", "BR", "B", "BL", "L", "FL"];
const STATES = ["free", "carry", "celebrate"];
let checks = 0;

function check(condition, label) {
  checks++;
  if (!condition) throw new Error("FAIL: " + label);
}
function near(a, b, eps = 1e-9) {
  return Math.abs(a - b) <= eps;
}
function finite(n, label) {
  if (!Number.isFinite(n)) throw new TypeError(label + " must be finite");
}
function nonnegative(n, label) {
  finite(n, label);
  if (n < 0) throw new RangeError(label + " must be nonnegative");
}
function clamp(x, lo, hi) {
  return Math.max(lo, Math.min(hi, x));
}
function localVelocity(vx, vz, yaw) {
  finite(vx, "vx"); finite(vz, "vz"); finite(yaw, "yaw");
  const c = Math.cos(yaw), s = Math.sin(yaw);
  const x = vx * c - vz * s;
  const z = vx * s + vz * c;
  finite(x, "local x"); finite(z, "local z");
  return { x, z };
}
function smooth2(current, target, halfLife, dt) {
  finite(current.x, "current x"); finite(current.z, "current z");
  finite(target.x, "target x"); finite(target.z, "target z");
  nonnegative(halfLife, "halfLife"); nonnegative(dt, "dt");
  if (dt === 0) return { x: current.x, z: current.z };
  const alpha = halfLife === 0 ? 1 : 1 - Math.pow(2, -dt / halfLife);
  const x = current.x + alpha * (target.x - current.x);
  const z = current.z + alpha * (target.z - current.z);
  finite(x, "filtered x"); finite(z, "filtered z");
  return { x, z };
}
function addWeight(weights, name, value) {
  if (value > 0) weights[name] = (weights[name] || 0) + value;
}
function locomotion(x, z) {
  finite(x, "x"); finite(z, "z");
  const rawSpeed = Math.hypot(x, z);
  finite(rawSpeed, "speed");
  const speed = Math.min(rawSpeed, 4);
  if (rawSpeed < 1e-8) {
    return {
      rawSpeed, speed: 0, weights: { idle: 1 },
      gait: { idle: 1, walk: 0, run: 0 }, phaseRate: 0
    };
  }
  const gait = speed <= 2
    ? { idle: 1 - speed / 2, walk: speed / 2, run: 0 }
    : { idle: 0, walk: (4 - speed) / 2, run: (speed - 2) / 2 };

  let angle = Math.atan2(x, z);
  if (angle < 0) angle += TAU;
  // Protect the wrap against a rounded angle equal to TAU.
  const u = (angle / STEP) % 8;
  const k = Math.floor(u);
  const t = u - k;
  const directional = [
    { name: DIRS[k], weight: 1 - t },
    { name: DIRS[(k + 1) % 8], weight: t }
  ];
  const weights = {};
  addWeight(weights, "idle", gait.idle);
  for (const d of directional) {
    addWeight(weights, "walk_" + d.name, gait.walk * d.weight);
    addWeight(weights, "run_" + d.name, gait.run * d.weight);
  }
  const movingWeight = gait.walk + gait.run;
  const stride = (2 * gait.walk + 3 * gait.run) / movingWeight;
  return { rawSpeed, speed, weights, gait, phaseRate: speed / stride };
}
function oneHot(name) {
  if (!STATES.includes(name)) throw new RangeError("unknown state");
  return Object.fromEntries(STATES.map(key => [key, key === name ? 1 : 0]));
}
class StateFade {
  constructor(initial = "free") {
    this.weights = oneHot(initial);
    this.from = { ...this.weights };
    this.goal = initial;
    this.elapsed = 0;
    this.duration = 0;
  }
  request(target, duration) {
    const targetWeights = oneHot(target);
    nonnegative(duration, "duration");
    if (target === this.goal) return false;
    this.from = { ...this.weights };
    this.goal = target;
    this.elapsed = 0;
    this.duration = duration;
    if (duration === 0) this.weights = targetWeights;
    return true;
  }
  advance(dt) {
    nonnegative(dt, "dt");
    this.elapsed = Math.min(this.duration, this.elapsed + dt);
    const a = this.duration === 0 ? 1 : this.elapsed / this.duration;
    const target = oneHot(this.goal);
    this.weights = Object.fromEntries(STATES.map(key => [
      key, (1 - a) * this.from[key] + a * target[key]
    ]));
    return { ...this.weights };
  }
}
function assemble(locoWeights, stateWeights) {
  const result = {};
  for (const state of ["free", "carry"]) {
    for (const [clip, w] of Object.entries(locoWeights)) {
      addWeight(result, state + ":" + clip, stateWeights[state] * w);
    }
  }
  addWeight(result, "celebrate", stateWeights.celebrate);
  return result;
}
function advancePhase(phase, rate, dt) {
  finite(phase, "phase"); nonnegative(rate, "rate"); nonnegative(dt, "dt");
  if (phase < 0 || phase >= 1) throw new RangeError("phase outside [0,1)");
  if (dt > 0.25) throw new RangeError("subdivide or resync a long phase step");
  const delta = rate * dt;
  finite(delta, "phase delta");
  return (phase + delta) % 1;
}
function assertWeights(weights, label) {
  let sum = 0;
  for (const [name, w] of Object.entries(weights)) {
    check(Number.isFinite(w), label + " finite " + name);
    check(w >= 0 && w <= 1 + 1e-12, label + " range " + name);
    sum += w;
  }
  check(near(sum, 1), label + " sum");
}
function rejects(fn, label) {
  let threw = false;
  try { fn(); } catch (_) { threw = true; }
  check(threw, label);
}

// Coordinate contract.
const turned = localVelocity(2, 0, Math.PI / 2);
check(near(turned.x, 0) && near(turned.z, 2), "world right becomes local forward");
const right = localVelocity(2, 0, 0);
check(near(right.x, 2) && near(right.z, 0), "yaw zero basis");

// Speed anchors and known intermediate points.
const idle = locomotion(0, 0);
check(idle.weights.idle === 1 && idle.phaseRate === 0, "zero is idle");
const slow = locomotion(0, 1);
check(near(slow.weights.idle, 0.5), "slow idle");
check(near(slow.weights.walk_F, 0.5), "slow walk");
const diagonal = locomotion(3 / Math.SQRT2, 3 / Math.SQRT2);
check(near(diagonal.weights.walk_FR, 0.5), "diagonal walk");
check(near(diagonal.weights.run_FR, 0.5), "diagonal run");
check(near(diagonal.phaseRate, 1.2), "blended stride frequency");
const halfAngle = Math.PI / 8;
const quartered = locomotion(3 * Math.sin(halfAngle), 3 * Math.cos(halfAngle));
for (const key of ["walk_F", "walk_FR", "run_F", "run_FR"]) {
  check(near(quartered.weights[key], 0.25), "quarter " + key);
}
const excess = locomotion(0, 6);
check(excess.rawSpeed === 6 && excess.speed === 4, "keep out-of-domain evidence");
check(excess.weights.run_F === 1, "clamped blend weights");

// Direction wrap continuity near forward.
const leftOfForward = locomotion(-1e-8, 3).weights;
const rightOfForward = locomotion(1e-8, 3).weights;
const wrapKeys = new Set([
  ...Object.keys(leftOfForward), ...Object.keys(rightOfForward)
]);
let wrapDifference = 0;
for (const key of wrapKeys) {
  wrapDifference += Math.abs((leftOfForward[key] || 0) - (rightOfForward[key] || 0));
}
check(wrapDifference < 1e-7, "continuous angular seam");

// Filtering: constant target only, not a claim about arbitrary event histories.
const start = { x: 0, z: 0 }, target = { x: 4, z: -2 };
const full = smooth2(start, target, 0.1, 0.1);
const half = smooth2(start, target, 0.1, 0.05);
const twice = smooth2(half, target, 0.1, 0.05);
check(near(full.x, 2) && near(full.z, -1), "half-life meaning");
check(near(full.x, twice.x) && near(full.z, twice.z), "split constant-target step");
check(smooth2(start, target, 0, 0).x === 0, "zero dt does not snap");
check(smooth2(start, target, 0, 0.1).x === 4, "zero half-life snaps");

// Interrupted crossfade and idempotent repeated request.
const interrupted = new StateFade();
interrupted.request("carry", 0.2);
interrupted.advance(0.05);
check(near(interrupted.weights.free, 0.75), "source before interrupt");
check(near(interrupted.weights.carry, 0.25), "target before interrupt");
const before = { ...interrupted.weights };
interrupted.request("celebrate", 0.3);
for (const key of STATES) {
  check(near(interrupted.weights[key], before[key]), "no weight jump " + key);
}
interrupted.advance(0.15);
check(near(interrupted.weights.free, 0.375), "interrupted free");
check(near(interrupted.weights.carry, 0.125), "interrupted carry");
check(near(interrupted.weights.celebrate, 0.5), "interrupted celebrate");
check(interrupted.request("celebrate", 0.3) === false, "same goal is idempotent");
interrupted.advance(0.15);
check(near(interrupted.weights.celebrate, 1), "repeat did not restart fade");
interrupted.request("free", 0);
check(interrupted.weights.free === 1, "zero-duration cut");

// Sweep a speed/direction grid; verify outer and inner weights together.
const stateMixes = [
  { free: 1, carry: 0, celebrate: 0 },
  { free: 0.3, carry: 0.5, celebrate: 0.2 }
];
for (let si = 0; si <= 20; si++) {
  const speed = si * 0.25;
  for (let ai = 0; ai < 64; ai++) {
    const angle = ai * TAU / 64;
    const l = locomotion(speed * Math.sin(angle), speed * Math.cos(angle));
    assertWeights(l.weights, "locomotion grid");
    check(Number.isFinite(l.phaseRate) && l.phaseRate >= 0, "phase rate valid");
    for (const states of stateMixes) {
      assertWeights(assemble(l.weights, states), "assembled grid");
    }
  }
}

// Invalid input is rejected instead of entering the blend graph.
rejects(() => locomotion(NaN, 0), "reject NaN velocity");
rejects(() => locomotion(Infinity, 0), "reject infinite velocity");
rejects(() => localVelocity(0, 0, NaN), "reject invalid yaw");
rejects(() => smooth2(start, target, -1, 0.1), "reject negative half-life");
rejects(() => smooth2(start, target, 0.1, -0.1), "reject negative filter dt");
rejects(() => interrupted.request("missing", 0.2), "reject unknown state");
rejects(() => interrupted.request("carry", -0.2), "reject negative duration");
rejects(() => interrupted.advance(-0.1), "reject negative fade dt");
rejects(() => advancePhase(1, 1, 0.1), "reject invalid initial phase");
rejects(() => advancePhase(0, 1, 0.3), "reject long phase step");
check(near(advancePhase(0.9, 2, 0.1), 0.1), "phase wraps");

// Reproducible garden sample.
const fade = new StateFade();
fade.request("carry", 0.2);
const states = fade.advance(0.1);
const sampleWeights = assemble(diagonal.weights, states);
assertWeights(sampleWeights, "sample");
const samplePhase = advancePhase(0.2, diagonal.phaseRate, 0.1);
check(near(samplePhase, 0.32), "sample phase");
for (const key of [
  "free:walk_FR", "free:run_FR", "carry:walk_FR", "carry:run_FR"
]) {
  check(near(sampleWeights[key], 0.25), "sample contribution " + key);
}
const rounded = Object.fromEntries(Object.entries(sampleWeights).map(
  ([key, value]) => [key, Number(value.toFixed(6))]
));
console.log(JSON.stringify({
  checks,
  sample: {
    weights: rounded,
    phaseRate: Number(diagonal.phaseRate.toFixed(6)),
    phase: Number(samplePhase.toFixed(6))
  }
}, null, 2));
```

### 10.1. Cách đọc kết quả

Chương trình phải hoàn tất mà không ném lỗi. Đối tượng sample có bốn trọng số bằng 0,25, phaseRate bằng 1,2 và phase bằng 0,32. Trường checks là số điều kiện số học đã được chạy, không phải số khung render hay số người đã thử nghiệm.

Các kiểm tra grid đi qua tốc độ từ 0 đến 5 m/s, 64 góc và hai hỗn hợp trạng thái. Chúng bắt các lỗi tổng trọng số, miền giá trị và số không hữu hạn. Kiểm tra đường nối góc đi qua phía trước từ hai bên để bắt lỗi quên modulo.

### 10.2. Giới hạn chủ động của mã

- Không có pose bộ xương, phép nội suy quaternion, skinning, root motion, marker chân hoặc âm thanh.
- Không có quyền gameplay vào Celebrate; lớp StateFade chỉ nhận đích đã được tầng trên cho phép.
- assemble nhận trọng số do các hàm nội bộ đã kiểm soát. Nếu biến thành API công khai, cần xác thực cả map nguồn và danh sách clip.
- Không có hệ thống tải tài nguyên. Một tên clip hợp lệ về chuỗi chưa chứng minh clip tồn tại trong engine.
- advancePhase giới hạn một bước ở 0,25 s. Caller phải chia bước hoặc đồng bộ lại sau khung treo; hàm không âm thầm bỏ mất thời gian.
- Chia bước pha không tự tái tạo lịch input đã mất và không liệt kê sự kiện bị bỏ qua.
- Bộ lọc chỉ hỗ trợ số hữu hạn trong miền sử dụng thực tế; phép tính tràn vẫn bị từ chối ở đầu ra thay vì lan vào graph.
- Các state hiển thị đều có cùng schema trọng số. Trộn đồ thị lớn thực tế còn cần kiểm soát tài nguyên, chi phí lấy mẫu và vòng đời đối tượng.

Đây là ranh giới bằng chứng: code chạy đúng chỉ chứng minh các hợp đồng đã kiểm thử. Nó không chứng minh dáng ôm chậu đẹp, tiếp xúc chân hợp lý hoặc hiệu năng trên thiết bị mục tiêu.

## 11. Đưa mô hình vào engine mà không sao chép sai giả định

### 11.1. Unity

Blend Tree dùng tham số số thực để trộn chuyển động; lựa chọn kiểu 2D phải phù hợp ý nghĩa dữ liệu. Tài liệu Unity phân biệt kiểu hướng đơn giản, hướng nhiều tốc độ và kiểu Cartesian. Bộ tám hướng có nhiều mức tốc độ không nên được cấu hình bằng một kiểu chỉ phù hợp một mẫu mỗi hướng rồi trông chờ đúng mọi trường hợp. Đối chiếu [tài liệu 2D Blending của Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/BlendTree-2DBlending.html).

Một quy trình thực hành:

1. Chọn một rig, xác nhận import và loại bỏ chuyển vị gốc nếu dùng in-place.
2. Tạo thử Free locomotion trước; xác nhận trục và tốc độ tác giả.
3. Đưa vận tốc cục bộ đúng đơn vị vào tham số, không dùng screen X/Y thay cho local X/Z.
4. Kiểm tra riêng ranh giới trước/trái, đứng yên và đi lùi.
5. Sau khi Free ổn mới thêm Carry và crossfade ngoài.
6. Xem các tùy chọn đồng bộ, thời gian clip và root motion ở đúng phiên bản, không suy từ tên nút.

Các layer có chế độ override/additive và mặt nạ; chọn theo loại dữ liệu pose chứ không theo tên “upper body”. [Animation Layers của Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/AnimationLayers.html) là điểm kiểm tra thuật ngữ. Pipeline ví dụ chỉ là mô hình giảng dạy, không phải một Animator Controller sẵn dùng.

### 11.2. Godot

AnimationTree tham chiếu các animation từ AnimationPlayer và cung cấp các node để phối hợp chúng. BlendSpace2D trong một phiên bản có thể dùng các tam giác nội suy, khác hẳn phép nội suy vòng góc tách gait trong code. Đừng kỳ vọng đặt cùng vài điểm là trọng số mọi nơi giống hệt ví dụ.

Quy trình thích hợp là xác định bài toán tọa độ và pha trước, rồi ánh xạ sang các node/parameter path của đúng tài nguyên. Chỉ để một hệ điều khiển việc phát các track đang được graph sở hữu; tránh script phát animation riêng trong khi AnimationTree cùng ghi pose. Xem [Using AnimationTree của Godot 4.4](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_tree.html) và tài liệu lớp ứng với phiên bản dự án, nhất là ý nghĩa tùy chọn sync.

### 11.3. Unreal Engine

Các clip locomotion có thể được phối hợp trong Blend Space; hệ đồng bộ cung cấp cơ chế nhóm các chu kỳ liên quan. Với các clip có cùng ý nghĩa mốc chân, Sync Groups hỗ trợ việc phối hợp thời gian và quy tắc leader/follower. Điều đó không thay công việc chuẩn bị tài nguyên. [Tài liệu Sync Groups](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sync-groups-in-unreal-engine) cũng nêu các giới hạn khi chuyển những clip không có chu kỳ tương ứng.

Trong mọi engine, ghi lại tên phiên bản, loại rig, chế độ root motion, hệ tọa độ và cấu hình đồng bộ của ca kiểm thử. Một ảnh chụp graph không đủ để người khác tái hiện vì nhiều giả định nằm ở import settings và clip.

### 11.4. Bảng kiểm thử hình ảnh tối thiểu

| Ca | Quan sát cần có | Dấu hiệu cần điều tra |
|---|---|---|
| Tăng 0 → 2 → 4 m/s rồi giảm | Nhịp chân, độ nghiêng thân, dừng hẳn | Trượt chân, nhảy pose tại 2 m/s |
| Quay vector bước quanh đủ vòng | Tính liên tục hướng và đường nối trước | Khựng ở góc 0/360 hoặc clip đảo |
| Đổi hướng 180 độ | Chính sách quay thân và chân | Hai clip triệt pose, chân đi xuyên nhau |
| Free ↔ Carry khi đứng và đang đi | Pha chân, tay/chậu, trọng tâm | Chậu nhảy, hông bật, hai hệ ghi tay |
| Ngắt chuyển tiếp giữa chừng | Tính liên tục pose và trạng thái | Hồi về pose cũ dù trọng số không nhảy |
| Bị hàng rào chặn | Vận tốc thật và chuyển động chân | Chạy tại chỗ không chủ ý |
| 30/60/120 khung/s, lịch input giống nhau | Thời gian thực và pha tại mốc chung | Blend dài/ngắn theo FPS |
| Pause, resume, tải lại scene | Clock, state, clip reference | One-shot phát lại ngoài ý muốn |
| Cấu hình giảm chuyển động | Các chuyển tiếp vẫn đọc được | Cảm giác mất kiểm soát hoặc rung thừa |

Các mức FPS là cấu hình thử nghiệm, không phải kết quả đo đã thực hiện trong bài. Nên dùng replay input để so tại các mốc thời gian chung; đừng so hai lượt người điều khiển khác nhau rồi quy mọi khác biệt cho thuật toán.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Hướng sửa hoặc thí nghiệm tách lỗi |
|---|---|---|
| Quay nhân vật thì clip đi thẳng thành bước ngang | Dùng vận tốc thế giới trong graph cục bộ | Vẽ basis nhân vật, in cả hai vector; thử yaw 0 và 90 độ |
| Đứng yên có NaN hoặc đổi hướng liên tục | Chuẩn hóa vector 0, nhiễu tốc độ rất nhỏ | Nhánh idle trước tính hướng; ngưỡng nhỏ có đơn vị và test |
| Trọng số âm ở tốc độ cao | Nội suy ngoài đoạn thay vì clamp miền | Giữ rawSpeed, clamp riêng speed; báo ngoài miền |
| Đi qua hướng trước bị giật | Góc không được nối vòng | Dùng modulo và cặp hướng cuối–đầu; test hai bên đường nối |
| Walk–Run đúng trọng số nhưng chân bật | Mốc chân không đồng bộ hoặc clip không tương thích | Tắt blend, so từng clip tại các mốc pha chung |
| Chân trượt nhiều hơn sau khi làm mượt | Tham số theo sau vận tốc thật quá lâu | Giảm độ trễ, xét reset, vẽ raw/filtered speed cùng quãng đường |
| Crossfade mãi không xong | Yêu cầu cùng đích reset elapsed mỗi khung | Idempotent theo goal; trace request mới thật sự |
| Ngắt transition làm trở lại dáng ban đầu | Lấy one-hot state cũ làm nguồn | Snapshot hỗn hợp hiện tại hoặc pose theo yêu cầu liên tục |
| Nhân vật đi gấp đôi quãng đường | Root motion và gameplay cùng cộng chuyển vị | Chọn một nguồn; đo delta từng nguồn riêng |
| Hai tiếng bước chân cho một bước | Nhiều clip cùng phát notify | Leader hoặc đồng hồ sự kiện tiếp xúc duy nhất |
| Tay đúng khi đứng nhưng chậu nhảy khi đi | Mask/layer/track vật cầm chồng quyền | Tắt từng layer, xác định owner từng transform |
| Trộn hai sprite thành bóng ma | Dùng alpha blend thay cho chọn khung phù hợp | Chọn hướng/khung rời rạc hoặc làm tài nguyên trung gian |
| Tốc độ animation lệ thuộc FPS | Alpha cố định mỗi khung hoặc lấy frame làm giây | Dùng dt theo giây; replay cùng lịch input |
| Tổng trọng số đúng mà nhân vật vẫn méo | Sai rig, reference pose hoặc phép quay | Kiểm tra import/retarget, quaternion và track thiếu trước sửa weight |
| Mọi kiểm thử số qua nhưng máy yếu bị giật | Quá nhiều pose/track/layer được đánh giá | Profile trên thiết bị, đo thời gian graph và số clip hoạt động |

Bảng là các giả thuyết chẩn đoán, không phải ánh xạ một-một. Ví dụ trượt chân có thể do cả tốc độ tác giả, pha, root motion, trễ bộ lọc và cách hiệu chỉnh tiếp xúc. Mỗi lần chỉ đổi một giả thuyết có thể đo được, giữ trace để biết thay đổi nào thật sự có tác dụng.

## Bài thực hành

Các bài dưới đây độc lập nếu không nói khác. Dùng đúng quy ước X phải, Z trước, yaw và dữ kiện đã cho; không cần tài nguyên engine để làm phần số.

### Bài 1 — Đổi hệ tọa độ

Nhân vật quay yaw \(90^\circ\), có vận tốc thế giới \((v_X,v_Z)=(0,-2)\) m/s. Tính vận tốc cục bộ, tốc độ và hướng clip tương ứng. Nêu vì sao chỉ nhìn dấu của vX thế giới sẽ gây kết luận sai.

Sản phẩm cần nộp: phép tính hai tích vô hướng và tên hướng trong bảng tám hướng.

### Bài 2 — Hai tầng nội suy

Cho tốc độ 3 m/s, góc cục bộ \(22,5^\circ\), trạng thái Free 0,2 và Carry 0,8, không Celebrate. Tính mọi clip có trọng số khác 0 và kiểm tra tổng. Không cần lọc vận tốc hoặc tiến pha.

Sản phẩm cần nộp: bảng tối đa tám hàng, gồm tên clip và trọng số.

### Bài 3 — Ngắt crossfade

Ban đầu Free 1. Yêu cầu Carry trong 0,4 s, tiến 0,1 s. Ngay sau đó yêu cầu Celebrate trong 0,2 s, rồi tiến 0,05 s. Giả sử gameplay đã chấp thuận yêu cầu. Tính vector state ngay trước/ngay sau yêu cầu thứ hai và sau 0,05 s. Nếu gửi lại cùng Celebrate trước một lần advance nữa, đồng hồ nên thay đổi như thế nào?

Sản phẩm cần nộp: ba vector state, giải thích nguồn snapshot và quy tắc idempotent.

### Bài 4 — Nhịp và pha có giới hạn

Cho tốc độ 3 m/s, walk/run cùng trọng số 0,5, chiều dài chu kỳ walk 2 m và run 3 m. Pha hiện tại 0,94; tiến 0,1 s. Tính nhịp và pha mới. Sau đó giải thích vì sao kết quả không chứng minh chân không trượt và không cho biết đầy đủ số notify đã phát.

Sản phẩm cần nộp: hai kết quả số và hai giới hạn bằng chứng.

### Bài 5 — Chứng minh bộ lọc trong một trường hợp

Giá trị scalar hiện tại bằng 0, đích không đổi bằng 4, half-life 0,2 s. Tính kết quả một bước 0,2 s, rồi hai bước 0,1 s. Chỉ ra điều gì thay đổi nếu đích đổi thành 0 đúng giữa hai bước.

Sản phẩm cần nộp: phép tính với \(2^{-dt/h}\), kết quả trường hợp đích cố định và kết quả trường hợp đổi đích.

### Bài 6 — Điều tra cảnh thật

Một nhân vật ôm chậu có tổng trọng số luôn bằng một nhưng bị trượt chân khi giảm tốc và có tiếng bước đôi. Dữ kiện: gameplay di chuyển in-place; graph lọc vận tốc với half-life 0,35 s; walk và run đều có sự kiện âm thanh ở tiếp xúc chân; hai clip đã căn cùng mốc chân trái.

Thiết kế ít nhất bốn phép thử phân biệt các nguyên nhân, nêu dữ liệu cần ghi và kết quả nào làm bạn giữ hoặc bác bỏ giả thuyết. Không được kết luận “tăng blend time” là đáp án chung. Không tự bịa kết quả đo.

Sản phẩm cần nộp: bảng giả thuyết–thử nghiệm–bằng chứng, cùng một kế hoạch sửa có điều kiện.

<details>
<summary>Đáp án và hướng tự đối chiếu bài tập</summary>

**Bài 1.** Với yaw \(90^\circ\), \(R=(0,-1)\) và \(F=(1,0)\), bỏ qua sai số lượng giác rất nhỏ. Tích vô hướng cho \(x=2\), \(z=0\); tốc độ 2 m/s, hướng R. Nhân vật đang bước phải cục bộ dù vX thế giới bằng 0. Ở tốc độ này, walk_R bằng một trong nhóm locomotion.

**Bài 2.** Tốc độ 3 cho walk/run mỗi loại 0,5. Góc \(22,5^\circ\) cho F/FR mỗi hướng 0,5. Bốn trọng số trong mỗi graph là 0,25. Nhân Free 0,2 cho free:walk_F, free:walk_FR, free:run_F, free:run_FR mỗi clip 0,05. Nhân Carry 0,8 cho bốn tên tương ứng mỗi clip 0,2. Tổng \(4\times0,05+4\times0,2=1\). Không có idle hoặc celebrate.

**Bài 3.** Sau 0,1/0,4 thời lượng đầu: Free 0,75, Carry 0,25, Celebrate 0. Ngay sau request thứ hai, vector vẫn vậy. Sau 0,05/0,2 thời lượng mới, a bằng 0,25; kết quả Free \(0,75\times0,75=0,5625\), Carry \(0,25\times0,75=0,1875\), Celebrate 0,25. Request Celebrate lặp không đổi elapsed hoặc from. Đổi target thật sự mới tạo snapshot mới. Tính liên tục trọng số chưa chứng minh liên tục pose.

**Bài 4.** Chiều dài chu kỳ pha trộn \(L=2,5\) m, nhịp \(f=3/2,5=1,2\) chu kỳ/s. Pha mới \((0,94+0,12)\bmod1=0,06\). Quan hệ chiều dài trung bình là heuristic và không chứa tư thế chân cụ thể, nên không chứng minh tiếp xúc. Phép modulo chỉ cho pha cuối; hệ notify cần xét các khoảng đi qua marker, leader và chính sách phát sự kiện.

**Bài 5.** Một bước 0,2 s có alpha bằng 0,5 nên kết quả 2. Một bước 0,1 s có \(r=2^{-0,5}\approx0,70710678\), alpha \(1-r\). Sau bước một: \(4(1-r)\approx1,171572875\); bước hai với cùng đích: \(4(1-r^2)=2\). Nếu đích bước hai đổi thành 0, kết quả là \(4(1-r)r=4(r-r^2)\approx0,828427125\). Lúc này không thể gộp thành một bước có đích cố định bằng 4.

**Bài 6.** Một kế hoạch hợp lý gồm: (a) vẽ raw/filtered speed và quãng đường thật khi giảm tốc, thử tắt lọc riêng để xem trượt giảm hay không; (b) phát walk/run riêng tại pha chung và xem tiếp xúc để xác nhận giả định tài nguyên; (c) log ID clip, pha tiếp xúc và timestamp notify để tìm hai nguồn cho cùng một bước; (d) kiểm tra riêng track root và delta do controller để xác nhận không có chuyển vị gốc sót; (e) so graph trước/sau hiệu chỉnh chân nếu có. Chỉ giảm half-life hoặc dùng reset khi dữ liệu chỉ ra trễ là nguyên nhân; chọn leader/clock duy nhất khi log chứng minh notify trùng. Nếu trượt vẫn tồn tại ở tốc độ cố định không lọc, cần kiểm tra tốc độ tác giả, playback và pose thay vì tiếp tục sửa bộ lọc. Không có phép thử nào trong đề đã được chạy trên một scene thật.

</details>

## Câu hỏi tự kiểm tra

Hãy trả lời trước khi mở phần bài tập đối chiếu hoặc sửa graph:

1. Vì sao tổng trọng số một là cần nhưng không đủ cho hoạt ảnh đẹp?
2. Tại sao walk/run nên căn mốc chân thay vì chỉ ép cùng thời lượng?
3. Khi trạng thái gameplay đã là Carry, pose hiển thị còn Free 0,3 có phải lỗi không?
4. Snapshot vector trọng số khác snapshot pose ở điểm nào?
5. Vì sao nên giữ cả rawSpeed và tốc độ đã clamp?
6. Khi nào không nên dùng vận tốc thế giới tổng để quyết định nhịp chân?
7. Hệ quả của việc cả clip và controller cùng dịch chuyển root là gì?
8. Nếu hai sprite khác hướng bị trộn thành bóng mờ, bộ số học có nhất thiết sai không?

Một lời giải tốt nêu được hợp đồng nào đang được kiểm tra và bằng chứng nào còn thiếu. Ví dụ “cứ giảm blend time” không trả lời được các câu hỏi về pha, dữ liệu clip và quyền sở hữu root.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Tổng trọng số một chỉ bảo toàn mức đóng góp của nhóm override.** Nó chưa kiểm tra rig, pha tiếp xúc, kiểu nội suy phép quay hoặc sự tương thích của pose; các lỗi đó vẫn có thể làm chân bật hoặc nhân vật méo dù mọi weight hợp lệ.
2. **Căn mốc chân giữ cùng ý nghĩa chuyển động tại một pha.** Ép thời lượng bằng nhau mà một clip bắt đầu ở chân trái, clip kia ở chân phải vẫn trộn hai tiếp xúc trái ngược. Cần sửa mốc hoặc dùng marker đồng bộ phù hợp trước khi đánh giá blend.
3. **Không nhất thiết là lỗi.** Gameplay có thể đã chọn Carry nhưng phần trình diễn đang crossfade có chủ đích, nên Free 0,3 còn đóng góp trong một khoảng hữu hạn. Quyền nhặt/đặt chậu phải theo state gameplay, không đợi hoặc suy từ weight lớn nhất.
4. **Snapshot trọng số lưu mức đóng góp; snapshot pose lưu các biến đổi đang hiển thị.** Nếu clip nguồn tiếp tục chạy hoặc one-shot mới reset, giữ cùng weight chưa giữ cùng hình dạng pose. Muốn giữ pose chính xác phải có cơ chế lưu/lấy mẫu pose tương ứng và tính đến chi phí của nó.
5. **rawSpeed giữ bằng chứng chuyển động ngoài miền tài nguyên.** Clamp riêng tốc độ blend ngăn trọng số âm khi vượt 4 m/s, nhưng không làm clip 4 m/s khớp với nhân vật đi 6 m/s. Có cả hai giá trị mới phát hiện được nhu cầu giới hạn gameplay, đổi clip hoặc điều chỉnh playback.
6. **Khi tổng vận tốc chứa phần không do chân tạo ra.** Băng chuyền, thang máy, lực đẩy hoặc teleport không nên tự làm chân tăng nhịp tương ứng. Cần tách vận tốc tự di chuyển theo hợp đồng của trò chơi; nếu thiết kế động tác đẩy/trượt riêng thì dùng state/clip được tác giả chủ đích.
7. **Chuyển vị bị cộng hai lần.** Ví dụ controller dịch 3 m/s và root clip lại thêm 3 m/s tạo ra 6 m/s ngoài ý muốn; blend time không sửa được quyền sở hữu đó. Chọn gameplay-driven hoặc root-motion-driven, rồi ghi riêng delta yêu cầu và delta sau va chạm để kiểm chứng.
8. **Không nhất thiết sai số học.** Alpha blend hai hình sprite khác hướng có thể tạo hai bóng dù trọng số hợp lệ. Với pixel art, nên chọn hướng/khung rời rạc, thêm hysteresis hoặc tạo tài nguyên trung gian; đừng áp dụng máy móc phép trộn pose bộ xương cho ảnh điểm.

</details>

## Checklist nghiệm thu

- [ ] Trục trước/phải, radian và m/s được ghi lại; hai ca yaw 0/90 độ cho kết quả đúng.
- [ ] Idle xử lý vector gần 0 mà không tạo NaN hoặc đổi hướng vô nghĩa.
- [ ] Miền tốc độ, các mẫu và cách xử lý vượt miền được nêu công khai.
- [ ] Mọi nhóm override đều có trọng số không âm và tổng gần một.
- [ ] Đường nối vòng góc được kiểm thử, không chỉ bốn hướng trục.
- [ ] Walk/run/carry có cùng ý nghĩa mốc chân; không chỉ cùng tên hoặc cùng độ dài.
- [ ] Yêu cầu trùng state không reset crossfade; ngắt giữa chừng có chính sách rõ.
- [ ] Gameplay quyết định hành vi hợp lệ, không suy quyền hành động từ weight lớn nhất.
- [ ] Một nơi duy nhất sở hữu chuyển vị gốc và một nơi rõ ràng sở hữu sự kiện tiếp xúc.
- [ ] Layer/mask/additive reference pose được kiểm tra riêng trước khi chồng toàn bộ graph.
- [ ] Có test 0 tốc độ, ngoài miền, pause, đổi scene, dữ liệu lỗi và khung thời gian dài.
- [ ] Đã tách những gì kiểm thử số học chứng minh với những gì cần engine, hình ảnh và profile.

## Tài liệu tham khảo

Các nguồn sau được mở để đối chiếu khái niệm và cấu hình. Đường dẫn theo phiên bản giúp tránh áp dụng nhầm thuộc tính; tài liệu trực tuyến vẫn có thể thay đổi. Công thức vòng tám hướng, dữ kiện nhà kính, chương trình và bài tập là mô hình giảng dạy riêng của bài, không phải bản sao thuật toán nội bộ của các engine.

1. [Unity 6.0 — 2D Blending](https://docs.unity3d.com/6000.0/Documentation/Manual/BlendTree-2DBlending.html): phân biệt các kiểu 2D có ý nghĩa hướng hoặc Cartesian; dùng để chọn cấu hình theo dữ liệu.
2. [Unity 6.0 — Animation Blend Trees](https://docs.unity3d.com/6000.0/Documentation/Manual/class-BlendTree.html): khái niệm blend tree và các lưu ý về root motion. Không suy tốc độ root từ một bảng weight đơn giản.
3. [Unity 6.0 — Animation Layers](https://docs.unity3d.com/6000.0/Documentation/Manual/AnimationLayers.html): override, additive và mask cho layer hoạt ảnh.
4. [Godot 4.4 — Using AnimationTree](https://docs.godotengine.org/en/4.4/tutorials/animation/animation_tree.html): quan hệ AnimationTree–AnimationPlayer, blend nodes, state machine và các lưu ý đồng bộ ở phiên bản tương ứng.
5. [Epic Games — Animation Sync Groups](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sync-groups-in-unreal-engine): cơ chế đồng bộ clip liên quan, leader/follower và điều kiện về chuyển động có chu kỳ tương ứng.
6. [Khronos — glTF 2.0 Specification, Animations](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#animations): hợp đồng dữ liệu animation, lấy mẫu thuộc tính và nội suy rotation. Đặc tả định dạng không thay thế một hệ blend nhiều clip hoàn chỉnh.
