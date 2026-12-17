# Sử dụng lưới điều hướng và tránh vật cản

> **Trọng tâm bài học:** Tách tuyến toàn cục trên navmesh, vận tốc tránh cục bộ và chuyển động thực tế để chẩn đoán đúng vì sao xe trong trò chơi chưa tới bàn giao hàng. **Nguyên tắc cốt lõi:** Một đề xuất tránh chỉ được dùng khi còn đúng profile, phiên bản và ràng buộc của motor; bộ thử hướng trong bài không phải ORCA và không bảo đảm mọi xe cuối cùng đều tới đích.

## Mục tiêu học tập

- Phân biệt lưới đa giác đi được, đồ thị kề, hành lang đường đi và danh sách điểm bám.
- Giải thích tại sao bán kính thân xe, vùng đệm và độ rộng cửa phải được xử lý trước khi coi một đường là dùng được.
- Tách bốn kết quả: chưa có dữ liệu, không có đường, đang bị cản cục bộ và đã đến đúng vị trí.
- Tạo vận tốc mong muốn có giới hạn tốc độ, rồi kiểm tra một đề xuất tránh nhau mà không để nó bỏ qua miền chuyển động hợp lệ.
- Thiết kế vòng cập nhật theo snapshot, dùng đúng phiên bản bản đồ và loại kết quả cũ sau khi cảnh hoặc đích thay đổi.
- Tái hiện được đường vòng, đảo không nối, cửa hẹp và xung đột chuyển động đồng thời bằng chương trình ở phần thực hành.

Một xe chở hạt giống trong trò chơi có thể biết đúng gian nhà kính cần đến nhưng vẫn dừng trước một xe khác. Nó cũng có thể chạy rất mượt quanh những xe gần đó mà hoàn toàn không có đường tới gian cần giao hàng. Hai tình huống này không mâu thuẫn: tìm đường và tránh nhau đang trả lời hai câu hỏi khác nhau.

Bài học xây dựng một cách nhìn có thể kiểm chứng: **mặt đi được quyết định những tuyến nào hợp lệ; bộ bám đường đề xuất chuyển động; tránh cục bộ điều chỉnh đề xuất trước những đối tượng gần; bộ chuyển động và va chạm mới quyết định chuyển động được chấp nhận**. Không tầng nào được tự nhận kết quả của tầng khác.

Toàn bộ tình huống, tọa độ, xe và vật cản trong bài là mô hình trừu tượng của một trò chơi nhà kính không có bạo lực. Các phép thử JavaScript chỉ kiểm tra mô hình số học tự chứa. Chúng không vận hành thiết bị, không xử lý dữ liệu cảm biến ngoài đời và không chứng minh một tích hợp engine đã hoạt động.

## 1. Bối cảnh và kiến thức chuẩn bị

Cần biết vector hai chiều, tích vô hướng, khoảng cách, vòng lặp cập nhật và đồ thị cơ bản. Bài không yêu cầu đã học lập trình shader, giải bài toán tối ưu lồi hay viết bộ sinh navmesh. Nếu đã làm A* trên lưới ô, hãy giữ lại khái niệm nút và cạnh nhưng bỏ giả định “mỗi nút luôn là một ô vuông cùng kích thước”.

Khi thực hành, vẽ hai lớp riêng: lớp vị trí được phép đứng và lớp hình va chạm. Đừng chỉ nhìn hình ảnh xe. Hình ảnh có thể được làm mượt hoặc lệch trục hiển thị, trong khi bộ giải chuyển động dùng một vị trí khác.

## 2. Bốn tầng không nên nhập làm một

### 2.1. Navmesh không phải mesh hiển thị

Navigation mesh, thường gọi ngắn là navmesh, mô tả các miền mà **tâm đại diện** của một loại nhân vật hoặc xe có thể di chuyển. Một cách biểu diễn quen thuộc là tập đa giác lồi cùng quan hệ kề qua các cổng nối.

“Mesh” ở đây không có nghĩa cứ dùng mô hình đồ họa làm đường đi. Một mái kính nhìn rất rõ vẫn có thể không phải sàn. Một ô trang trí trên sàn có thể được đi qua. Một cửa có hình vẽ đang mở chưa chắc đã được ghi nhận là mở trong dữ liệu điều hướng.

Navmesh cũng không tự nói xe phải đi đâu. Nó là một miền ràng buộc, còn yêu cầu giao hạt giống tới bàn C là mục tiêu do gameplay đưa ra.

### 2.2. Tìm đường toàn cục

Tầng tìm đường chọn một chuỗi miền nối từ chỗ đang đứng tới đích có thể đến được. Kết quả thường là một hành lang qua nhiều đa giác. Sau đó có thể rút gọn thành các điểm hoặc một đường nằm trong hành lang.

Nếu một bức vách ảo chia hoàn toàn hai gian không có cửa nối, đổi vận tốc cục bộ không tạo ra cạnh nối còn thiếu. Tầng phù hợp để trả lời “có tuyến nào khác không?” vẫn là tìm đường trên dữ liệu bản đồ đã phản ánh bức vách.

“Không thấy đường” cũng chưa đủ kết luận thiết kế màn chơi sai. Có thể hệ thống chưa đồng bộ bản đồ, chọn nhầm lớp điều hướng, dùng profile xe quá lớn hoặc đang đọc kết quả của một phiên bản cũ.

### 2.3. Bám đường và tránh cục bộ

Bộ bám đường chọn hướng mong muốn theo một đoạn đường hiện tại. Ví dụ, xe muốn đi về điểm tiếp theo với tốc độ không vượt 1 đơn vị trò chơi mỗi giây.

Tránh cục bộ xem xét các xe hoặc vật cản động gần đó để chọn một vận tốc khác, thường gần với vận tốc mong muốn. Nó có thể làm xe chậm lại hoặc đi chếch sang bên. Nó không nhất thiết đổi tuyến toàn cục.

Cùng một hành lang rộng có thể được hàng chục xe sử dụng ở các thời điểm khác nhau. Không cần tìm lại đường toàn cục cho mỗi sự nhích vị trí của từng xe. Ngược lại, một tủ ảo mới chắn kín cửa trong thời gian dài thường cần thay đổi dữ liệu tuyến, không chỉ thêm một lực đẩy sang bên.

### 2.4. Bộ chuyển động và va chạm

Vận tốc được đề xuất vẫn phải qua bộ chuyển động. Bộ này có thể áp dụng giới hạn tăng tốc, kiểm tra va chạm, bậc thềm, nền chuyển động hoặc điều kiện gameplay khác.

Trong nguyên mẫu, có thể chọn “không chấp nhận cả bước nếu vi phạm”. Trong engine, có thể dùng trượt dọc vật cản. Hai chính sách tạo kết quả khác nhau; phải ghi rõ chính sách nào sở hữu vị trí cuối tick.

Nếu bộ tránh tính vận tốc A, nhưng bộ chuyển động thực tế chỉ thực hiện B do một collider, tick sau phải phản hồi B hoặc độ dời thật. Tiếp tục báo A làm mô hình dự đoán tưởng rằng xe đã đi xa hơn thực tế.

| Tầng | Đầu vào chính | Đầu ra | Không được tự kết luận |
| --- | --- | --- | --- |
| Miền và dữ liệu tuyến | Hình học đã chọn, profile, cửa/lớp | Miền đi được, cạnh nối, phiên bản | Xe đã di chuyển |
| Tìm đường | Điểm đầu, đích hợp lệ, bản đồ | Hành lang hoặc lý do thất bại | Đã tới đích gameplay |
| Bám đường và tránh cục bộ | Đường, snapshot láng giềng, tốc độ | Vận tốc đề xuất | Không thể xuyên vật cản trong mọi engine |
| Motor và gameplay | Đề xuất, collider, điều kiện tương tác | Độ dời thật và trạng thái | Một đường cũ vẫn còn hợp lệ |

### 2.5. Dòng dữ liệu một chiều, phản hồi có chủ đích

Sơ đồ dưới đây là hợp đồng thiết kế cho bài, không phải sơ đồ nội bộ của một engine cụ thể.

```mermaid
flowchart TD
    A["Yêu cầu giao hạt giống và mã đích"] --> B["Kiểm tra cảnh, profile và bản đồ sẵn sàng"]
    B --> C["Chiếu điểm trong giới hạn cho phép"]
    C --> D["Tìm hành lang theo phiên bản bản đồ"]
    D --> E{"Có đường hợp lệ?"}
    E -->|"Không"| F["Báo nguyên nhân hoặc chọn việc khác"]
    E -->|"Có"| G["Bám đường tạo vận tốc mong muốn"]
    G --> H["Snapshot cùng tick của các xe"]
    H --> I["Tránh cục bộ tạo đề xuất"]
    I --> J["Motor kiểm tra miền, va chạm và giới hạn"]
    J --> K["Commit vị trí cùng tick"]
    K --> L["Ghi độ dời thật và tiến độ"]
    L --> G
    L --> M{"Đến điểm phục vụ đúng điều kiện?"}
    M -->|"Có"| N["Gameplay xác nhận giao hàng"]
    M -->|"Chưa"| G
    J -->|"Từ chối nhiều lần"| O["Chẩn đoán kẹt, nhường lượt hoặc yêu cầu tuyến mới"]
    O --> D
```

Không đặt một mũi tên trực tiếp từ “tránh cục bộ” sang “đã giao hàng”. Xe đi qua gần bàn không đồng nghĩa bàn đó còn nhận hạt giống, cùng mã đối tượng và còn nằm trong tầm tương tác.

## 3. Từ sàn nhà kính đến miền đi được cho một profile

### 3.1. Tâm xe khác với vỏ xe

Giả sử một xe được mô hình hóa bằng hình tròn bán kính \(r=0,30\) đơn vị, còn vùng đệm mong muốn là \(m=0,05\). Tâm xe không thể chạy sát biên vật cản như một điểm không có kích thước.

Trong một hành lang thẳng rộng \(W\), điều kiện hình học tối thiểu để một xe tròn đi qua với đệm hai bên là:

\[
W \ge 2(r+m).
\]

Với số liệu này, cần ít nhất \(0,70\) đơn vị. Một cửa rộng \(0,60\) không trở nên đi được chỉ vì đặt ngưỡng tới waypoint lớn hơn.

Đây mới là điều kiện cho tiết diện thẳng đơn giản. Ở một góc cua hoặc đoạn cong, kiểm tra độ rộng cổng riêng lẻ chưa chứng minh toàn bộ thân xe quay hoặc đi qua được. Muốn một mặt điều hướng dùng cho profile cụ thể, dữ liệu miền phải đã xét kích thước và khả năng di chuyển của profile đó.

### 3.2. Hai hình ảnh tương đương để suy nghĩ

Có thể hình dung:

1. Giữ xe có kích thước, thu hẹp miền vị trí của tâm ra khỏi biên.
2. Giữ tâm xe như điểm, nới vật cản ra bằng bán kính và đệm thích hợp.

Với vật cản chữ nhật và xe tròn, nới cả bốn cạnh thành một AABB lớn hơn là phép xấp xỉ bảo thủ ở góc. Nó có thể loại một số đường tròn thực tế đi được, nhưng dễ kiểm tra trong ví dụ học tập. Không gọi đó là phép bù hình tròn chính xác.

