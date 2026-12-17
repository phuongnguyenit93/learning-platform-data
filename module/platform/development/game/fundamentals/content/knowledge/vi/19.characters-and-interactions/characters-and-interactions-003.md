# Hệ thống sức khỏe, sát thương, hồi phục và trạng thái bất lợi

> **Trọng tâm bài học:** Thiết kế thanh điểm và trạng thái bất lợi thành một lõi luật có bất biến, thứ tự lệnh và ranh giới tick kiểm chứng được, để lượng thực áp dụng và phản hồi luôn nhất quán.
> **Nguyên tắc cốt lõi:** Một nơi duy nhất chốt trạng thái; widget, hiệu ứng và callback chỉ gửi yêu cầu hoặc đọc kết quả, không tự quyết định điểm, khóa tại 0 hay thời hạn hiệu ứng.

## Mục tiêu học tập

1. Phân biệt cấu hình bất biến, trạng thái đang chạy, yêu cầu thay đổi và sự kiện kết quả trong một trace cụ thể.
2. Tính lượng hiệu lực, lượng thực áp dụng và giới hạn thanh theo công thức số nguyên đã chọn.
3. Thiết kế khóa ngừng hoạt động, hồi thường và bật lại thành các nhánh riêng có điều kiện rõ ràng.
4. Xác định tick hết bảo vệ, hết hiệu ứng và nhịp hồi bằng hợp đồng khoảng nửa mở.
5. Kiểm chứng thứ tự lệnh, chống lặp, thay thế hiệu ứng và tính nguyên vẹn của batch bằng assertion độc lập.
6. Tách phản hồi dễ đọc khỏi quyền sửa luật và chỉ ra phần còn phải xác minh trong engine.

## 1. Bối cảnh và kiến thức cần có

Một thanh sức khỏe nhìn có vẻ chỉ là phép trừ. Nhưng điều người chơi thực sự trải nghiệm là cả chuỗi quyết định: sự kiện nào được chấp nhận, thay đổi bao nhiêu, hai sự kiện cùng lúc có thứ tự nào, hiệu ứng tồn tại đến đâu, và chuyện gì xảy ra khi thanh chạm 0. Nếu va chạm, hoạt ảnh và widget đều tự sửa cùng một biến, hệ thống rất dễ có lỗi “mất hai lần”, “hết hiệu ứng nhưng vẫn chậm” hoặc “đã hết năng lượng mà vẫn tự bật lại”.

Bài này dùng **robot chăm vườn hoàn toàn hư cấu**. Thanh pin đóng vai trò thanh sức khỏe trong luật chơi. Vũng nước tưởng tượng làm giảm điểm pin; đệm sạc khôi phục điểm; bọt màu tạo trạng thái đi chậm có thời hạn. Không có mô phỏng tổn thương con người, hướng dẫn y tế hay cơ chế thiết bị ngoài đời. Các con số chỉ là đơn vị trò chơi để kiểm tra phần mềm.

Ta sẽ xây một lõi luật độc lập với engine, rồi đặt ranh giới của nó với vật lý, hoạt ảnh, âm thanh và giao diện. Ví dụ JavaScript chỉ kiểm chứng hợp đồng số học và thời gian của mô hình, không thay thế tích hợp engine hoặc thử chơi.

Bạn nên biết hàm, lớp, mảng, đối tượng và vòng lặp cập nhật cố định. Không cần biết engine cụ thể. “Sức khỏe”, “sát thương” và “hồi phục” ở đây là tên nhóm cơ chế gameplay; trong ví dụ, chúng tương ứng với điểm pin, mất điểm pin và nạp điểm pin.

### 1.1. Vì sao không bắt đầu từ widget?

Widget trả lời “vẽ bao nhiêu”; lõi luật trả lời “thực sự còn bao nhiêu”. Thanh hiển thị có thể chuyển động mềm từ 70 về 55 trong 0,2 giây, nhưng điểm có thẩm quyền đã là 55 ngay sau tick. Một yêu cầu mới trong lúc thanh đang chuyển động phải dùng 55, không phải số 63 đang vẽ.

Tương tự, hoạt ảnh robot ngồi xuống có thể chạy sau khi pin bằng 0. Nếu đợi hoạt ảnh xong mới khóa di chuyển, hình ảnh và luật bất đồng trong một khoảng thời gian. Lõi phải chốt kết quả ngay; tầng trình bày quyết định cách kể lại kết quả đó.

## 2. Bốn loại dữ liệu không nên trộn chung

| Loại | Ví dụ trong khu vườn | Chủ sở hữu |
|---|---|---|
| Cấu hình | Pin tối đa 100, giảm hao hụt 250 phần nghìn, chờ hồi 3 tick | Công cụ cấu hình trước phiên |
| Trạng thái | Pin 55, tick 2, bọt A đang hoạt động | Một lõi luật duy nhất |
| Yêu cầu | Vũng A đề nghị giảm 20, số thứ tự nguồn 1 | Bộ chuyển đổi gameplay tạo, lõi kiểm tra |
| Kết quả | Thực giảm 15; vũng B bị chặn; robot ngừng hoạt động | Lõi phát ra, các hệ thống khác đọc |

Yêu cầu giảm 20 không đồng nghĩa thực giảm 20. Giảm hao hụt, bảo vệ ngắn, điểm còn lại và trạng thái ngừng hoạt động có thể làm kết quả khác đi.

Phân biệt ba lượng:

- **Yêu cầu:** nguồn đề nghị giảm 100.
- **Sau quy tắc giảm hao hụt:** còn 75.
- **Thực áp dụng:** nếu thanh chỉ còn 69 thì thực giảm 69.

Âm thanh, con số nổi và thống kê phải lấy lượng đúng mục đích. Hiển thị “−100” có thể là lựa chọn thẩm mỹ, nhưng không nên vô tình gọi 100 là lượng đã áp dụng khi thanh chỉ giảm 69.

### 2.1. Bất biến nằm trong lõi, không nằm ở thanh vẽ

Gọi \(H\) là điểm hiện tại và \(H_{\max}\) là điểm tối đa:

\[
0 \le H \le H_{\max}, \qquad H_{\max}>0
\]

Nếu chỉ giới hạn ở giao diện, dữ liệu bên trong vẫn có thể là −12 hoặc 145. Điều kiện “điểm bằng 0” sẽ sai với −12, và phép hồi có thể bắt đầu từ dữ liệu âm. Lõi giữ bất biến sau từng thay đổi.

Bản mẫu dùng số nguyên để quan sát rõ phép làm tròn. Nếu cần hao hụt nhỏ hơn một điểm, có thể dùng đơn vị nhỏ hơn, ví dụ 1.000 đơn vị nội bộ cho một điểm hiển thị, hoặc bộ tích lũy phân số. Không tự ép mọi lượng dương thành tối thiểu 1 mà bỏ qua tác động tới nhịp chơi.

### 2.2. Không dùng số âm để đổi nghĩa câu lệnh

Lệnh giảm −20 không nên được hiểu ngầm thành hồi 20. Cấu hình sai khi đó biến thành hành động hợp lệ khác.

Trong bài:

- Lượng mất và hồi là số nguyên không âm.
- Lượng khởi động lại ít nhất 1.
- Hệ số đi chậm nằm trong trường riêng.
- `NaN`, vô cực, chuỗi số và trường gõ sai bị từ chối.
- Cấu hình và câu lệnh đều có giới hạn hữu hạn.

Các kiểm tra này là hợp đồng dữ liệu nội bộ, không phải xác thực người chơi qua mạng hoặc hệ thống chống can thiệp.

## 3. Đường đi của một lần giảm điểm

Với lượng yêu cầu \(D\), hệ số giảm hao hụt \(R\) tính theo phần nghìn:

\[
D_{\text{hiệu lực}}
=\left\lfloor\frac{D(1000-R)}{1000}\right\rfloor
\]

\[
D_{\text{áp dụng}}=\min(H,D_{\text{hiệu lực}}),
\qquad H'=H-D_{\text{áp dụng}}
\]

Trong bài, \(R=250\): giữ 75% lượng hao hụt trước khi lấy phần nguyên. Yêu cầu 20 cho 15; yêu cầu 13 cho 9. Đây không phải làm tròn gần nhất, làm tròn lên hay trừ cố định 25 điểm.

Một lệnh giảm được giải quyết theo thứ tự:

1. Kiểm tra cấu trúc, nguồn và miền giá trị trước khi bắt đầu tick.
2. Bỏ lệnh có số thứ tự đã xử lý hoặc cũ hơn.
3. Từ chối nếu robot đang ngừng hoạt động.
4. Từ chối nếu vẫn trong cửa sổ bảo vệ ngắn.
5. Tính lượng hiệu lực và lượng thực áp dụng.
6. Chỉ khi thực giảm dương mới đặt lại mốc chờ hồi và bảo vệ ngắn.
7. Nếu điểm về 0, khóa ngừng hoạt động và dọn bọt.
8. Trả sự kiện kết quả, không gọi trực tiếp widget.

### 3.1. Bảo vệ ngắn là luật gameplay

Sau khi thực giảm ở tick \(t\), đặt:

\[
t_{\text{bảo vệ đến}}=t+G
\]

Lệnh mới bị chặn khi tick hiện tại **nhỏ hơn** mốc đó. Với \(G=2\), giảm tại tick 1 chặn các lệnh tiếp theo tại tick 1 và 2; tick 3 đã hết bảo vệ. Đây là khoảng nửa mở \([1,3)\). Dùng `<=` thay `<` sẽ kéo dài thêm một tick.

Với \(G=0\), hai nguồn hợp lệ có thể cùng giảm trong một tick, theo thứ tự danh sách.

Bảo vệ ngắn và chống lặp khác nhau:

- Bảo vệ ngắn chặn yêu cầu mới vì luật thời gian.
- Chống lặp bỏ cùng yêu cầu cũ dù cửa sổ bảo vệ đã hết.
- Nguồn tiếp xúc liên tục còn cần hợp đồng về từng đợt tiếp xúc hoặc nhịp phát.

