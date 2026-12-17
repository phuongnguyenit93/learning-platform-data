# Đặt chìa khóa ở vùng có thể tới trước khi mở cửa tương ứng

> **Trọng tâm bài học:** Đặt chìa trong vùng thật sự tới được khi cổng tương ứng còn đóng, rồi kiểm toàn màn theo trạng thái vị trí và inventory. **Nguyên tắc cốt lõi:** Một đường thắng hoặc một kiểm tra chìa-trước-cổng đạt chưa loại được softlock; chỉ chấp nhận kết quả đã kiểm đủ chính sách nhiệm vụ, khả năng phục hồi và đúng snapshot luật chơi.

## Mục tiêu học tập

1. Phân biệt phòng gần cửa trên hình với phòng tới được trong trạng thái hiện tại.
2. Tìm vùng đặt chìa mà không giả định cổng phụ thuộc đã mở.
3. Đặt hai chìa theo chuỗi nhiệm vụ, không dựa vào thứ tự tên phòng.
4. Giải thích vì sao có một đường thắng chưa đủ để loại tình huống mắc kẹt.
5. Phân biệt `PASS`, `FAIL` và `UNKNOWN` khi kiểm tra hữu hạn.
6. Gắn kết quả với phiên bản dữ liệu, luật nhặt chìa và checkpoint mà engine thực sự thực hiện.

Một tấm thẻ mặt trời nằm sau cánh cổng chỉ nhận chính tấm thẻ ấy. Khi cho mọi cửa mở sẵn, bản đồ có đường nối các phòng; nhưng người chơi mới vào màn không thể bắt đầu câu đố. Đây là lỗi phụ thuộc nhiệm vụ, không phải lỗi trang trí.

Lỗi tinh vi hơn vẫn có đường thắng: lấy thẻ, trở về ngã rẽ rồi qua cổng. Tuy nhiên, nếu chọn lối xuống một chiều trước khi lấy thẻ, người chơi tới checkpoint mà không còn đường trở lại. Câu “màn có thể hoàn thành” đúng với một cách chơi, nhưng không bảo vệ những lựa chọn khác.

Bài này xây dựng bộ đặt chìa cho **trò chơi giải đố nhà kính hoàn toàn ảo**. Chìa là vật phẩm nhiệm vụ không tiêu hao; cửa là cạnh có điều kiện trong đồ thị màn chơi. Ví dụ không mô tả khóa, hệ thống truy cập hay đường đi ngoài đời. Ta đi từ vùng ứng viên lúc cổng còn đóng, tới chuỗi nhiều chìa, rồi kiểm tra trạng thái “đang ở đâu, đang sở hữu gì”.

## 1. Bối cảnh và kiến thức cần có

Cần biết mảng, tập hợp, ánh xạ, hàng đợi, cạnh có hướng và AND/OR trên bit. Không cần engine để chạy mã JavaScript; chương trình dùng Node.js, không dùng thư viện ngoài và không truy cập mạng.

Ba câu hỏi cần giữ suốt bài: **chìa được nhận lúc nào, cửa xét điều kiện lúc nào, và người chưa nhặt chìa có thể phục hồi sau một lựa chọn không đảo ngược hay không?**

## 2. Chốt luật trước khi chọn vị trí

### 2.1. Hợp đồng cố định của ví dụ

| Thành phần | Luật trong bài | Khi dự án khác luật |
|---|---|---|
| Phòng | ID ổn định, ví dụ `F` | Phòng lớn có thể phải chia thành nhiều vùng |
| Liên kết | Có hướng; hai chiều cần hai cạnh | Không tự suy đường quay về |
| Bước di chuyển | Đi qua một cạnh hợp lệ | Một bước không tự tương đương giây hay mét |
| Nhặt chìa | Tự động, ngay khi vào phòng | Nhặt bằng nút bấm cần hành động riêng |
| Sở hữu chìa | Giữ vĩnh viễn trong lượt chơi | Chìa dùng một lần cần bộ đếm và trạng thái cửa |
| Qua cửa | Xét điều kiện ở trạng thái nguồn | Animation không được âm thầm thay luật |
| Lối ra | Kết thúc màn, không đi tiếp sau đó | Màn cho quay lại cần luật terminal khác |
| Reset | Không có trong chương trình | Có reset phải mô tả cạnh và thứ được giữ |
| Checkpoint | Chỉ là một phòng trong đồ thị | Tên checkpoint không tự cho quyền quay lại |
| Start | Ở `start`, nhận chìa tại đó nếu dữ liệu có | Bộ đặt bên dưới cố ý cấm đặt ở start/exit |
| Hình học | Cạnh khai báo được coi là đi qua được | Engine còn phải kiểm tra khoảng hở và va chạm |

“Mang chìa” có thể là biến boolean. Mặt nạ bit chỉ nén nhiều boolean thành một số; nó không thay đổi cơ chế trò chơi.

Nếu chìa giữ vĩnh viễn và qua cửa không tiêu hao gì, cạnh có thể kiểm tra trực tiếp tập chìa mà không lưu `doorOpened`. Nhưng nếu cửa có thể đóng lại, chỉ mở từ một phía, hoặc cần tương tác riêng, trạng thái cửa ảnh hưởng lựa chọn tương lai và phải được bổ sung.

**Quy tắc chọn trạng thái:** chỉ gộp hai lịch sử khi chúng có cùng các bước hợp lệ và cùng điều kiện thắng về sau. Nếu không, phép gộp bỏ mất thông tin cần thiết.

### 2.2. ID nội bộ không thay tín hiệu người chơi

`sun` là ID. Người chơi có thể thấy “Thẻ mặt trời”, biểu tượng và hoa văn tương ứng trên cổng. Không dùng riêng màu vàng cho thông tin bắt buộc. ID phòng `K` cũng không tự làm vật phẩm dễ tìm.

Bộ sinh chịu trách nhiệm quan hệ dữ liệu. Engine và giao diện chịu trách nhiệm vật phẩm xuất hiện, nhận được và có phản hồi nhất quán. Đồ thị hợp lệ không chứng nhận rằng người chơi đã nhìn thấy chìa.

## 3. Ba cấu trúc cần phân biệt