Nếu cần xe hình hộp dài phải xoay trong lối hẹp, mô hình tâm cộng một bán kính có thể quá thô. Có thể phải chọn profile bảo thủ hơn, giới hạn chuyển động hoặc dùng biểu diễn khác. Chỉ đổi hình vẽ xe không đổi hợp đồng hình học.

### 3.3. Profile không phải một con số radius rời rạc

Một profile có thể gồm:

- Bao hình của tác nhân và khoảng hở.
- Loại bề mặt được dùng.
- Chiều cao rảnh, khả năng lên bậc hoặc độ dốc trong trò chơi 3D.
- Những liên kết đặc biệt được phép sử dụng.
- Đơn vị, tỉ lệ và phiên bản dữ liệu đã tạo.

Trong ví dụ có mã profile 'cart-small'. Bản đồ mẫu được **tác giả khai báo sẵn là miền tâm hợp lệ** cho bán kính tới \(0,50\) và đệm \(0,05\). Đây không phải lệnh yêu cầu chương trình JavaScript tự bake hình học. Xe lớn hơn bị trả 'PROFILE_MISMATCH'.

Đặt radius của bộ tránh lớn hơn không tự làm lại mặt đi được. Đặt radius nhỏ hơn cũng không tự mở một lối đã bị loại khỏi dữ liệu. Vì thế cần đặt tên rõ như 'bakedProfile', 'collisionRadius', 'avoidanceRadius', không gọi cả ba là 'radius' rồi cho rằng chúng được đồng bộ tự động.

### 3.4. Nối miền và những đường nối không có thật

Hai đa giác sát nhau trên hình không nhất thiết có cạnh nối sử dụng được:

- Chúng có thể ở hai tầng khác nhau.
- Chỉ chạm tại một đỉnh.
- Cửa nối đã đóng.
- Khoảng nối đủ cho xe nhỏ nhưng không đủ cho xe hiện tại.
- Được gán hai nhóm điều hướng không cho phép giao nhau.

Ở chiều ngược lại, khoảng cho phép nối cạnh quá rộng có thể sinh một kết nối qua khe mà thiết kế không muốn. Chẩn đoán phải nhìn dữ liệu cạnh và trạng thái cửa, không chỉ ảnh tô màu navmesh.

Với điểm trên cạnh chung, cần một quy tắc chọn miền nhất quán. Mã thực hành dùng thứ tự mã miền khi khoảng cách bằng nhau; đây là quy tắc xác định để bài dễ tái hiện, không phải lời khẳng định một điểm đúng ở cửa đóng có thể tùy ý chuyển phòng. Trong dự án thật, trạng thái “đang ở trên liên kết” hoặc miền hiện tại của motor có thể quan trọng hơn khoảng cách gần nhất.

### 3.5. Chuẩn bị dữ liệu có thể kiểm tra

Quy trình nhập dữ liệu nên cho phép trả lời: “Miền này dành cho loại xe nào, được tạo từ hình nào và ở phiên bản nào?” Một lỗi đơn vị lớn gấp 100 lần có thể làm mọi cổng nối đều sai mà thuật toán tìm đường vẫn chạy đúng.

Với một gian nhà kính nhỏ, trước hết làm bốn phép thử không có đám đông:

- Điểm trong phòng được nhận đúng.
- Điểm ngoài sàn bị từ chối hoặc được chiếu trong ngưỡng đã định.
- Hai phòng nối qua cửa mở có tuyến.
- Cùng hai phòng khi cửa đóng không dùng lại cạnh cũ.

Chỉ thêm xe thứ hai sau khi các kiểm tra này rõ ràng. Nếu một xe đơn đã không đi được tới bàn, thay tham số láng giềng không chữa đúng tầng.

## 4. Đích được yêu cầu, đích được chiếu và đích đã hoàn thành

### 4.1. Không biến phép chiếu gần nhất thành dịch chuyển tùy ý

Người chơi có thể chọn một điểm nằm ngoài miền tâm. Hệ thống có thể chiếu nó về điểm hợp lệ gần nhất, nhưng cần giới hạn khoảng cách và kiểm tra tuyến.

Trong bài, điểm yêu cầu '[12.1, 2]' có \(x=12,1\), \(y=2\). Biên miền ở \(x=12\), nên khoảng chiếu là \(0,10\). Với 'maxSnap=0.25', kết quả có thể chấp nhận, nhưng phải giữ cả 'requested' và 'final'.

Điểm '[14, 2]' cách biên 2 đơn vị bị trả 'OFF_MESH', không âm thầm kéo về bàn gần nhất. Điểm '[22, 2]' nằm trên một đảo miền G hợp lệ nhưng không có cạnh nối từ A bị trả 'UNREACHABLE'.

Ba kết quả đó giải thích ba việc khác nhau: cần sửa vị trí chọn, cần sửa kết nối hoặc có thể dùng đích đã điều chỉnh.

### 4.2. Một điểm gần không nhất thiết ở đúng tầng

Trong màn 3D có ban công, phép đo Euclid có thể chọn điểm trên tầng trên dù xe ở tầng dưới. Vì bài thực hành chỉ có mặt phẳng 2D, nó không giải quyết được vấn đề này.

Tích hợp thật cần thêm ngữ cảnh: bản đồ, tầng hoặc nhóm vùng được phép, kết nối tới điểm xuất phát và giới hạn chiếu phù hợp. Đừng tăng khoảng snap chỉ để làm biến mất thông báo lỗi; rất có thể đang chuyển một yêu cầu sai tầng thành một đường đi hợp lệ tới sai nơi.

### 4.3. Kết thúc danh sách điểm chưa phải tới mục tiêu

Tách ít nhất ba cờ:

- 'routeFinished': không còn điểm cần bám trong kết quả đường hiện tại.
- 'positionSatisfied': đang trong miền khoảng cách/độ cao phù hợp với đích đã thỏa thuận.
- 'taskCompleted': gameplay đã chấp nhận thao tác tại đúng đối tượng.

Một API có thể trả đường tới điểm gần nhất trên miền mà không tới đích người dùng ban đầu. Một đoạn đường cũng có thể bị cắt theo giới hạn tìm kiếm. Nếu chỉ nghe “finished” rồi cộng điểm giao hàng, xe sẽ được tính thành công ở sai bàn.

Nên lưu 'targetId', 'targetGeneration', 'requestId', 'sceneEpoch', 'mapVersion' và đích điều hướng được chấp nhận. Không nhất thiết mọi nguyên mẫu cần đủ sáu trường; điều quan trọng là dùng một khóa chứng minh kết quả còn thuộc đúng yêu cầu.

### 4.4. Hợp đồng trạng thái nhỏ nhưng có nghĩa

| Trạng thái mẫu | Ý nghĩa trong bài | Cách phản hồi phù hợp |
| --- | --- | --- |
| WAITING_MAP | Chưa được phép hỏi dữ liệu tuyến mới | Chờ sự kiện sẵn sàng, giữ yêu cầu có mã |
| PROFILE_MISMATCH | Miền không phục vụ profile này | Đổi profile hợp lệ hoặc dữ liệu, không giảm collider lén |
| OFF_MESH | Điểm đầu/đích lệch quá ngưỡng chiếu | Giữ vị trí, báo lựa chọn không hợp lệ |
| UNREACHABLE | Hai miền không có đường trong snapshot | Chọn nhiệm vụ khác hoặc chờ thay đổi topology |
| FOLLOWING | Có tuyến hiện hành và còn tiến độ | Tạo vận tốc mong muốn |
| LOCAL_WAIT | Tuyến còn hợp lệ nhưng đang nhường chỗ | Giữ tuyến, theo dõi tiến độ và thời hạn |
| ARRIVED_POSITION | Đã đạt vị trí điều hướng đã thống nhất | Yêu cầu gameplay kiểm tra tương tác |
| STALE_RESULT | Kết quả thuộc yêu cầu hoặc bản đồ cũ | Bỏ kết quả, không commit |

Đây là bộ tên do bài đề xuất. Không trộn chúng với enum của Godot rồi giả định engine đã phân loại hết lý do thay ứng dụng.

## 5. Hành lang đa giác, portal và bộ bám đường

### 5.1. Chuỗi miền chưa phải đường ngắn nhất

Giả sử có chuỗi A → B → C. Đồ thị cho biết đi qua B, nhưng chưa quyết định các vị trí trên cạnh nối. Một cách học dễ kiểm tra là đi qua trung điểm mỗi portal. Đường luôn có thể gãy khúc không cần thiết.

Những kỹ thuật làm thẳng hành lang chọn các điểm khác để giảm góc ngoặt trong miền cho phép. Không được nối thẳng điểm đầu và đích chỉ vì hai đầu đều nằm trên navmesh: đoạn giữa có thể xuyên qua phần không đi được.

Mã trong bài cố ý dùng trung điểm và BFS. Vì cạnh có độ dài hình học khác nhau, BFS chỉ chọn ít cạnh nhất theo thứ tự đã cho, **không chứng minh tối ưu khoảng cách**. Hai thiết kế này giữ phần tìm tuyến đủ nhỏ để tập trung vào hợp đồng tránh cục bộ.

Khi chuyển sang thuật toán có trọng số, độ dài, chi phí vùng và heuristic phải dùng cùng nghĩa. Một tuyến ít polygon không mặc nhiên nhanh hơn tuyến nhiều polygon.

### 5.2. Chọn điểm bám có ngân sách chuyển động

Bộ bám đường cần biết khi nào đi tiếp sang waypoint sau. Chọn ngưỡng quá bé so với tốc độ mỗi tick có thể gây quay lại; chọn quá lớn ở góc cửa có thể cắt qua biên.

Một mô hình học tập xác định hơn là cấp ngân sách độ dài \(b=v_{\max}\Delta t\), dùng hết từng đoạn và chuyển sang đoạn kế tiếp khi đã tới đúng điểm. Với tuyến thẳng dài 8, ngân sách 20 đưa xe đến cuối, còn dư 12; không để xe đi xuyên quá đích.

Đó là hành vi của hàm 'consume' trong chương trình. Nó không kiểm tra va chạm; chỉ dùng khi các đoạn đã được phê duyệt và khi chủ sở hữu biết chưa hoàn thành. Sau khi 'finished=true', không gọi lại nó với chỉ số bằng chiều dài mảng. Motor thật cần bám dựa trên vị trí thực, không chỉ tiến chỉ số theo vận tốc đã định.

### 5.3. Vận tốc mong muốn và phanh tại đích

Với vị trí \(p\), điểm bám \(q\), tốc độ tối đa \(s\), bước \(\Delta t>0\):

\[
d=q-p,\qquad
v_{\mathrm{pref}}=
\begin{cases}
0 & \|d\|=0,\\
\frac{d}{\|d\|}\min(s,\|d\|/\Delta t) & \text{còn lại}.
\end{cases}
\]

Giới hạn \(\|d\|/\Delta t\) tránh đi quá một điểm trên đoạn thẳng khi motor nhận vận tốc ngay. Nếu motor có giới hạn tăng tốc hoặc quán tính, công thức này chưa đảm bảo dừng tại đích; cần một bộ điều khiển phù hợp hơn và phản hồi độ dời thực.

Không nhân \(\Delta t\) hai lần. Vận tốc có đơn vị quãng đường/giây; độ dời là vận tốc nhân dt. Một API engine nhận vận tốc không nên nhận độ dời đã nhân dt rồi lại tích phân lần nữa.

### 5.4. Sai lệch khỏi hành lang