Đừng phát yêu cầu mỗi lần vẽ rồi trông chờ bảo vệ ngắn thay thế logic tiếp xúc. Một vùng làm hao pin định kỳ phải phát theo tick đến hạn, không theo số khung hình. Bộ vật lý có thể báo nhiều collider con trong cùng lần tiếp xúc; bộ chuyển đổi cần biết đó là nhiều nguồn thật hay một đợt đã được chuẩn hóa.

### 3.2. Lượng hiệu lực 0 không đặt lại đồng hồ

Yêu cầu 1 với \(R=250\) bị lấy sàn thành 0. Trong mô hình, nó không kéo dài bảo vệ, không trì hoãn hồi và không phát `meter-lost`.

Một vùng chỉ gửi lượng 1 do đó không làm giảm thanh. Nếu không đúng ý đồ, hãy đổi đơn vị hoặc phép tích lũy, không sửa giao diện để giả rằng thanh đang giảm.

Với \(R=1000\), mọi lượng hao hụt hiệu lực bằng 0. Cấu hình này hợp lệ để kiểm tra nhánh hấp thụ hoàn toàn; nó không có nghĩa trạng thái đi chậm cũng bị vô hiệu. Miễn giảm điểm và miễn trạng thái là hai thuộc tính khác nhau.

### 3.3. Không mở rộng công thức một cách mơ hồ

Nếu thêm giảm cố định \(F\), giảm theo phần trăm và một lớp đệm riêng, thứ tự phải được ghi thành pipeline. Ví dụ, “trừ cố định trước rồi nhân” không tương đương “nhân trước rồi trừ cố định”. Bài này không triển khai các lớp đó để tránh trộn quá nhiều chính sách trong lõi đầu tiên.

Trước mỗi mở rộng, hãy viết một ca số học độc lập, nêu lượng đầu vào, từng bước trung gian, lượng thực áp dụng và nơi phần dư đi đâu. Tên như “kháng” hay “bảo vệ” tự nó không quy định được công thức.

## 4. Hồi điểm, hồi định kỳ và bật lại là ba hành vi

### 4.1. Hồi trực tiếp

Với lượng đề nghị \(Q\):

\[
Q_{\text{áp dụng}}=\min(Q,H_{\max}-H)
\]

Pin 96 và đề nghị hồi 10 chỉ thực tăng 4. Phần dư 6 bị bỏ, không tự biến thành một lớp đệm. Bộ đếm lượng hồi thực phải dùng 4.

Hồi khi thanh đầy không đổi dữ liệu. Số thứ tự yêu cầu vẫn được tiêu thụ, để cùng lượt đệm sạc không được phát lại sau khi thanh đã giảm.

### 4.2. Hồi rời rạc sau thời gian chờ

Mô hình dùng nhịp hồi theo tick, không phải tốc độ liên tục theo giây:

- Sau lần thực giảm cuối ở \(L\), lần hồi đầu tại \(L+W\).
- Những lần sau cách \(P\) tick.
- Chỉ hồi khi đang hoạt động và chưa đầy.
- Hồi trực tiếp không đổi pha hồi định kỳ.
- Bật lại đặt mốc chờ mới.

Điều kiện:

\[
t \ge L+W
\quad\text{và}\quad
(t-(L+W)) \bmod P=0
\]

Với \(L=1,W=3,P=2\), nhịp hồi là 4, 6, 8… nếu không có thực giảm mới. Một lần thực giảm ngay tick 4 đặt \(L=4\) trước giai đoạn hồi; nhịp cũ ở tick 4 không còn diễn ra.

Ban đầu, `lastLossTick=0`. Robot bắt đầu dưới tối đa được hồi từ tick 3 theo cấu hình mặc định. Muốn “chỉ hồi sau lần mất đầu tiên”, hãy thêm một trạng thái rõ nghĩa. Không dùng số rất lớn tùy ý làm mốc giả.

### 4.3. Khóa tại 0

Khi pin về 0:

- `disabled=true`;
- tốc độ hiệu lực bằng 0;
- xóa các hiệu ứng bọt;
- từ chối giảm, hồi thường và hiệu ứng mới;
- không chạy hồi định kỳ.

Một lệnh hồi thường không tự bật robot. Đệm sạc cần gửi `reboot` riêng, chỉ hợp lệ khi robot đang ngừng hoạt động và lượng dương.

Chính sách này ngăn việc pin về 0 rồi hồi định kỳ ngay cùng tick làm robot tự chạy lại. Game khác có thể cho hồi từ 0, nhưng phải thay hợp đồng và kiểm thử; không để một callback đặc biệt lén vượt khóa.

Khóa này không tự hủy đối tượng ngay giữa vòng lặp. Lõi phát `disabled`; chủ sở hữu nhân vật quyết định hủy hành động, chuyển trạng thái hoặc bắt đầu quy trình đặt lại. Hoạt ảnh không được tự đảo cờ chỉ vì clip đã kết thúc.

### 4.4. Đổi điểm tối đa cần chính sách riêng

Nếu điểm tối đa tăng từ 100 lên 150 khi robot đang có 60, các chính sách có thể là giữ 60, giữ tỷ lệ thành 90 hoặc cộng thêm đúng 50 thành 110. Nếu giảm tối đa xuống dưới điểm hiện tại, cần giới hạn hoặc chuyển phần dư có chủ đích.

Mã trong bài không hỗ trợ đổi cấu hình lúc chạy. Không sửa trực tiếp `maxMeter` qua snapshot. Hãy thêm lệnh riêng với chính sách, ca kiểm thử và sự kiện kết quả nếu sản phẩm thật cần chức năng này.

## 5. Trạng thái bất lợi có danh tính và thời hạn

Thanh điểm trả lời “còn bao nhiêu”; trạng thái trả lời “luật nào đang sửa hành vi”. Bọt làm chậm nhưng không tự trừ pin. Mỗi hiệu ứng cần:

- nguồn ổn định;
- cường độ và đơn vị;
- tick hết hạn;
- quy tắc áp dụng lại;
- quy tắc kết hợp;
- quy tắc dọn khi rửa, ngừng hoạt động hoặc đổi vòng đời.

### 5.1. Khoảng tồn tại nửa mở

Áp dụng tại tick 2, thời lượng 4 thì `end=6`. Hiệu ứng còn ở cuối tick 2, 3, 4, 5; hết đầu tick 6.

\[
t_{\text{áp dụng}}\le t<t_{\text{hết hạn}}
\]

Nếu cùng nguồn gửi hiệu ứng mới ở tick 6, lõi dọn cũ trước rồi thêm mới. Tầng trình bày đọc snapshot cuối tick, tránh nhấp nháy biểu tượng vì quan sát riêng hai sự kiện trung gian.

Số tick còn lại bằng `end-currentTick`. Đổi ra giây bằng thời lượng tick mô phỏng. Không nhân với delta của khung hình vừa vẽ. Khi pause và không gọi `step`, thời hạn không tiến.

### 5.2. Cùng nguồn: lần mới nhất thay toàn bộ

Lần mới từ cùng nguồn thay cả hệ số lẫn mốc hết hạn. Không ghép độ mạnh cũ với thời hạn mới. Lệnh lặp cùng số thứ tự không làm mới gì.

Ví dụ, A đang giữ tốc độ 20% trong 20 tick. Tick sau A gửi 80% trong 1 tick. Hệ số A trở thành 80% và hết sau 1 tick. Đó là chính sách “lần mới nhất thắng”, không phải “mạnh nhất thắng”.

Thiết kế “mạnh nhất còn hiệu lực” cần lưu từng lần áp dụng hoặc một phép gộp đúng. Chỉ lấy hệ số nhỏ nhất và mốc hết hạn lớn nhất có thể giữ độ chậm mạnh cũ lâu hơn mọi lần áp dụng đã cấp nó.

### 5.3. Khác nguồn: lấy mức chậm mạnh nhất

Với các hệ số phần nghìn \(m_i\):

\[
m_{\text{hiệu lực}}=\min(1000,m_1,m_2,\ldots)
\]

Bọt 600 và 500 tạo tốc độ 50%, không phải 30%. Không bọt thì 100%; robot ngừng hoạt động thì 0%.

Quy tắc này dễ giải thích, có giới hạn và làm rõ hiệu ứng còn lại khi nguồn mạnh hết hạn. Nếu chọn nhân hệ số, hãy kiểm tra tốc độ sàn và làm tròn. Nếu cộng phần trăm, hãy định nghĩa cộng phần trăm nào. Không có một công thức cộng dồn đúng cho mọi game.

Bản mẫu nhận hệ số 100–1000. Không dùng 0 cho trạng thái khóa hoàn toàn; khóa là loại khác cần quyền ưu tiên và phản hồi riêng.

### 5.4. Không hoàn tác bằng phép chia

`speed *= 0.6` khi vào bọt và `speed /= 0.6` khi ra dễ sai khi nhiều bọt, thay tốc độ cơ sở hoặc callback đến muộn.

Thay vào đó:

1. Giữ tốc độ cơ sở 4 đơn vị thế giới/giây.
2. Tính hệ số từ tập trạng thái hiện thời.
3. Trả tốc độ `baseSpeed*factor/1000`.
4. Bộ điều khiển đọc ở ranh giới tick được thống nhất.

Gỡ hiệu ứng là bỏ nguồn sửa đổi, không phải cố hoàn tác phép nhân cuối. Nếu trang bị và môi trường cùng sửa tốc độ, cần tầng tổng hợp chung. Lõi trong bài chỉ tổng hợp hai nguồn bọt, chưa phải hệ thống thuộc tính tổng quát.

## 6. Thứ tự trong một tick là một phần của luật

Một `step` tương ứng một tick gameplay, không phải khung hình bất kỳ. Bộ điều phối đưa danh sách lệnh theo thứ tự có thẩm quyền:

1. Kiểm tra toàn bộ batch, chưa tăng tick.
2. Sao chép trạng thái, tăng tick.
3. Dọn hiệu ứng đã hết hạn.
4. Xử lý lệnh theo thứ tự danh sách.
5. Xét hồi định kỳ.
6. Chốt trạng thái mới.
7. Trả snapshot độc lập cùng sự kiện.