“Nhận thẻ mặt trời rồi dùng nó để tới thẻ mưa” là quan hệ nhiệm vụ. “Phòng A nối phòng B” là quan hệ không gian. Sự phân biệt mission và space được trình bày trong [nghiên cứu của Dormans và Bakkes](https://pure.hva.nl/ws/files/149264/453867_Dormans_Bakkes_-_Generating_Missions_and_Spaces_for_Adaptable_Play_Experiences.pdf). Bài này dùng phân biệt đó để tự xây ví dụ nhỏ, không sao chép hệ thống sinh của nghiên cứu.

### 3.1. Đồ thị không gian

Ký hiệu:

- \(V\): tập phòng; \(E\): tập cạnh có hướng.
- \(s\): start; \(e\): exit.
- \(R(a)\): tập chìa cần để dùng cạnh \(a\).
- \(P(v)\): tập chìa tự nhận khi vào phòng \(v\).

Nếu bỏ qua điều kiện cửa, đường tìm được có thể đi xuyên cổng đóng. Kết nối hình học đơn thuần không chứng minh nhiệm vụ khả thi.

### 3.2. Đồ thị phụ thuộc

Một chuỗi có thể là:

`nhận sun → vượt gateSun → nhận rain → vượt gateRain → exit`.

Muốn giữ chuỗi này, phải đặt `rain` ở vùng không tới được khi thiếu `sun`, không chỉ đặt `sun` trước trong mảng JSON.

Nếu `sun` chỉ lấy được sau cửa cần `rain`, còn `rain` chỉ lấy được sau cửa cần `sun`, chuỗi không khởi động được trong mô hình không có chìa hay đường thay thế. Tuy nhiên, đừng tuyên bố mọi đồ thị nhiệm vụ có chu trình đều vô nghiệm: trò chơi có thể cho nhiều cách mở cửa. Hãy xét luật cụ thể.

### 3.3. Đồ thị trạng thái

Trạng thái chuẩn hóa là \(q=(v,I)\), với \(I\) là tập chìa. Dùng cạnh \(a:v\to u\):

1. Chỉ cho đi nếu \(R(a)\subseteq I\).
2. Chuyển sang \(u\).
3. Nhận chìa ở \(u\): \(I'=I\cup P(u)\).
4. Tạo trạng thái \(q'=(u,I')\).

`F chưa có thẻ` và `F có thẻ` không được gộp. Nếu chỉ lưu `visited[F]`, lượt duyệt có thể bỏ qua lần quay lại sau khi lấy thẻ, chính là lần mở được đường mới.

Với \(n\) phòng và \(k\) chìa vĩnh viễn, giới hạn trên đơn giản là \(n2^k\) trạng thái. Không phải mọi tổ hợp đều tới được. Mã giới hạn 64 phòng và 8 chìa, tức tối đa 16.384 trạng thái; đây là miền giảng dạy, không phải cấu hình hiệu năng cho mọi game.

## 4. Tìm vùng ứng viên khi cửa còn đóng

### 4.1. Một chìa

Khi `sun` chưa được đặt, tìm từ start theo luật hiện có. Các cạnh cần `sun` đóng. Phòng tới được là ứng viên ban đầu, sau đó lọc theo thiết kế:

- Không đặt ở start hoặc exit nếu không muốn nhận miễn phí.
- Không trùng vị trí vật phẩm bắt buộc khác.
- Có điểm spawn thực sự hợp lệ trong engine.
- Không cần cơ chế chưa được dạy.
- Có tín hiệu vật phẩm đọc được.
- Không thuộc danh sách cấm do người thiết kế đặt.

Ứng viên không đồng nghĩa kết quả cuối đạt. Phòng có thể vào được nhưng không có đường rời đi hữu ích; người bỏ qua nhánh chìa có thể kẹt ở nhánh khác. Vẫn phải kiểm tra toàn màn sau khi đặt.

### 4.2. Không thay reachability bằng khoảng cách

Chìa cách cửa hai ô có thể ở bên kia vách. ID phòng nhỏ hơn cửa không chứng minh thứ tự gameplay. Khoảng cách Euclid, chỉ số spawn và thứ tự render đều không đủ.

Khoảng cách chỉ nên xếp hạng những vị trí đã hợp lệ về luật. BFS trong bài đếm cạnh vì mọi bước bằng chi phí; nó không đo thời gian chạy thật. Nếu cạnh có thời lượng, nguy cơ hoặc phí tài nguyên khác nhau, chọn thước đo phù hợp và nói rõ.

### 4.3. Nhiều chìa: không cấp sẵn một inventory giả

Một cách sai là “đã đặt `sun`, vậy từ nay giả sử người chơi mang nó ở start”. Người chơi có thể lấy nó sau lối một chiều và không thể quay lại start; phép giả định đã tạo đường không tồn tại.

Bộ đặt bên dưới làm khác:

1. Giữ vị trí các chìa trước đã đặt.
2. Duyệt trạng thái thật từ start.
3. Chỉ xét phòng có trạng thái tới được với đủ mọi chìa trước.
4. Yêu cầu phòng đó không có trạng thái tới được khi thiếu một chìa trước.
5. Giao tập ứng viên với danh sách `allowed` của thiết kế.
6. Chọn một nơi chưa bị dùng, thêm chìa và tiếp tục.
7. Kiểm tra toàn màn, không kẹt và vai trò cổng sau khi đặt đủ.

Điều 4 là chính sách **chuỗi chặt**. Hai chìa cho phép thu tùy thứ tự không phù hợp với chính sách đó. Khi nhiệm vụ là đồ thị nhánh, hãy thay bộ lập kế hoạch, đừng đổi nghĩa hàm `placeChain` một cách ngầm định.

### 4.4. Khả thi trước, biến thiên sau

Sau khi có ứng viên khả thi, mới dùng RNG để chọn. Tách luồng lựa chọn vật phẩm khỏi trang trí để thêm cây cỏ không đổi nhiệm vụ. Lưu phiên bản thuật toán, seed, đầu vào và chính sách ứng viên.

PRNG nhỏ trong bài phục vụ tái hiện, không dùng bảo mật và không cam kết phân bố hoàn hảo. Phép lấy dư để chọn chỉ số có thể có sai lệch phân bố; điều đó không thay thế kiểm tra hợp lệ. Tài liệu [Godot RandomNumberGenerator 4.5](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html) cũng nói thuật toán nền là chi tiết triển khai. Seed đơn lẻ không cam kết replay qua mọi bản cập nhật.

## 5. Bốn câu hỏi kiểm tra kết quả

### 5.1. Chìa có thể nhận trước chính cổng đó không?

Tạm bỏ toàn bộ cạnh mang ID cổng cần kiểm tra. Giữ luật cổng khác và vị trí chìa. Nếu lượt duyệt có trạng thái mang chìa tương ứng, tồn tại cách nhận chìa mà không đi qua chính cổng ấy.

Đây là chứng cứ tồn tại, không khẳng định mọi người chơi đều lấy chìa trước khi tới cửa. Nếu cổng hai chiều, phải gắn chung ID cho cả hai cạnh; chỉ bỏ một chiều là sai bài toán. Compiler yêu cầu mọi cạnh cùng cổng dùng cùng một chìa.

### 5.2. Cổng có bắt buộc với mục tiêu không?

Trong bản bỏ cổng, nếu vẫn thắng thì có đường vòng; báo `bypass: true` theo chính sách cổng bắt buộc.

Cổng thưởng có thể được phép bỏ qua. Vì vậy `requiredGates` là chính sách tường minh, không tự xem mọi cổng đều chặn đường ra. “Lấy được chìa trước cổng” và “không thể thắng mà bỏ qua cổng” là hai mệnh đề độc lập.

### 5.3. Có ít nhất một đường thắng không?

Duyệt từ trạng thái đầu, giữ `parent` để xuất đường chứng minh tới exit. Đường đó cho người thiết kế biết checker thật sự dùng cạnh và inventory nào.

Nếu chỉ muốn chứng minh tồn tại, có thể dừng khi gặp exit. Nhưng muốn kiểm tra mắc kẹt phải duyệt cả các lựa chọn khác. Dừng sớm ở đường đẹp nhất sẽ bỏ qua nhánh xấu.

### 5.4. Mọi trạng thái tới được còn có đường thắng không?

Duyệt xuôi đầy đủ để có đồ thị trạng thái đạt được. Từ mọi trạng thái thắng, duyệt ngược trên các cạnh đảo chiều. Trạng thái không nằm trong tập ngược không còn đường thắng theo luật đã khai báo.

Đảo cạnh là kỹ thuật phân tích, **không thêm đường quay về cho người chơi**.

Đặt \(Q\) là tập trạng thái tới được và \(W\) là tập thắng:

\[
C=\{q\in Q\mid q\text{ có đường tới ít nhất một trạng thái trong }W\}.
\]

Chính sách không kẹt là \(Q=C\). Nó có nghĩa mỗi trạng thái còn một cách thắng, không có nghĩa mọi lựa chọn tương lai đều tự dẫn tới thắng. Người chơi vẫn có thể đi vòng mãi trong chu trình có lối ra.

Nền tảng duyệt hàng đợi có thể xem ở [MIT 6.006, bài BFS](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/resources/mit6_006f11_lec13/). Phần inventory, cổng và fixture trong bài là mô hình tự xây dựng.

## 6. Ví dụ hoàn chỉnh: đặt thẻ nhà kính và phát hiện checkpoint kẹt

### 6.1. Dữ kiện đầy đủ

**Hợp đồng sản phẩm mẫu.** Đầu vào là sáu nơi, bảy cạnh có hướng và một placement `sun@K` dưới đây; bản sửa chỉ thêm cạnh `C→F`, không tự tặng chìa hay thêm reset. Đầu ra cần bàn giao gồm dữ liệu hai phiên bản và báo cáo kiểm tra: bản lỗi có witness thắng nhưng `status=FAIL`, `reached=9`, `stranded=["C:0"]`; bản sửa có `status=PASS`, `reached=9`, `stranded=[]`. Chương trình tự chứa ở mục 8 tạo và kiểm hai bản này; mục 9 công bố toàn bộ JSON cùng ca hai chìa độc lập, không cộng dữ kiện hai kịch bản.

| Nơi | Vai trò |
|---|---|
| S | Start |
| F | Ngã rẽ |
| K | Có thẻ `sun` |
| C | Checkpoint sau lối xuống một chiều |
| G | Sau cổng `gateSun` |
| E | Exit terminal |

Cạnh: `S↔F`, `F↔K`, `F→C`, `C→G` cần `sun`, `G→E`. Vào K tự nhận thẻ, giữ vĩnh viễn. Không có reset, teleport hay lối quay lên từ C.

Đường thắng:

`S0 → F0 → K1 → F1 → C1 → G1 → E1`.

Nhưng `S0 → F0 → C0` kẹt. Chữ số là chưa có/có thẻ.

```mermaid
flowchart LR
  S["S: bắt đầu"] <--> F["F: ngã rẽ"]
  F <--> K["K: tự nhận thẻ sun"]
  F --> C["C: checkpoint sau lối một chiều"]
  C -->|"Cần sun"| G["G: sau cổng"]
  G --> E["E: kết thúc"]
  C -.->|"Chỉ bản sửa mới có cạnh này"| F
```

Nét đứt minh họa bản sửa, không thuộc bản lỗi. Đây là sơ đồ topology, không phải hình học.

### 6.2. Kết quả phải thu được

Các trạng thái tới được:

`S0, F0, K1, C0, F1, S1, C1, G1, E1`.

Có **9 trạng thái**, chỉ `C0` không thể thắng. Không có K0 vì vào K đã nhặt thẻ; không có G0 vì cổng không cho qua.

Bỏ cổng để kiểm tra chìa-trước-cửa vẫn tìm được K1. Không có đường thắng đi vòng cổng. Hai kiểm tra cục bộ đạt nhưng toàn màn thất bại.

Thêm `C→F`: từ C0 trở về F0, lấy thẻ rồi quay lại C1. Vẫn **9 trạng thái tới được**, không còn trạng thái kẹt. Số phòng hay số trạng thái không đo được điều này; chuyển tiếp mới quyết định khả năng phục hồi.

### 6.3. Lý do thiết kế

- Giữ chìa ở nhánh K để còn lựa chọn khám phá.
- Thêm phục hồi thật, không chỉ viết “người chơi có thể quay lại”.
- Không tự tặng chìa khi vào C; giữ luật nhặt đã công bố.
- Không gán năng lực cứu vãn cho tên checkpoint.
- Nếu không muốn lối quay về, chủ động đổi điều kiện lối xuống hoặc vị trí chìa rồi kiểm lại.
- Tách tính đúng khỏi độ dễ đọc: đường quay lại hợp lệ còn phải được thể hiện rõ trong build.

Có thể chuyển chìa sang C. Người chơi vẫn có chìa trước cạnh `C→G`, nhưng K không còn nhánh bắt buộc. Đây là thay đổi nhịp nhiệm vụ, không phải bản sửa tương đương mà bộ sinh được tự ý áp dụng.

## 7. Chuỗi hai chìa độc lập

Ví dụ này khác ca sáu nơi ở trên:

- `S↔A`.
- `A↔B` qua `gateSun`, cần `sun`.
- `B↔C`.
- `C↔D` qua `gateRain`, cần `rain`.
- `D→E`, E terminal.
- `sun` chỉ được đặt ở A; `rain` chỉ ở C.
- Cả hai cổng bắt buộc.

Khi chưa đặt chìa, A tới được. Đặt `sun` ở A mở B và C trong tập trạng thái. C chỉ tới được khi đã mang `sun`, nên đạt điều kiện đặt `rain` sau `sun`.

Đảo thứ tự đặt sẽ không tới C để đặt `rain`. Đặt `sun` ở B khiến nó ở sau cửa cần chính nó. Hai trường hợp đều phải từ chối sau ngân sách đã cho, không thử vô hạn.

Thứ tự bit lấy theo ID chìa đã sắp xếp, thứ tự nhiệm vụ lấy theo `plan`. Vì vậy `rain` là bit 1, `sun` là bit 2, cả hai là mask 3. Kết quả có `A:2`, không phải `A:1`. Bit không phải số giai đoạn.

Bản thử biến thiên còn thêm A2 nối hai chiều với A và C2 nối hai chiều với C. Cho phép `sun` ở A/A2, `rain` ở C/C2. Các seed thử nghiệm tạo hơn một cách đặt; mọi kết quả được chấp nhận vẫn phải qua cùng checker.

## 8. Chương trình tự chứa: đặt, duyệt, kiểm tra

Sao chép toàn bộ khối vào tệp thực hành, chẳng hạn `key-before-gate.js`, chạy `node key-before-gate.js`. Chương trình chỉ dùng bộ nhớ và in JSON, không nạp game, không ghi save hay scene.

Các phần chính:

- `compile`: kiểm schema, chuẩn hóa thứ tự. Cho phép vị trí chìa còn thiếu ở bản nháp, nhưng từ chối ID lạ.
- `explore`: duyệt trạng thái chuẩn hóa, giữ cạnh xuôi/ngược và witness.
- `inspect`: yêu cầu đủ vị trí chìa, có đường thắng, không kẹt và chính sách cổng đạt.
- `placeChain`: chuỗi phụ thuộc chặt, lượt thử hữu hạn, không sửa template.
- `oracle`: đối chiếu chậm hơn trên đồ thị nhỏ, không dùng bảng reverse/parent của `explore`.

Cổng có ID chung bị bỏ cùng nhau khi phân tích. Cạnh không có ID cổng có thể cần nhiều chìa; riêng cổng có nhãn trong schema giảng dạy chỉ nhận một loại chìa. Không có chìa tiêu hao hay thao tác mở riêng.

```javascript
"use strict";
let checks = 0;
function check(ok, message) {
  checks++;
  if (!ok) throw new Error(message);
}
function same(a, b, message) {
  check(JSON.stringify(a) === JSON.stringify(b), message);
}
function expectThrow(fn, text) {
  let error = null;
  try { fn(); } catch (e) { error = e; }
  check(error instanceof Error && error.message.includes(text), text);
}
function need(ok, message) {
  if (!ok) throw new Error(message);
}
function plain(x) {
  return x !== null && typeof x === "object" &&
    Object.getPrototypeOf(x) === Object.prototype;
}
function fields(x, allowed, message) {
  need(plain(x) && Object.keys(x).every(k => allowed.includes(k)), message);
}
const idOK = x => typeof x === "string" && /^[A-Za-z][A-Za-z0-9_-]{0,31}$/.test(x);
const copy = x => JSON.parse(JSON.stringify(x));

function compile(raw) {
  fields(raw, ["schema", "nodes", "keys", "start", "exit", "links", "placements"],
    "bad model");
  need(raw.schema === 1, "bad schema");
  need(Array.isArray(raw.nodes) && raw.nodes.length >= 2 &&
    raw.nodes.length <= 64 && raw.nodes.every(idOK), "bad nodes");
  need(new Set(raw.nodes).size === raw.nodes.length, "duplicate node");
  need(Array.isArray(raw.keys) && raw.keys.length <= 8 &&
    raw.keys.every(idOK) && new Set(raw.keys).size === raw.keys.length, "bad keys");
  const nodes = [...raw.nodes].sort();
  const keys = [...raw.keys].sort();
  const has = new Set(nodes);
  need(has.has(raw.start) && has.has(raw.exit) && raw.start !== raw.exit, "bad endpoints");
  const bit = new Map(keys.map((key, i) => [key, 1 << i]));
  const pickup = new Map(nodes.map(n => [n, 0]));
  const placed = new Set();
  need(Array.isArray(raw.placements) && raw.placements.length <= keys.length,
    "bad placements");
  for (const p of raw.placements) {
    fields(p, ["key", "node"], "bad placement");
    need(bit.has(p.key) && has.has(p.node), "unknown placement");
    need(!placed.has(p.key), "duplicate key placement");
    placed.add(p.key);
    pickup.set(p.node, pickup.get(p.node) | bit.get(p.key));
  }
  need(Array.isArray(raw.links) && raw.links.length <= 512, "bad links");
  const adjacency = new Map(nodes.map(n => [n, []]));
  const gates = new Map();
  const seenArc = new Set();
  for (const e of raw.links) {
    fields(e, ["from", "to", "needs", "gate"], "bad link");
    need(has.has(e.from) && has.has(e.to) && e.from !== e.to, "bad link nodes");
    need(Array.isArray(e.needs) && e.needs.every(k => bit.has(k)) &&
      new Set(e.needs).size === e.needs.length, "bad link needs");
    const gate = e.gate === undefined ? null : e.gate;
    need(gate === null || idOK(gate), "bad gate id");
    need(gate === null || e.needs.length === 1, "gate needs one key");
    const mask = e.needs.reduce((m, k) => m | bit.get(k), 0);
    const tag = JSON.stringify([e.from, e.to]);
    need(!seenArc.has(tag), "duplicate directed arc");
    seenArc.add(tag);
    if (gate !== null) {
      const key = e.needs[0];
      need(!gates.has(gate) || gates.get(gate) === key, "inconsistent gate key");
      gates.set(gate, key);
    }
    adjacency.get(e.from).push({ to: e.to, mask, gate });
  }
  for (const arcs of adjacency.values()) {
    arcs.sort((a, b) => a.to < b.to ? -1 : a.to > b.to ? 1 : 0);
  }
  return { raw, nodes, keys, bit, pickup, placed, adjacency, gates };
}

function stateID(node, mask) { return node + ":" + mask; }
function decode(id) {
  const p = id.lastIndexOf(":");
  return { node: id.slice(0, p), mask: Number(id.slice(p + 1)) };
}

/* Mỗi trạng thái được chuẩn hóa: nhặt ngay các chìa tại nơi vừa tới.
   Đích là terminal. Không có hành động reset/teleport ngầm. */
function explore(c, options = {}) {
  fields(options, ["maxStates", "skipGate"], "bad search options");
  const maxStates = options.maxStates === undefined ? 20000 : options.maxStates;
  const skipGate = options.skipGate === undefined ? null : options.skipGate;
  need(Number.isSafeInteger(maxStates) && maxStates >= 1 && maxStates <= 20000,
    "bad maxStates");
  need(skipGate === null || c.gates.has(skipGate), "unknown skipped gate");
  const first = stateID(c.raw.start, c.pickup.get(c.raw.start));
  const queue = [first], parent = new Map([[first, null]]);
  const outgoing = new Map(), reverse = new Map([[first, []]]);
  const distance = new Map([[first, 0]]);
  let head = 0;
  while (head < queue.length) {
    const current = queue[head++];
    const { node, mask } = decode(current);
    outgoing.set(current, []);
    if (node === c.raw.exit) continue;
    for (const e of c.adjacency.get(node)) {
      if (e.gate === skipGate && skipGate !== null) continue;
      if ((mask & e.mask) !== e.mask) continue;
      const next = stateID(e.to, mask | c.pickup.get(e.to));
      if (!parent.has(next)) {
        if (parent.size === maxStates) {
          return { status: "UNKNOWN", reason: "STATE_BUDGET", discovered: parent.size };
        }
        parent.set(next, current);
        distance.set(next, distance.get(current) + 1);
        reverse.set(next, []);
        queue.push(next);
      }
      outgoing.get(current).push(next);
      reverse.get(next).push(current);
    }
  }
  const winners = queue.filter(id => decode(id).node === c.raw.exit);
  const canWin = new Set(winners), back = [...winners];
  for (let h = 0; h < back.length; h++) {
    for (const previous of reverse.get(back[h])) {
      if (!canWin.has(previous)) {
        canWin.add(previous);
        back.push(previous);
      }
    }
  }
  const stranded = queue.filter(id => !canWin.has(id));
  let witness = [];
  if (winners.length > 0) {
    for (let id = winners[0]; id !== null; id = parent.get(id)) witness.push(id);
    witness.reverse();
  }
  return { status: "COMPLETE", queue, parent, outgoing, reverse,
    distance, winners, stranded, witness };
}

/* requiredGates là chính sách thiết kế, không tự suy từ mọi cửa trên bản đồ. */
function inspect(raw, requiredGates = [], maxStates = 20000) {
  const c = compile(raw);
  need(Array.isArray(requiredGates) &&
    new Set(requiredGates).size === requiredGates.length &&
    requiredGates.every(g => c.gates.has(g)), "bad requiredGates");
  const result = explore(c, { maxStates });
  if (result.status === "UNKNOWN") return result;
  const missingKeys = c.keys.filter(k => !c.placed.has(k));
  const gateChecks = [];
  for (const gate of [...requiredGates].sort()) {
    const r = explore(c, { maxStates, skipGate: gate });
    if (r.status === "UNKNOWN") return r;
    const key = c.gates.get(gate);
    const keyBeforeGate = r.queue.some(id => (decode(id).mask & c.bit.get(key)) !== 0);
    gateChecks.push({ gate, key, keyBeforeGate, bypass: r.winners.length > 0 });
  }
  const pass = missingKeys.length === 0 && result.winners.length > 0 &&
    result.stranded.length === 0 &&
    gateChecks.every(x => x.keyBeforeGate && !x.bypass);
  return {
    status: pass ? "PASS" : "FAIL",
    reached: result.queue.length,
    missingKeys,
    stranded: [...result.stranded].sort(),
    witness: result.witness,
    gateChecks
  };
}

/* PRNG đồ chơi, không dùng cho bảo mật. Phiên bản là một phần replay ticket. */
function makeRNG(seed) {
  need(Number.isSafeInteger(seed) && seed >= 0 && seed <= 0xffffffff, "bad seed");
  let x = seed >>> 0;
  if (x === 0) x = 0x9e3779b9;
  return function next32() {
    x ^= x << 13; x ^= x >>> 17; x ^= x << 5;
    return x >>> 0;
  };
}

/* Danh sách plan là một chuỗi phụ thuộc chặt, không phải đồ thị nhiệm vụ tùy ý.
   Chìa sau chỉ được đặt ở nút chưa tới được khi thiếu một chìa trước. */
function placeChain(template, plan, seed, maxAttempts, requiredGates) {
  const base = compile(template);
  need(template.placements.length === 0, "template must have no placements");
  need(Array.isArray(plan) && plan.length === base.keys.length, "bad plan");
  const used = new Set();
  for (const p of plan) {
    fields(p, ["key", "allowed"], "bad plan step");
    need(base.bit.has(p.key) && !used.has(p.key), "bad plan key");
    used.add(p.key);
    need(Array.isArray(p.allowed) && p.allowed.length > 0 &&
      new Set(p.allowed).size === p.allowed.length &&
      p.allowed.every(n => base.pickup.has(n)), "bad allowed nodes");
  }
  need(Number.isSafeInteger(maxAttempts) && maxAttempts >= 1 && maxAttempts <= 64,
    "bad attempt budget");
  const rng = makeRNG(seed);
  const inputBefore = JSON.stringify(template);
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const working = copy(template);
    let prefix = 0, viable = true;
    for (const p of plan) {
      const c = compile(working);
      const search = explore(c);
      need(search.status === "COMPLETE", "internal budget");
      const occupied = new Set(working.placements.map(x => x.node));
      const candidates = [...p.allowed].sort().filter(node => {
        if (node === working.start || node === working.exit || occupied.has(node)) return false;
        const here = search.queue.filter(id => decode(id).node === node);
        return here.some(id => decode(id).mask === prefix) &&
          here.every(id => decode(id).mask === prefix);
      });
      if (candidates.length === 0) { viable = false; break; }
      const chosen = candidates[rng() % candidates.length];
      working.placements.push({ key: p.key, node: chosen });
      prefix |= base.bit.get(p.key);
    }
    if (!viable) continue;
    const report = inspect(working, requiredGates);
    if (report.status === "PASS") {
      need(JSON.stringify(template) === inputBefore, "template mutated");
      return { status: "PASS", version: "key-chain-1", seed,
        attempt, model: working, report };
    }
  }
  need(JSON.stringify(template) === inputBefore, "template mutated");
  return { status: "EXHAUSTED", version: "key-chain-1", seed,
    attempts: maxAttempts };
}

const link = (from, to, needs = [], gate) =>
  gate === undefined ? { from, to, needs } : { from, to, needs, gate };
function oneKey(repaired = false) {
  const raw = {
    schema: 1, nodes: ["S", "F", "K", "C", "G", "E"], keys: ["sun"],
    start: "S", exit: "E",
    links: [
      link("S", "F"), link("F", "S"), link("F", "K"), link("K", "F"),
      link("F", "C"), link("C", "G", ["sun"], "gateSun"), link("G", "E")
    ],
    placements: [{ key: "sun", node: "K" }]
  };
  if (repaired) raw.links.push(link("C", "F"));
  return raw;
}
function chainTwo() {
  return {
    schema: 1, nodes: ["S", "A", "B", "C", "D", "E"], keys: ["sun", "rain"],
    start: "S", exit: "E",
    links: [
      link("S", "A"), link("A", "S"),
      link("A", "B", ["sun"], "gateSun"), link("B", "A", ["sun"], "gateSun"),
      link("B", "C"), link("C", "B"),
      link("C", "D", ["rain"], "gateRain"), link("D", "C", ["rain"], "gateRain"),
      link("D", "E")
    ],
    placements: []
  };
}

/* Oracle nhỏ độc lập: tập trạng thái mở rộng đến điểm bất động,
   rồi hỏi từng trạng thái có đường thắng bằng lượt duyệt riêng.
   Không dùng reverse/parent của explore. */
function oracle(raw) {
  const keys = [...raw.keys].sort();
  const bit = new Map(keys.map((k, i) => [k, 1 << i]));
  const pickup = node => raw.placements.filter(p => p.node === node)
    .reduce((m, p) => m | bit.get(p.key), 0);
  const nexts = id => {
    const { node, mask } = decode(id);
    if (node === raw.exit) return [];
    return raw.links.filter(e => e.from === node &&
      e.needs.every(k => (mask & bit.get(k)) !== 0))
      .map(e => stateID(e.to, mask | pickup(e.to)));
  };
  const reached = new Set([stateID(raw.start, pickup(raw.start))]);
  let changed = true;
  while (changed) {
    changed = false;
    for (const id of [...reached]) {
      for (const next of nexts(id)) {
        if (!reached.has(next)) { reached.add(next); changed = true; }
      }
    }
  }
  const stranded = [];
  for (const start of reached) {
    const todo = [start], seen = new Set(todo);
    let wins = false;
    for (let h = 0; h < todo.length; h++) {
      if (decode(todo[h]).node === raw.exit) { wins = true; break; }
      for (const next of nexts(todo[h])) {
        if (!seen.has(next)) { seen.add(next); todo.push(next); }
      }
    }
    if (!wins) stranded.push(start);
  }
  return { reached: reached.size, stranded: stranded.sort() };
}

const bad = oneKey(false), repaired = oneKey(true);
const badReport = inspect(bad, ["gateSun"]);
same(badReport.status, "FAIL", "one-way must fail");
same(badReport.reached, 9, "nine states");
same(badReport.stranded, ["C:0"], "only C without key");
same(badReport.witness, ["S:0", "F:0", "K:1", "F:1", "C:1", "G:1", "E:1"],
  "winning witness");
same(badReport.gateChecks,
  [{ gate: "gateSun", key: "sun", keyBeforeGate: true, bypass: false }],
  "key before door is not enough");
const fixedReport = inspect(repaired, ["gateSun"]);
same([fixedReport.status, fixedReport.reached, fixedReport.stranded],
  ["PASS", 9, []], "return repairs");
const behind = copy(repaired);
behind.placements[0].node = "G";
same(inspect(behind, ["gateSun"]).gateChecks[0].keyBeforeGate, false, "self lock");
same(inspect(behind).witness, [], "no win behind own gate");
const bypassed = copy(repaired);
bypassed.links.push(link("F", "E"));
same(inspect(bypassed, ["gateSun"]).gateChecks[0].bypass, true, "detect bypass");
same(inspect(repaired, [], 1).status, "UNKNOWN", "budget not proof of failure");

const plan = [{ key: "sun", allowed: ["A"] }, { key: "rain", allowed: ["C"] }];
const baseTwo = chainTwo(), beforeTwo = JSON.stringify(baseTwo);
const generated = placeChain(baseTwo, plan, 17, 4, ["gateSun", "gateRain"]);
same(generated.status, "PASS", "two-key placement");
same(generated.model.placements,
  [{ key: "sun", node: "A" }, { key: "rain", node: "C" }], "stage order");
same(JSON.stringify(baseTwo), beforeTwo, "no input mutation");
same(placeChain(baseTwo, [...plan].reverse(), 17, 4, ["gateSun", "gateRain"]).status,
  "EXHAUSTED", "wrong dependency order");
const wrongSide = [{ key: "sun", allowed: ["B"] }, plan[1]];
same(placeChain(baseTwo, wrongSide, 17, 4, []).status, "EXHAUSTED", "key behind own gate");
same(placeChain(baseTwo, plan, 17, 4, ["gateSun", "gateRain"]),
  generated, "same version/input/seed gives same ticket");

const rawInvalid = copy(repaired); rawInvalid.links[0].needs = ["missing"];
expectThrow(() => compile(rawInvalid), "bad link needs");
const duplicate = copy(repaired); duplicate.placements.push({ key: "sun", node: "C" });
expectThrow(() => compile(duplicate), "bad placements");
expectThrow(() => inspect(repaired, ["missingGate"]), "bad requiredGates");
expectThrow(() => placeChain(baseTwo, plan, -1, 4, []), "bad seed");
expectThrow(() => placeChain(baseTwo, plan, 1, 0, []), "bad attempt budget");
const invalidID = copy(repaired); invalidID.nodes[0] = "S:0";
expectThrow(() => compile(invalidID), "bad nodes");

const varied = copy(baseTwo);
varied.nodes.push("A2", "C2");
varied.links.push(link("A", "A2"), link("A2", "A"),
  link("C", "C2"), link("C2", "C"));
const variedPlan = [
  { key: "sun", allowed: ["A", "A2"] },
  { key: "rain", allowed: ["C", "C2"] }
];
const signatures = new Set();
for (let seed = 1; seed <= 64; seed++) {
  const item = placeChain(varied, variedPlan, seed, 3, ["gateSun", "gateRain"]);
  check(item.status === "PASS", "varied placement valid");
  signatures.add(JSON.stringify(item.model.placements));
}
check(signatures.size > 1, "placement actually varies in tested seeds");
for (let seed = 0; seed < 128; seed++) {
  const a = placeChain(baseTwo, plan, seed, 2, ["gateSun", "gateRain"]);
  check(a.status === "PASS", "fixed admissible slots");
  check(a.report.stranded.length === 0, "generated no stranded");
  const b = copy(a.model);
  b.nodes.reverse(); b.links.reverse(); b.keys.reverse(); b.placements.reverse();
  same(inspect(b, ["gateRain", "gateSun"]), a.report, "input order invariant");
}
/* Tất cả 2^12 đồ thị có hướng trên 4 nút; một chìa nhặt ở K.
   Các cung tới E là cửa sun; E terminal; input luôn cùng hợp đồng. */
const vertices = ["S", "F", "K", "E"], possible = [];
for (const from of vertices) for (const to of vertices) {
  if (from !== to) possible.push([from, to]);
}
for (let layout = 0; layout < (1 << possible.length); layout++) {
  const links = [];
  possible.forEach(([from, to], i) => {
    if ((layout & (1 << i)) === 0) return;
    links.push(to === "E" ? link(from, to, ["sun"], "door") : link(from, to));
  });
  const raw = { schema: 1, nodes: vertices, keys: ["sun"], start: "S", exit: "E",
    links, placements: [{ key: "sun", node: "K" }] };
  const actual = inspect(raw), expected = oracle(raw);
  same(actual.reached, expected.reached, "oracle reached");
  same(actual.stranded, expected.stranded, "oracle stranded");
  same(actual.status === "PASS",
    expected.stranded.length === 0 && actual.witness.length > 0, "oracle pass");
}
console.log(JSON.stringify({
  checks,
  trap: { reached: badReport.reached, stranded: badReport.stranded,
    witness: badReport.witness },
  repaired: { status: fixedReport.status, reached: fixedReport.reached,
    stranded: fixedReport.stranded },
  twoKey: { status: generated.status, attempt: generated.attempt,
    placements: generated.model.placements,
    reached: generated.report.reached, witness: generated.report.witness }
}, null, 2));
```

## 9. Đọc đầu ra mà không phóng đại kết quả

Khối mã trên in đúng cấu trúc sau khi các kiểm tra đều qua:

```json
{
  "checks": 12759,
  "trap": {
    "reached": 9,
    "stranded": ["C:0"],
    "witness": ["S:0", "F:0", "K:1", "F:1", "C:1", "G:1", "E:1"]
  },
  "repaired": {
    "status": "PASS",
    "reached": 9,
    "stranded": []
  },
  "twoKey": {
    "status": "PASS",
    "attempt": 1,
    "placements": [
      {"key": "sun", "node": "A"},
      {"key": "rain", "node": "C"}
    ],
    "reached": 10,
    "witness": ["S:0", "A:2", "B:2", "C:3", "D:3", "E:3"]
  }
}
```

Ý nghĩa của `checks` là số lần gọi hàm kiểm tra trong chương trình, không phải số seed, số phòng hay benchmark. Nó bao gồm:

- Fixture lỗi và bản sửa.
- Chìa nằm sau cửa của chính nó.
- Đường vòng bỏ qua cổng bắt buộc.
- Kết quả `UNKNOWN` khi hạ giới hạn trạng thái.
- Chuỗi hai chìa đúng thứ tự và những ràng buộc không thể thỏa.
- Dữ liệu sai schema/ID.
- 64 seed ở biến thể có nhiều vị trí.
- 128 seed cùng các hoán vị thứ tự mảng đầu vào.
- Tất cả 4.096 đồ thị có hướng trên bốn nút với cách gán cửa trong đoạn test, đối chiếu cách duyệt chính với oracle.

Đối chiếu oracle tăng độ tin cậy ở miền đã thử. Nó không chứng minh mọi mô hình game tương lai đúng. Hai cách vẫn dùng chung hợp đồng nhặt chìa, ID và decode; lỗi trong chính hợp đồng có thể xuất hiện ở cả hai.

### 9.1. Vì sao số trạng thái không tăng sau bản sửa?

C0 đã tới được trong bản lỗi; cạnh mới C→F chỉ cho nó đường ra. Những trạng thái cần thiết sau đó như F0, K1, C1 đều đã nằm trong tập tới được nhờ đường khác. Vì thế số lượng vẫn chín, nhưng tập `canWin` thay đổi.

Đừng yêu cầu bản sửa phải tăng số trạng thái mới được coi là có tác dụng. Chỉ số phải gắn với thuộc tính đang sửa.

### 9.2. Vì sao chỉ một đường witness?

`parent` giữ lần tới đầu tiên theo BFS và thứ tự cạnh đã chuẩn hóa. Witness chứng minh một đường tồn tại, không liệt kê mọi cách chơi và không khẳng định đường ấy dễ nhận ra nhất.

Trong game thực, có thể xuất thêm một trace ngắn từ start tới trạng thái stranded. Mã đã giữ parent nên có dữ liệu để làm việc đó, nhưng báo cáo nhỏ hiện chỉ in ID stranded nhằm giữ giao diện dễ đọc. Nếu bổ sung trace, đừng dùng cạnh đảo phân tích làm bước gameplay.

### 9.3. PASS của checker không phải PASS của mọi yêu cầu thiết kế

`inspect` kiểm các thuộc tính được ghi trong hàm: đủ vị trí chìa, có đường thắng, không kẹt và danh sách cổng bắt buộc. Nó **không nhận `plan`**, nên không tự kiểm vị trí chìa có nằm trong `allowed` hay không.

`placeChain` là lớp thêm các ràng buộc ấy trong lúc đặt. Nếu sau đó công cụ biên tập chuyển cả hai chìa vào A, một màn vẫn có thể qua `inspect` nhưng không còn chuỗi khám phá mong muốn. Phải giữ plan/phiên bản chính sách và kiểm lại ràng buộc authored khi nhận dữ liệu đã chỉnh tay. Không lấy nhãn PASS chung chung che đi khác biệt giữa “luật chơi giải được” và “nhịp nhiệm vụ đúng ý đồ”.

## 10. Tại sao cách kiểm này hoạt động trong miền đã khai báo?

### 10.1. Bất biến của hàng đợi

Mỗi ID trong hàng đợi đại diện một trạng thái có đường từ start, với inventory đã nhận chìa ở phòng hiện tại.

- Trạng thái đầu chuẩn hóa chìa tại start.
- Chỉ sinh kế tiếp khi đủ mọi bit điều kiện cạnh.
- Inventory mới là OR inventory cũ với chìa ở đích.
- Một ID chỉ được đưa vào hàng đợi lần đầu.

Bằng quy nạp theo số bước, mọi trạng thái được ghi nhận đều có một đường thật trong mô hình. Ngược lại, nếu duyệt hoàn tất, mọi bước hợp lệ từ mọi trạng thái đã tới đều được xét, nên không bỏ sót một trạng thái tới được hữu hạn.

### 10.2. Tại sao cần reverse đầy đủ?

Có hai đường khác nhau cùng dẫn tới một trạng thái thắng; cả hai tiền nhiệm đều phải được đánh dấu có thể thắng. Chỉ đảo cây parent của BFS sẽ mất các cạnh không thuộc cây. Vì vậy chương trình lưu reverse cho **mọi cạnh trạng thái được xét**, kể cả khi đích đã thăm.

Có thể dùng thuật toán khác để trả lời cùng câu hỏi, nhưng không được nhầm cây tìm kiếm với toàn đồ thị chuyển tiếp.

### 10.3. Giới hạn chi phí

Gọi \(Q\) là số trạng thái thật sự tới được, \(T\) là số cạnh trạng thái được xét. Một lượt duyệt cùng reverse dùng thời gian và bộ nhớ \(O(Q+T)\), bỏ qua chi phí sắp xếp đầu vào. Có \(g\) cổng bắt buộc thì `inspect` còn chạy kiểm tra bỏ cổng cho từng cổng, nên chi phí tỷ lệ với khoảng \(g+1\) lượt duyệt.

Bộ đặt có tối đa `maxAttempts` lượt; mỗi lượt duyệt lại sau từng bước đặt chìa. Mã ưu tiên rõ nghĩa hơn tối ưu. Nó quét các trạng thái để lấy ứng viên theo từng phòng, vì vậy đừng lấy công thức của một BFS rồi quảng cáo toàn bộ generator cũng chỉ là một BFS.

Giới hạn mặc định 20.000 trạng thái lớn hơn giới hạn 16.384 của schema hiện tại. Tham số nhỏ hơn được giữ để minh họa và kiểm thử kết quả chưa biết. Khi mở rộng schema, phải tính lại cả trạng thái, cạnh và tổng lượt kiểm tra.

### 10.4. Ba kết quả không được trộn

| Kết quả | Điều thực sự biết | Cách xử lý |
|---|---|---|
| `PASS` | Mọi kiểm tra được yêu cầu đã hoàn tất và đạt trong mô hình | Chuyển tới bước dựng/kiểm tra engine, chưa công bố trải nghiệm |
| `FAIL` | Duyệt đã đầy đủ và vi phạm một thuộc tính được kiểm | Xem witness, stranded, thiếu chìa hoặc gate check để sửa |
| `UNKNOWN` | Hết ngân sách trước khi kết luận | Không coi là đạt; tăng ngân sách có chủ đích hoặc từ chối/fallback |

`EXHAUSTED` của bộ đặt lại là kết quả khác: không tìm ra ứng viên được chấp nhận trong số lượt thử đã cho. Nó không chứng minh không có cách đặt nào trên mọi vị trí, nhất là khi `allowed` hẹp hoặc lựa chọn thử chưa bao phủ hết.

Không có vòng `while (!valid) randomize()` vô hạn. Với sản phẩm thật, một fallback thủ công cũng phải qua **cùng các chính sách** và cùng phiên bản checker; nếu fallback không đạt, báo lỗi nội dung thay vì xuất màn lỗi cho người chơi.

## 11. Tích hợp vào engine và công cụ nội dung

### 11.1. Dựng scene từ dữ liệu đã chấp nhận

Một pipeline hợp lý:

1. Chốt snapshot topology, plan, luật chìa/cổng và phiên bản.
2. Đặt chìa trên bản sao; chạy kiểm tra và giữ báo cáo.
3. Tạo dữ liệu nội dung bất biến hoặc bản sao riêng của lượt chơi.
4. Dựng phòng/cửa/vật phẩm từ đúng snapshot.
5. Đối chiếu ID spawn, hướng cạnh, trạng thái cửa và trigger nhặt.
6. Chạy đường chứng minh trong build.
7. Thử nhánh gây kẹt của fixture cũ để xác nhận cách sửa tồn tại về mặt vật lý.
8. Chỉ cho người chơi điều khiển sau khi phần dựng bắt buộc xác nhận sẵn sàng.

Nếu dựng chìa thất bại nhưng scene vẫn chạy, đường chứng minh đã dùng một vật phẩm không tồn tại. Nếu collision của cửa chặn cả khi đủ chìa, graph PASS không cứu được runtime.

[Godot Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html) phân biệt tài nguyên dữ liệu và node hành vi, đồng thời có cơ chế chia sẻ resource đã nạp. Vì thế khi dùng Resource làm định nghĩa màn, phải chủ động tách `định nghĩa` khỏi `inventory/door state` của một lượt chơi; không sửa asset dùng chung như thể đó là state instance riêng.

### 11.2. Tìm đường trên lưới không tự biết inventory

[Godot AStarGrid2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html) tìm đường trên lưới với các điểm solid và thiết lập chuyển động. Nó hữu ích để kiểm đường hình học theo một snapshot cửa. Không nên gửi một truy vấn từ start tới exit rồi cho rằng API đã tự mô phỏng nhặt chìa, quay lại và mở cửa.

Có hai lớp có thể phối hợp:

- Lớp nhiệm vụ cho biết chuỗi vùng/điều kiện nào hợp lệ.
- Lớp hình học kiểm rằng cạnh vùng ấy thật sự có lối đi cho profile nhân vật.

Phải giữ quy tắc đường chéo, kích thước tác nhân, ô chặn và tọa độ nhất quán. Nếu bản abstract coi “cùng phòng” là đi qua được nhưng một vách trong phòng chia chìa khỏi lối vào, cần tách vùng hoặc bổ sung kiểm tra hình học.

### 11.3. Phiên bản và kết quả bất đồng bộ

Một kiểm tra chạy nền trên topology revision 14 không được áp vào revision 15 sau khi nhà thiết kế thêm lối một chiều. Kết quả cần mang ít nhất:

- ID nội dung và revision.
- Phiên bản schema, generator và checker.
- Seed, danh sách allowed/plan hoặc ID chính sách.
- Snapshot chìa/cổng được dùng.
- Thuộc tính nào đã được kiểm và kết quả đầy đủ hay chưa.

Nếu callback cũ trở về, bỏ qua hoặc lưu như lịch sử, không dùng để bật nút xuất bản cho bản mới. Trong bài, mọi hàm đồng bộ nên không triển khai job token hay worker thread; đây là trách nhiệm adapter khi tích hợp.

### 11.4. Checkpoint phải giữ một cặp state nhất quán

Ở checkpoint C của ca đầu:

- C cùng `hasSun=true` có đường ra.
- C cùng `hasSun=false` có thể kẹt nếu không có C→F.

Lưu vị trí C nhưng phục hồi inventory rỗng không tương đương snapshot đã kiểm. Nếu inventory và world reset khác nhau, cần mô phỏng sự kết hợp đó. Không được nói “dữ liệu checkpoint hợp lệ vì vị trí nằm trong phòng có thật”.

Việc làm atomic save trên đĩa, chống hỏng tệp và di trú phiên bản không được triển khai ở đây. Trước mắt, hãy xác định cấu trúc trạng thái đúng và những bất biến cần giữ. Đây là nền để xây save data đúng, không phải một hệ thống lưu trữ hoàn chỉnh.

## 12. Những trường hợp buộc phải mở rộng mô hình

### 12.1. Nhặt bằng thao tác, có thể bỏ qua

Nếu đứng trong K nhưng chưa bấm nhận thẻ, cần hai trạng thái ở cùng vị trí. Có thể biểu diễn bước `pickup(sun)` riêng. Không chuẩn hóa OR tự động như mã hiện tại.

Quyền bỏ qua vật phẩm còn ảnh hưởng softlock: nếu bước qua lối một chiều trước khi bấm nhận, đó là lịch sử khác. Cấm hành động ấy hoặc cung cấp phục hồi phải là luật thật.

### 12.2. Chìa bị tiêu hao

Với một thẻ dùng một lần và hai cửa riêng đều cần tiêu hao một thẻ, boolean `có thẻ` sẽ cho qua cả hai trong khi luật thật có thể không đủ tài nguyên.

Tùy cơ chế, trạng thái cần số lượng từng loại, tập vật phẩm đã nhặt để tránh nhặt lặp sinh vô hạn, và bit cửa đã mở nếu cửa mở vĩnh viễn. Mỗi bước phải cập nhật cùng lúc chi phí và cửa, không trừ một nửa rồi thất bại phần còn lại.

Đừng đổi một phép kiểm bit thành `count > 0` rồi coi đã xử lý đủ. Mọi hành động tương lai liên quan phải dùng state mới.

### 12.3. Điều kiện AND, OR và vật phẩm thay thế

`needs` trong chương trình có nghĩa AND: phải có mọi chìa trong mảng. Một cửa “sun hoặc rain” không được nhập `["sun","rain"]`; như vậy đã đổi OR thành AND.

Có thể tạo biểu thức điều kiện rõ kiểu, hoặc nhiều hành động qua cùng cửa với guard khác. Khi đó cần kiểm schema, chuẩn hóa và gỡ lỗi tương ứng. Bộ đặt chuỗi chặt cũng không tự thành bộ giải mọi quan hệ này.

### 12.4. Nhiệm vụ nhiều người

Hai người cùng mang chìa hay mỗi người giữ inventory riêng là hai bài toán. Nếu cửa cần hai người đứng đồng thời ở hai chỗ, phải có vị trí của cả hai và luật phối hợp. Mã một người không chứng minh màn nhiều người khả thi.

Không lén “gộp inventory cả đội” để làm checker đạt nếu runtime không chia sẻ vật phẩm như vậy.

### 12.5. Thay đổi không gian sau khi nhận chìa

Một cây cầu xuất hiện sau công tắc, cửa bị khóa lại hay đường sập sau lần đi qua đều làm topology phụ thuộc state. Phải thêm biến thế giới và hàm sinh bước kế tiếp. Việc sửa danh sách cạnh toàn cục trong lúc duyệt sẽ trộn các lịch sử khác nhau và làm sai kết quả.

### 12.6. Trải nghiệm không suy từ chứng minh đồ thị

PASS không cho biết:

- Người chơi có phân biệt thẻ với trang trí không.
- Đường quay lại có đủ rõ khi camera bị che không.
- Cử chỉ nhận thẻ có phù hợp thiết bị hay khả năng thao tác không.
- Nhánh lấy chìa có dài đến mức mệt mỏi không.
- Điểm checkpoint có báo lại những vật phẩm được giữ không.
- Thời gian loading có làm mất phản hồi không.

Cần blockout, kiểm tra build và quan sát tự nguyện trên các tác vụ cụ thể. Không yêu cầu người tham gia tự gỡ một softlock đã biết chỉ để “xem họ phản ứng”; sửa điều kiện logic trước rồi đánh giá trải nghiệm hợp lệ.

## 13. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra/sửa cụ thể |
|---|---|---|
| Bản đồ nối nhưng không lấy được chìa đầu | Duyệt hình học với cửa mở sẵn | Duyệt lại từ inventory rỗng, in các cạnh bị chặn |
| Chìa bị đặt sau chính cửa của nó | So khoảng cách/ID thay reachability | Bỏ toàn bộ cạnh cùng gate ID rồi tìm trạng thái nhận chìa |
| Có đường thắng nhưng vẫn kẹt checkpoint | Dừng BFS khi thấy exit | Duyệt đủ, reverse từ mọi trạng thái thắng |
| Không tìm ra đường dù lấy chìa rồi quay lại | `visited` chỉ lưu phòng | Lưu `(phòng, inventory)` đã chuẩn hóa |
| Một cạnh quay về “tự xuất hiện” | Đồng nhất đồ thị vô hướng với bản có lối một chiều | Khai báo từng cạnh và kiểm trace thực |
| Cổng nhiệm vụ bị đi vòng | Chỉ kiểm chìa có lấy được | Bỏ cổng, thử tìm đường thắng không đi qua nó |
| Cổng thưởng làm cả màn bị từ chối | Tự coi mọi cổng là bắt buộc | Truyền đúng `requiredGates` theo thiết kế |
| Hai chìa sinh ra quá sớm | Checker chung không biết plan | Kiểm `allowed`, thứ tự phụ thuộc và ứng viên ở lớp đặt |
| Tăng trang trí làm đổi nơi đặt thẻ | Dùng chung RNG hoặc thứ tự gọi đổi | Tách luồng và giữ ticket phiên bản/đầu vào |
| Hết ngân sách nhưng ghi “không có đường” | Trộn UNKNOWN với FAIL | Tách enum kết quả; không công bố khi chưa đủ bằng chứng |
| Game chạy khác checker | Pickup không tự động hoặc cổng có state phụ | Đổi mô hình cho đúng luật runtime rồi chạy lại |
| Quay lại phòng nhặt tạo thêm chìa | Chìa tiêu hao nhưng không lưu vật phẩm đã lấy | Theo dõi pickup instance/state trong mô hình mở rộng |
| Báo cáo hợp lệ sau khi sửa layout | Dùng callback/revision cũ | Kiểm revision và policy ID trước khi nhận kết quả |
| Qua cửa có chìa nhưng collider vẫn chặn | Adapter hình học không cập nhật | Chạy witness trong build, kiểm cả state và collision |
| Khôi phục checkpoint mất chìa cần thiết | Save vị trí và inventory không cùng snapshot | Kiểm cặp world/inventory và đường phục hồi |
| Bộ sinh không bao giờ kết thúc | Thử ngẫu nhiên vô hạn | Giới hạn lượt và dùng fallback đã kiểm hoặc báo lỗi |

Nếu sửa một lỗi bằng cách đổi luật nhiệm vụ, ghi rõ thay đổi. Ví dụ “chuyển thẻ sang C” không giống “thêm đường C→F”: cả hai có thể làm PASS nhưng trải nghiệm khám phá khác nhau.

## 14. Bài thực hành

Mỗi bài độc lập; bắt đầu lại từ dữ liệu được chỉ định. Không cộng các cạnh hay thay đổi của bài trước sang bài sau.

### Bài 1 — Một chứng cứ thắng và một chứng cứ kẹt

Dùng `oneKey(false)` nguyên bản. Liệt kê mọi trạng thái tới được theo ký hiệu ngắn, một đường thắng và một đường dẫn vào kẹt. Trả lời vì sao `keyBeforeGate=true` mà `inspect` vẫn FAIL.

Đề xuất hai sửa đổi khác nhau, trong đó một sửa giữ nguyên vị trí chìa K. Nêu thay đổi thiết kế của cách còn lại.

### Bài 2 — Đọc mask và thứ tự nhiệm vụ

Dùng `chainTwo()` nguyên bản, chưa có placements. Plan gốc là `sun` ở A rồi `rain` ở C, seed 17, bốn lượt thử.

a. Viết mask khi ở A, C và E trên witness.
b. Vì sao `rain` ở C chưa là ứng viên nếu thử đặt nó đầu tiên?
c. Giữ thứ tự sun/rain nhưng thay allowed của sun thành `["B"]`. Đầu ra cấp bộ đặt là gì?
d. Nếu thêm nhánh A2 nối A hai chiều và cho sun ở A/A2, thuộc tính nào vẫn phải giữ trước khi chọn ngẫu nhiên?

### Bài 3 — Cổng bắt buộc hay cổng tùy chọn?

Tạo mới `oneKey(true)`, thêm đúng cạnh không điều kiện `F→E`. Giữ placements `sun` tại K.

So sánh `inspect(model, ["gateSun"])` với `inspect(model, [])`. Tính số trạng thái tới được, stranded, witness ngắn nhất và hai cờ gate check. Giải thích vì sao hai trạng thái kết quả khác nhau không phải mâu thuẫn.

### Bài 4 — PASS nhưng sai ý đồ đặt

Tạo mới `chainTwo()`, đặt `sun` và `rain` cùng ở A bằng cách chỉnh dữ liệu trực tiếp. `compile` cho phép nhiều chìa ở một phòng; đây không phải schema error.

a. `inspect` với hai cổng bắt buộc có PASS không?
b. Có bao nhiêu trạng thái tới được?
c. Plan generator cấm điều gì khiến cách đặt này không được sinh ra?
d. Nếu công cụ sửa tay cho phép thay placements sau khi sinh, phải giữ và kiểm thêm loại dữ liệu gì?

### Bài 5 — Chưa biết không có nghĩa là sai

Dùng `oneKey(true)` nguyên bản, gọi `inspect(model, ["gateSun"], 8)`.

a. Kết quả và `discovered` là gì?
b. Có được tuyên bố không có đường thắng không?
c. Thiết kế luồng xử lý khi runtime chỉ cho ngân sách thấp: tăng ngân sách, thử lại, fallback và báo lỗi phải có điều kiện gì?
d. Vì sao `EXHAUSTED` sau bốn lượt đặt không chứng minh mọi cách đặt đều vô nghiệm?

### Bài 6 — Chìa dùng một lần

Bài độc lập, không dùng trực tiếp luật vĩnh viễn của chương trình. Có tuyến một chiều `S→K→G1→G2→E`. K cho đúng một thẻ. `K→G1` và `G1→G2` là hai cửa riêng, mỗi cửa cần và tiêu hao một thẻ; không có nguồn thẻ khác.

a. Người chơi có thể thắng không?
b. Boolean “đã từng có thẻ” đưa ra kết luận sai thế nào?
c. Liệt kê state cần có nếu mở rộng thành bản có đường quay lại, mỗi cửa sau khi trả phí sẽ mở vĩnh viễn và thẻ ở K chỉ nhặt một lần.
d. Đưa ba kiểm thử hồi quy, nêu đầu vào/kết quả mong đợi. Không cần viết hệ thống save hay engine.

<details>
<summary>Đáp án và cách tự đối chiếu bài tập</summary>

**Bài 1.** Chín trạng thái: S0, F0, K1, C0, F1, S1, C1, G1, E1. Đường thắng S0–F0–K1–F1–C1–G1–E1. Đường kẹt S0–F0–C0. Chìa có thể nhận khi cổng bị bỏ, nên kiểm cục bộ đạt; nhưng C0 không nằm trong tập có thể đi tới thắng.

Sửa giữ K: thêm C→F, kiểm lại có chín trạng thái và zero stranded. Sửa khác: chuyển chìa sang C để tự nhận khi xuống; lúc đó nhánh K không còn bắt buộc để có thẻ. Phải chấp nhận thay đổi nhiệm vụ ấy, không gọi hai sửa hoàn toàn tương đương.

**Bài 2.** IDs chìa được sort thành rain/sun nên sun=2, rain=1. Witness có A:2, C:3, E:3. Trước sun, không qua được gateSun để tới C. Đặt sun ở B không có ứng viên vì B nằm sau cửa cần sun; `EXHAUSTED`, không phải `PASS` bằng một seed khác. Ở bản A2, mọi ứng viên vẫn phải tới được trong trạng thái hợp lệ, nằm trong allowed, không phải start/exit, chưa bị chiếm và đúng tiền tố chìa. Ngẫu nhiên chỉ lựa giữa các nơi đã lọc.

**Bài 3.** Có mười trạng thái vì thêm E0 vào chín trạng thái cũ. Không có stranded. Witness ngắn nhất S:0–F:0–E:0. Với required gate, `keyBeforeGate=true`, `bypass=true`, kết quả FAIL. Không yêu cầu cổng bắt buộc thì PASS vì các điều kiện chung còn lại đều đạt. Chính sách thiết kế khác nhau; mô hình không tự biết cổng này nhằm chặn đường chính hay chỉ dẫn tới phần thưởng.

**Bài 4.** `inspect` PASS với bảy trạng thái: S0, A3, S3, B3, C3, D3, E3. Mỗi cổng vẫn bắt buộc và chìa của nó có thể nhận trước cổng; không có stranded. Nhưng `placeChain` không chọn phòng đã bị chìa trước chiếm, và với bước rain còn yêu cầu phòng chưa thể tới khi thiếu sun. A không thỏa. Cần lưu plan/allowed/chính sách thứ tự và tái kiểm chúng khi nhận placements sửa tay; checker chung không nhận plan nên không tự biết lỗi ý đồ.

**Bài 5.** `UNKNOWN`, reason `STATE_BUDGET`, discovered=8. Không được suy “không có đường”; lượt duyệt chưa đầy đủ. Có thể lên lịch chạy tiếp/kiểm lại với ngân sách lớn hơn cho đúng snapshot, hoặc từ chối công bố và chọn fallback đã qua cùng các thuộc tính bắt buộc. Nếu fallback không đạt thì báo lỗi nội dung. Kết quả của bản revision cũ không được áp cho bản mới. EXHAUSTED chỉ nói các lượt đã thử không đạt; allowed có thể quá hẹp hoặc thuật toán chưa thử cách hợp lệ.

**Bài 6.** Không thắng: sau cửa đầu số thẻ bằng 0 nên không qua cửa thứ hai. Boolean vĩnh viễn giữ bit có thẻ và cho qua sai. Bản có quay lại cần vị trí, số thẻ, trạng thái đã lấy vật phẩm K và các bit cửa đã mở, theo đúng cơ chế chọn. Bước trả phí chỉ xảy ra nếu cửa còn đóng và đủ thẻ; mở rồi không trừ lại.

Ba kiểm thử tối thiểu: một thẻ/hai cửa đóng không có nguồn bổ sung → không thắng; hai thẻ/hai cửa đóng → có đường thắng; đi vòng về K sau khi đã nhặt → không nhận thêm thẻ, lượng không tự tăng. Có thể thêm trường hợp đi lại cửa đã mở không trừ thẻ. Đây là đặc tả cho mô hình mở rộng, không phải khả năng đã được mã vĩnh viễn phía trên triển khai.

</details>

## 15. Câu hỏi tự kiểm tra

1. Bạn đang chứng minh một đường thắng tồn tại hay mọi trạng thái tới được còn có đường thắng?
2. Trong game của bạn, đứng ở phòng chìa có đồng nghĩa đã nhận chìa không?
3. Điều gì phải thay nếu cửa mở vĩnh viễn sau khi tiêu hao chìa?
4. Tại sao cùng một phòng với hai inventory khác nhau phải được thăm riêng?
5. Vì sao reverse graph của checker không cung cấp lối quay lại trong gameplay?
6. `inspect` có biết `allowed` và thứ tự authored của plan hay không?
7. Bằng chứng nào bị mất nếu nhận báo cáo của revision cũ cho layout mới?
8. Khi hết ngân sách, hệ thống giữ UNKNOWN rõ ràng hay âm thầm đổi thành đạt/không đạt?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Phải nêu rõ thuộc tính đang chứng minh.** Witness tới exit chỉ chứng minh tồn tại một cách thắng. Yêu cầu không kẹt cần duyệt đầy đủ mọi trạng thái tới được và xác nhận từng trạng thái nằm trong tập có đường tới thắng; ca `C:0` phân biệt hai kết luận.
2. **Trong mã hiện tại, có; trong dự án chưa chắc.** `explore` OR chìa ở phòng đích ngay khi sinh state, nên không có `K:0`. Nếu pickup cần nút bấm hoặc có thể bị từ chối, phải thêm hành động và trạng thái chưa nhặt, không giữ chuẩn hóa tự động ấy.
3. **Phải biểu diễn tài nguyên và trạng thái thế giới.** Chìa tiêu hao cần số lượng còn lại, vật phẩm nào đã được lấy và cửa nào đã mở vĩnh viễn. Nếu chỉ giữ bit “đã từng có”, lượt kiểm có thể cho dùng một thẻ nhiều lần hoặc cho nhặt lại vô hạn.
4. **Vì inventory thay đổi tập bước hợp lệ.** `F:0` chưa dùng được cạnh cần `sun`; sau khi tới K rồi quay lại, `F:1` mở được đường ấy. Gộp bằng `visited[F]` làm mất một lịch sử có tương lai khác và có thể kết luận sai rằng không có đường thắng.
5. **Reverse chỉ là phép tính trên đồ thị đã khám phá.** Nó đánh dấu các tiền nhiệm có đường tới exit, không thay danh sách cạnh runtime. Chỉ khi dữ liệu thật có `C→F`, người chơi ở C0 mới quay về lấy chìa được.
6. **Không.** `inspect` nhận mô hình, `requiredGates` và ngân sách; nó không nhận `plan`/`allowed`. Việc đặt hai chìa cùng A có thể PASS checker chung nhưng sai chuỗi chặt, nên công cụ sửa tay phải lưu và tái kiểm chính sách authored riêng.
7. **Mất liên kết giữa bằng chứng và đối tượng được kiểm.** Bản mới có thể thêm lối một chiều, đổi pickup hay gate guard; witness và tập trạng thái bản cũ không chứng minh gì cho các chuyển tiếp mới. Chỉ nhận báo cáo có snapshot/revision, phiên bản luật và checker khớp.
8. **Phải giữ `UNKNOWN` và khóa việc chấp nhận màn chưa kiểm.** Tăng ngân sách hoặc chạy lại phải trên đúng snapshot; fallback cũng phải qua cùng thuộc tính bắt buộc. `EXHAUSTED` của bộ đặt chỉ nói số lượt hữu hạn đã thử không thành công, không chứng minh mọi cách đặt đều vô nghiệm.

</details>

## 16. Checklist trước khi xuất bản

- [ ] Ghi tường minh luật nhặt, tiêu hao, cửa, exit và reset; nếu khác hợp đồng vĩnh viễn của bài thì mở rộng state trước khi dùng báo cáo.
- [ ] Chạy kiểm schema để loại ID trùng/lạ, cổng dùng chìa không nhất quán và cạnh một chiều bị tự suy thành hai chiều.
- [ ] Xác nhận từng vị trí chìa ứng viên tới được trong trạng thái thật khi điều kiện tương ứng chưa có vẫn đóng.
- [ ] Lưu và kiểm thứ tự `plan`, `allowed`, vị trí đã chiếm và chính sách chuỗi chặt, không suy chúng từ thứ tự mảng hoặc RNG.
- [ ] Kiểm chìa-trước-cổng bằng cách bỏ mọi cạnh cùng gate ID, không chỉ bỏ một chiều.
- [ ] Truyền danh sách cổng bắt buộc đúng thiết kế; kiểm bypass riêng, không biến mọi cửa thưởng thành bắt buộc.
- [ ] Duyệt đầy đủ đồ thị trạng thái và reverse trên mọi cạnh chuyển tiếp; đối chiếu witness thắng cùng danh sách stranded.
- [ ] Giữ `UNKNOWN`/`EXHAUSTED` riêng; giới hạn lượt thử và chỉ nhận fallback đã qua cùng chính sách, nếu không thì báo lỗi nội dung.
- [ ] Gắn báo cáo với snapshot layout/plan, seed và phiên bản schema/generator/checker; từ chối kết quả revision cũ.
- [ ] Đối chiếu pickup, collider, hướng cạnh và gate guard trong build với mô hình; chạy witness và nhánh lỗi hồi quy trên đúng dữ liệu.
- [ ] Kiểm checkpoint phục hồi world và inventory tương thích, đặc biệt ca C có/không có chìa, không coi vị trí tồn tại là đủ.
- [ ] Ghi riêng kết quả số học, kiểm build và quan sát tự nguyện; không dùng PASS đồ thị để tuyên bố khả năng đọc hay trải nghiệm đã được xác minh.

## 17. Tài liệu tham khảo

Các liên kết sau được kiểm tra khi biên soạn. Số liệu nhà kính, fixture, bộ đặt và chương trình trong bài là ví dụ tự xây dựng, không phải mã hay benchmark trích từ các nguồn.

1. [Dormans và Bakkes — Generating Missions and Spaces for Adaptable Play Experiences](https://pure.hva.nl/ws/files/149264/453867_Dormans_Bakkes_-_Generating_Missions_and_Spaces_for_Adaptable_Play_Experiences.pdf): nghiên cứu về tách cấu trúc nhiệm vụ và cấu trúc không gian.
2. [Shaker, Liapis, Togelius, Lopes và Bidarra — Constructive Generation Methods for Dungeons and Levels](https://antoniosliapis.com/articles/pcgbook_dungeons.php): chương sách trên trang tác giả, các cách tổ chức và dựng mô hình màn. Không dùng nó để suy rằng mọi đầu ra đều đạt trải nghiệm.
3. [MIT 6.006 — Lecture 13: Breadth-first search](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-fall-2011/resources/mit6_006f11_lec13/): nền tảng duyệt đồ thị bằng hàng đợi; cần tự chọn state phù hợp với game.
4. [Godot 4.5 — AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html): hợp đồng truy vấn đường trên lưới, solid và chế độ di chuyển; không thay kiểm nhiệm vụ inventory.
5. [Godot 4.5 — RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html): seed/state và giới hạn khi dựa vào chi tiết thuật toán engine.
6. [Godot 4.5 — Resources](https://docs.godotengine.org/en/4.5/tutorials/scripting/resources.html): dữ liệu tài nguyên và chia sẻ instance, hữu ích khi tách định nghĩa màn khỏi trạng thái lượt chơi.