Một xe có thể bị lệch do tránh nhau, va chạm hoặc thay đổi sàn. Nếu sai lệch nhỏ, bộ bám có thể chiếu tiến độ lên hành lang hiện tại. Nếu đã sang vùng không còn phù hợp, tìm lại đường từ vị trí thật có thể hợp lý.

Không tăng chỉ số đường theo mọi waypoint gần bất kể thứ tự. Xe ở gần hai đoạn hành lang song song có thể nhảy sang đoạn phía sau tường. Tìm tiến độ cần ràng buộc trên phần corridor hiện hành và kiểm tra hợp lệ, không chỉ “điểm nào gần nhất trong toàn bộ danh sách”.

## 6. Tránh cục bộ: dự đoán ngắn hạn không phải bảo đảm đến đích

### 6.1. Từ vị trí tới chuyển động tương đối

Xét hai hình tròn trong trò chơi, vị trí \(p_a,p_b\), vận tốc giữ không đổi \(v_a,v_b\) trên khoảng dự đoán \([0,T]\).

Đặt:

\[
p=p_b-p_a,\quad w=v_b-v_a,\quad
R=r_a+r_b+m.
\]

Khoảng cách giữa hai tâm tại thời điểm \(t\) là \(\|p+wt\|\). Nếu \(w\ne0\), thời điểm gần nhất trên đoạn dự đoán được tìm bằng:

\[
t_*=\operatorname{clamp}\left(-\frac{p\cdot w}{w\cdot w},0,T\right).
\]

Nếu \(w=0\), khoảng cách không đổi và có thể lấy \(t_*=0\). Đề xuất vi phạm mô hình nếu \(\|p+wt_*\|<R\).

Đây là phép kiểm tra cho vận tốc thẳng không đổi trong khoảng hữu hạn. Nó không tự xử lý gia tốc, các hình phức tạp, mạng trễ hay tác nhân tự đổi ý giữa khoảng đó. Ghi giả định giúp ta biết khi nào một kết quả đúng về số học nhưng không đúng với chuyển động thật.

### 6.2. Ví dụ không thể chỉ kiểm tra hai đầu

Hai xe bắt đầu tại '[-1, 0]' và '[1, 0]', lần lượt đi với '[1, 0]' và '[-1, 0]' trong 1 giây. Đầu khoảng cách bằng 2; cuối khoảng chúng trùng nhau. Nếu bước là 2 giây, hai xe đã đổi bên và khoảng cuối lại là 2.

Vì thế chỉ kiểm tra đầu/cuối sẽ bỏ sót đi xuyên giữa tick. Với công thức tương đối, khoảng cách nhỏ nhất vẫn là 0. Chương trình dùng phép kiểm tra trên toàn đoạn cho từng cặp đề xuất đã commit, không chỉ quan sát ảnh ở cuối tick.

### 6.3. Vận tốc láng giềng là ước lượng của snapshot

Một bộ chọn ứng viên đơn giản có thể thử hướng ưu tiên, các hướng lệch cố định, nửa tốc độ và dừng. Mỗi ứng viên bị loại nếu dự đoán vi phạm khoảng cách với láng giềng đang giữ vận tốc snapshot. Sau đó chọn ứng viên còn lại gần vận tốc ưu tiên nhất.

Hai xe cùng làm vậy có thể cùng chọn một hướng mà mỗi xe tưởng hợp lệ theo vận tốc cũ của xe kia. Vì vậy mẫu ở bài **không nhận là ORCA hoặc RVO**, và không coi từng ứng viên qua kiểm tra riêng là bằng chứng an toàn của toàn bộ bước đồng thời.

Để minh họa lỗ hổng này, motor mẫu kiểm tra lại tất cả đề xuất thật của tick. Khi có một xung đột, nó giữ nguyên cả nhóm. Cách từ chối cả nhóm bảo thủ và không phù hợp để dùng nguyên xi cho đám đông lớn, nhưng làm rõ ranh giới giữa “dự đoán” và “commit”.

### 6.4. Đệm đôi hay đệm một lần?

Cần quy ước cụ thể. Mã dùng:

- Giữa hai xe: tổng bán kính cộng **một** 'world.margin'.
- Xe với vật cản tĩnh: nới vật cản bằng bán kính xe cộng margin.
- Cổng nối: độ rộng tối thiểu bằng hai lần bán kính cộng margin trong ngoặc.

Các quy ước này phục vụ những kiểm tra khác nhau, không thể nhìn cùng tên margin rồi cộng lần nữa ở mọi tầng. Khi chuyển vào một thư viện, hãy xác định radius là thân xe, thân cộng đệm hay khoảng nhận biết; không chồng ba khoảng đệm làm cửa rộng trở thành không đi được.

### 6.5. Tránh nhau không giải quyết mọi bế tắc

Hai xe trong lối chỉ đủ một xe đi qua có thể đều dừng. Tăng số hướng ứng viên không làm lối rộng hơn. Cần một chính sách gameplay, chẳng hạn:

1. Giữ quyền sử dụng đoạn hẹp cho một xe.
2. Cho xe còn lại chờ ở vị trí đệm được thiết kế sẵn.
3. Nhả quyền khi xe đầu đã ra khỏi đoạn.
4. Hủy quyền khi xe biến mất hoặc yêu cầu hết hạn.
5. Chọn lượt theo quy tắc có tuổi chờ để không bỏ đói xe nào.

Đây là điều phối tài nguyên trong một trò chơi, không phải thay thế bộ tránh. Nếu tất cả xe cùng ưu tiên tối đa, chưa hề có thứ tự nhường lượt hữu ích.

Một trạng thái đứng yên cũng có thể là thành công: xe đã ở bàn phục vụ, đang chờ cửa mở đúng luật hoặc đang nhường người chơi. Đừng quy mọi vận tốc 0 thành lỗi AI.

### 6.6. Thời gian dự đoán và số láng giềng

Thời gian dự đoán lớn hơn nhìn xa hơn theo mô hình nhưng cũng có thể làm xe quá thận trọng. Ít láng giềng hơn giảm công việc nhưng có thể bỏ qua tương tác quan trọng. Không có một bộ số “chuẩn cho mọi game”.

Trong nguyên mẫu, đo riêng số ứng viên, số cặp đã xét, số bước bị từ chối và thời gian chờ có lý do. Những đại lượng đếm này không phải thời gian CPU. Chỉ khi chạy trên thiết bị và engine cụ thể mới có thể báo hiệu năng thực.

Phạm vi bài JavaScript rất nhỏ: 2 xe, mọi cặp được xét, 13 ứng viên mỗi xe. Việc chương trình chạy được không dự báo tải của một cảnh 500 xe có hoạt ảnh và vật lý.

## 7. Ví dụ hoàn chỉnh: xe hạt giống trong nhà kính nhiều gian

**Sản phẩm đầu-cuối:** dùng dữ kiện mục 7.1 và sân riêng ở mục 7.4 để chạy nguyên chương trình mục 8; nộp kết quả JSON, các assertion và giải thích thiết kế mục 7.3. Nghiệm thu gồm tuyến ABC dài 8 khi mở cửa, đường vòng ADEFC dài khoảng 13,656854 khi đóng AB, UNREACHABLE khi mất cả hai lối ra A, cùng một đề xuất đồng thời bị từ chối bằng PAIR_CONFLICT. Kết quả chuẩn ở mục 8.3 chỉ xác nhận hai mô hình đã nêu, không xác nhận đã ghép chúng thành hệ điều hướng engine.

### 7.1. Dữ kiện đầu vào

Bản đồ học tập có bảy miền tâm hình chữ nhật trong mặt phẳng trò chơi. Tọa độ dưới đây là tọa độ **miền tâm đã được tác giả chuẩn bị cho profile**, không phải mép collider thô của gian phòng.

| Miền | Khoảng x | Khoảng y | Vai trò |
| --- | --- | --- | --- |
| A | 0 đến 4 | 0 đến 4 | Vị trí xuất phát |
| B | 4 đến 8 | 0 đến 4 | Lối ngắn |
| C | 8 đến 12 | 0 đến 4 | Bàn giao hạt giống |
| D | 0 đến 4 | 4 đến 8 | Đầu đường vòng |
| E | 4 đến 8 | 4 đến 8 | Giữa đường vòng |
| F | 8 đến 12 | 4 đến 8 | Cuối đường vòng |
| G | 20 đến 24 | 0 đến 4 | Đảo không kết nối |

Có sáu portal hai chiều: AB, BC, AD, DE, EF và FC. Độ rộng khai báo ban đầu đều bằng 2 đơn vị trò chơi. Tọa độ trung điểm lần lượt là [4,2], [8,2], [2,4], [4,6], [8,6], [10,4].

Điểm đầu là [2,2], đích yêu cầu [10,2]. Xe có bán kính 0,30; đệm 0,05; ngưỡng snap 0,25. Bản đồ mang phiên bản 1 và profile 'cart-small', phục vụ bán kính không quá 0,50 với đúng đệm đã công bố.

Bộ kiểm tra độ rộng portal là một điều kiện bổ sung. **Nó không thay thế chứng minh miền tâm phù hợp với thân xe**. Ví dụ này nhận các hình chữ nhật làm dữ liệu đáng tin do tác giả soạn, không tính bù hình học tổng quát từ level. Nếu người học tự thay hình miền hoặc thêm lỗ bên trong, phải xét lại tính lồi, portal và tính hợp lệ của mọi đoạn.

### 7.2. Đầu ra cần kiểm tra

Lần đầu, tuyến là A → B → C, qua hai trung điểm nằm trên đường thẳng y=2. Tổng chiều dài từ [2,2] tới [10,2] là 8.

Khi đóng AB và tăng phiên bản bản đồ, tuyến mới là A → D → E → F → C. Các đoạn có độ dài 2, \(\sqrt8\), 4, \(\sqrt8\), 2. Tổng là:

\[
8+4\sqrt2 \approx 13,656854.
\]

Khi đóng thêm AD, A không còn cạnh đi ra trong đồ thị mẫu, nên kết quả là 'UNREACHABLE'. Đó không phải lỗi tránh cục bộ; không có láng giềng nào trong thí nghiệm này.

Khi chỉ thu hẹp AB còn 0,60 nhưng vẫn mở AD, xe phải dùng đường vòng, vì \(0,60<0,70\). Nếu tăng radius vượt 0,50, không dùng kết quả đường: profile không còn phù hợp.

### 7.3. Vì sao chọn các quyết định này?

**Giữ kết quả đường có phiên bản.** Sau khi đóng AB, dữ liệu đường cũ vẫn là một mảng tọa độ hợp lệ về kiểu, nhưng không còn hợp lệ về nghĩa. Hàm 'isCurrent' thể hiện kiểm tra phiên bản/profile trước khi tái sử dụng.

**Không đồng nhất đảo G với điểm ngoài mesh.** G nằm trong miền hình học, nhưng không nối với A. Điều này buộc giao diện phân biệt lỗi định vị đích và lỗi kết nối.

**Giữ requested bên cạnh final.** Điểm [12.1,2] được chiếu về [12,2]; không xóa bằng chứng đã điều chỉnh yêu cầu. Điều kiện gameplay cuối tuyến vẫn cần dùng mục tiêu đã thỏa thuận.

**Dùng BFS và trung điểm có giới hạn được nêu rõ.** Bài chứng minh được tuyến mẫu và các trạng thái biên mà không che giấu một thư viện tìm đường. Nó không tuyên bố tìm tuyến ngắn nhất trên navmesh tùy ý.