Lệnh thứ hai sai dữ liệu khiến cả batch không chạy; lệnh thứ nhất không được áp dụng một nửa. Ngược lại, hồi khi đang ngừng hoạt động là lệnh đúng cấu trúc nhưng bị luật từ chối; tick vẫn tiến và có kết quả từ chối.

### 6.1. Các phép thay đổi không giao hoán

Với điểm 95/100, không giảm hao hụt, không hồi định kỳ:

- Hồi 20 rồi giảm 20: 95 → 100 → 80.
- Giảm 20 rồi hồi 20: 95 → 75 → 95.

“Cộng tổng thành 0” làm mất thông tin hồi tràn. Nếu lệnh giảm đưa thanh về 0 trước lệnh hồi, khóa tại 0 còn tạo khác biệt khác.

Không giả định engine tự bảo đảm thứ tự callback mong muốn. Bộ điều phối cần thứ tự ổn định có ý nghĩa, chẳng hạn giai đoạn xử lý và số sự kiện mô phỏng. Sắp chữ cái tên nguồn chỉ để có kết quả lặp lại chưa chắc phù hợp thiết kế.

### 6.2. Sơ đồ truy dấu

```mermaid
flowchart TD
    A["Nhận batch cho tick kế tiếp"] --> B{"Toàn bộ dữ liệu hợp lệ?"}
    B -->|"Không"| C["Báo lỗi, giữ nguyên tick và trạng thái"]
    B -->|"Có"| D["Sao chép trạng thái, tăng tick"]
    D --> E["Dọn bọt hết hạn"]
    E --> F["Đọc lệnh kế tiếp theo thứ tự"]
    F --> G{"Số thứ tự mới và luật cho phép?"}
    G -->|"Không"| H["Ghi kết quả bỏ qua hoặc từ chối"]
    G -->|"Có"| I["Áp dụng thay đổi hợp lệ"]
    I --> J{"Điểm vừa về 0?"}
    J -->|"Có"| K["Khóa ngừng hoạt động, dọn bọt"]
    J -->|"Không"| L["Tiếp tục batch"]
    K --> L
    H --> L
    L --> M{"Còn lệnh?"}
    M -->|"Có"| F
    M -->|"Không"| N["Xét nhịp hồi định kỳ"]
    N --> O["Chốt snapshot và trả sự kiện"]
```

Mô hình kiểm tra lệnh mới trước luật ngừng hoạt động và bảo vệ. Một lần thử đúng cấu trúc nhưng bị chặn vẫn tiêu thụ số thứ tự. Chạy lại cùng lệnh vào tick sau là gửi lệnh cũ, không phải cơ hội thử lại.

### 6.3. Phạm vi chống lặp có giới hạn

Mỗi nguồn có dãy tăng riêng. `puddle-a:1` và `pad:1` khác nhau. Nếu `pad:3` đã đến thì `pad:2` sau đó bị bỏ. Đây là đầu vào cục bộ đã được sắp thứ tự, không có hàng chờ sắp lại gói mạng.

Danh sách nguồn khai báo trước làm bảng số thứ tự có giới hạn. Trong dự án nhiều đối tượng, cần phạm vi phiên, thế hệ đối tượng, đăng ký/hủy nguồn và giới hạn bộ nhớ. Khi nguồn khởi động lại số thứ tự, phải tạo thế hệ mới theo thiết kế; không lén xóa bảng vì “lệnh mới không chạy”.

Tên `pad` cũng không chứng minh quyền nạp thật. Bộ chuyển đổi gameplay phải xác minh robot còn ở đệm và đệm đang bật. Bảng quyền loại lệnh trong ví dụ chỉ bắt lỗi mô hình; nó không xác thực bên gửi.

## 7. Ví dụ hoàn chỉnh: robot qua khu vườn bọt

### 7.1. Đầu vào

| Đại lượng | Giá trị |
|---|---:|
| Điểm tối đa | 100 |
| Điểm ban đầu | 70 |
| Giảm hao hụt | 250 phần nghìn |
| Bảo vệ ngắn | 2 tick |
| Chờ hồi sau lần thực giảm | 3 tick |
| Chu kỳ hồi | 2 tick |
| Mỗi lần hồi | 4 điểm |
| Tốc độ cơ sở | 4 đơn vị thế giới/giây |

Sự kiện theo thứ tự từng dòng. Tick trống vẫn gọi `step([])`:

| Tick | Danh sách yêu cầu |
|---:|---|
| 1 | Vũng A seq 1 giảm 20 |
| 2 | Vũng B seq 1 giảm 20; bọt A seq 1 hệ số 600 thời lượng 4 |
| 3 | Đệm seq 1 hồi 10; bọt B seq 1 hệ số 500 thời lượng 2 |
| 4 | Không có |
| 5 | Không có |
| 6 | Vũng A seq 2 giảm 100 |
| 7 | Đệm seq 2 hồi 50 |
| 8 | Đệm seq 3 bật lại với 30 |
| 9 | Khu rửa seq 1 xóa bọt |
| 10 | Không có |
| 11 | Không có |

Đầu ra là bảng điểm, tốc độ, khóa hoạt động sau mỗi tick và sự kiện tại nhánh chặn, về 0, bật lại. Không cần dựng cảnh để giải số học.

### 7.2. Kết quả

| Tick | Điểm cuối | Hệ số tốc độ | Tốc độ | Diễn giải |
|---:|---:|---:|---:|---|
| 1 | 55 | 1000 | 4 | Thực giảm 15, bảo vệ tới 3 |
| 2 | 55 | 600 | 2,4 | Giảm mới bị chặn; bọt A tới 6 |
| 3 | 65 | 500 | 2 | Hồi 10; bọt B mạnh hơn tới 5 |
| 4 | 69 | 500 | 2 | Lần hồi định kỳ đầu |
| 5 | 69 | 600 | 2,4 | Bọt B hết đầu tick |
| 6 | 0 | 0 | 0 | Bọt A hết; hiệu lực 75 nhưng thực giảm 69 |
| 7 | 0 | 0 | 0 | Hồi thường không vượt khóa |
| 8 | 30 | 1000 | 4 | Bật lại, đặt mốc chờ mới 8 |
| 9 | 30 | 1000 | 4 | Xóa bọt khi không bọt vẫn hợp lệ |
| 10 | 30 | 1000 | 4 | Chưa tới nhịp hồi 11 |
| 11 | 34 | 1000 | 4 | Hồi sau bật lại |

Tick 6 phát hết bọt, mất điểm, ngừng hoạt động theo thứ tự. Không hồi vì đã khóa. Tick 8 dùng lệnh bật lại số 3, không phát lại lệnh hồi số 2.

### 7.3. Lý do và đánh đổi

1. Điểm nguyên làm phép tính dễ soi, đổi lại lượng nhỏ có thể thành 0.
2. Khóa tại 0 tách hồi thường khỏi reset, đổi lại cần đường bật lại riêng.
3. Lấy bọt mạnh nhất tránh nhân quá nhiều hệ số; nguồn yếu vẫn trở lại khi nguồn mạnh hết.
4. Thời hạn tick tuyệt đối không phụ thuộc widget, đổi lại pause/catch-up phải nhất quán.
5. Trả sự kiện giúp lõi không cần scene, đổi lại tầng tích hợp phải quản lý đăng ký và hủy đăng ký.
6. Kiểm tra toàn batch tránh nửa trạng thái, đổi lại phải báo nguồn dữ liệu sai chứ không nuốt lỗi.

Các nhánh ngoại lệ đều có ý nghĩa riêng: sai cấu trúc giữ nguyên tick; lệnh cũ bị bỏ; bảo vệ chặn nhưng tiêu thụ ID; bật lại khi đang chạy bị từ chối; hồi tràn bị bỏ; robot hết pin không tự hồi.

## 8. Chương trình JavaScript tự chứa

Dùng Node.js có private fields và `Object.hasOwn`, chẳng hạn Node.js 20 trở lên. Sao chép toàn khối thành một tệp JavaScript rồi chạy `node ten-tep.js`. Không có thư viện ngoài, truy cập mạng, phát âm thanh hay điều khiển thiết bị. `baseSpeed` chỉ là kết quả số, chưa nối động cơ vật lý.

Giới hạn chủ đích: tối đa 64 lệnh/tick; nguồn cố định; hai nguồn bọt; tick và số thứ tự không quá một tỷ; thời lượng bọt tối đa 600 tick. Đây là giới hạn của bài học, không phải thông số cân bằng khuyến nghị.