**Tách hai thí nghiệm.** Phần route kiểm tra miền và đồ thị. Phần tránh cục bộ kiểm tra hai hình tròn trong một sân hình chữ nhật khác. Chương trình không giả vờ đã ghép một bộ navmesh sản xuất với motor vật lý đầy đủ.

**Kiểm tra commit đồng thời.** Một bộ chọn vận tốc nhìn snapshot chỉ là dự đoán. Thử cố ý đề xuất hai vận tốc xung đột để motor độc lập từ chối giúp lỗi không bị ẩn sau đường đi đẹp.

### 7.4. Sân kiểm tra tránh cục bộ

Sân riêng có biên thế giới từ x=-5 đến 5 và y=-3 đến 3 trước khi xét bán kính thân. Một vật cản chữ nhật đứng yên có AABB [-0.25,1.3,0.25,2.0]. Xe không được đi vào AABB đã nới bằng bán kính cộng margin.

Hai xe bán kính 0,30 bắt đầu tại [-2,0] và [2,0], cùng tốc độ tối đa 1. Chúng muốn đổi chỗ. Bước thời gian 0,1 giây, tầm dự đoán 0,8 giây, tổng cộng 120 tick. Mọi vận tốc được tính từ cùng snapshot trước khi commit.

Một ca riêng bắt đầu tại [-0.8,0] và [0.8,0], ép đề xuất [1,0] và [-1,0] trong 1 giây. Hai tâm sẽ gặp nhau giữa tick; motor phải trả 'PAIR_CONFLICT' và giữ nguyên cả hai vị trí.

Trạng thái chồng lấn ngay từ đầu bị từ chối, không được mô tả là bộ tránh đã tự sửa được. Một thuật toán giải xuyên lấn cần hợp đồng riêng; “đứng yên” không chữa một trạng thái đầu đã vi phạm.

### 7.5. Cách đọc một lần thành công

Kết quả hai xe đổi chỗ được trong sân rộng chỉ xác nhận ca cụ thể với bộ ứng viên đã cho. Không suy ra mọi đám đông đều hết bế tắc, có thể bỏ collider, horizon càng lớn càng tốt hoặc mô hình có cùng tính chất toán học với ORCA.

Thực hành tốt là giữ cả ca thành công và ca cố ý bị motor từ chối. Nếu chỉ quay lại đoạn video hai xe tránh nhau đẹp nhất, học viên không thấy được giới hạn quan trọng nhất của hệ thống.

## 8. Chương trình thực hành tự chứa

### 8.1. Phạm vi và cách chạy

Sao chép toàn bộ block JavaScript dưới đây vào một tệp, chẳng hạn 'navmesh-local-demo.cjs', rồi chạy bằng Node.js có module chuẩn 'node:assert/strict'. Không cần gói ngoài, kết nối mạng hay tài nguyên âm thanh/hình ảnh.

Chương trình có hai mô hình **riêng**:

1. Một đồ thị portal trên các miền lồi do bài khai báo sẵn. Nó chiếu điểm trong giới hạn, lọc profile/cửa/độ rộng và tạo polyline qua trung điểm.
2. Một bộ chọn ứng viên vận tốc cho sân phẳng, cùng bộ commit kiểm tra biên chữ nhật, vật cản AABB bảo thủ và khoảng cách cặp trong cả tick.

Không có bước bake từ tam giác, funnel, bộ vật lý 3D, xử lý bậc thềm hay liên kết nhảy. Không có cơ chế đảm bảo tính sống, tức bảo đảm mọi xe cuối cùng đều tới đích. Việc đóng băng cả nhóm khi một đề xuất vi phạm là lựa chọn minh họa, không phải kiến trúc đám đông khuyến nghị.

Dữ liệu map, rectangle và portal là dữ liệu hằng đáng tin trong bài. Các hàm kiểm tra một số biên số học quan trọng, nhưng không phải một bộ kiểm định đầy đủ cho file level không đáng tin. Chẳng hạn muốn nạp AABB do bên ngoài cung cấp, cần kiểm tra thứ tự min/max, hữu hạn, tính lồi và quan hệ portal một cách riêng.

Chương trình dùng số thực JavaScript. Các phép so sánh có dung sai nhỏ nhằm xử lý sai số của ca mẫu; chúng không làm cho hai triển khai khác engine hoặc khác nền tảng tự có cùng replay.

### 8.2. Mã JavaScript

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, message) { checks++; assert.ok(value, message); }
function near(a, b, eps = 1e-9) { ok(Math.abs(a - b) <= eps, a + " != " + b); }
function throws(fn) { checks++; assert.throws(fn); }
const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1]],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1]],
  mul: (a, s) => [a[0] * s, a[1] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1],
  len: a => Math.hypot(a[0], a[1])
};
function number(x) { return typeof x === "number" && Number.isFinite(x); }
function vector(v) {
  if (!Array.isArray(v) || v.length !== 2 || !v.every(number)) {
    throw Error("finite vec2 required");
  }
}
function positive(x, name) {
  if (!number(x) || x <= 0) throw Error(name);
}
function clamp(x, lo, hi) { return Math.max(lo, Math.min(hi, x)); }
function distance(a, b) { return V.len(V.sub(a, b)); }
function rectPoint(p, r) {
  return [clamp(p[0], r[0], r[2]), clamp(p[1], r[1], r[3])];
}
function inside(p, r) {
  return p[0] >= r[0] && p[0] <= r[2] &&
         p[1] >= r[1] && p[1] <= r[3];
}
function makeMap() {
  // Authored center-domain cells for one teaching profile, not raw level geometry.
  const cells = new Map([
    ["A", [0, 0, 4, 4]], ["B", [4, 0, 8, 4]],
    ["C", [8, 0, 12, 4]], ["D", [0, 4, 4, 8]],
    ["E", [4, 4, 8, 8]], ["F", [8, 4, 12, 8]],
    ["G", [20, 0, 24, 4]]
  ]);
  const portals = [
    ["AB", "A", "B", [4, 2], 2],
    ["BC", "B", "C", [8, 2], 2],
    ["AD", "A", "D", [2, 4], 2],
    ["DE", "D", "E", [4, 6], 2],
    ["EF", "E", "F", [8, 6], 2],
    ["FC", "F", "C", [10, 4], 2]
  ].map(([id, a, b, mid, width]) => ({ id, a, b, mid, width }));
  return { version: 1, profile: "cart-small", maxRadius: 0.5,
    bakedMargin: 0.05, cells, portals, closed: new Set() };
}
function project(map, p) {
  vector(p);
  let best = null;
  for (const [cell, bounds] of map.cells) {
    const point = rectPoint(p, bounds), gap = distance(p, point);
    if (!best || gap < best.gap ||
        (gap === best.gap && cell < best.cell)) best = { cell, point, gap };
  }
  return best;
}
function route(map, start, requested, options = {}) {
  vector(start); vector(requested);
  const { radius = 0.3, margin = 0.05, maxSnap = 0.25 } = options;
  positive(radius, "radius");
  if (!number(margin) || Math.abs(margin - map.bakedMargin) > 1e-12 ||
      !number(maxSnap) || maxSnap < 0) throw Error("profile options");
  const base = { mapVersion: map.version, profile: map.profile,
    requested: [...requested], status: "UNREACHABLE", cells: [], points: [] };
  if (radius > map.maxRadius) return { ...base, status: "PROFILE_MISMATCH" };
  const s = project(map, start), g = project(map, requested);
  if (!s || !g || s.gap > maxSnap || g.gap > maxSnap) {
    return { ...base, status: "OFF_MESH" };
  }
  const queue = [s.cell], prev = new Map([[s.cell, null]]);
  const via = new Map(), required = 2 * (radius + margin);
  for (let head = 0; head < queue.length; head++) {
    const from = queue[head];
    if (from === g.cell) break;
    for (const p of map.portals) {
      if (map.closed.has(p.id) || p.width + 1e-12 < required) continue;
      const to = p.a === from ? p.b : p.b === from ? p.a : null;
      if (to === null || prev.has(to)) continue;
      prev.set(to, from); via.set(to, p); queue.push(to);
    }
  }
  if (!prev.has(g.cell)) return { ...base, final: s.point };
  const cells = [], portals = [];
  for (let c = g.cell; c !== null; c = prev.get(c)) {
    cells.push(c);
    if (via.has(c)) portals.push(via.get(c));
  }
  cells.reverse(); portals.reverse();
  return { ...base, status: "READY", cells,
    points: [s.point, ...portals.map(p => [...p.mid]), g.point],
    final: [...g.point], snapped: g.gap > 0, startSnap: s.gap };
}
function routeLength(r) {
  let sum = 0;
  for (let i = 1; i < r.points.length; i++) sum += distance(r.points[i-1], r.points[i]);
  return sum;
}
function isCurrent(r, map) {
  return r.mapVersion === map.version && r.profile === map.profile;
}
function seek(p, goal, maxSpeed, dt) {
  vector(p); vector(goal); positive(maxSpeed, "maxSpeed"); positive(dt, "dt");
  const delta = V.sub(goal, p), len = V.len(delta);
  return len === 0 ? [0, 0] : V.mul(delta, Math.min(maxSpeed, len / dt) / len);
}
function consume(points, index, p, budget) {
  // Teaching follower only: no physics. Every segment already approved by route.
  if (!Array.isArray(points) || !Number.isSafeInteger(index) ||
      index < 0 || index >= points.length ||
      !number(budget) || budget < 0) throw Error("follower inputs");
  vector(p);
  let pos = [...p], next = index, left = budget;
  while (next < points.length) {
    vector(points[next]);
    const delta = V.sub(points[next], pos), len = V.len(delta);
    if (len <= 1e-10) { pos = [...points[next++]]; continue; }
    if (left < len) { pos = V.add(pos, V.mul(delta, left / len)); left = 0; break; }
    pos = [...points[next++]]; left -= len;
  }
  return { pos, next, finished: next === points.length, unused: left };
}
function minSeparation(aPos, aVel, bPos, bVel, seconds) {
  positive(seconds, "seconds");
  const p = V.sub(bPos, aPos), w = V.sub(bVel, aVel);
  const ww = V.dot(w, w);
  const t = ww < 1e-20 ? 0 : clamp(-V.dot(p, w) / ww, 0, seconds);
  return V.len(V.add(p, V.mul(w, t)));
}
function segmentHitsRect(a, b, rect) {
  // Closed AABB, slab test. Touch counts as blocked.
  let lo = 0, hi = 1;
  for (let axis = 0; axis < 2; axis++) {
    const d = b[axis] - a[axis];
    if (Math.abs(d) < 1e-12) {
      if (a[axis] < rect[axis] || a[axis] > rect[axis + 2]) return false;
    } else {
      const t1 = (rect[axis] - a[axis]) / d;
      const t2 = (rect[axis + 2] - a[axis]) / d;
      lo = Math.max(lo, Math.min(t1, t2));
      hi = Math.min(hi, Math.max(t1, t2));
      if (lo > hi) return false;
    }
  }
  return true;
}
function worldClear(agent, velocity, dt, world) {
  const r = agent.radius + world.margin, p = agent.pos;
  const next = V.add(p, V.mul(velocity, dt));
  const box = [world.bounds[0] + r, world.bounds[1] + r,
    world.bounds[2] - r, world.bounds[3] - r];
  if (!inside(p, box) || !inside(next, box)) return false;
  for (const o of world.obstacles) {
    const expanded = [o[0] - r, o[1] - r, o[2] + r, o[3] + r];
    if (segmentHitsRect(p, next, expanded)) return false;
  }
  return true;
}
function validateAgents(agents, world) {
  const ids = new Set();
  for (const a of agents) {
    if (typeof a.id !== "string" || !a.id || ids.has(a.id)) throw Error("agent id");
    ids.add(a.id); vector(a.pos); vector(a.vel);
    positive(a.radius, "radius"); positive(a.maxSpeed, "maxSpeed");
    if (!worldClear(a, [0, 0], 1, world)) throw Error("invalid initial world placement");
  }
  for (let i = 0; i < agents.length; i++) for (let j = i+1; j < agents.length; j++) {
    const need = agents[i].radius + agents[j].radius + world.margin;
    if (distance(agents[i].pos, agents[j].pos) + 1e-10 < need) {
      throw Error("initial overlap");
    }
  }
}
function chooseVelocity(agent, preferred, snapshot, dt, horizon, world) {
  vector(preferred); positive(dt, "dt"); positive(horizon, "horizon");
  if (V.len(preferred) > agent.maxSpeed + 1e-10) throw Error("preferred speed");
  const angles = [0, Math.PI/4, -Math.PI/4, Math.PI/2, -Math.PI/2, Math.PI];
  const candidates = [];
  for (const scale of [1, 0.5]) for (const angle of angles) {
    const c = Math.cos(angle), s = Math.sin(angle);
    candidates.push(V.mul([
      c * preferred[0] - s * preferred[1],
      s * preferred[0] + c * preferred[1]
    ], scale));
  }
  candidates.push([0, 0]);
  let best = null, bestScore = Infinity;
  for (const v of candidates) {
    // This hard-world test is an injected motor query, not a property of avoidance.
    if (!worldClear(agent, v, dt, world)) continue;
    let clear = true;
    for (const other of snapshot) {
      if (other.id === agent.id) continue;
      const need = agent.radius + other.radius + world.margin;
      if (minSeparation(agent.pos, v, other.pos, other.vel, horizon) + 1e-10 < need) {
        clear = false; break;
      }
    }
    if (!clear) continue;
    const delta = V.sub(v, preferred), score = V.dot(delta, delta);
    if (score < bestScore - 1e-12) { best = v; bestScore = score; }
  }
  return { velocity: best || [0, 0], found: best !== null };
}
function commitStep(agents, proposed, dt, world) {
  // Independent final check of all actual proposals, not old neighbor velocities.
  positive(dt, "dt"); validateAgents(agents, world);
  if (proposed.length !== agents.length) throw Error("proposal count");
  let rejection = null;
  for (let i = 0; i < agents.length; i++) {
    vector(proposed[i]);
    if (V.len(proposed[i]) > agents[i].maxSpeed + 1e-10 ||
        !worldClear(agents[i], proposed[i], dt, world)) rejection = "WORLD_OR_SPEED";
  }
  for (let i = 0; i < agents.length; i++) for (let j = i+1; j < agents.length; j++) {
    const need = agents[i].radius + agents[j].radius + world.margin;
    if (minSeparation(agents[i].pos, proposed[i], agents[j].pos, proposed[j], dt)
        + 1e-10 < need) rejection = "PAIR_CONFLICT";
  }
  // If valid initial state, freezing every cart preserves it for this toy tick.
  const actual = rejection ? agents.map(() => [0, 0]) : proposed;
  const moved = agents.map((a, i) => ({
    ...a, pos: V.add(a.pos, V.mul(actual[i], dt)), vel: [...actual[i]]
  }));
  return { agents: moved, rejection };
}
const map = makeMap();
const direct = route(map, [2, 2], [10, 2]);
ok(direct.status === "READY"); ok(direct.cells.join("") === "ABC");
near(routeLength(direct), 8);
const sampled = route(map, [2, 2], [12.1, 2]);
ok(sampled.status === "READY" && sampled.snapped);
near(sampled.final[0], 12); near(sampled.requested[0], 12.1);
ok(route(map, [2, 2], [14, 2]).status === "OFF_MESH");
ok(route(map, [2, 2], [22, 2]).status === "UNREACHABLE");
ok(route(map, [2, 2], [10, 2], { radius: 0.6 }).status === "PROFILE_MISMATCH");
map.closed.add("AB"); map.version++;
ok(!isCurrent(direct, map));
const detour = route(map, [2, 2], [10, 2]);
ok(detour.cells.join("") === "ADEFC");
near(routeLength(detour), 8 + 4 * Math.SQRT2);
map.closed.add("AD"); map.version++;
ok(route(map, [2, 2], [10, 2]).status === "UNREACHABLE");
const narrow = makeMap(); narrow.portals[0].width = 0.6;
ok(route(narrow, [2, 2], [10, 2]).cells.join("") === "ADEFC");
throws(() => route(map, [NaN, 0], [10, 2]));
throws(() => route(map, [2, 2], [10, 2], { margin: -1 }));
throws(() => route(map, [2, 2], [10, 2], { margin: 0.06 }));
const followed = consume(direct.points, 1, [2, 2], 20);
ok(followed.finished); near(followed.pos[0], 10); near(followed.unused, 12);
for (let k = 1; k <= 100; k++) {
  const f = consume(direct.points, 1, [2, 2], k / 10);
  near(f.pos[0], Math.min(2 + k/10, 10)); near(f.pos[1], 2);
}
const world = { bounds: [-5, -3, 5, 3], margin: 0.05,
  obstacles: [[-0.25, 1.3, 0.25, 2.0]] };