```javascript
"use strict";
let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error("FAIL: " + label);
}
function equal(a, b, label) {
  check(JSON.stringify(a) === JSON.stringify(b), label);
}
function throws(fn, label) {
  let didThrow = false;
  try { fn(); } catch { didThrow = true; }
  check(didThrow, label);
}
const MAX = 1_000_000_000;
const LIMITS = Object.freeze({
  "puddle-a": Object.freeze(["loss"]),
  "puddle-b": Object.freeze(["loss"]),
  "pad": Object.freeze(["restore", "reboot"]),
  "foam-a": Object.freeze(["slow"]),
  "foam-b": Object.freeze(["slow"]),
  "wash": Object.freeze(["cleanse"])
});
function integer(x, min, max, name) {
  if (!Number.isSafeInteger(x) || x < min || x > max) {
    throw new RangeError(name);
  }
}
function plain(x) {
  return x !== null && typeof x === "object" &&
    Object.getPrototypeOf(x) === Object.prototype;
}
function cloneState(s) {
  return {
    ...s,
    lastSeq: { ...s.lastSeq },
    slows: Object.fromEntries(
      Object.entries(s.slows).map(([k, v]) => [k, { ...v }])
    )
  };
}
class BatteryModel {
  #state;
  #cfg;
  constructor(options = {}) {
    if (!plain(options)) throw new TypeError("options");
    const defaults = {
      maxMeter: 100, initial: 70, reductionPermille: 250,
      graceTicks: 2, regenWait: 3, regenEvery: 2, regenAmount: 4,
      baseSpeed: 4
    };
    for (const k of Object.keys(options)) {
      if (!Object.hasOwn(defaults, k)) throw new TypeError("unknown config " + k);
    }
    const c = { ...defaults, ...options };
    integer(c.maxMeter, 1, 1_000_000, "maxMeter");
    integer(c.initial, 0, c.maxMeter, "initial");
    integer(c.reductionPermille, 0, 1000, "reductionPermille");
    integer(c.graceTicks, 0, 600, "graceTicks");
    integer(c.regenWait, 1, 600, "regenWait");
    integer(c.regenEvery, 1, 600, "regenEvery");
    integer(c.regenAmount, 0, 1_000_000, "regenAmount");
    if (!Number.isFinite(c.baseSpeed) || c.baseSpeed <= 0 ||
        c.baseSpeed > 1000) throw new RangeError("baseSpeed");
    this.#cfg = Object.freeze(c);
    this.#state = {
      tick: 0, meter: c.initial, disabled: c.initial === 0,
      protectionUntil: 0, lastLossTick: 0,
      lastSeq: {}, slows: {}
    };
  }
  #validateCommand(c) {
    if (!plain(c)) throw new TypeError("command");
    if (typeof c.source !== "string" ||
        !Object.hasOwn(LIMITS, c.source) ||
        !LIMITS[c.source].includes(c.kind)) {
      throw new TypeError("source/kind permission");
    }
    integer(c.seq, 1, MAX, "seq");
    const extra = c.kind === "slow" ? ["factor", "duration"] :
      ["loss", "restore", "reboot"].includes(c.kind) ? ["amount"] : [];
    const keys = ["source", "kind", "seq", ...extra];
    if (Object.keys(c).length !== keys.length ||
        Object.keys(c).some(k => !keys.includes(k))) {
      throw new TypeError("command shape");
    }
    if (extra.includes("amount")) {
      integer(c.amount, c.kind === "reboot" ? 1 : 0, 1_000_000, "amount");
    }
    if (c.kind === "slow") {
      integer(c.factor, 100, 1000, "factor");
      integer(c.duration, 1, 600, "duration");
    }
  }
  step(commands = []) {
    if (!Array.isArray(commands) || commands.length > 64) {
      throw new RangeError("batch");
    }
    // Validate the WHOLE batch before touching time or state.
    commands.forEach(c => this.#validateCommand(c));
    if (this.#state.tick >= MAX) throw new RangeError("tick horizon");
    const s = cloneState(this.#state);
    s.tick++;
    const events = [];
    const emit = (type, data = {}) => events.push({ tick: s.tick, type, ...data });
    // Status lifetime is [appliedTick, endTick).
    for (const [source, effect] of Object.entries(s.slows)) {
      if (effect.end <= s.tick) {
        delete s.slows[source];
        emit("slow-expired", { source });
      }
    }
    const c = this.#cfg;
    // Preserve authoritative list order; do not sort by kind or source.
    for (const cmd of commands) {
      const { source, kind, seq } = cmd;
      if (seq <= (s.lastSeq[source] ?? 0)) {
        emit("duplicate-or-old", { source, seq });
        continue;
      }
      // Domain-rejected attempts are consumed too.
      s.lastSeq[source] = seq;
      if (kind === "reboot") {
        if (!s.disabled) {
          emit("reboot-rejected", { source, reason: "already-enabled" });
          continue;
        }
        s.meter = Math.min(cmd.amount, c.maxMeter);
        s.disabled = false;
        s.slows = {};
        s.lastLossTick = s.tick;
        s.protectionUntil = s.tick + c.graceTicks;
        emit("rebooted", { source, applied: s.meter });
        continue;
      }
      if (s.disabled) {
        emit("rejected-disabled", { source, kind });
        continue;
      }
      if (kind === "loss") {
        if (s.tick < s.protectionUntil) {
          emit("loss-blocked", { source });
          continue;
        }
        const effective = Math.floor(
          cmd.amount * (1000 - c.reductionPermille) / 1000
        );
        const applied = Math.min(s.meter, effective);
        if (applied === 0) {
          emit("loss-zero", { source });
          continue;
        }
        s.meter -= applied;
        s.lastLossTick = s.tick;
        s.protectionUntil = s.tick + c.graceTicks;
        emit("meter-lost", { source, requested: cmd.amount, applied });
        if (s.meter === 0) {
          s.disabled = true;
          s.slows = {};
          emit("disabled");
        }
      } else if (kind === "restore") {
        const applied = Math.min(cmd.amount, c.maxMeter - s.meter);
        s.meter += applied;
        if (applied > 0) emit("meter-restored", { source, applied });
      } else if (kind === "slow") {
        // Latest command from the SAME source replaces strength AND expiry.
        s.slows[source] = {
          factor: cmd.factor, end: s.tick + cmd.duration
        };
        emit("slow-set", { source, factor: cmd.factor, end: s.tick + cmd.duration });
      } else if (kind === "cleanse") {
        const removed = Object.keys(s.slows).length;
        s.slows = {};
        emit("cleansed", { source, removed });
      }
    }
    const firstRegenTick = s.lastLossTick + c.regenWait;
    if (!s.disabled && s.meter < c.maxMeter &&
        s.tick >= firstRegenTick &&
        (s.tick - firstRegenTick) % c.regenEvery === 0) {
      const applied = Math.min(c.regenAmount, c.maxMeter - s.meter);
      s.meter += applied;
      if (applied > 0) emit("regenerated", { applied });
    }
    this.#state = s;
    return { snapshot: this.snapshot(), events };
  }
  snapshot() {
    const s = this.#state;
    const slows = Object.entries(s.slows)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([source, v]) => ({
        source, factor: v.factor, end: v.end,
        remainingTicks: v.end - s.tick
      }));
    const speedPermille = s.disabled ? 0 :
      Math.min(1000, ...slows.map(v => v.factor));
    return {
      tick: s.tick, meter: s.meter, maxMeter: this.#cfg.maxMeter,
      disabled: s.disabled,
      speedPermille, speed: this.#cfg.baseSpeed * speedPermille / 1000,
      protectionUntil: s.protectionUntil, lastLossTick: s.lastLossTick,
      slows
    };
  }
}
const loss = (source, seq, amount) => ({ source, seq, kind: "loss", amount });
const restore = (seq, amount) => ({ source: "pad", seq, kind: "restore", amount });
const reboot = (seq, amount) => ({ source: "pad", seq, kind: "reboot", amount });
const slow = (source, seq, factor, duration) => ({
  source, seq, kind: "slow", factor, duration
});
const cleanse = seq => ({ source: "wash", seq, kind: "cleanse" });

// Reproducible garden trace.
const demo = new BatteryModel();
const script = [
  [loss("puddle-a", 1, 20)],
  [loss("puddle-b", 1, 20), slow("foam-a", 1, 600, 4)],
  [restore(1, 10), slow("foam-b", 1, 500, 2)],
  [], [],
  [loss("puddle-a", 2, 100)],
  [restore(2, 50)],
  [reboot(3, 30)],
  [cleanse(1)], [], []
];
const trace = script.map(cmds => {
  const r = demo.step(cmds);
  return {
    tick: r.snapshot.tick, meter: r.snapshot.meter,
    speedPermille: r.snapshot.speedPermille,
    disabled: r.snapshot.disabled,
    events: r.events.map(e => e.type)
  };
});
equal(trace.map(t => t.meter), [55,55,65,69,69,0,0,30,30,30,34], "trace meter");
equal(trace.map(t => t.speedPermille),
  [1000,600,500,500,600,0,0,1000,1000,1000,1000], "trace speed");
equal(trace[5].events, ["slow-expired","meter-lost","disabled"], "disable order");
equal(trace[6].events, ["rejected-disabled"], "restore cannot reboot");
equal(trace[7].events, ["rebooted"], "explicit reboot");

// Clamping and integer rounding.
for (let initial = 1; initial <= 100; initial++) {
  for (const amount of [0,1,2,3,4,39,100,1_000_000]) {
    const b = new BatteryModel({ initial, regenAmount: 0 });
    const r = b.step([loss("puddle-a", 1, amount)]);
    const expectedLoss = Math.min(initial, Math.floor(amount * 0.75));
    equal(r.snapshot.meter, initial - expectedLoss, "loss/clamp");
    equal(r.snapshot.disabled, expectedLoss === initial, "zero latch");
    equal(r.events.filter(e => e.type === "meter-lost").length,
      expectedLoss > 0 ? 1 : 0, "positive loss event");
  }
}
const full = new BatteryModel({ initial: 99 });
equal(full.step([restore(1,1_000_000)]).snapshot.meter, 100, "restore clamp");

// Grace is half-open and consumed command IDs are not retried later.
const guard = new BatteryModel({ initial:100, regenAmount:0 });
equal(guard.step([loss("puddle-a",1,20),loss("puddle-b",1,20)])
  .snapshot.meter,85,"same-tick guard");
equal(guard.step([loss("puddle-a",2,20)]).snapshot.meter,85,"next tick guard");
equal(guard.step([loss("puddle-a",2,20)]).events[0].type,
  "duplicate-or-old","blocked id consumed");
equal(guard.step([loss("puddle-a",3,20)]).snapshot.meter,70,"new seq later");
const noGrace = new BatteryModel({initial:100,graceTicks:0,regenAmount:0});
equal(noGrace.step([loss("puddle-a",1,20),loss("puddle-b",1,20)])
  .snapshot.meter,70,"no grace can apply twice");
const zeroLoss = new BatteryModel({initial:50,reductionPermille:1000});
equal(zeroLoss.step([loss("puddle-a",1,100)]).snapshot.lastLossTick,
  0,"fully reduced loss does not restart delay");

// Slow lifetime, nonstacking and per-source replace rule.
const foam = new BatteryModel({initial:100});
equal(foam.step([slow("foam-a",1,600,2),slow("foam-b",1,500,4)])
  .snapshot.speedPermille,500,"strongest source");
equal(foam.step([slow("foam-a",2,800,1)]).snapshot.speedPermille,
  500,"replacement stays dominated");
let fr = foam.step();
equal(fr.snapshot.slows.map(s => s.source),["foam-b"],"end exclusive");
equal(fr.snapshot.speedPermille,500,"other source persists");
equal(foam.step([cleanse(1)]).snapshot.speedPermille,1000,"cleanse");
const replace = new BatteryModel({initial:100});
replace.step([slow("foam-a",1,200,20)]);
equal(replace.step([slow("foam-a",2,800,1)]).snapshot.speedPermille,
  800,"weaker latest source replaces");
equal(replace.step().snapshot.speedPermille,1000,"replacement expiry");

// Regen timing and ordering.
const regen = new BatteryModel({initial:50});
equal([regen.step().snapshot.meter,regen.step().snapshot.meter,
  regen.step().snapshot.meter,regen.step().snapshot.meter,
  regen.step().snapshot.meter],[50,50,54,54,58],"initial regen phase");
const regenLoss = new BatteryModel({initial:100,graceTicks:0});
regenLoss.step([loss("puddle-a",1,20)]);
regenLoss.step(); regenLoss.step();
equal(regenLoss.step([loss("puddle-a",2,4)]).snapshot.meter,
  82,"new loss suppresses old regen tick");
const disabled = new BatteryModel({initial:0});
equal(disabled.step([restore(1,100)]).snapshot.meter,0,"disabled restore rejected");
equal(disabled.step([reboot(2,1000)]).snapshot.meter,100,"reboot clamps");
equal(disabled.step([reboot(3,50)]).snapshot.meter,100,"enabled reboot rejected");

// Whole-batch validation and defensive snapshots.
const atomic = new BatteryModel();
const before = atomic.snapshot();
throws(() => atomic.step([
  loss("puddle-a",1,20), slow("foam-a",1,99,4)
]), "malformed second command");
equal(atomic.snapshot(),before,"invalid batch cannot partially advance");
throws(() => atomic.step([{source:"pad",seq:1,kind:"loss",amount:20}]),
  "source permission");
throws(() => atomic.step([{...restore(1,10), typo:true}]),"unknown key");
throws(() => atomic.step(new Array(65).fill(restore(1,10))),"bounded batch");
for (const bad of [NaN,Infinity,-1,1.5,MAX+1,"1"]) {
  throws(() => atomic.step([loss("puddle-a",bad,20)]),"bad sequence");
}
for (const bad of [NaN,Infinity,-1,0.5,1_000_001,"20"]) {
  throws(() => atomic.step([restore(1,bad)]),"bad amount");
}
throws(() => new BatteryModel({initial:101}),"initial limit");
throws(() => new BatteryModel({regenEvery:0}),"regen division");
throws(() => new BatteryModel({baseSpeed:NaN}),"finite speed");
const copy = new BatteryModel();
copy.step([slow("foam-a",1,600,2)]);
const leaked = copy.snapshot();
leaked.slows[0].factor = 100;
leaked.meter = -100;
equal(copy.snapshot().speedPermille,600,"snapshot not authority");
equal(copy.snapshot().meter,70,"snapshot meter isolated");

// Same ordered inputs produce same outputs; bounded randomized invariants.
let seed = 123456;
function randomInt(n) {
  seed = (Math.imul(seed,1664525) + 1013904223) >>> 0;
  return seed % n;
}
const left = new BatteryModel();
const right = new BatteryModel();
let seq = 0;
for (let i = 0; i < 1200; i++) {
  seq++;
  let cmd;
  switch (randomInt(7)) {
    case 0: cmd=loss("puddle-a",seq,randomInt(141)); break;
    case 1: cmd=loss("puddle-b",seq,randomInt(101)); break;
    case 2: cmd=restore(seq,randomInt(81)); break;
    case 3: cmd=reboot(seq,1+randomInt(100)); break;
    case 4: cmd=slow("foam-a",seq,100+randomInt(901),1+randomInt(20)); break;
    case 5: cmd=slow("foam-b",seq,100+randomInt(901),1+randomInt(20)); break;
    default: cmd=cleanse(seq);
  }
  const l = left.step([cmd]);
  const r = right.step([cmd]);
  equal(l,r,"deterministic trace");
  const s = l.snapshot;
  check(Number.isInteger(s.meter) && s.meter >= 0 && s.meter <= s.maxMeter,
    "meter invariant");
  equal(s.disabled,s.meter===0,"latch invariant");
  check(s.slows.length<=2 && s.slows.every(v=>v.remainingTicks>0),
    "bounded unexpired effects");
  check(s.speedPermille>=0 && s.speedPermille<=1000,"speed limits");
  if(s.disabled) equal(s.slows,[],"disabled clears effects");
}
console.log(JSON.stringify({trace,final:demo.snapshot(),checks},null,2));

```


Chương trình in trace 11 tick và `checks: 8827`. Con số kiểm tra gồm các vòng lặp bất biến, không có nghĩa 8.827 tình huống độc lập của engine. Một phần đầu ra quan trọng:

```text
điểm:    55, 55, 65, 69, 69, 0, 0, 30, 30, 30, 34
hệ số: 1000,600,500,500,600, 0, 0,1000,1000,1000,1000
cuối: tick=11, meter=34, disabled=false, speed=4
checks=8827
```

### 8.1. Những gì chương trình đã và chưa chứng minh

Nó kiểm tra được:

- Toán giảm và giới hạn trên nhiều mức điểm ban đầu.
- Thời điểm hết bảo vệ, hết bọt và nhịp hồi.
- Khác biệt giữa lệnh cũ và lệnh mới bị chặn.
- Khóa tại 0, hồi thường và bật lại riêng.
- Quy tắc thay thế cùng nguồn và tổng hợp khác nguồn.
- Batch sai không tăng thời gian, không tiêu thụ một phần lệnh.
- Snapshot không làm lộ tham chiếu có thể sửa trạng thái gốc.
- Hai lõi với cùng cấu hình và cùng thứ tự đầu vào cho cùng kết quả.
- Bộ nhớ trạng thái bọt bị chặn bởi tập nguồn cố định.

Nó chưa kiểm tra collider, tiếp xúc, scene lifecycle thật, widget, âm thanh, hoạt ảnh hay kết nối mạng. Tính xác định ở đây là tính xác định của lõi số nguyên và dữ liệu giống nhau trong môi trường JavaScript đã chạy. Nó không tự chứng minh vật lý đa nền tảng cho kết quả trùng nhau.

### 8.2. Vì sao sao chép trạng thái?

Bản mẫu tính trên bản sao rồi chốt. Với cấu trúc nhỏ, cách này làm hợp đồng “lỗi kiểm tra không thay đổi trạng thái” dễ đọc. Không vì vậy mà mọi game cần sao chép toàn thế giới mỗi tick.

Trong hệ thống lớn, có thể dùng hàng lệnh đã xác thực trước, vùng dữ liệu riêng hoặc một cơ chế giao dịch khác. Trước khi tối ưu, phải đo trong bối cảnh thật. Số vòng assertion không phải benchmark; thời gian chạy Node cũng không đại diện cho CPU của một scene trong engine.

Mỗi snapshot cũng là bản sao. Giao diện được phép thêm trường riêng hoặc thay số đang vẽ mà không sửa được lõi. Nếu dùng cấu trúc chia sẻ để giảm cấp phát, cần cơ chế bất biến hoặc quyền đọc rõ ràng; không âm thầm trả thẳng map hiệu ứng đang sống.

## 9. Đưa lõi vào engine mà không tạo nhiều chủ sở hữu

### 9.1. Sắp xếp các tầng

Một đường tích hợp rõ ràng có thể là:

1. Bộ thế giới nhận tiếp xúc vũng, đệm sạc và bọt từ engine.
2. Bộ chuyển đổi gameplay xác minh nguồn, vòng đời, đợt tiếp xúc và điều kiện tại tick hiện tại.
3. Bộ điều phối tạo danh sách lệnh theo thứ tự được thiết kế.
4. Lõi điểm/trạng thái chạy đúng một lần cho tick.
5. Bộ nhân vật nhận tốc độ hiệu lực và khóa hoạt động theo hợp đồng cập nhật.
6. Tầng trình bày đọc snapshot và sự kiện để cập nhật thanh, biểu tượng, âm thanh.

Nếu nguồn phát lệnh sau giai đoạn lõi của tick hiện tại, nó phải được gán vào tick tiếp theo theo quy tắc chung, không thỉnh thoảng gọi lõi lần hai. Nếu tốc độ được dùng cho bước vật lý tiếp theo, phải nêu rõ phản hồi có độ trễ một tick; không vừa dùng trước vừa dùng sau tùy scene.

Bài không quy định kiến trúc engine cụ thể. Điều quan trọng là người đọc có thể chỉ ra một đường dữ liệu duy nhất, tick nào có thẩm quyền, và nơi mọi thay đổi được chốt.

### 9.2. Godot: signal và timer không thay hợp đồng