function cart(id, pos) { return { id, pos, vel: [0, 0], radius: 0.3, maxSpeed: 1 }; }
const conflict = [cart("a", [-0.8, 0]), cart("b", [0.8, 0])];
const guarded = commitStep(conflict, [[1, 0], [-1, 0]], 1, world);
ok(guarded.rejection === "PAIR_CONFLICT");
near(guarded.agents[0].pos[0], -0.8); near(guarded.agents[1].pos[0], 0.8);
near(minSeparation([-1, 0], [1, 0], [1, 0], [-1, 0], 1), 0);
ok(segmentHitsRect([-2, 1.5], [2, 1.5], [-0.25, 1.3, 0.25, 2]));
ok(!segmentHitsRect([-2, 0], [2, 0], [-0.25, 1.3, 0.25, 2]));
throws(() => commitStep([cart("x", [0, 0]), cart("x", [2, 0])], [[0,0],[0,0]], 1, world));
throws(() => commitStep([cart("a", [0, 0]), cart("b", [0.2, 0])], [[0,0],[0,0]], 1, world));
let agents = [cart("a", [-2, 0]), cart("b", [2, 0])], rejected = 0;
const goals = [[2, 0], [-2, 0]];
for (let tick = 0; tick < 120; tick++) {
  const snapshot = agents.map(a => ({ ...a, pos: [...a.pos], vel: [...a.vel] }));
  const proposed = snapshot.map((a, i) => chooseVelocity(
    a, seek(a.pos, goals[i], a.maxSpeed, 0.1), snapshot, 0.1, 0.8, world
  ).velocity);
  const result = commitStep(snapshot, proposed, 0.1, world);
  if (result.rejection) rejected++;
  agents = result.agents;
  validateAgents(agents, world);
  near(agents[0].radius, 0.3);
  ok(distance(agents[0].pos, agents[1].pos) + 1e-10 >= 0.65);
  for (const a of agents) {
    ok(V.len(a.vel) <= 1 + 1e-10);
    ok(worldClear(a, [0, 0], 1, world));
  }
}
// Reproducible geometry checks: reciprocal relative motion yields same minimum.
for (let i = 0; i < 1000; i++) {
  const p = [Math.sin(i) * 3, Math.cos(i * 0.7)];
  const q = [Math.cos(i * 0.3) * 2, Math.sin(i * 0.2)];
  const u = [Math.sin(i * 0.1), Math.cos(i * 0.11)];
  const v = [Math.cos(i * 0.13), Math.sin(i * 0.17)];
  near(minSeparation(p, u, q, v, 0.7), minSeparation(q, v, p, u, 0.7), 1e-8);
}
console.log(JSON.stringify({
  directCells: direct.cells, directLength: routeLength(direct),
  detourCells: detour.cells, detourLength: Number(routeLength(detour).toFixed(6)),
  unreachableIsland: route(makeMap(), [2,2], [22,2]).status,
  pairGuard: guarded.rejection,
  finalDistance: Number(distance(agents[0].pos, agents[1].pos).toFixed(6)),
  rejectedTicks: rejected, checks
}, null, 2));
```

### 8.3. Kết quả tham chiếu

Khi chạy nguyên trạng bằng Node.js, phần in cuối có dạng:

```json
{
  "directCells": ["A", "B", "C"],
  "directLength": 8,
  "detourCells": ["A", "D", "E", "F", "C"],
  "detourLength": 13.656854,
  "unreachableIsland": "UNREACHABLE",
  "pairGuard": "PAIR_CONFLICT",
  "finalDistance": 4,
  "rejectedTicks": 0,
  "checks": 1948
}
```

Các assertion không chỉ đếm ca đường thuận. Chúng còn kiểm tra:

- Snap trong ngưỡng và giữ điểm được yêu cầu.
- Điểm xa mesh, đảo không nối và profile quá lớn.
- Vô hiệu hóa tuyến khi phiên bản bản đồ thay đổi.
- Đường vòng do cạnh đóng hoặc cửa hẹp.
- Ngân sách bám đường vượt chiều dài tuyến nhưng không vượt đích.
- Hai đề xuất gặp nhau giữa tick bị từ chối.
- Mã xe trùng và chồng lấn ban đầu bị từ chối.
- Giới hạn tốc độ, biên thế giới và khoảng cách trong 120 tick.
- Tính đối xứng của phép tính khoảng cách tương đối trên 1.000 bộ số.

Con số 1.948 là số assertion trong đúng ví dụ này, không phải số kịch bản engine, số đa giác hay điểm chất lượng. Thay bộ test hợp lý sẽ làm con số đổi.

### 8.4. Đọc những chỗ chương trình cố tình bảo thủ

Trong 'worldClear', mở rộng AABB vật cản theo r tạo góc vuông. Một xe tròn có thể đi được gần góc tròn thực tế nhưng bị phép kiểm tra này từ chối. Đó là sai số theo hướng hạn chế chuyển động trong mô hình đã chọn, không phải chứng minh thuật toán sai.

Chạm AABB mở rộng được coi là bị chặn. Trong khi đó khoảng cách cặp bằng đúng tổng bán kính cộng margin được chấp nhận với dung sai. Sự khác biệt là một quy ước của mô hình; không tự đoán engine có cùng quy ước tiếp xúc.

Trong 'commitStep', một cặp vi phạm khiến mọi xe dừng. Với hai xe, lựa chọn này dễ hiểu và bảo toàn trạng thái ban đầu hợp lệ. Với nhiều nhóm độc lập, nó có thể làm cả sân dừng vì một cặp ở góc xa. Một triển khai khác có thể giải theo thành phần xung đột, nhường lượt hoặc bộ tối ưu vận tốc, nhưng phải kiểm tra lại tính nhất quán sau khi sửa đề xuất.

Khi 'chooseVelocity' không tìm được ứng viên, nó trả vận tốc 0 và 'found=false'. Không được đọc vận tốc 0 ấy như “đã tìm được lời giải tránh”. Bộ commit vẫn kiểm tra chuyển động chung; controller cấp cao cần ghi lại thất bại để không đứng chờ vô hạn không lý do.

### 8.5. Nếu muốn ghép hai mô hình

Bài chưa làm việc ghép này, nhưng có thể mô tả đầu vào cần có:

1. Một route gắn phiên bản/profile/cảnh và một vị trí thực đang nằm trong miền đã nhận.
2. Bộ bám chỉ chọn điểm tiếp theo từ hành lang hợp lệ.
3. Bộ chọn ứng viên gọi được phép kiểm tra motor/corridor đúng với đoạn đang dùng.
4. Mọi xe dùng snapshot cùng tick; proposal không đổi vị trí ngay.
5. Motor commit, sau đó follower đọc vị trí thật để cập nhật tiến độ.
6. Nếu motor làm trượt ra ngoài corridor, controller kiểm tra lại miền trước khi dùng đường cũ.

Không thay bước 3 bằng “kẹp x và y về min/max toàn bản đồ”. Một navmesh không lồi có thể có khoảng trống ở giữa bounding box. Kẹp vào hộp ngoài chỉ giữ xe trong hộp, không giữ nó trong phần đi được.

## 9. Đưa mô hình vào engine mà không đánh tráo hợp đồng

### 9.1. Các khái niệm cần đối chiếu khi chọn công cụ

Recast Navigation phân tách phần tạo navmesh, truy vấn đường ở runtime và mô phỏng crowd thành các thành phần riêng. Cài thư viện tạo mesh không tự đồng nghĩa đã có motor cho nhân vật. [Recast Navigation](https://recastnav.com/)

Trong Godot, tài liệu mô tả navmesh theo miền của tâm; kích thước tác nhân phải được tính vào miền thích hợp, không chờ hình va chạm tự sửa đường. [Using navigation meshes](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationmeshes.html)

Với dự án thật, chốt phiên bản engine và package trước khi sao chép property. Những liên kết 'stable' có thể đổi. Ví dụ ở đây giải thích hợp đồng, không tuyên bố đã được chạy trong một scene Godot cụ thể.

### 9.2. Thiết lập tối thiểu cần quan sát được

Trong một cảnh thử của riêng dự án:

- Hiển thị mesh hoặc polygon được dùng để hỏi đường.
- Hiển thị thân va chạm riêng với hình nhân vật.
- Đánh dấu điểm yêu cầu và điểm cuối tuyến bằng hai ký hiệu khác nhau.
- Vẽ vận tốc mong muốn và vận tốc được áp dụng thật bằng hai mũi tên.
- Hiển thị trạng thái có/không dữ liệu bản đồ và mã yêu cầu hiện hành.
- Có một cửa ảo đóng/mở làm thay đổi tuyến theo cách tái hiện được.

Không cần đồ họa đẹp. Mục tiêu là mỗi ảnh chụp hoặc log giải thích được ai sở hữu dữ liệu đang thấy. Một overlay có mũi tên đề xuất nhưng gắn nhãn “vận tốc thật” sẽ làm chẩn đoán khó hơn không có overlay.

### 9.3. Nhịp sử dụng NavigationAgent

Theo hướng dẫn Godot, NavigationAgent không tự di chuyển node cha. Ứng dụng lấy điểm tiếp theo, tạo chuyển động và áp dụng bằng mã của mình. Khi theo đường, gọi 'get_next_path_position()' theo physics frame; kiểm tra đã kết thúc sớm để tránh tiếp tục cập nhật gây rung ở cuối đường. Avoidance dùng tín hiệu 'velocity_computed'; kết quả cần được đưa vào đường chuyển động thực. [Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html)

Phần trên là quy tắc dùng API, không phải bằng chứng motor nào cũng phù hợp. Nếu animation cũng ghi vị trí thân xe, hiện có hai chủ sở hữu transform. Hãy giữ animation ở lớp hiển thị hoặc xác định một nơi hợp nhất chuyển động, thay vì để callback sau cùng thắng ngẫu nhiên.

### 9.4. Đừng đánh đồng navigation finished với target reached

Tài liệu NavigationAgent3D phân biệt kết thúc đường với đạt đích; khi đích không thể tới, đường có thể kết thúc ở waypoint cuối. Lớp này cũng cung cấp các truy vấn reachability và vị trí cuối. Ứng dụng cần dùng ý nghĩa đúng với nhiệm vụ, không suy thành công chỉ từ tín hiệu kết thúc. [NavigationAgent3D](https://docs.godotengine.org/en/stable/classes/class_navigationagent3d.html)

Trong trò chơi nhà kính, bàn có thể bị di chuyển sau khi đã hỏi đường. Ngay cả reachability đúng ở lúc truy vấn cũng không chứng minh mã bàn/generation vẫn còn hiện hành khi xe tới. Phần này thuộc vòng đời gameplay của ứng dụng, không phải một tính năng tự động của navigation API.

### 9.5. Đồng bộ bản đồ và kết quả bất đồng bộ

NavigationServer3D lưu ý phần lớn thay đổi bản đồ/region/agent được áp dụng sau một physics frame, không nhất thiết ngay tại chỗ gọi. Server cũng nêu tránh nhau không biết miền region; cần phối hợp với chuyển động/physics trong tình huống phức tạp. [NavigationServer3D](https://docs.godotengine.org/en/stable/classes/class_navigationserver3d.html)

Ở tầng ứng dụng, một yêu cầu đường nên được chụp ngữ cảnh. Ví dụ request 41 thuộc cảnh 7, bản đồ 12; trong khi chờ kết quả, người chơi chuyển cảnh lên 8. Callback request 41 không được áp vào xe mới dù có cùng tên node. Một token cảnh hoặc generation giúp loại kết quả này trước khi nó ghi đường.

Không tăng requestId mỗi frame nếu đích đứng yên. Khi dữ liệu đầu vào không đổi, điều đó chỉ tạo thêm kết quả cần bỏ. Nên có điều kiện gửi lại: đích thay đổi đủ lớn, topology/profile thay đổi, đường lệch quá giới hạn hoặc yêu cầu trước đã thất bại theo chính sách có thời hạn.

### 9.6. Vật cản bake và vật cản avoidance

NavigationObstacle của Godot có vai trò ảnh hưởng bake và/hoặc avoidance theo cấu hình. Một thay đổi dùng cho avoidance không đồng nghĩa đồ thị tuyến đã được tính lại; tác động bake cần được hiểu trong quy trình tạo/cập nhật mesh. [Using NavigationObstacles](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationobstacles.html)

Trong cảnh mẫu của ứng dụng, hãy thử riêng hai ca: một xe khác dừng tạm ở lối rộng, và một tủ ảo che kín portal duy nhất. Nếu cả hai đều chỉ hiện “kẹt”, bộ log chưa đủ giải thích thay đổi thuộc tầng nào.

### 9.7. Motor vẫn là nơi commit chuyển động

CharacterBody3D có các API chuyển động/va chạm như 'move_and_slide()' và truy vấn độ dời/vận tốc thực. Cần kiểm tra hợp đồng đơn vị và nhịp gọi của phiên bản đang dùng thay vì tự cộng transform song song. [CharacterBody3D](https://docs.godotengine.org/en/stable/classes/class_characterbody3d.html)

Thử nghiệm độc lập: tắt tránh cục bộ, gửi một vận tốc vào một collider của cảnh, ghi yêu cầu và độ dời thật. Nếu chúng khác nhau, controller cần phản hồi phần thực hiện thực tế. Chỉ sau khi hợp đồng motor rõ ràng mới bật tránh.

Đối với tham số bake, 'NavigationMesh' có các thuộc tính profile và độ phân giải; làm nhỏ bước raster hóa có thể thay đổi cả dữ liệu và chi phí, không phải nút “sửa mọi kẹt xe”. [NavigationMesh](https://docs.godotengine.org/en/stable/classes/class_navigationmesh.html)

### 9.8. ORCA là tham khảo thuật toán, không phải tên cho mọi phép tránh

Trang công bố ORCA trình bày một phương pháp tránh tương hỗ có điều kiện và cách giải bài toán vận tốc. Bộ thử hướng hữu hạn trong bài này không triển khai phương pháp đó, nên không được mượn bảo đảm toán học của nó. [ORCA, trang nghiên cứu gốc](https://gamma.cs.unc.edu/ORCA/)

Việc biết giới hạn còn quan trọng hơn tên thuật toán. Dù dùng thư viện nào, vẫn cần hỏi: mô hình vận tốc có phù hợp motor, tác nhân nào được tính, vật cản nào nằm trong dữ liệu, và sau khi engine chỉnh chuyển động thì trạng thái dự đoán có được cập nhật không?

## 10. Chẩn đoán kẹt theo tiến độ, không theo cảm giác

### 10.1. Phân biệt đang chờ có lý do và không còn tiến độ

Một bộ đếm “tốc độ dưới 0,1 trong một giây” dễ gắn lỗi cho xe đang đợi cửa mở. Thay vào đó, ghi rõ trạng thái mục tiêu và loại chờ.

Với một tuyến hiện hành, có thể theo dõi phần chiều dài còn lại hoặc tiến độ trên đoạn. Trong khoảng thời gian quan sát, nếu vị trí thật không tiến gần theo ý nghĩa phù hợp, đồng thời không có lý do chờ được thiết kế, mới phát sinh một sự kiện nghi ngờ kẹt.

Các số như 0,1 hay một giây chỉ là ví dụ. Chọn ngưỡng theo tốc độ, tỉ lệ level và trải nghiệm mong muốn. Đừng dùng một ngưỡng khoảng cách tuyệt đối cho cả xe tí hon và nhân vật gấp 20 lần kích thước.

### 10.2. Thứ tự điều tra

1. **Dữ liệu hiện hành:** map có sẵn, đúng cảnh/profile/phiên bản không?
2. **Đích:** điểm đầu và điểm cuối có được chấp nhận đúng hợp đồng không?
3. **Tuyến:** cạnh nối, cửa và lớp nào được dùng?
4. **Bám:** đang chọn đoạn/waypoint nào, có bị quay ngược do overshoot không?
5. **Cục bộ:** láng giềng nào làm đổi vận tốc, có đủ không gian để nhường không?
6. **Motor:** vì sao đề xuất bị sửa hoặc từ chối?
7. **Gameplay:** tác vụ đang chờ sự kiện nào, có thời hạn/hủy không?

Không cần tìm lại đường từ đầu ở mọi bước. Nếu collider đang từ chối một vận tốc đi qua tường mà navmesh nói đi được, cần sửa sự không nhất quán dữ liệu. Một tuyến mới trên cùng dữ liệu sai có thể chỉ đưa lại lỗi cũ.

### 10.3. Log tối thiểu có thể đọc được

Một dòng chẩn đoán hữu ích có thể chứa tick, cảnh, mã xe, mã yêu cầu, mapVersion, profile, portal hiện tại, tiến độ, ba vận tốc và lý do từ chối. Với đoạn hẹp được điều phối, thêm chủ quyền qua đoạn và tuổi chờ.

Dùng bộ đệm vòng hữu hạn. Không ghi toàn bộ navmesh ở mọi tick. Khi sự kiện bất thường xảy ra, lưu một lát cắt trước/sau vừa đủ để tái hiện. Một hệ thống log làm tụt khung hình có thể tự tạo ra triệu chứng mà nó đang đo.

### 10.4. Tìm lại đường có điều kiện

Nếu portal vừa đóng, yêu cầu tuyến mới trên map đã cập nhật là hợp lý. Nếu hai xe nhường nhau trong lối rộng, tuyến không đổi vẫn có thể đúng. Nếu một xe ngoài dự kiến dừng vĩnh viễn chặn cửa, cần chính sách chuyển từ cản động tạm thời sang thay đổi có ý nghĩa toàn cục.

Một thời hạn giúp chẩn đoán nhưng không tự xác định nguyên nhân. Hết 3 giây không chứng minh bức vách có thêm cạnh nối. Controller có thể trả lại nhiệm vụ, chọn bàn khác hoặc hiện chỉ báo, thay vì teleport xuyên vật cản để làm biến mất lỗi.

### 10.5. Hạn chế tải mà vẫn giữ nghĩa

Có thể chia lịch hỏi đường theo nhóm để không dồn mọi yêu cầu vào cùng tick. Tuy nhiên, thay đổi topology quan trọng cần có cách vô hiệu hóa đường cũ ngay khi ứng dụng biết nó không còn được dùng.

Phân biệt tần suất cập nhật mục tiêu, truy vấn đường, tránh cục bộ, motor/physics và vẽ overlay. Giảm truy vấn đường không có nghĩa được giữ vận tốc cục bộ cũ qua một khoảng bất kỳ. Nếu giảm nhịp tránh, khoảng dự đoán, sai số và bước motor phải được kiểm tra trong mô hình mới. Chỉ số đếm “ít lần gọi hơn” chưa chứng minh chuyển động vẫn đúng.

## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng sửa hoặc phép thử phân biệt |
| --- | --- | --- |
| Đường vẽ xuyên qua một tủ ảo | Dữ liệu mesh chưa loại miền bị tủ chiếm | Tắt crowd, thử một xe; kiểm tra nguồn bake và phiên bản trước khi đổi tham số tránh |
| Xe lớn chọn đường của xe nhỏ | Profile tuyến không tương thích thân | Từ chối profile, dùng miền phù hợp; không giảm collider để che lỗi |
| Hai xe dừng đối mặt trong lối hẹp | Không có không gian nhường hoặc thiếu điều phối | Đo tiết diện, thêm điểm chờ/quyền qua đoạn; không tìm lại cùng tuyến mỗi frame |
| Xe chuyển qua lại giữa hai waypoint | Ngưỡng bám, bước chuyển động hoặc yêu cầu tuyến thay đổi quá dày | Log chỉ số điểm, độ dời thật và số lần hỏi đường trên ca một xe |
| Xe trượt ngoài sàn sau khi tránh | Đề xuất tránh không bị kiểm tra bởi miền/motor | Thử tắt tránh; thêm ràng buộc chuyển động độc lập và phản hồi vị trí thực |
| Báo đã giao hàng ở chân bàn không đến được | Nhầm hết đường với hoàn tất gameplay | So sánh requested, final, reachability và điều kiện tương tác |
| Chỉ lỗi ngay khi mở cảnh | Dữ liệu chưa sẵn sàng hoặc callback cũ | Ghi map-ready và sceneEpoch; loại callback không cùng yêu cầu |
| Tăng radius tránh nhưng vẫn xuyên cửa hẹp | Tránh và miền tâm không cùng hợp đồng | Kiểm tra profile/bake và thân, không trông chờ avoidance sửa topology |
| Xe rung khi dừng dù đích đứng yên | Vẫn hỏi/cập nhật tuyến và chọn hướng từ nhiễu rất nhỏ | Dừng vòng bám khi đạt điều kiện; dùng ngưỡng chuyển trạng thái có nghĩa |
| Hai đề xuất riêng đều “hợp lệ” nhưng bước chung va nhau | Mỗi xe dự đoán bằng vận tốc cũ của xe kia | Tính từ snapshot và kiểm tra đề xuất chung hoặc dùng solver phù hợp |
| Ca thử qua nhưng engine vẫn va ở góc | Mô hình hình học hoặc motor khác mẫu | Đối chiếu AABB bảo thủ, sweep, tăng tốc, collider và nhịp gọi |
| Cả cảnh giật khi cửa đổi trạng thái | Mọi xe đồng loạt truy vấn tuyến và vẽ debug | Ghi số truy vấn theo tick, giới hạn công việc; không làm chậm vô hiệu hóa đường đã sai |
| Xe giữ chỗ trong cửa mãi sau khi despawn | Quyền qua đoạn không có owner/generation/hủy | Gắn vòng đời vào reservation và thử spawn/despawn lặp lại |
| Điểm chọn nhảy lên tầng không mong muốn | Phép chiếu chỉ dựa khoảng cách không gian | Ràng buộc tầng/miền/đường nối, không tăng snap cho qua lỗi |

Một biện pháp sửa tốt cần nêu rõ dự đoán: “nếu do map chưa sẵn sàng thì đường rỗng chỉ xuất hiện trước sự kiện đồng bộ”. Nếu thử nghiệm không khớp, đừng giữ giả thuyết chỉ vì đã chỉnh rất nhiều tham số theo nó.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập, trừ các thao tác nối tiếp được nói rõ trong chính bài đó. Các số là đơn vị trò chơi. Không cộng dồn thay đổi của một bài sang bài khác.

### Bài 1 — Độ rộng cổng nối

Xét xe bán kính 0,30 và đệm 0,05. Theo điều kiện cửa thẳng của bài, phân loại ba portal rộng 0,60; 0,70; 2,00 là đủ hay thiếu.

Đầu ra cần nộp:

1. Công thức và giá trị độ rộng tối thiểu.
2. Ba kết quả.
3. Một câu giải thích vì sao “portal đủ” chưa chứng minh cả một góc cua tùy ý đi được.
4. Nếu sửa đúng AB trong một bản 'makeMap()' mới thành 0,60, tuyến A tới C sẽ qua các miền nào?

Không đổi đệm profile trong chương trình; câu hỏi chỉ dùng profile đã công bố.

### Bài 2 — Thay đổi topology có phiên bản

Bắt đầu bằng 'makeMap()' mới, điểm đầu [2,2], đích [10,2].

- Lưu tuyến r1 ở phiên bản 1.
- Đóng AB rồi tăng version một lần, tìm tuyến r2.
- Đóng tiếp AD rồi tăng version một lần, tìm tuyến r3.

Đầu ra cần nộp: trạng thái, chuỗi miền và chiều dài của r1/r2 khi có đường; lý do không tái sử dụng r1 sau bước hai; trạng thái r3. Giải thích vì sao tăng horizon tránh cục bộ không làm r3 có đường.

### Bài 3 — Snap có giới hạn

Dùng bản đồ mới, xe và đệm mặc định, maxSnap=0,25. Hỏi đường từ [2,2] tới ba điểm độc lập:

- P = [12.24,2].
- Q = [12.26,2].
- R = [22,2].

Với mỗi điểm, ghi trạng thái và final nếu có đường. Với P, giữ cả requested và final, tính khoảng điều chỉnh. Xe tới final của P có thể tự nhận đã tương tác với một bàn nằm ở requested không? Nêu dữ kiện gameplay còn thiếu.

### Bài 4 — Đường đi giữa hai frame

Dùng hai xe bán kính 0,30, margin cặp 0,05. Chúng bắt đầu tại [-1,0] và [1,0], nhận vận tốc [1,0] và [-1,0] không đổi trong 2 giây. Bỏ vật cản tĩnh; dùng sân đủ rộng.

Tính:

- Khoảng cách đầu và cuối.
- Thời điểm khoảng cách nhỏ nhất.
- Khoảng cách nhỏ nhất và khoảng cần giữ.
- Một bộ kiểm tra chỉ xét cuối tick có thể sai thế nào.
- Motor mẫu nên trả loại kết quả nào khi nhận cả hai đề xuất.

Không gọi kết quả này là bằng chứng cho vật lý 3D có gia tốc; nó là bài toán hai hình tròn chuyển động thẳng.

### Bài 5 — Đường vẫn có nhưng không thể vượt nhau

Một hành lang thẳng của trò chơi có biên vật lý y từ -0,60 tới 0,60. Hai xe có radius 0,30 và margin với tường 0,05. Giữ khoảng cách tâm giữa hai xe ít nhất 0,65. Hai xe muốn đổi thứ tự theo trục x bên trong hành lang; không có nhánh hay cửa phụ.

Đầu ra cần nộp:

1. Khoảng y mà từng tâm được phép có.
2. Chênh lệch y lớn nhất giữa hai tâm.
3. Vì sao hai xe không thể đi ngang qua nhau liên tục trong miền này, dù mỗi xe đơn có đường từ đầu này tới đầu kia.
4. Một chính sách giao quyền đi qua không làm xe đứng giữ chỗ vĩnh viễn khi bị xóa.
5. Loại log nào giúp phân biệt ca này với một portal toàn cục đã đóng.

Không cần và không được suy ra một “bộ tham số solver thần kỳ” giải được mâu thuẫn hình học.

### Bài 6 — Chặn kết quả cũ

Một controller hiện có các khóa:

- sceneEpoch = 8;
- mapVersion = 4;
- requestId = 12;
- profile = 'cart-small';
- targetKey = 'table-C:3'.

Nó chỉ nhận một kết quả nếu **tất cả** năm khóa trùng. Các kết quả sau là năm ca độc lập, không tự thay đổi controller sau khi xét một dòng.

| Kết quả | Cảnh | Bản đồ | Yêu cầu | Profile | Target key |
| --- | --- | --- | --- | --- | --- |
| R1 | 7 | 4 | 12 | cart-small | table-C:3 |
| R2 | 8 | 3 | 12 | cart-small | table-C:3 |
| R3 | 8 | 4 | 11 | cart-small | table-C:3 |
| R4 | 8 | 4 | 12 | cart-large | table-C:3 |
| R5 | 8 | 4 | 12 | cart-small | table-C:3 |

Ghi nhận hay loại, và chỉ ra khóa nào sai. Sau đó xét thêm R6 có cả bốn khóa đầu giống R5 nhưng targetKey='table-C:4'. Tại sao chỉ so tên bàn 'table-C' là chưa đủ?

<details>
<summary>Đáp án và cách tự đối chiếu sáu bài tập</summary>

**Bài 1.** Độ rộng cần là \(2(0,30+0,05)=0,70\). Portal 0,60 thiếu; 0,70 vừa ngưỡng theo mô hình; 2,00 đủ. Ngưỡng bề rộng cổng không mô tả đường quét toàn thân qua góc, tính hợp lệ của đoạn hoặc profile khác. Khi AB=0,60 và các portal khác giữ nguyên, tuyến là A → D → E → F → C.

Nếu nhận 0,70 là thiếu vì dùng phép so sánh lớn hơn nghiêm ngặt, hãy ghi rõ đã chọn chính sách khác đề. Mã mẫu cho phép bằng ngưỡng với dung sai nhỏ. Dung sai không phải quyền cho xe lọt qua một cửa thiếu rõ rệt 0,10 đơn vị.

**Bài 2.** r1 có trạng thái READY, miền ABC, chiều dài 8, mapVersion=1. r2 có trạng thái READY, miền ADEFC, chiều dài \(8+4\sqrt2\approx13,656854\), mapVersion=2. Kiểm tra 'isCurrent(r1,map)' phải sai sau khi version lên 2. r3 là UNREACHABLE ở version=3 vì A không còn cạnh mở ra ngoài. Hệ tránh không thể thêm cạnh AD hoặc AB vào dữ liệu tuyến chỉ bằng việc đổi vận tốc.

**Bài 3.** P là READY, final=[12,2], requested=[12.24,2], khoảng điều chỉnh 0,24. Q là OFF_MESH do 0,26 lớn hơn 0,25. R là UNREACHABLE: nó nằm trong G nhưng không có đường nối từ A.

Tới [12,2] chỉ thỏa vị trí điều hướng đã chấp nhận. Còn cần xác định đúng đối tượng/generation, nó còn tồn tại, miền tương tác có bao gồm vị trí đó và luật giao hàng có chấp nhận hay không. Không thể tự cộng điểm dựa trên snap.

**Bài 4.** Khoảng cách đầu là 2, cuối cũng là 2. Vector tương đối \(p=(2,0)\), \(w=(-2,0)\); \(t_*=1\) giây. Khoảng cách nhỏ nhất là 0, nhỏ hơn \(R=0,65\). Một phép kiểm tra cuối tick thấy hai xe đã đổi bên có thể bỏ lỡ giao nhau ở giữa. Motor mẫu phải từ chối với PAIR_CONFLICT và giữ nguyên hai vị trí. Nếu trạng thái đầu hợp lệ, dừng cả hai bảo toàn nó trong mô hình không có vật cản tự di chuyển; không nhầm với một phép tách chồng lấn.

**Bài 5.** Tâm mỗi xe phải nằm trong [-0,25;0,25] vì \(0,60-0,30-0,05=0,25\). Chênh y tối đa là 0,50, nhỏ hơn 0,65. Muốn đổi thứ tự x bằng chuyển động liên tục, sẽ có thời điểm hai x bằng nhau; lúc đó khoảng cách tâm chỉ còn chênh y, không thể đạt ngưỡng cần giữ. Đây là lý do hình học, không phải thiếu lần thử hướng.

Một cách tổ chức là cấp quyền vào đoạn cho một owner có id/generation, một hàng chờ hữu hạn có quy tắc tuổi chờ và một điểm đợi bên ngoài. Nhả quyền khi ra đoạn, khi owner bị xóa/chuyển cảnh hoặc yêu cầu bị hủy; có kiểm tra phục hồi nếu sự kiện nhả bị mất. Log cần chứng minh tuyến vẫn nối, quyền thuộc ai và xe đang LOCAL_WAIT vì quyền hay vì motor, khác với UNREACHABLE sau thay đổi topology.

**Bài 6.** R1 loại do sceneEpoch, R2 loại do mapVersion, R3 loại do requestId, R4 loại do profile. R5 nhận vì cả năm khóa trùng. R6 loại do generation nằm trong targetKey khác. Một bàn mới có thể tái sử dụng tên hoặc id cũ sau khi bàn cũ bị xóa; so tên không chứng minh còn cùng đối tượng của yêu cầu.

Các khóa phải được so trước khi ghi đường. Ghi vào controller rồi mới phát hiện stale có thể làm mất tuyến hợp lệ hiện hành dù callback sau đó trả lỗi.

</details>

## 13. Câu hỏi tự kiểm tra

Thử trả lời ngắn trước khi nhìn lại các phần trên:

1. Một xe có đường tới bàn, nhưng đứng nhường xe khác trong lối rộng. Cần xóa đường ngay không? Cần quan sát dữ kiện nào?
2. Tại sao đổi avoidance radius không tương đương tạo lại miền đi được cho xe lớn hơn?
3. Một đề xuất được chọn theo vận tốc snapshot của láng giềng có phải đề xuất cuối cùng chắc chắn hợp lệ không?
4. Vì sao một bounding box bao ngoài navmesh không đủ làm phép kiểm tra “vẫn trên sàn”?
5. Đường đã hết nhưng requested khác final. Trạng thái hoàn thành nào vẫn phải kiểm tra?
6. Nếu hai xe đối đầu không có không gian vượt, giải pháp thuộc điều phối nào thay vì chỉ tinh chỉnh solver?
7. Trường hợp nào cần loại một kết quả đường hoàn toàn đúng về tọa độ?
8. Các assertion JavaScript trong bài chưa kiểm tra những phần engine và trải nghiệm nào?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Không xóa đường chỉ vì xe đang nhường.** Trước hết kiểm tra topology/profile còn hiện hành, trạng thái LOCAL_WAIT có owner hoặc lý do chờ và tiến độ theo thời hạn. Một tuyến đúng vẫn có thể phải chờ lưu lượng cục bộ; tìm lại cùng tuyến mỗi frame chỉ tăng tải.
2. **Avoidance radius thuộc mô hình tránh, không tái tạo miền tâm.** Nếu miền được bake cho thân nhỏ hơn, xe lớn vẫn có thể chọn cửa thiếu khoảng hở. Phải dùng profile/miền phù hợp với thân và kiểm tra độ rộng/collider thay vì đổi riêng tham số cục bộ.
3. **Không, vì vận tốc snapshot chỉ là một giả định dự đoán.** Các xe khác cũng đang chọn đề xuất mới và motor có thể sửa chuyển động. Cần kiểm tra bộ đề xuất thực sự được commit hoặc dùng solver/motor có hợp đồng tương thích; bộ lấy mẫu trong bài không có bảo đảm ORCA.
4. **Hộp bao có thể chứa lỗ, tường và vùng ngoài sàn.** Hai điểm nằm trong bounding box không chứng minh đoạn nối giữa chúng nằm trong hành lang. Phép kiểm tra đúng phải xét miền/hành lang hiện hành và va chạm cần thiết, không chỉ kẹp hai tọa độ.
5. **Vẫn phải kiểm tra vị trí được chấp nhận và hoàn tất gameplay.** Hết route có thể chỉ tới final đã snap hoặc điểm gần nhất. Chỉ xác nhận giao hàng nếu đúng bàn/generation còn tồn tại và điều kiện tương tác thật sự thỏa; không cộng điểm từ routeFinished một mình.
6. **Cần điều phối quyền dùng đoạn hẹp và nơi chờ hợp lệ.** Gán owner có vòng đời, thứ tự phục vụ và điều kiện nhả/hủy khi xe ra đoạn hoặc bị xóa. Tăng số ứng viên vận tốc không thể tạo đủ chiều ngang để hai thân xe vượt nhau.
7. **Loại khi kết quả thuộc ngữ cảnh cũ dù tọa độ vẫn đẹp.** Chẳng hạn cảnh đã đổi, mapVersion/profile khác, request không còn mới nhất hoặc bàn được tái tạo với generation mới. So khóa trước khi ghi controller để callback cũ không phá đường đang hợp lệ.
8. **Chưa kiểm tra bake, tích hợp engine/motor vật lý, góc cua thật, tải thực và trải nghiệm người chơi.** Các assertion chỉ xác nhận số học, trạng thái và dữ liệu mẫu dưới giả định đã công bố. Chúng không thay cho chạy scene mục tiêu, đo hiệu năng, quan sát chuyển động hoặc thử nghiệm người dùng.

</details>

## 14. Checklist nghiệm thu

- [ ] Ghi rõ đơn vị tọa độ, vận tốc, bán kính, margin và thời gian; kiểm tra bước tích phân không nhân dt hai lần.
- [ ] Đối chiếu profile miền tâm với thân xe; tái hiện cửa 0,60 bị loại và cửa 0,70 được nhận trong mô hình thẳng đã công bố.
- [ ] Từ cùng điểm đầu, kiểm tra riêng điểm ngoài miền trả OFF_MESH và đảo G trả UNREACHABLE.
- [ ] Giữ requested bên cạnh final; ca snap 0,24 không tự xác nhận tương tác gameplay.
- [ ] Đóng AB, tăng mapVersion và chứng minh đường cũ bị loại trước khi ghi controller; kiểm tra thêm cảnh/request/target generation ở tích hợp.
- [ ] Chỉ một motor commit vị trí cuối tick; phản hồi độ dời thật và kiểm tra animation không ghi đè thân xe.
- [ ] Cho follower ngân sách vượt chiều dài tuyến và kiểm tra dừng đúng cuối; không nhảy qua đoạn không hợp lệ hay gọi lại sau finished.
- [ ] Tính các đề xuất từ cùng snapshot; ép cặp vận tốc xung đột và kiểm tra PAIR_CONFLICT giữ nguyên cả hai vị trí.
- [ ] Kiểm tra đề xuất qua ràng buộc miền/vật cản; không dùng avoidance thay thế collision response hoặc kẹp hộp bao thay navmesh.
- [ ] Tách nhánh found=false khỏi thành công và từ chối chồng lấn ban đầu thay vì nhận đã tự giải xuyên lấn.
- [ ] Nếu thêm quyền dùng đoạn hẹp, thử nhả/hủy khi owner ra đoạn, bị xóa hoặc đổi cảnh; không giữ reservation vô hạn không lý do.
- [ ] Lưu ca một xe, hai xe, cửa đóng, đích sai và callback cũ với lý do chờ/từ chối; tách số đếm công việc khỏi phép đo CPU thực.
- [ ] Báo đúng giới hạn: hai mô hình chưa ghép, dữ liệu miền do tác giả chuẩn bị, sampler không phải ORCA và không có bảo đảm mọi xe tới đích.

## 15. Tài liệu tham khảo

Các nguồn sau hỗ trợ thuật ngữ hoặc hợp đồng API được dẫn trong bài. Các miền A–G, số đo nhà kính, chương trình JavaScript, quy ước margin và bài tập là ví dụ tự xây dựng, không phải benchmark hoặc mã sao chép từ nguồn. Khi dùng engine, đối chiếu tài liệu đúng phiên bản của dự án; các trang 'stable' có thể thay đổi.

1. [Godot — Using navigation meshes](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationmeshes.html): miền của tâm và quan hệ giữa kích thước tác nhân với dữ liệu điều hướng.
2. [Godot — NavigationMesh](https://docs.godotengine.org/en/stable/classes/class_navigationmesh.html): các thuộc tính tài nguyên và tham số bake.
3. [Godot — Using NavigationAgents](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationagents.html): nhịp bám đường, chuyển động do ứng dụng thực hiện và tín hiệu avoidance.
4. [Godot — NavigationAgent3D](https://docs.godotengine.org/en/stable/classes/class_navigationagent3d.html): trạng thái kết thúc đường, reachability và đích.
5. [Godot — NavigationServer3D](https://docs.godotengine.org/en/stable/classes/class_navigationserver3d.html): bản đồ/region và thời điểm đồng bộ.
6. [Godot — Using NavigationObstacles](https://docs.godotengine.org/en/stable/tutorials/navigation/navigation_using_navigationobstacles.html): phân biệt ảnh hưởng tới bake và avoidance.
7. [Godot — CharacterBody3D](https://docs.godotengine.org/en/stable/classes/class_characterbody3d.html): chuyển động/va chạm và phản hồi của body.
8. [Recast Navigation — tài liệu dự án](https://recastnav.com/): bộ tạo navmesh, truy vấn runtime và thành phần crowd.
9. [Optimal Reciprocal Collision Avoidance — trang nghiên cứu gốc](https://gamma.cs.unc.edu/ORCA/): tham khảo phương pháp tránh tương hỗ; mã ứng viên trong bài không phải triển khai ORCA.