Godot có `Signal` để các đối tượng quan sát sự kiện mà không cần ghép chặt với nhau. Có thể phát tín hiệu từ adapter sau khi lõi chốt trạng thái; widget đăng ký khi vào cây scene và hủy/đảm bảo vòng đời đăng ký khi rời scene. Đừng vừa sửa điểm trong hàm nhận tín hiệu của widget, vừa sửa trong lõi. Cũng cần tránh đăng ký hai lần làm cùng sự kiện tạo hai hiệu ứng trình bày. [Tài liệu Signal của Godot](https://docs.godotengine.org/en/stable/classes/class_signal.html)

`Timer` hỗ trợ đếm và phát timeout, nhưng chọn timer vật lý hay khung hình, chịu time scale hay bỏ qua, đều làm khác đồng hồ. Nếu lõi dùng tick tuyệt đối còn bọt được xóa bởi một timer thời gian thực, pause có thể làm hai bên lệch nhau. Dùng một nguồn quyết định thời hạn; timer ngoài chỉ nên hỗ trợ trình bày hoặc được chuyển về cùng hợp đồng mô phỏng. [Tài liệu Timer của Godot](https://docs.godotengine.org/en/stable/classes/class_timer.html)

Không cần tạo một node timer cho mỗi bọt trong bản mẫu. Hai mốc hết hạn trong dữ liệu đã đủ. Với nhiều hiệu ứng, có thể cân nhắc lịch hết hạn tập trung, nhưng phải giữ quy tắc khi hủy, làm mới và tái sử dụng đối tượng. Một callback cũ không được xóa hiệu ứng mới cùng tên.

### 9.3. Unity: tick mô phỏng khác frame trình bày

Unity phân biệt cập nhật theo khung hình và cập nhật cố định, cùng các giới hạn khi thời gian một frame biến động. Adapter cần lựa chọn rõ nơi tiến lõi. Không gọi một lần trong `Update` rồi thêm một lần trong `FixedUpdate` “cho chắc”; số lần mô phỏng sẽ sai. [Tài liệu Unity về biến động thời gian](https://docs.unity3d.com/6000.0/Documentation/Manual/time-handling-variations.html)

Nếu thay bước thời gian cố định của dự án, các giá trị tính bằng tick cũng đổi thời lượng theo giây. Với 20 tick/giây, 4 tick là 0,2 giây; với 60 tick/giây, 4 tick xấp xỉ 0,0667 giây. Có thể lưu cấu hình bằng giây rồi chuyển sang tick theo quy tắc lấy trần, nhưng phải ghi sai số lượng tử và kiểm thử ranh giới.

Không gọi `Date.now()` trong lõi để biết hiệu ứng đã hết hay chưa. Thời gian tường, thời gian gameplay, pause và tua lại không có cùng nghĩa.

### 9.4. Pause, catch-up và lag

Bản mẫu không có hàm `step(0.5)`. Nếu mô phỏng bị chậm, bộ điều phối phải quyết định:

- Chạy đủ các tick còn thiếu có giới hạn công việc;
- chấp nhận mô phỏng chậm hơn thời gian thực;
- hoặc dùng một hệ mô phỏng có khả năng nhảy thời gian và xử lý đúng các mốc.

Không bỏ 20 tick rồi gọi một lần và coi đã mô phỏng cả khoảng. Bạn sẽ bỏ qua nhịp hồi và các đầu vào ở giữa. Ngược lại, vòng lặp catch-up không giới hạn có thể khiến ứng dụng không bắt kịp. Các thuộc tính tick và số bước tối đa của engine liên quan tới đánh đổi này, không làm nó biến mất. [Tài liệu Engine của Godot](https://docs.godotengine.org/en/stable/classes/class_engine.html)

### 9.5. Vòng đời, pooling và tín hiệu đến muộn

Khi robot được trả về pool rồi dùng lại, phải có thế hệ vòng đời mới. Một tín hiệu bọt cũ không được áp dụng lên robot mới chỉ vì nó có cùng vị trí bộ nhớ hoặc cùng tên hiển thị.

Một thiết kế thực tế thường gắn envelope với:

- ID phiên hoặc scene;
- ID thực thể và thế hệ;
- tick đích;
- ID nguồn và số thứ tự;
- payload đã kiểm tra.

Ví dụ trong bài chỉ có một robot và tập nguồn cố định nên không triển khai envelope thế hệ. Không được quảng bá bảng `lastSeq` của nó là giải pháp vòng đời hoàn chỉnh. Cũng không nên cho nó giữ ID từ mọi scene mãi mãi mà không chính sách dọn.

## 10. Phản hồi giúp người chơi hiểu luật

### 10.1. Snapshot cho trạng thái, sự kiện cho thay đổi

Snapshot trả lời “hiện tại ra sao”: pin còn bao nhiêu, robot có ngừng hoạt động, bọt nào đang tồn tại, tốc độ cuối là gì.

Sự kiện trả lời “đã có điều gì xảy ra”: thực giảm 15, được hồi 4, hiệu ứng hết hạn, một lệnh bị chặn. Tách hai loại này giúp:

- Giao diện xuất hiện muộn vẫn dựng đúng từ snapshot.
- Hiệu ứng một lần không bị phát lại chỉ vì widget được làm mới.
- Nhật ký có thể giải thích vì sao một yêu cầu không đổi thanh.
- Phản hồi khi hết pin không phụ thuộc việc so sánh hai thanh vẽ.

Khi nhận nhiều sự kiện trong tick, UI có thể gộp con số để dễ đọc, nhưng không được gửi lại tổng gộp vào lõi. Thống kê có thể cần giữ chi tiết, còn âm thanh có thể chỉ phát một cue; đó là hai người tiêu thụ cùng kết quả, không phải hai nguồn luật.

### 10.2. Không chỉ đổi màu

Bọt nên có biểu tượng, nhãn ngắn như “Chậm 50%”, số thời gian còn lại nếu hữu ích, và trạng thái hết hạn rõ. Thanh thấp cần thông tin ngoài màu sắc; chữ hoặc hình dạng giúp người không phân biệt được màu vẫn hiểu. Đây là nguyên tắc thông tin bổ sung ngoài màu, không phải tuyên bố sản phẩm đã đạt mọi yêu cầu tiếp cận. [Giải thích Use of Color của W3C](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)

Cho phép giảm hoặc tắt rung, chớp và chuyển động không thiết yếu. Không làm toàn bộ HUD nhấp nháy liên tục khi pin thấp. Phản hồi bị chặn cũng nên phân biệt với lỗi đầu vào nếu điều đó giúp người chơi hiểu: một biểu tượng bảo vệ ngắn có thể hữu ích hơn việc thanh không đổi một cách bí ẩn.

### 10.3. Hồi từ 0 phải nhìn thấy là hành vi riêng

Nếu hồi thường không bật lại, đệm sạc cần thông báo đúng như “Cần khởi động lại”, không chỉ hiện “+50” rồi robot vẫn nằm yên. Nút hoặc điều kiện bật lại phải rõ và nhất quán với quyền điều khiển hiện tại.

Không dùng thông báo debug “rejected-disabled” nguyên xi trong sản phẩm. Đó là mã sự kiện cho lập trình viên. Adapter trình bày chuyển sang ngôn ngữ người chơi, đồng thời giữ mã ổn định để phân tích lỗi.

## 11. Lưu trạng thái, tái hiện và quan sát

### 11.1. Snapshot hiển thị không nhất thiết là save

Snapshot của chương trình không chứa `lastSeq`. Nó đủ cho hiển thị và kiểm thử kết quả, **không đủ để khôi phục toàn bộ lõi**. Nếu nạp nó rồi mất lịch sử số thứ tự, một lệnh cũ có thể được áp dụng lại.

Thiết kế save cần phiên bản dữ liệu, cấu hình tương ứng, điểm hiện tại, khóa hoạt động, các mốc liên quan tới đồng hồ, hiệu ứng theo nguồn và trạng thái chống lặp phù hợp. Các tham chiếu scene hoặc timer sống không được tự coi là dữ liệu save bền vững. Cách engine tuần tự hóa có quy tắc riêng; phải đọc theo phiên bản dự án. [Tài liệu serialization của Unity](https://docs.unity3d.com/6000.0/Documentation/Manual/script-serialization.html)

Nếu lưu thời hạn còn lại thay vì mốc tuyệt đối, khi nạp phải định nghĩa có trừ thời gian đóng ứng dụng hay không. Bài này không tự tiến thời gian khi ứng dụng không chạy. Đó là một lựa chọn mô phỏng, không phải lỗi timer.

### 11.2. Ghi đủ để tái hiện

Một bản ghi điều tra ngắn nên có:

| Nhóm | Trường cần thiết |
|---|---|
| Môi trường | Phiên bản mã, hash cấu hình hoặc giá trị cấu hình |
| Phạm vi | Phiên/scene/thế hệ robot |
| Đầu vào | Tick, thứ tự trong tick, source, seq, kind, payload |
| Kết quả | Mã chấp nhận/từ chối, lượng áp dụng, điểm sau |
| Thời gian | Tick hết bảo vệ, lần thực giảm cuối, mốc hiệu ứng |
| Biểu hiện | Widget, âm thanh hoặc di chuyển có phản ánh snapshot không |

Không ghi mọi frame không giới hạn. Một ring buffer có giới hạn, chụp phần liên quan khi bất biến hỏng, thường dễ sử dụng hơn hàng triệu dòng lặp. Dữ liệu ca kiểm thử trong bài là tổng hợp và không cần danh tính người chơi.

### 11.3. Vì sao có trần số nguyên?

JavaScript `Number` chỉ biểu diễn chính xác số nguyên trong một miền an toàn. Kiểm tra `Number.isSafeInteger` cùng các trần nhỏ hơn giúp phép nhân và mốc thời gian của ví dụ không âm thầm vượt độ chính xác. Với lượng tối đa một triệu và hệ số tối đa một nghìn, tích dùng trong công thức không vượt một tỷ. [Tài liệu Number.isSafeInteger của MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger)

Trần một tỷ tick là giới hạn thực thi có chủ đích, không tự reset về 0. Một hệ thống chạy lâu hơn cần kế hoạch số nguyên, epoch hoặc dịch mốc an toàn. Tự để bộ đếm quay vòng mà không sửa phép so sánh có thể làm bảo vệ hoặc hiệu ứng tồn tại sai.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Một vũng làm giảm hai lần | Hai collider con tạo hai yêu cầu mới | Chuẩn hóa đợt tiếp xúc ở adapter; kiểm thử cùng nguồn/đợt |
| Thanh vẽ dừng 0 nhưng logic vẫn chạy | Chỉ giới hạn giá trị hiển thị | Giữ bất biến trong lõi và chốt khóa tại 0 |
| Hồi thường bật robot ngoài ý đồ | Hồi và bật lại dùng chung đường | Tách lệnh, kiểm tra khóa trong lõi |
| Tốc độ không trở về đúng | Nhân/chia tốc độ tùy callback | Giữ tốc độ cơ sở, tính lại từ tập nguồn hiện hành |
| Hiệu ứng sống thêm một tick | Dùng so sánh thời hạn không nhất quán | Ghi khoảng nửa mở và kiểm thử tick ngay trước/đúng/sau end |
| Bọt cũ xóa bọt mới | Callback timer cũ chỉ biết tên hiệu ứng | Dùng generation hoặc mốc hiện hành để xác minh; một chủ sở hữu thời hạn |
| Lượng nhỏ không giảm thanh | Phép lấy sàn cho kết quả 0 | Chọn đơn vị nhỏ hơn hoặc tích lũy có hợp đồng, không vá UI |
| Lệnh bị chặn lại chạy ở tick sau | Không tiêu thụ ID của lần thử | Ghi số thứ tự đã xử lý cho cả nhánh bị luật từ chối |
| Robot vừa hết pin lại hồi ngay | Hồi chạy sau giảm mà không xét khóa | Xét trạng thái sau toàn bộ lệnh trước khi hồi |
| Pause làm hiệu ứng hết còn pin chưa đổi | Trộn timer thực với tick game | Chọn đồng hồ có thẩm quyền; timer còn lại chỉ trình bày |
| Cùng dữ liệu nhưng kết quả khác | Thứ tự batch khác giữa các lần chạy | Ghi thứ tự và tái hiện đúng; không chỉ lưu tập sự kiện |
| Hiệu ứng yếu kéo dài hiệu ứng mạnh | Gộp min hệ số với max thời hạn | Chọn replace hoặc lưu từng lần có danh tính riêng |
| Nạp save làm lệnh cũ áp dụng lại | Save thiếu chống lặp/vòng đời | Thiết kế save đủ trạng thái, phân biệt UI snapshot |
| Pin thay đổi khi chỉnh UI | Trả map hoặc object sống | Trả dữ liệu chỉ đọc hoặc bản sao; kiểm thử sửa snapshot |
| Lỗi thứ hai nhưng lệnh thứ nhất đã chạy | Vừa kiểm tra vừa áp dụng | Kiểm tra cả batch trước hoặc cơ chế giao dịch tương đương |
| Nhiều FPS làm hồi nhanh hơn | Hồi trên mỗi lần vẽ | Chuyển nhịp hồi sang clock mô phỏng đã định nghĩa |

Đừng sửa tất cả bằng cách thêm điều kiện ngẫu nhiên. Hãy lấy một trace nhỏ, tính tay, so với lõi, rồi mới kiểm tra adapter. Nếu lõi đúng mà widget sai, không đổi công thức lõi để làm hình ảnh trông đúng.

## 13. Bài thực hành

Mỗi bài bắt đầu với một mô hình mới, không cộng dồn dữ liệu giữa các bài. Trừ khi ghi khác, dùng cấu hình mặc định. Đầu ra nên gồm bảng theo tick, mã sự kiện chính và ít nhất một assertion cho ranh giới được hỏi.

### Bài 1 — Lượng yêu cầu và lượng thực áp dụng

Khởi tạo điểm 47, `graceTicks=0`, `regenAmount=0`, giảm hao hụt mặc định 250.

- Tick 1: vũng A seq 1 giảm 13, sau đó pad seq 1 hồi 90.
- Tick 2: vũng A seq 2 giảm 1.

Tính lượng hiệu lực, lượng thực giảm, lượng thực hồi và điểm cuối mỗi tick. Lần giảm ở tick 2 có đặt lại `lastLossTick` không? Không đổi phép lấy sàn.

### Bài 2 — Bảo vệ và chống lặp không giống nhau

Khởi tạo điểm 100, hồi định kỳ bằng 0, bảo vệ 2 tick.

- Tick 1: A seq 1 giảm 20.
- Tick 2: A seq 2 giảm 20.
- Tick 3: gửi lại A seq 2 giảm 20.
- Tick 4: A seq 3 giảm 20.

Giao bảng điểm và lý do không giảm ở tick 2, 3. Bổ sung assertion chứng minh tick 3 đã ra khỏi bảo vệ nhưng lệnh vẫn không áp dụng.

### Bài 3 — Thay thế cùng nguồn

Khởi tạo điểm 100, hồi định kỳ bằng 0.

- Tick 1: foam-a seq 1 hệ số 600 thời lượng 4; foam-b seq 1 hệ số 500 thời lượng 2.
- Tick 2: foam-a seq 2 hệ số 800 thời lượng 1.
- Tick 3: batch trống.

Tính mốc hết hạn từng hiệu ứng, hệ số tốc độ và tốc độ cuối mỗi tick. Giải thích vì sao không giữ bọt A ban đầu đến tick 5. Không đổi sang chính sách mạnh nhất theo từng lần áp dụng.

### Bài 4 — Mất điểm đúng nhịp hồi cũ

Khởi tạo điểm 50, cấu hình hồi mặc định.

- Tick 1, 2 trống.
- Tick 3: vũng A seq 1 giảm 4.
- Tick 4 trống.
- Tick 5: pad seq 1 hồi 10.
- Tick 6, 7, 8 trống.

Tính điểm cả 8 tick. Chỉ rõ lần giảm mới thay mốc hồi như thế nào và vì sao hồi trực tiếp ở tick 5 không trì hoãn nhịp hồi tick 6.

### Bài 5 — Khóa tại 0 và thứ tự câu lệnh

Khởi tạo điểm 10, `reductionPermille=0`, `graceTicks=0`, `regenAmount=0`.

- Tick 1: A seq 1 giảm 100, rồi pad seq 1 hồi 20.
- Tick 2: pad seq 2 bật lại với 25, rồi foam-a seq 1 hệ số 400 thời lượng 2.
- Tick 3: pad seq 2 hồi 90, rồi wash seq 1 xóa bọt.
- Tick 4: pad seq 3 bật lại với 50.

Giao điểm, tốc độ, khóa sau từng tick. Đổi kind của cùng `pad:2` ở tick 3 có làm nó thành lệnh mới không? Bật lại ở tick 4 có hợp lệ không?

### Bài 6 — Batch lỗi không được thay đổi nửa trạng thái

Khởi tạo mặc định.

1. Gửi batch gồm A seq 1 giảm 20 và foam-a seq 1 hệ số 600, thời lượng **0**.
2. Bắt lỗi và so snapshot với trước gọi.
3. Sửa thời lượng thành 2, gửi lại cả batch.
4. Tick tiếp theo gửi lại A seq 1.
5. Tick tiếp nữa để trống.
6. Ngay sau bước 3 hoặc 4, khi bọt còn tồn tại, lấy một snapshot, sửa trường `meter` và `slows[0].factor` của bản sao rồi đọc snapshot mới từ lõi. Đối chiếu hai giá trị; không đợi bọt hết mới truy cập `slows[0]`.

Nêu tick và điểm sau từng lần gọi, giải thích số thứ tự A seq 1 có bị tiêu thụ ở bước lỗi hay không. Giao một đoạn kiểm thử ngắn hoặc bảng assertion, không chỉ câu “có validation”.

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài</summary>

### Bài 1

Giảm 13 cho lượng hiệu lực `floor(13*750/1000)=9`, thực giảm 9: 47 → 38. Đệm đề nghị 90 nhưng chỉ thực hồi `100-38=62`: điểm cuối tick 1 là 100.

Tick 2, yêu cầu 1 có hiệu lực 0, điểm vẫn 100. `lastLossTick` vẫn 1, không thành 2. Không phát `meter-lost` cho lượng 0.

Assertion chính: điểm `[100,100]`, lượng hồi sự kiện là 62, mốc mất cuối là 1.

### Bài 2

Điểm sau từng tick: `[85,85,85,70]`.

Tick 1 đặt bảo vệ đến 3. Tick 2 bị bảo vệ chặn, nhưng A seq 2 đã được tiêu thụ. Tick 3, `3<3` là sai nên bảo vệ đã hết; tuy vậy seq 2 vẫn cũ và bị `duplicate-or-old`. Tick 4 dùng seq 3 mới nên thực giảm 15.

Assertion phải phân biệt mã `loss-blocked` ở tick 2 với `duplicate-or-old` ở tick 3.

### Bài 3

Tick 1: A có end 5, B có end 3; hệ số 500, tốc độ 2.

Tick 2: A được thay thành hệ số 800, end 3; B vẫn hệ số 500, end 3. Hệ số cuối 500, tốc độ 2.

Tick 3: cả hai có `end<=3` nên bị dọn. Hệ số 1000, tốc độ 4.

Hiệu ứng A cũ không còn là một bản ghi độc lập; chính sách của cùng nguồn là thay toàn bộ. Muốn giữ nó đến 5 phải dùng mô hình khác và kiểm thử khác.

### Bài 4

Điểm: `[50,50,47,47,57,61,61,65]`.

Tick 3 thực giảm `floor(4*0.75)=3`, mốc mất cuối chuyển thành 3. Nhịp hồi cũ tại tick 3 không chạy; nhịp mới bắt đầu 6, sau đó 8. Hồi trực tiếp tick 5 tăng 10 nhưng không đặt lại mốc mất cuối, nên tick 6 vẫn hồi 4.

### Bài 5

| Tick | Điểm | Khóa | Tốc độ | Lý do chính |
|---:|---:|---|---:|---|
| 1 | 0 | Có | 0 | Thực giảm 10, hồi thường bị từ chối |
| 2 | 25 | Không | 1,6 | Bật lại thành công rồi áp dụng bọt 40% |
| 3 | 25 | Không | 4 | pad seq 2 cũ dù đổi kind; wash xóa bọt |
| 4 | 25 | Không | 4 | Đang hoạt động nên không cho bật lại |

Danh tính chống lặp là nguồn + số thứ tự, không phải nguồn + số thứ tự + kind. Cố đổi payload không tạo quyền thử lại. Đây cũng là lý do không tái sử dụng cùng seq cho hai ý định khác nhau.

### Bài 6

Lần gọi lỗi giữ tick 0, điểm 70, không có bọt. Không số thứ tự nào bị tiêu thụ vì kiểm tra toàn batch xảy ra trước tính toán.

Batch đã sửa chạy ở tick 1: điểm 55, hệ số 600, end bọt 3. Tick 2 gửi lại A seq 1 không giảm, điểm 55, hệ số 600. Tick 3 trống làm bọt hết, điểm vẫn 55 vì hồi đầu sau mất ở tick 1 là tick 4. Hệ số trở về 1000.

Sửa snapshot không thay lõi. Để chứng minh nhánh bọt, phải sửa bản sao khi bọt còn ở tick 1 hoặc 2 rồi đọc snapshot mới. Nếu đợi tick 3 mới truy cập `slows[0]` thì không còn phần tử; lỗi truy cập đó không phải bằng chứng về tính bất biến.

Các assertion nên có: snapshot trước/sau batch lỗi bằng nhau; batch sửa áp dụng được A seq 1; lệnh lặp bị bỏ; end loại trừ chính xác ở tick 3; chỉnh bản sao không làm đổi snapshot tiếp theo.

</details>

## 14. Câu hỏi tự kiểm tra

1. Bạn có thể nói rõ khác biệt giữa lượng yêu cầu, lượng hiệu lực và lượng thực áp dụng không?
2. Đúng tại tick hết hạn, hiệu ứng được dùng thêm một lần hay bị dọn trước?
3. Hai lệnh giảm và hồi cùng tick lấy thứ tự từ đâu?
4. Một lệnh bị bảo vệ chặn có thể phát lại sau đó bằng cùng seq không?
5. Điểm bằng 0 là một con số hay còn là một khóa chuyển trạng thái?
6. Cùng nguồn bọt được làm mới theo replace, mạnh nhất hay cộng dồn? Công thức nào trong mã thể hiện điều đó?
7. Snapshot trả ra có đủ để làm save không, và còn thiếu gì?
8. Điều gì trong hệ thống đã được kiểm thử bằng Node, điều gì cần xác minh trong engine?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Ba lượng có vai trò khác nhau.** Yêu cầu là con số nguồn đề nghị; lượng hiệu lực đã qua phép giảm và làm tròn; lượng thực áp dụng còn bị giới hạn bởi điểm hiện có hoặc chỗ trống của thanh. Vì thế yêu cầu mất 100 có thể chỉ thực mất 69; phản hồi và thống kê phải ghi đúng loại lượng mà chúng định thể hiện.

2. **Dọn trước ở đúng tick hết hạn.** Hiệu ứng áp dụng tại tick 2 với end 6 có hiệu lực ở tick 2–5, không ở tick 6. Điều kiện `end <= currentTick` chạy trước batch, nên nguồn mới tại tick 6 tạo bản ghi mới thay vì kéo dài bản cũ một cách vô tình.

3. **Thứ tự do bộ điều phối gameplay giao cho lõi.** Ví dụ pin 95, hồi 20 rồi giảm 20 kết thúc ở 80; đảo thứ tự kết thúc ở 95 do hồi tràn bị bỏ. Không thể thay batch bằng tổng số học hoặc dựa vào thứ tự callback chưa được quy định.

4. **Không được thử lại bằng cùng seq.** Một lệnh đúng cấu trúc nhưng bị bảo vệ chặn vẫn được ghi vào `lastSeq`. Khi bảo vệ hết, cùng nguồn và seq vẫn là lệnh cũ; một ý định mới phải dùng seq mới. Ngược lại, batch sai cấu trúc bị từ chối trước khi tiêu thụ bất kỳ seq nào.

5. **Số 0 còn chốt khóa chuyển trạng thái.** Lõi đặt `disabled`, dọn bọt, trả tốc độ 0 và từ chối hồi thường; hoạt ảnh hoặc thanh hiển thị không có quyền mở khóa. Chỉ lệnh `reboot` hợp lệ mới bỏ khóa, nên nhịp hồi không vô tình bật robot cùng tick.

6. **Cùng nguồn thay toàn bộ, khác nguồn lấy mức chậm mạnh nhất.** Phép gán `s.slows[source] = { factor, end }` thay cả cường độ lẫn thời hạn; `Math.min(1000, ...slows.map(v => v.factor))` tổng hợp các nguồn còn hạn. Không ghép hệ số mạnh cũ với end mới, vì đó sẽ là một chính sách khác.

7. **Chưa đủ để lưu và khôi phục lõi.** Snapshot dùng cho hiển thị không chứa `lastSeq`; nạp nó làm save có thể khiến lệnh cũ được áp dụng lại. Save còn cần phiên bản/cấu hình, trạng thái chống lặp, vòng đời và chính sách đổi mốc thời gian; không tuần tự hóa timer hoặc tham chiếu scene như dữ liệu bền vững.

8. **Node mới kiểm chứng lõi mô hình.** Các assertion kiểm tra công thức, thời gian tick, thứ tự, giới hạn, sao chép snapshot và cùng đầu vào cho cùng kết quả trong chương trình. Collider, adapter vòng đời, widget, âm thanh, hiệu năng và cảm nhận người chơi vẫn phải xác minh riêng; số assertion không phải số ca thử engine hay chứng nhận tiếp cận.

</details>

## 15. Mẫu nghiệm thu trong engine và giới hạn mở rộng

Trước khi dùng nguyên mẫu, hãy tạo một scene thử nhỏ có thể đặt robot ở ba vị trí: vùng trống, bọt và đệm sạc. Cho phép xem tick hiện tại và snapshot, không chỉnh trực tiếp snapshot để “sửa” trạng thái.

Một vòng thử có ích:

1. Dùng một nguồn tiếp xúc thật, xác nhận nó chỉ tạo số lệnh như hợp đồng.
2. Tạm dừng ở giữa bọt, quan sát thời hạn không tự trôi nếu thiết kế dùng game time.
3. Đổi tốc độ dựng hình trong môi trường thử, giữ cùng tick/input và so kết quả lõi.
4. Đưa thanh về 0, xác nhận di chuyển và hành động bị khóa theo cùng snapshot.
5. Gửi hồi thường, rồi bật lại, kiểm tra phản hồi khác nhau.
6. Tắt/bật widget, xác nhận điểm không thay đổi và widget đọc lại đúng trạng thái.
7. Chuyển scene hoặc tái sử dụng robot, kiểm tra tín hiệu cũ không chạm vòng đời mới.
8. Giảm hoặc tắt phản hồi chuyển động, vẫn đọc được pin thấp và trạng thái bọt.
9. Ghi trace ngắn khi có lỗi, so với ca số học thay vì đoán từ hình ảnh.

Các bước trên là quy trình đề xuất, chưa được thực hiện bởi chương trình console. Không coi bài kiểm tra số học là chứng nhận tích hợp, hiệu năng hoặc khả năng tiếp cận.

Khi mở rộng, nên thêm từng chính sách với một ca số độc lập: nguồn hao định kỳ, nhiều loại bọt, thay đổi tối đa, miễn trạng thái, tầng đệm, save/load hoặc máy chủ có thẩm quyền. Đừng xây một “hàm mọi thứ” nhận hàng chục cờ không có nghĩa rõ ràng. Một lõi nhỏ có bất biến, thời gian và quyền sở hữu rõ thường dễ mở rộng hơn một lớp lớn chỉ hoạt động nhờ thứ tự callback hiện tại.

## 16. Checklist nghiệm thu

- [ ] Chỉ lõi luật được sửa điểm, khóa hoạt động và tập hiệu ứng; chỉnh widget hoặc snapshot không đổi kết quả đọc lại.
- [ ] Cấu hình, nguồn, kind và miền số được kiểm tra; batch có lệnh thứ hai sai giữ nguyên cả tick, điểm và seq của lệnh đầu.
- [ ] Bảng ca mẫu 11 tick khớp dãy điểm `[55,55,65,69,69,0,0,30,30,30,34]` và đúng nhánh chặn/khóa/bật lại.
- [ ] Phân biệt lượng yêu cầu, hiệu lực và thực áp dụng; kiểm tra lấy sàn thành 0, hồi tràn và giảm vượt số điểm còn lại.
- [ ] Kiểm thử tick ngay trước, đúng và sau mốc hết bảo vệ; cùng seq từng bị chặn không được áp dụng lại sau mốc đó.
- [ ] Cùng nguồn bọt thay cả factor và end; khác nguồn lấy hệ số nhỏ nhất còn hạn; hết nguồn mạnh trả về đúng nguồn yếu.
- [ ] Nhịp hồi bắt đầu từ lần thực giảm cuối; hồi trực tiếp không đổi pha, còn bật lại đặt mốc chờ mới.
- [ ] Pin về 0 khóa chuyển động và dọn bọt; hồi thường không bật lại, reboot khi đang hoạt động bị từ chối.
- [ ] Bộ điều phối giữ thứ tự lệnh có thẩm quyền, tiến đúng số tick; pause và catch-up không dùng clock trình bày để sửa thời hạn.
- [ ] Adapter xác minh scene/thế hệ và đợt tiếp xúc trước khi gửi lệnh; callback cũ không chạm robot tái sử dụng.
- [ ] Pin thấp, bọt và trạng thái ngừng hoạt động đọc được bằng nhãn/hình dạng ngoài màu; giảm chuyển động không làm mất thông tin cốt lõi.
- [ ] Báo cáo phân biệt kết quả Node với phần chưa thử trong engine; UI snapshot không được dùng làm save đầy đủ nếu thiếu chống lặp/cấu hình.

## 17. Tài liệu tham khảo

Những nguồn dưới đây hỗ trợ API hoặc nguyên tắc được nhắc trong bài. Chúng không xác nhận các con số, công thức cân bằng, khu vườn hay chương trình mô hình tự xây dựng ở đây. Khóa phiên bản engine trong dự án trước khi sao chép cấu hình; đường tài liệu trực tuyến có thể đổi theo thời gian.

1. [Godot — Signal](https://docs.godotengine.org/en/stable/classes/class_signal.html): kết nối, phát và quản lý người nghe tín hiệu; dùng để tách sự kiện kết quả khỏi người tiêu thụ.
2. [Godot — Timer](https://docs.godotengine.org/en/stable/classes/class_timer.html): thời gian chờ, pause, time scale và lựa chọn callback; không thay hợp đồng tick của lõi.
3. [Godot — Engine](https://docs.godotengine.org/en/stable/classes/class_engine.html): tick vật lý và giới hạn số bước theo frame, hữu ích khi thiết kế bộ điều phối.
4. [Unity — Handling variation in time](https://docs.unity3d.com/6000.0/Documentation/Manual/time-handling-variations.html): sự khác nhau giữa thời gian, khung hình và cập nhật cố định.
5. [Unity — Script serialization](https://docs.unity3d.com/6000.0/Documentation/Manual/script-serialization.html): ranh giới dữ liệu lưu/khôi phục; UI snapshot không mặc nhiên là save đủ.
6. [MDN — Number.isSafeInteger](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger): miền số nguyên an toàn mà kiểm tra đầu vào của ví dụ sử dụng.
7. [W3C — Understanding Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): dùng dấu hiệu bổ sung ngoài màu; cần đánh giá đầy đủ hơn nếu tuyên bố tuân thủ một tiêu chuẩn.
