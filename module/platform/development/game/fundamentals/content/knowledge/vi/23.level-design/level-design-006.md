# Quản lý điểm bắt đầu, checkpoint và khoảng cách thất bại

> **Trọng tâm bài học:** Thiết kế điểm bắt đầu và checkpoint như hợp đồng khôi phục một trạng thái có thể chơi tiếp, đồng thời phân rã đúng chi phí thử lại. **Nguyên tắc cốt lõi:** Khôi phục inventory và thế giới theo cùng một cam kết, xác thực khả năng tiếp tục trước khi mở lại điều khiển, và không gọi snapshot trong bộ nhớ là bản lưu bền vững.

## Mục tiêu học tập

1. Phân biệt điểm vào màn, checkpoint trong lượt, bản lưu bền vững và điểm quay lại của một thử thách.
2. Mô tả khoảng cách thất bại bằng thời gian, thao tác phải làm lại, tài nguyên và thông tin bị mất, thay vì chỉ đo mét.
3. Viết bảng giữ lại/khôi phục/đặt lại cho người chơi, vật phẩm, thế giới, cấu hình và phản hồi.
4. Phát hiện trường hợp màn có đường thắng nhưng một checkpoint lại đưa người chơi vào ngõ cụt.
5. Tổ chức luồng thử lại có xác thực dữ liệu, chặn callback cũ, phương án dự phòng và trạng thái lỗi rõ ràng.
6. Thiết kế kiểm thử số học và quan sát chơi thử mà không nhầm dữ liệu giả lập với bằng chứng về trải nghiệm thật.

Một robot chăm cây trong trò chơi có thể hoàn thành gần hết một thử thách rồi phải quay lại. Nếu trò chơi chỉ đưa nó về một tọa độ, người chơi có thể nhận lại vị trí nhưng mất chìa khóa, giữ vận tốc cũ, nhìn thấy cánh cửa chưa kịp khôi phục hoặc lập tức kích hoạt thao tác đang giữ. Ngược lại, một checkpoint lưu quá nhiều thứ có thể tái tạo cả tình trạng không thể tiếp tục.

Bài này xem điểm bắt đầu và checkpoint là **hợp đồng khôi phục một tình huống có thể chơi tiếp**, không phải một biểu tượng đặt trên bản đồ. Chúng ta kết hợp thiết kế màn chơi, trạng thái gameplay và phép đo trải nghiệm thử lại. Mọi ví dụ đều là không gian nhà kính ảo, robot, hạt giống và cổng câu đố; “thất bại” nghĩa là một lượt chơi cần đặt lại, không mô tả tổn hại ngoài đời.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Bạn nên biết vòng lặp cập nhật, trạng thái nhân vật, đồ thị có hướng và các phép kiểm tra đơn giản. Ví dụ chạy bằng JavaScript thuần trong Node.js; phần nối với engine được trình bày thành hợp đồng tích hợp, không yêu cầu một dự án Godot đã có sẵn.

Phạm vi bài là một màn chơi đơn. Đồng bộ nhiều người, ghi tệp chịu mất điện, hệ thống save đám mây và di trú toàn bộ dữ liệu qua các phiên bản không được triển khai trong ví dụ.

## 2. Bốn loại điểm quay lại không nên gọi chung là “spawn”

### 2.1. Điểm vào màn: lời giới thiệu bằng không gian

Điểm vào màn quyết định người chơi nhìn thấy gì trước khi phải quyết định. Nó cần phù hợp với trạng thái bắt đầu, camera, cách điều khiển và mục tiêu hiện tại.

Một điểm vào tốt cho nhà kính thử nghiệm có thể đặt robot trên nền bằng, nhìn thấy bảng mục tiêu và lối đến ngã rẽ, không nằm ngay trên nút kích hoạt. Nó không nhất thiết nằm ở chính giữa bản đồ. Nó cần cho người chơi đủ điều kiện hiểu bước tiếp theo.

Hãy ghi rõ:

- Hướng nhìn ban đầu và khoảng trống dành cho camera.
- Cách người chơi nhận lại quyền điều khiển sau khi tải màn.
- Mục tiêu nào đã hoàn thành, mục tiêu nào còn phải làm.
- Trạng thái cửa, vật phẩm và các cơ chế đầu màn.
- Điều kiện kiểm tra nền đứng, khoảng trống thân và vị trí không chồng lấn.
- Quy tắc khi bản đồ hoặc gói nội dung không có điểm vào hợp lệ.

Tọa độ hợp lệ về kiểu dữ liệu chưa có nghĩa là vị trí đứng hợp lệ trong engine. Một điểm hữu hạn có thể nằm trong tường; một vị trí không chồng vật cản có thể ở phía không thể thoát của cánh cổng.

### 2.2. Checkpoint: biên cam kết tiến trình

Checkpoint là một trạng thái được cam kết làm mốc khôi phục. “Đã chạm biểu tượng”, “đã chụp snapshot” và “đã ghi xuống thiết bị” là ba sự kiện khác nhau.

Trong ví dụ:

- Chạm một điểm neo chỉ tạo đề nghị kích hoạt.
- Bộ điều phối kiểm tra điểm neo, trạng thái, thứ tự sự kiện và khả năng tiếp tục.
- Chỉ sau khi đề nghị hợp lệ, snapshot trong bộ nhớ mới thay thế snapshot trước.
- Không có thao tác ghi tệp. Do đó, thông báo đúng là “Điểm thử lại đã cập nhật trong lượt”, không phải “Đã lưu an toàn lên thiết bị”.

Checkpoint có thể làm thay đổi nhịp độ: một đoạn đã học không còn phải lặp lại trước mỗi lần luyện đoạn mới. Đây là quyết định thiết kế. Không nên vô tình tạo checkpoint chỉ vì một trigger tiện đặt trong scene.

### 2.3. Bản lưu bền vững: một cam kết mạnh hơn

Bản lưu bền vững cần giải quyết ít nhất tính đầy đủ của dữ liệu, lỗi ghi, phiên bản nội dung, khả năng đọc lại và phương án khi bản lưu không sử dụng được. Có snapshot trong một biến hoặc Autoload không chứng minh dữ liệu sống qua việc đóng ứng dụng.

Godot có hướng dẫn nhận diện đối tượng cần lưu và tuần tự hóa trạng thái. Đó là điểm bắt đầu để thiết kế định dạng lưu của dự án, không phải bằng chứng rằng mọi thao tác ghi tự động đã nguyên tử hoặc chịu được mất điện. [Godot 4.5: Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html)

### 2.4. Điểm thử lại của thử thách: biên luyện tập

Một thử thách tưới luống cây theo thứ tự có thể cho thử lại từ đầu luống, trong khi checkpoint của màn vẫn ở cửa nhà kính. Hai mốc phục vụ hai mục tiêu khác nhau:

| Mốc | Phạm vi khôi phục | Câu hỏi thiết kế |
|---|---|---|
| Điểm vào màn | Thiết lập đầu màn | Người mới có biết bước tiếp theo không? |
| Checkpoint trong lượt | Một phần tiến trình đã cam kết | Phần nào đã được công nhận và không cần lặp? |
| Điểm thử lại thử thách | Một hoạt động cục bộ | Người chơi đang được luyện kỹ năng nào? |
| Bản lưu bền vững | Trạng thái cần qua phiên chơi | Nếu thoát ứng dụng thì điều gì còn lại? |

Không để giao diện dùng cùng một câu “Đã lưu” cho cả bốn loại nếu mức bảo đảm khác nhau.

## 3. Khoảng cách thất bại là một vector chi phí

### 3.1. Hai đoạn đường dài bằng nhau có thể rất khác nhau

Đoạn A dài 20 đơn vị, chỉ cần đi thẳng. Đoạn B cũng dài 20 đơn vị nhưng phải nhặt lại ba hạt giống, chờ một thang nâng ảo và lặp hai tương tác chính xác. Nếu chỉ tính khoảng cách không gian, bạn sẽ đánh giá sai phần phải làm lại.

Một mô tả thực dụng gồm:

```text
D = (
  quãng đường quay lại,
  thời gian chờ và khôi phục,
  thời gian lặp đoạn đã biết,
  số quyết định phải lặp,
  số thao tác cần độ chính xác,
  tài nguyên hoặc lựa chọn bị đặt lại,
  mức độ rõ ràng của trạng thái sau khôi phục
)
```

Không cộng trực tiếp các thành phần khác đơn vị thành một “điểm khó” tùy ý. Dùng chúng để so sánh hai phương án hoặc để tìm thành phần cần cải thiện.

Ví dụ, giảm thời gian tải không sửa được việc phải xem lại lời hướng dẫn dài. Chuyển checkpoint đến gần hơn không sửa được việc snapshot làm mất công tắc bắt buộc.

### 3.2. Tách thời gian đã mất và thời gian sắp phải lặp

Giả sử cùng một đồng hồ thời gian thực đơn điệu ghi:

| Mốc | Thời điểm, giây |
|---|---:|
| Checkpoint trước đó được cam kết | 70 |
| Lượt chơi cần thử lại | 100 |
| Người chơi chọn thử lại | 103 |
| Thế giới được dựng lại | 105 |
| Trò chơi bật lại quyền điều khiển | 106 |
| Robot đến lại ranh giới thử thách cũ | 124 |

Từ đó:

- Thời gian lựa chọn: `103 − 100 = 3 s`.
- Khôi phục sau lựa chọn: `106 − 103 = 3 s`.
- Lặp đường đã biết sau khi có điều khiển: `124 − 106 = 18 s`.
- Tổng thời gian từ thất bại đến trở lại ranh giới: `124 − 100 = 24 s`.
- Khoảng thời gian lịch sử kể từ checkpoint: `100 − 70 = 30 s`.

**30 giây lịch sử không phải một thành phần cộng thêm vào 24 giây tương lai.** Làm vậy sẽ đếm hai cách nhìn của cùng tiến trình thành hai chi phí độc lập. Người chơi có thể đã khám phá nhánh phụ trong 30 giây đầu nhưng quay lại bằng lối tắt trong 18 giây sau.

`controlReady` là tín hiệu phần mềm đã bật điều khiển. Nó không chứng minh người chơi đã thấy cảnh, nghe xong thông báo hoặc sẵn sàng về nhận thức. Nếu cần đo điều đó, phải có định nghĩa quan sát riêng; không đổi tên một callback thành “người chơi đã hiểu”.

### 3.3. Đừng biến mẫu chưa hoàn thành thành số không

Nếu người chơi dừng trước khi đến lại ranh giới, `frontierReached = null`. Dữ liệu đó không có thời gian quay lại bằng 0. Có thể báo:

- Số lượt có đủ mốc để tính thời gian.
- Số lượt dừng, bị gián đoạn hoặc chưa tới ranh giới.
- Thời gian ở các lượt đã hoàn thành, với mẫu số rõ ràng.

Không được suy ra thời gian của mọi người từ riêng nhóm tiếp tục đến cuối.

### 3.4. Ước lượng thiết kế có thể giúp, nhưng có giả định

Với một đoạn thử thách lý tưởng hóa:

- Xác suất hoàn thành mỗi lần là `p > 0`.
- Mỗi lượt thành công mất `T_s`.
- Mỗi lượt không thành công mất `T_f`, rồi chi phí thử lại `R`.
- Các lượt độc lập, cùng xác suất và cùng phân bố thời gian giả định.

Kỳ vọng thỏa:

`E = p T_s + (1 − p)(T_f + R + E)`,

nên:

`E = T_s + ((1 − p) / p)(T_f + R)`.

Với `p = 0,5`, `T_s = 30 s`, `T_f = 20 s` và `R = 6 s`, kết quả là `56 s`. Đây là phép tính theo mô hình, không phải dự báo một nhóm người chơi thật. Họ có thể học nhanh, mệt dần, đổi cách chơi hoặc dùng hỗ trợ, làm `p` thay đổi.

Dùng công thức để hỏi “nếu phần lặp đã biết giảm thì sao?”, không dùng nó để tuyên bố mọi người chịu được một thời lượng cụ thể.

## 4. Đặt checkpoint theo biên học và biên khôi phục

### 4.1. Đặt trước điều cần luyện, không đặt trong trạng thái bất ổn

Một ứng viên checkpoint tốt thường nằm sau đoạn đã được công nhận nhưng trước đoạn người chơi cần luyện lại. Trong nhà kính:

1. Người chơi học mở cửa bằng công tắc.
2. Người chơi vượt một đoạn di chuyển.
3. Một khu mới yêu cầu kết hợp hai kỹ năng.

Checkpoint có thể nằm ở nền chờ giữa bước 2 và 3. Tuy nhiên, vị trí đó chỉ hợp lệ nếu cửa cần thiết, chìa khóa và trạng thái luống cây cũng khôi phục tương thích.

Không đặt mốc ngay trong lúc robot đang bị một nền di động kéo đi rồi chỉ lưu vị trí thế giới. Nếu cần checkpoint trên nền động, phải lưu danh tính nền, tọa độ tương đối, trạng thái nền và hợp đồng khi nền không còn. Phương án đơn giản hơn cho nguyên mẫu là chọn vùng đứng tĩnh.

### 4.2. Một vùng đứng cần được kiểm tra nhiều tầng

Có ít nhất bốn câu hỏi khác nhau:

1. **Hình học:** thân robot có khoảng trống không?
2. **Vận động:** sau khôi phục, bộ điều khiển có thể nhận thao tác và di chuyển không?
3. **Tiến trình:** từ trạng thái đồ vật và vật phẩm này có cách hoàn thành không?
4. **Trình bày:** camera, mục tiêu, focus và thông báo có giúp người chơi hiểu bước tiếp theo không?

Một truy vấn không chồng lấn chỉ trả lời một phần câu 1. Nó không chứng minh câu 2–4.

### 4.3. Khoảng cách có thể thay đổi theo lựa chọn hỗ trợ

Thử lại ngay trước thử thách, bỏ qua đoạn đã hoàn thành hoặc cho lưu thủ công có thể là các lựa chọn độc lập. Không nhất thiết giảm toàn bộ độ khó để giảm thao tác phải lặp. Tên tùy chọn nên mô tả hành vi, chẳng hạn “Giữ các công tắc đã mở khi thử lại”, thay vì phán xét người sử dụng.

XAG 108 khuyến khích lựa chọn độ khó, hỗ trợ phù hợp và cơ chế lưu để hạn chế mất tiến trình; hướng dẫn không thay cho kiểm tra tình huống cụ thể của trò chơi. Các chính sách trong bài là ví dụ tự thiết kế, không phải chứng nhận tuân thủ XAG. [Xbox: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options)

### 4.4. Công nhận checkpoint phải dễ nhận biết và trung thực

Thông báo nên trả lời được:

- Mốc nào vừa được kích hoạt?
- Thử lại sẽ quay về đâu?
- Vật phẩm/công tắc nào được giữ?
- Đây là mốc trong lượt hay bản lưu qua lần mở ứng dụng?

Dùng văn bản và dấu hiệu hình ảnh có nghĩa, không chỉ đổi màu một viên đèn. Không bắt buộc phát rung hoặc camera chuyển động để xác nhận. Không cho hiệu ứng “đã lưu” chạy trước khi snapshot đã được chấp nhận.

## 5. Viết bảng giữ lại/khôi phục/đặt lại trước khi viết code

### 5.1. Phân biệt ba động từ

- **Giữ lại:** dùng giá trị hiện hành, không quay về snapshot.
- **Khôi phục:** lấy giá trị đã cam kết tại checkpoint.
- **Đặt lại:** gán một giá trị hoặc trạng thái mặc định được quy định.

Ba hành vi này không hoán đổi được. “Giữ chìa khóa” có thể nghĩa là giữ chìa khóa vừa nhặt sau checkpoint, còn “khôi phục chìa khóa” nghĩa là lấy đúng inventory ở thời điểm checkpoint.

Chính sách của ví dụ là **khôi phục đồng bộ inventory và thế giới**. Nếu checkpoint chưa có chìa khóa, khi thử lại robot không có chìa nhưng chìa xuất hiện lại ở K. Nếu checkpoint đã có chìa, inventory có chìa và vật phẩm ở K không xuất hiện lại.

### 5.2. Bảng chính sách cho nhà kính

| Thành phần | Chính sách ví dụ | Bất biến cần giữ |
|---|---|---|
| Điểm neo người chơi | Khôi phục theo ID checkpoint | Điểm neo thuộc đúng màn và phiên bản |
| Chìa trong inventory | Khôi phục | Không đồng thời nằm trong inventory và trên thế giới |
| Chìa trên thế giới | Khôi phục cùng snapshot inventory | Không mất cả hai bản |
| Vận tốc | Đặt lại về 0 | Không mang xung chuyển động từ lượt cũ |
| Hành động đang thực hiện | Đặt lại về idle | Không tiếp tục callback tưới cây cũ |
| Đầu vào đang giữ | Chưa được chấp nhận cho đến khi thả | Thử lại không tự kích hoạt thao tác |
| Yêu cầu bất đồng bộ cũ | Vô hiệu bằng token | Không được ghi vào vòng đời mới |
| Số yêu cầu thử lại | Giữ lại, tăng khi nhận yêu cầu | Không quay ngược thống kê theo snapshot |
| Cấu hình giảm chuyển động | Giữ lại | Thử lại không đảo lựa chọn hỗ trợ |
| Giao diện/âm thanh chuyển tiếp | Xây lại từ trạng thái đã cam kết | Không phát lại hàng đợi thông báo cũ |
| Phần thưởng tài khoản lâu dài | Ngoài ví dụ | Cần sổ cam kết riêng nếu có |
| Dữ liệu ghi ra thiết bị | Không triển khai | Không thông báo bảo đảm ghi bền vững |

Nếu dự án muốn giữ đồ nhặt sau checkpoint, cần thiết kế chính sách khác: danh sách vật phẩm đã tiêu thụ, danh tính ổn định, xử lý phần thưởng trùng và điều kiện mở khóa sau khôi phục. Không chỉ đổi một ô trong bảng rồi giữ nguyên code.

### 5.3. Phân loại state theo quyền sở hữu

Một checkpoint không nên chụp mọi biến đang tồn tại trong scene:

- Dữ liệu thiết kế bất biến: bản đồ, danh sách điểm neo, phiên bản nội dung.
- Tiến trình khôi phục: inventory và trạng thái thế giới có liên hệ.
- Trạng thái tạm thời: vận tốc, animation, timer hành động, hàng đợi tương tác.
- Cấu hình người dùng: bản đồ phím, cỡ chữ, giảm hiệu ứng.
- Theo dõi phiên: số lượt thử, lỗi khôi phục và thời gian đã quan sát.
- Dữ liệu dài hạn: mở khóa hoặc thành tích, nếu trò chơi có.

Ranh giới này giúp tránh việc “load checkpoint” vô tình đổi cỡ chữ hoặc xóa thống kê của lần thất bại vừa xảy ra.

## 6. Có đường thắng từ đầu chưa đủ: kiểm tra cả trạng thái checkpoint

### 6.1. Một bản đồ sáu nơi

Ta có:

| Ký hiệu | Vai trò |
|---|---|
| S | Điểm vào màn |
| F | Ngã rẽ |
| K | Nơi lấy chìa; nhặt tự động khi đi vào |
| C | Khu checkpoint sau một lối xuống một chiều |
| G | Cổng yêu cầu mang chìa |
| E | Lối hoàn thành |

Các cạnh ban đầu:

```text
S <-> F <-> K
      |
      v
      C --(có chìa)--> G --> E
```

Không có lối từ C về F ở bản đầu. Chìa không bị tiêu thụ khi qua cổng. Để phân tích phần đi lại, **chưa tính thao tác thử lại hoặc nạp checkpoint là cạnh của đồ thị**.

Một đường thắng tồn tại:

`S → F → K → F → C → G → E`.

Nhưng người chơi cũng có thể đi:

`S → F → C`

mà chưa lấy chìa. Vị trí C đó không thể đi tiếp tới E bằng các cạnh di chuyển.

### 6.2. Đỉnh phải chứa tiến trình, không chỉ vị trí

Nếu chỉ tìm đường trên sáu tên nơi, bạn sẽ bỏ mất điều kiện chìa khóa. State nhỏ nhất đủ cho câu đố là:

`s = (place, hasKey)`.

Dùng hậu tố 0/1 để biểu diễn không/có chìa. Từ `(S, false)`, có chín state đạt được:

`S0, F0, K1, C0, F1, S1, C1, G1, E1`.

Không có `K0` vì vào K lập tức lấy chìa. Không có `G0` vì cạnh vào G yêu cầu chìa.

Để kiểm tra:

1. Duyệt xuôi từ state bắt đầu, ghi tất cả state và cạnh thực sự đạt được.
2. Xác định các state hoàn thành trong tập đó.
3. Duyệt ngược từ những state hoàn thành.
4. State đạt được nhưng không nằm trong tập duyệt ngược là ứng viên mắc kẹt.

Kết quả bản đầu: **điểm bắt đầu có đường thắng, nhưng C0 mắc kẹt**.

### 6.3. Hai cách sửa có ý nghĩa khác nhau

**Sửa bố cục:** thêm cạnh `C → F`. Người chơi có thể quay lại lấy chìa. Vẫn có chín state đạt được, nhưng không còn state mắc kẹt trong mô hình này.

**Cung cấp phục hồi rõ ràng:** giữ bố cục một chiều nhưng cho thử lại từ checkpoint trước đó ở S. Khi phân tích toàn hệ thống, phải thêm thao tác phục hồi và chính sách dữ liệu tương ứng. Đừng tự coi “khởi động lại cả màn” là một lối thoát nếu trò chơi không cho người chơi biết hoặc không cho thao tác đó.

Trong chương trình, bản đồ chưa sửa từ chối lưu C0, rồi minh họa phục hồi về S. Việc từ chối lưu **không tự đưa robot đang đứng ở C0 ra ngoài**. Trong lượt đang diễn ra, robot vẫn ở C cho đến khi luồng thử lại được thực hiện.

### 6.4. Điều gì chưa được chứng minh?

Duyệt state cho câu đố này chứng minh một thuộc tính trên **đồ thị và luật đã khai báo**. Nó chưa chứng minh:

- Khoảng trống vật lý đủ cho robot.
- Camera cho thấy lối quay lại.
- Cửa không bị một vật động chắn sau khi tải.
- Người chơi nhận ra chìa hoặc hiểu thông báo.
- Tất cả biến tiến trình trong trò chơi thật đã được đưa vào state.

Nếu còn công tắc, hộp, số lần dùng vật phẩm hoặc nhánh nhiệm vụ có ảnh hưởng, state phải chứa chúng hoặc một phép trừu tượng hóa bảo toàn thuộc tính cần kiểm tra. Bỏ qua điều kiện liên quan có thể tạo chứng minh sai.

## 7. Luồng thử lại: xác thực, áp dụng, công bố

### 7.1. Chỉ một nơi có quyền công bố trạng thái chơi

Một luồng rõ ràng gồm:

1. Nhận đúng một yêu cầu thử lại.
2. Đóng cổng gameplay input và tăng danh tính vòng đời.
3. Chọn snapshot, kiểm tra schema, màn và phiên bản.
4. Kiểm tra tính nhất quán inventory/thế giới và khả năng tiếp tục.
5. Kiểm tra điểm neo trong trạng thái thế giới sau khôi phục.
6. Chuẩn bị đầy đủ player/world; đặt lại transient state.
7. Áp dụng theo hợp đồng backend, kiểm tra danh tính yêu cầu lần nữa.
8. Công bố trạng thái đã khôi phục.
9. Đồng bộ camera/UI, cho biết trạng thái mới và chờ đầu vào về trung tính.
10. Mới nhận hành động gameplay tiếp theo.

```mermaid
flowchart TD
  A["Yêu cầu thử lại"] --> B["Khóa gameplay input, tăng life"]
  B --> C["Kiểm tra snapshot và phiên bản"]
  C --> D{"State có nhất quán và tiếp tục được?"}
  D -- "Có" --> E["Kiểm tra điểm neo và chuẩn bị đầy đủ"]
  D -- "Không" --> F["Thử điểm vào màn đã xác thực"]
  E --> G{"Backend chấp nhận?"}
  F --> G
  G -- "Không còn ứng viên" --> H["RECOVERY: giữ khóa, báo lựa chọn"]
  G -- "Có" --> I{"Token vẫn thuộc lượt hiện tại?"}
  I -- "Không" --> J["Bỏ completion cũ, không hồi sinh scene"]
  I -- "Có" --> K["Công bố player và world cùng nhau"]
  K --> L["Đồng bộ phản hồi, chờ thả thao tác"]
  L --> M["PLAYING và nhận hành động mới"]
```

Sơ đồ diễn đạt trách nhiệm, không phải lịch chính xác của mọi engine. Trong engine thật, hoàn tất scene, đồng bộ physics và sẵn sàng trình bày có thể là những mốc riêng.

### 7.2. Ba danh tính giải quyết ba loại cũ

Ví dụ dùng:

- `epoch`: thay đổi khi rời scene của lượt hiện tại.
- `life`: thay đổi khi nhận một yêu cầu khôi phục.
- `request`: số thứ tự yêu cầu thử lại.

Một completion phải khớp cả ba. Chỉ so sánh tên màn không đủ: người chơi có thể đã rời rồi mở lại cùng màn. Chỉ dùng cờ `is_loading` cũng không đủ: một yêu cầu cũ có thể hoàn tất trong lúc một yêu cầu mới đang chờ.

Đây là bảo vệ vòng đời trong mô hình, không phải cơ chế bảo mật mạng. Các số đếm tăng có kiểm tra giới hạn số nguyên an toàn, không dùng phép cuộn về 0.

### 7.3. Không hoàn tất được thì đừng giả vờ đã sẵn sàng

Nếu checkpoint chính không hợp lệ, có thể thử điểm vào màn đã xác thực. Nếu cả hai đều không áp dụng được:

- Giữ trạng thái `RECOVERY` và đóng gameplay input.
- Không công bố player mới với world cũ.
- Hiện lựa chọn thử lại, quay về menu hoặc báo lỗi theo chính sách sản phẩm.
- Không tự chạy vòng thử vô hạn.
- Không xóa bản lưu cũ chỉ để bỏ cảnh báo.

Ví dụ thử mỗi ứng viên nhiều nhất một lần trong một yêu cầu. Nó không tự di chuyển robot quanh bản đồ để tìm “điểm trống gần nhất”. Một phép tìm gần như vậy cần biết tập điểm hợp lệ, bán kính tối đa, cùng vùng chơi và tính tiếp tục của trạng thái; gần theo khoảng cách không đồng nghĩa đúng ngữ nghĩa.

## 8. Sản phẩm mẫu: checkpoint nhà kính có kiểm tra đường tiếp tục

Sản phẩm đầu-cuối của mục này là một chương trình thuần có thể chạy lại: nhận bản đồ, snapshot và yêu cầu thử lại; từ chối mốc C0 không có đường tiếp tục; khôi phục cặp inventory/world hoặc đi vào RECOVERY; cuối cùng in báo cáo JSON để đối chiếu. Đầu vào cụ thể nằm ở mục 8.1, toàn bộ mã ở 8.2, đầu ra chuẩn ở 8.3 và sáu quyết định thiết kế ở 8.4. Các nhánh sai phiên bản, điểm neo bị chiếm, backend từ chối và scene đã rời đều có phép kiểm tra trong mã, không phải lời hứa về một adapter engine chưa được tích hợp.

### 8.1. Hợp đồng của chương trình

Lưu khối JavaScript dưới đây thành `checkpoint-demo.cjs` rồi chạy:

```sh
node checkpoint-demo.cjs
```

Chương trình tự chứa, không tải package hoặc tài nguyên. Bản được thực thi khi soạn bài dùng Node.js v24.24.0. `node:assert/strict` kiểm tra kết quả trong bộ nhớ; tài liệu Assert giải thích chế độ so sánh nghiêm ngặt và ngoại lệ khi kiểm tra thất bại. [Node.js: Assert](https://nodejs.org/api/assert.html)

Đầu vào của bài thực hành là:

- Bản đồ sáu nơi ở mục 6, với công tắc có/không cạnh quay lại `C → F`.
- Hai điểm neo: `entry` ở S, hạng 0; `middle` ở C, hạng 1.
- Snapshot schema 1, phiên bản nội dung 1.
- Một chìa duy nhất: `hasKey` và `keyPresent` luôn đối nhau.
- Yêu cầu kích hoạt checkpoint có `epoch/life/seq`.
- Callback `blocked` và `apply` là adapter đồng bộ giả lập.

`blocked(id, snapshot, token)` nhận cả snapshot ứng viên để adapter có thể xét world sau khôi phục; nó phải trả đúng `false` khi điểm neo khả dụng; giá trị khác bị xem là không khả dụng. `apply(proposal, token)` chỉ được trả đúng `true` nếu chấp nhận; `false` phải không có biến đổi thấy được bên ngoài. Các callback của harness có hợp đồng không ném lỗi và không trả Promise. Adapter sản phẩm phải bắt lỗi tích hợp, giữ khóa điều khiển và đi vào nhánh phục hồi; không để ngoại lệ mở lại gameplay. Không truyền Promise rồi coi đó là xác nhận. Trong demo, mặc định `true` chỉ xác nhận số học, **không kiểm tra physics hoặc trạng thái render**.

Bộ điều phối này xử lý các lời gọi tin cậy trong tiến trình. Nó không có API nhập bản lưu từ mạng hoặc từ tệp chưa tin cậy; cấu trúc snapshot trong code không phải bộ giải mã an toàn cho dữ liệu bất kỳ.

### 8.2. Mã đầy đủ

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value) { checks++; assert.ok(value); }
function eq(a, b) { checks++; assert.deepEqual(a, b); }
function throws(fn) { checks++; assert.throws(fn); }
const copy = value => JSON.parse(JSON.stringify(value));
function freeze(value) {
  if (value && typeof value === "object") {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}
function counter(n) {
  if (!Number.isSafeInteger(n) || n < 0 ||
      n === Number.MAX_SAFE_INTEGER) throw Error("counter exhausted");
  return n + 1;
}
function level(withReturn) {
  const edges = [
    ["S","F",false], ["F","S",false],
    ["F","K",false], ["K","F",false],
    ["F","C",false], ["C","G",true], ["G","E",false]
  ];
  if (withReturn) edges.push(["C","F",false]);
  return freeze({
    id: "garden", version: 1,
    places: ["S","F","K","C","G","E"],
    edges,
    anchors: {
      entry: { place: "S", rank: 0 },
      middle: { place: "C", rank: 1 }
    }
  });
}
function validState(l, s) {
  return !!s && l.places.includes(s.place) &&
    typeof s.hasKey === "boolean" &&
    (s.place !== "K" || s.hasKey);
}
const sid = s => s.place + (s.hasKey ? "1" : "0");
function neighbours(l, s) {
  return l.edges
    .filter(e => e[0] === s.place && (!e[2] || s.hasKey))
    .map(e => ({ place: e[1], hasKey: s.hasKey || e[1] === "K" }));
}
function audit(l, start) {
  if (!validState(l, start)) throw Error("invalid graph state");
  const states = new Map([[sid(start), copy(start)]]);
  const adjacency = new Map();
  const queue = [copy(start)];
  for (let i = 0; i < queue.length; i++) {
    const s = queue[i], next = neighbours(l, s);
    adjacency.set(sid(s), next.map(sid));
    for (const n of next) {
      if (!states.has(sid(n))) {
        states.set(sid(n), n);
        queue.push(n);
      }
    }
  }
  const reverse = new Map([...states.keys()].map(id => [id, []]));
  for (const [from, dests] of adjacency) {
    for (const to of dests) reverse.get(to).push(from);
  }
  const wins = [...states.values()]
    .filter(s => s.place === "E").map(sid);
  const canWin = new Set(wins);
  const back = [...wins];
  for (let i = 0; i < back.length; i++) {
    for (const p of reverse.get(back[i])) {
      if (!canWin.has(p)) { canWin.add(p); back.push(p); }
    }
  }
  return {
    reachable: states.size,
    startCanWin: canWin.has(sid(start)),
    stranded: [...states.keys()].filter(id => !canWin.has(id)).sort()
  };
}
function record(l, checkpointId, body) {
  return freeze({
    schema: 1, levelId: l.id, contentVersion: l.version,
    checkpointId,
    player: { place: body.place, hasKey: body.hasKey },
    world: { keyPresent: body.keyPresent }
  });
}
function validRecord(l, r) {
  if (!r || r.schema !== 1 || r.levelId !== l.id ||
      r.contentVersion !== l.version) return false;
  const a = l.anchors[r.checkpointId];
  const p = r.player, w = r.world;
  if (!a || !p || !w || !validState(l, p) ||
      p.place !== a.place || typeof w.keyPresent !== "boolean" ||
      w.keyPresent === p.hasKey) return false;
  return audit(l, p).startCanWin;
}
function bodyFrom(r) {
  return {
    place: r.player.place, hasKey: r.player.hasKey,
    keyPresent: r.world.keyPresent,
    velocity: [0, 0], action: "idle"
  };
}
class Run {
  constructor(l) {
    this.l = l;
    this.body = {
      place: "S", hasKey: false, keyPresent: true,
      velocity: [0, 0], action: "idle"
    };
    this.entry = record(l, "entry", this.body);
    if (!validRecord(l, this.entry)) throw Error("bad entry");
    this.active = this.entry;
    this.epoch = 1; this.life = 1; this.serial = 0;
    this.lastActivationSeq = 0;
    this.phase = "PLAYING"; this.pending = null;
    this.inputArmed = true;
    this.retryRequests = 0;
    this.preferences = freeze({ reducedMotion: true });
  }
  move(to) {
    if (this.phase !== "PLAYING") return false;
    const next = neighbours(this.l, this.body).find(s => s.place === to);
    if (!next) return false;
    this.body = {
      ...this.body, ...next, keyPresent: !next.hasKey
    };
    return true;
  }
  activate(event) {
    if (this.phase !== "PLAYING" || !event ||
        event.epoch !== this.epoch || event.life !== this.life ||
        !Number.isSafeInteger(event.seq) ||
        event.seq <= this.lastActivationSeq) return false;
    const a = this.l.anchors[event.id];
    if (!a || a.place !== this.body.place ||
        a.rank < this.l.anchors[this.active.checkpointId].rank) return false;
    const proposal = record(this.l, event.id, this.body);
    if (!validRecord(this.l, proposal)) return false;
    this.active = proposal;
    this.lastActivationSeq = event.seq;
    return true;
  }
  exportRecord() { return copy(this.active); }
  requestRetry() {
    if (!["PLAYING","RECOVERY"].includes(this.phase)) return null;
    const nextLife = counter(this.life), nextSerial = counter(this.serial);
    const nextRequests = counter(this.retryRequests);
    this.life = nextLife; this.serial = nextSerial;
    this.retryRequests = nextRequests;
    this.phase = "RESTORING"; this.inputArmed = false;
    this.pending = freeze({
      epoch: this.epoch, life: this.life, request: this.serial
    });
    return copy(this.pending);
  }
  tokenMatches(t) {
    return !!t && !!this.pending &&
      this.phase === "RESTORING" &&
      t.epoch === this.epoch && t.life === this.life &&
      t.request === this.serial;
  }
  completeRetry(t, blocked = () => false, apply = () => true) {
    if (!this.tokenMatches(t)) return { status: "stale" };
    const seen = new Set();
    for (const r of [this.active, this.entry]) {
      if (!validRecord(this.l, r) || seen.has(r.checkpointId)) continue;
      seen.add(r.checkpointId);
      const occupied = blocked(r.checkpointId, copy(r), copy(t));
      if (!this.tokenMatches(t)) return { status: "stale" };
      if (occupied !== false) continue;
      const proposal = bodyFrom(r);
      // Adapter contract: false = no externally visible mutation.
      // In this pure demo, true only acknowledges numerical feasibility.
      const applied = apply(copy(proposal), copy(t));
      if (!this.tokenMatches(t)) return { status: "stale" };
      if (applied !== true) continue;
      this.body = proposal;
      this.active = freeze(copy(r));
      this.lastActivationSeq = 0;
      this.pending = null;
      this.phase = "PLAYING";
      return { status: "restored", checkpointId: r.checkpointId };
    }
    this.pending = null;
    this.phase = "RECOVERY";
    return { status: "needs-recovery" };
  }
  readAction(pressed) {
    if (typeof pressed !== "boolean") throw Error("boolean input required");
    if (this.phase !== "PLAYING") return false;
    if (!this.inputArmed) {
      if (!pressed) this.inputArmed = true;
      return false;
    }
    return pressed;
  }
  leaveScene() {
    this.epoch = counter(this.epoch);
    this.phase = "EXITED"; this.pending = null; this.inputArmed = false;
  }
}
function activation(run, id, seq) {
  return { epoch: run.epoch, life: run.life, id, seq };
}
function toMiddleWithKey(run) {
  for (const p of ["F","K","F","C"]) ok(run.move(p));
  ok(run.activate(activation(run, "middle", 1)));
}
function measuredRetryCost(t) {
  const names = ["failure","selected","worldReady","controlReady"];
  if (!t || names.some(n => !Number.isFinite(t[n]) || t[n] < 0)) {
    throw Error("invalid clock sample");
  }
  for (let i = 1; i < names.length; i++) {
    if (t[names[i]] < t[names[i-1]]) throw Error("reversed clock");
  }
  if (t.frontierReached !== null &&
      (!Number.isFinite(t.frontierReached) ||
       t.frontierReached < t.controlReady)) throw Error("bad frontier");
  return {
    choice: t.selected - t.failure,
    restore: t.controlReady - t.selected,
    replay: t.frontierReached === null ? null :
      t.frontierReached - t.controlReady,
    total: t.frontierReached === null ? null :
      t.frontierReached - t.failure
  };
}
const unsafe = level(false), repaired = level(true);
eq(audit(unsafe, {place:"S",hasKey:false}), {
  reachable:9, startCanWin:true, stranded:["C0"]
});
eq(audit(repaired, {place:"S",hasKey:false}), {
  reachable:9, startCanWin:true, stranded:[]
});
const trap = new Run(unsafe);
ok(trap.move("F")); ok(trap.move("C"));
const old = trap.exportRecord();
ok(!trap.activate(activation(trap, "middle", 1)));
eq(trap.exportRecord(), old);
eq(trap.body.place, "C"); // Rejecting a checkpoint does not move the robot.
const rescue = trap.requestRetry();
eq(trap.completeRetry(rescue), {status:"restored",checkpointId:"entry"});

const r = new Run(repaired);
toMiddleWithKey(r);
const saved = r.exportRecord();
ok(r.move("G")); ok(r.move("E"));
r.body.velocity = [7, -2]; r.body.action = "watering";
const t = r.requestRetry();
eq(r.requestRetry(), null);
ok(!r.move("G")); ok(!r.readAction(true));
eq(r.completeRetry({...t,life:t.life-1}), {status:"stale"});
eq(r.completeRetry(t), {status:"restored",checkpointId:"middle"});
eq(r.body, {
  place:"C",hasKey:true,keyPresent:false,velocity:[0,0],action:"idle"
});
eq(r.completeRetry(t), {status:"stale"});
eq(r.retryRequests, 1);
ok(r.preferences.reducedMotion);
ok(!r.readAction(true)); ok(!r.readAction(false)); ok(r.readAction(true));
saved.player.hasKey = false;
ok(r.exportRecord().player.hasKey); // No external alias.
const same = activation(r, "middle", 1);
ok(r.activate(same));
const snap = r.exportRecord();
ok(!r.activate(same)); eq(r.exportRecord(), snap);
ok(r.move("F")); ok(r.move("S"));
ok(!r.activate(activation(r, "entry", 2))); // No automatic downgrade.

const refresh = new Run(repaired);
ok(refresh.move("F")); ok(refresh.move("C"));
ok(refresh.activate(activation(refresh,"middle",1)));
eq(refresh.exportRecord().player.hasKey,false);
ok(refresh.move("F")); ok(refresh.move("K")); ok(refresh.move("F")); ok(refresh.move("C"));
ok(refresh.activate(activation(refresh,"middle",2)));
eq(refresh.exportRecord().player.hasKey,true);

const corrupt = new Run(repaired);
toMiddleWithKey(corrupt);
corrupt.active = {...corrupt.exportRecord(), contentVersion:99};
const ct = corrupt.requestRetry();
eq(corrupt.completeRetry(ct), {status:"restored",checkpointId:"entry"});
eq(corrupt.body.hasKey,false); eq(corrupt.body.keyPresent,true);
const occupied = new Run(repaired);
toMiddleWithKey(occupied);
const ot = occupied.requestRetry();
eq(occupied.completeRetry(ot, id => id==="middle"),
   {status:"restored",checkpointId:"entry"});
const denied = new Run(repaired);
toMiddleWithKey(denied);
const before = copy(denied.body), dt = denied.requestRetry();
eq(denied.completeRetry(dt, () => false, () => false),
   {status:"needs-recovery"});
eq(denied.body,before); eq(denied.phase,"RECOVERY"); ok(!denied.readAction(true));
const recovery = denied.requestRetry();
eq(denied.completeRetry(recovery),{status:"restored",checkpointId:"middle"});
const exiting = new Run(repaired);
const et = exiting.requestRetry(); exiting.leaveScene();
eq(exiting.completeRetry(et),{status:"stale"}); eq(exiting.phase,"EXITED");

const reentrant = new Run(repaired);
const reentrantToken = reentrant.requestRetry();
eq(reentrant.completeRetry(reentrantToken, () => false, () => {
  reentrant.leaveScene(); return true;
}), {status:"stale"});
eq(reentrant.phase,"EXITED");

for (let i = 0; i < 100; i++) {
  const rt = r.requestRetry();
  eq(r.completeRetry(rt),{status:"restored",checkpointId:"middle"});
  eq(r.body.hasKey,true); eq(r.body.keyPresent,false);
  eq(r.body.velocity,[0,0]); eq(r.body.action,"idle");
  eq(r.pending,null);
}
eq(r.retryRequests,101);
eq(measuredRetryCost({
  failure:100,selected:103,worldReady:105,controlReady:106,frontierReached:124
}), {choice:3,restore:3,replay:18,total:24});
eq(measuredRetryCost({
  failure:100,selected:103,worldReady:105,controlReady:106,frontierReached:null
}), {choice:3,restore:3,replay:null,total:null});
throws(() => measuredRetryCost({
  failure:100,selected:99,worldReady:105,controlReady:106,frontierReached:124
}));
throws(() => counter(Number.MAX_SAFE_INTEGER));
const inconsistent = copy(new Run(repaired).entry);
inconsistent.world.keyPresent = false;
ok(!validRecord(repaired,inconsistent));
console.log(JSON.stringify({
  checks,
  unsafe:audit(unsafe,{place:"S",hasKey:false}),
  repaired:audit(repaired,{place:"S",hasKey:false}),
  restored:r.body,
  retryCost:measuredRetryCost({
    failure:100,selected:103,worldReady:105,controlReady:106,frontierReached:124
  })
},null,2));
```

### 8.3. Kết quả cần đối chiếu

Không sửa code, chương trình in:

```json
{
  "checks": 678,
  "unsafe": {
    "reachable": 9,
    "startCanWin": true,
    "stranded": [
      "C0"
    ]
  },
  "repaired": {
    "reachable": 9,
    "startCanWin": true,
    "stranded": []
  },
  "restored": {
    "place": "C",
    "hasKey": true,
    "keyPresent": false,
    "velocity": [
      0,
      0
    ],
    "action": "idle"
  },
  "retryCost": {
    "choice": 3,
    "restore": 3,
    "replay": 18,
    "total": 24
  }
}
```

`checks = 678` là số lời gọi kiểm tra thành công trong harness, có cả các kiểm tra lặp 100 vòng khôi phục. Đây không phải 678 tình huống chơi độc lập, số mẫu người dùng, số frame đo hay chỉ số bao phủ toàn bộ engine.

Những kết luận đáng chú ý:

- Đồ thị ban đầu có đường thắng nhưng vẫn có state C0 mắc kẹt.
- Bổ sung lối quay lại loại state mắc kẹt trong tập state đã mô hình hóa.
- Snapshot ở C với chìa khôi phục cùng lúc inventory có chìa và thế giới không còn chìa.
- Vận tốc và hành động tạm thời không được phục hồi từ lượt trước.
- Một completion lặp lại không tăng số lần thử hoặc áp dụng thêm.
- Nếu scene thay đổi trong adapter, phần công bố trong bộ nhớ bị chặn bởi kiểm tra token.
- Một snapshot sai phiên bản và một điểm neo bị chiếm có thể dẫn về entry.
- Nếu backend từ chối mọi ứng viên, hệ thống không mở gameplay input.
- `null` ở thời điểm trở lại thử thách vẫn là thiếu quan sát, không phải 0 giây.

### 8.4. Đọc các quyết định trong code

**Không tự lùi checkpoint.** Hạng thấp hơn bị từ chối trong kích hoạt tự động. Đi qua lại điểm vào không làm mất checkpoint middle. Nếu muốn cho chọn mốc cũ bằng menu, đó là một lệnh riêng cần nêu rõ tác động.

**Có thể cập nhật cùng checkpoint bằng một lần kích hoạt mới.** `seq` mới hợp lệ cho phép lưu lại middle sau khi đã quay về lấy chìa. Bản sao của cùng sự kiện không ghi thêm. Nguồn tạo sự kiện vẫn phải phân biệt một lần vào vùng mới với callback chồng lặp; bộ đếm không tự suy ra ý định.

**Không chia sẻ tham chiếu snapshot với người gọi.** Export trả bản sao; snapshot nội bộ được đóng băng sâu cho dữ liệu JSON đơn giản. Mô hình không chứa các đối tượng engine, tài nguyên, vòng tham chiếu, `BigInt` hoặc kiểu dữ liệu cần bộ tuần tự hóa khác.

**Chọn điểm neo và áp dụng world là một cặp.** Khi fallback về entry, inventory trở lại chưa có chìa và chìa xuất hiện ở K. Không lấy player của entry ghép với world của middle.

**Không thưởng khi kích hoạt.** Chương trình không phát tiền, vật phẩm hoặc thành tích. Nếu thêm phần thưởng, phải định nghĩa sổ cam kết và danh tính sự kiện riêng; chặn ghi snapshot lặp không tự bảo đảm phần thưởng không lặp trong mọi đường code.

**Thử lại không đồng nghĩa load thành công trong sản phẩm.** Hàm đồng bộ chỉ mô phỏng đường điều phối. Việc hiển thị, đổi scene, kiểm tra hình học và ghi ra đĩa cần các adapter và mốc xác nhận riêng.

## 9. Từ mô hình tới engine: những phần phải chứng minh thêm

### 9.1. Player pose không chỉ có tọa độ

Trong nguyên mẫu thực, cần xác định:

- Dùng vị trí toàn cục hay vị trí tương đối một gốc màn.
- Đơn vị hình học và kích thước thân.
- Hướng đứng/quay mặt cần được phục hồi hay đặt lại.
- Vận tốc tuyến tính, trạng thái leo/thang, tiếp xúc nền và tác động nền động.
- Hành động đang chờ, bộ đệm nhấn, bộ đếm hỗ trợ và quyền sở hữu animation.
- Liên kết mục tiêu tương tác đã hết vòng đời.

Godot `CharacterBody2D` cung cấp trạng thái vận tốc và phương thức di chuyển/va chạm; việc dịch chuyển đến một pose không thay cho toàn bộ hợp đồng reset bộ điều khiển của dự án. Kiểm tra chuyển động sau bước physics tiếp theo, không suy ra từ một phép gán vị trí. [Godot 4.5: CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html)

### 9.2. Scene sẵn sàng khác physics và giao diện sẵn sàng

Nếu dùng Godot đổi scene, `scene_changed` được tài liệu dùng để truy cập scene mới sau khi được thêm và khởi tạo. Điều đó hữu ích cho giai đoạn nối lại tham chiếu, nhưng không tự chứng minh mọi tài nguyên tùy biến, camera hay nhiệm vụ tải riêng đã xong. [Godot 4.5: SceneTree](https://docs.godotengine.org/en/4.5/classes/class_scenetree.html)

Một giao thức tích hợp có thể quy định:

1. Scene mới đã có các entity bắt buộc.
2. Đã dựng world từ snapshot, chưa nhận input.
3. Đã xác thực điểm neo trong world đó.
4. Đã đặt player và reset state điều khiển.
5. Một bước kiểm tra physics xác nhận điều kiện tiếp tục.
6. Camera/HUD đã nhận snapshot mới theo cùng epoch.
7. Hiện thông báo khôi phục và mở cổng input theo chính sách rearm.

Đây là checklist cho adapter, không phải tuyên bố luôn phải đợi chính xác một frame trong mọi engine.

### 9.3. Đặt lại nội suy và phản hồi cũ

Khi bật physics interpolation, một phép dịch chuyển xa có thể làm ảnh chuyển từ pose cũ đến mới. Godot cung cấp `reset_physics_interpolation()` và hướng dẫn gọi sau khi di chuyển node; xử lý này không xóa vận tốc hay làm điểm đứng trở nên an toàn. [Godot 4.5: Node](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-reset-physics-interpolation)

Ngoài hình ảnh:

- Camera cần biết đây là cut/teleport, không nhất thiết là chuyển động cần làm mượt.
- Âm thanh vòng thuộc lượt cũ phải dừng hoặc chuyển theo chính sách.
- Toast cũ, thoại cũ và tác vụ haptic cũ không được phát lại chỉ vì view vừa tạo.
- UI nên dựng số liệu từ snapshot đã xác nhận, không tự cộng lại các sự kiện lịch sử.
- Đầu vào giữ từ màn xác nhận không được rơi xuyên thành hành động gameplay.

Mỗi backend cần token vòng đời phù hợp. Việc chặn callback ở bộ điều phối không tự dọn tác dụng phụ mà backend đã tạo trước đó.

### 9.4. Người giữ state qua scene cần có chủ

Một manager sống qua scene có thể giữ checkpoint trong lượt. Godot Autoload là một cơ chế để duy trì node/trạng thái giữa các scene; nó vẫn cần thiết kế quyền sở hữu và cleanup đúng, không phải một bản lưu bền vững tự động. [Godot 4.5: Singletons (Autoload)](https://docs.godotengine.org/en/4.5/tutorials/scripting/singletons_autoload.html)

Tránh cho cả player, trigger, menu và Autoload tự ghi checkpoint theo các định dạng khác nhau. Trigger gửi ý định kích hoạt; một nơi quyết định cam kết. Player/UI quan sát trạng thái đã công bố.

### 9.5. Khi phiên bản thay đổi

Demo từ chối `contentVersion` khác và fallback về entry của phiên bản hiện hành. Dự án có nhiều nội dung cần chính sách rõ hơn:

- Điểm neo cũ còn cùng ý nghĩa không?
- Item ID cũ có bản ánh xạ không?
- Cửa đã mở có còn trên đường chính không?
- Việc bỏ mốc cũ có làm mất tiến trình ngoài điều người chơi đã đồng ý không?
- Có thể giữ bản lưu nguồn để phục hồi hoặc hỗ trợ không?

Không đơn giản kẹp tọa độ về biên màn mới rồi tuyên bố “migration thành công”. Hợp lệ về tọa độ không bảo toàn ý nghĩa tiến trình.

## 10. Kiểm tra khoảng cách thất bại trong chơi thử

### 10.1. Một buổi thử có câu hỏi cụ thể

Ví dụ câu hỏi thiết kế:

> “Người chơi đang phải lặp lại đoạn đã hiểu trước khi được luyện lại câu đố cổng, hay họ cần đoạn đó để định hướng?”

Đây là câu hỏi có thể quan sát. “Checkpoint này có vui không?” quá rộng nếu không biết đoạn lặp, điều khiển, camera hay câu đố đang gây vấn đề.

Chuẩn bị hai bản nội dung có cùng câu đố nhưng khác biên checkpoint. Ghi rõ thành phần thay đổi; không vừa dời checkpoint, đổi tốc độ, đổi camera và tăng phần thưởng rồi gán toàn bộ khác biệt cho checkpoint.

### 10.2. Các mốc và dữ liệu tối thiểu

Một bản ghi kỹ thuật có thể gồm:

| Field | Ý nghĩa | Điều không được tự suy ra |
|---|---|---|
| `buildId/contentVersion` | Bản nội dung được thử | Không đồng nghĩa cùng cài đặt thiết bị |
| `checkpointId/policyId` | Mốc và quy tắc giữ/reset | Không chỉ là tọa độ |
| `attemptId` | Ghép các sự kiện cùng lượt | Không phải danh tính thật người tham gia |
| `failure` | Luật gameplay yêu cầu thử lại | Không phải chẩn đoán năng lực |
| `selected` | Lệnh thử lại được nhận | Không biết người chơi đã quyết định từ lúc nào |
| `worldReady` | World đã được dựng | Không biết họ đã thấy world |
| `controlReady` | Gameplay input được bật | Không biết họ đã sẵn sàng thao tác |
| `frontierReached` | Lại tới ranh giới đã định nghĩa | Có thể thiếu nếu họ dừng |
| `outcome` | Tiếp tục/dừng/gián đoạn/lỗi hệ thống | Không gộp tất cả thành thất bại của người chơi |

Đồng hồ phải cùng miền và đơn vị. Không trừ simulation tick đang bị pause với đồng hồ thời gian thực của UI. Nếu nhiều tiến trình có clock khác nhau, cần ánh xạ và độ bất định; ví dụ trong bài chưa triển khai.

Không cần ghi nội dung nhận dạng hoặc mọi phím bấm nếu câu hỏi chỉ cần các mốc này. Khi thử với người thật, giải thích mục đích, dữ liệu và quyền dừng; không buộc họ lặp đến khi mệt để tạo đủ mẫu.

### 10.3. Quan sát ngoài con số

Có thể hỏi sau một lượt:

- Bạn nghĩ lần thử lại vừa giữ lại những gì?
- Bước tiếp theo sau checkpoint có rõ không?
- Bạn có muốn lặp lại đoạn đường vừa qua không, và vì sao?
- Nếu đổi tùy chọn hỗ trợ, bạn có hiểu tiến trình nào thay đổi không?

Không kết luận “càng ít lần thử càng tốt” một cách tự động. Một màn có thể quá khó hiểu nên người chơi không thử tiếp; một màn có thử lại nhanh có thể khuyến khích luyện tập nhiều lần. Ghép số lượt với mục tiêu thiết kế và lời giải thích được người tham gia cho phép ghi lại.

### 10.4. Chuẩn kiểm tra dựa trên hành vi

Một bộ chấp nhận của nguyên mẫu có thể yêu cầu:

- Mọi checkpoint được tác giả chỉ định đều có kiểm thử phục hồi từ snapshot thực tế.
- Thử lại 100 lần không tạo thêm chìa, tự phát hành động hoặc đổi cấu hình.
- Tất cả phương án fallback đều có thông báo và lối thao tác bằng thiết bị đang hỗ trợ.
- Lỗi backend không tạo player chạy được trong world chưa hoàn chỉnh.
- Có quan sát người thật về phần phải lặp và sự rõ ràng sau khôi phục.

Bốn mục đầu có thể hỗ trợ bằng kiểm thử phần mềm. Mục cuối chưa được thực hiện chỉ vì chương trình JavaScript in PASS.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Robot trở lại điểm đúng nhưng không qua được cổng | Inventory và world lấy từ hai mốc | Khôi phục một snapshot cặp, kiểm tra bất biến chìa/cổng |
| Có hai chìa sau nhiều lần thử | Đồ thế giới reset nhưng inventory giữ không có sổ nguồn | Chọn chính sách nhất quán; dùng ID ổn định nếu giữ tiến trình sau mốc |
| Không có chìa ở đâu cả | Cả inventory và world đều bị xóa | Kiểm tra bảo toàn vật phẩm bắt buộc, từ chối snapshot lỗi |
| Vừa trở lại đã trượt khỏi nền | Vận tốc hoặc trạng thái bộ điều khiển cũ | Reset transient state và kiểm tra bước physics kế tiếp |
| Camera quét qua cả màn sau tải | Teleport bị coi như chuyển động bình thường | Báo cut cho camera; xử lý nội suy theo engine |
| Giữ nút thử lại làm robot tưới cây ngay | Input xác nhận đi xuyên qua biên scene | Đóng cổng gameplay và chờ thả về trung tính |
| Đi lùi làm mất checkpoint mới | Trigger cũ ghi vô điều kiện | Quy tắc ưu tiên/hạng hoặc lệnh chọn mốc riêng |
| Bấm thử lại hai lần tạo hai player | Nhiều nơi điều phối, không chặn yêu cầu chồng | Một owner, token yêu cầu và commit một lần |
| Load cũ hoàn tất sau khi đã về menu | Chỉ dùng tên màn hoặc cờ loading | Xác thực epoch/life/request trước công bố |
| Vẫn chạy sau khi mọi điểm neo bị chặn | Bỏ qua lỗi apply hoặc mặc định luôn thành công | Giữ RECOVERY, nêu lựa chọn, không mở input |
| Màn được báo có đường thắng nhưng checkpoint mắc kẹt | Tìm đường chỉ từ S hoặc chỉ theo vị trí | Duyệt state có tiến trình và kiểm tra ngược mọi state đạt được |
| Thông báo “đã lưu” nhưng đóng app mất mốc | Snapshot bộ nhớ bị gọi như ghi bền vững | Phân biệt loại cam kết trong state và trong câu chữ |
| Số đo quay lại trung bình quá nhỏ | Lượt chưa trở lại bị gán 0 | Giữ null/outcome và mẫu số quan sát đầy đủ |
| Cải tiến checkpoint không được người chơi cảm nhận | Đã giảm mét nhưng không giảm đoạn chờ/lặp | Quan sát thành phần chi phí và thông tin thực sự phải làm lại |

Bảng là tập giả thuyết chẩn đoán. Hãy tái hiện và xác nhận nguyên nhân trước khi sửa nhiều hệ thống cùng lúc.

## 12. Bài thực hành

Các bài độc lập. Không mang state đã sửa ở bài trước sang bài sau trừ khi đề nói rõ.

### Bài 1: tính chi phí thử lại, không đếm hai lần

Cùng một clock giây ghi:

- Checkpoint được cam kết ở `215`.
- Thất bại ở `240`.
- Chọn thử lại ở `244`.
- World sẵn sàng ở `247`.
- Điều khiển sẵn sàng ở `249`.
- Lại tới ranh giới thử thách ở `270`.

Tính thời gian lựa chọn, khôi phục sau lựa chọn, lặp đường đã biết, tổng từ thất bại đến ranh giới và thời gian lịch sử từ checkpoint đến thất bại. Giải thích vì sao không cộng tất cả thành một tổng.

### Bài 2: kiểm tra mốc có đường tiếp tục

Dùng đúng đồ thị S/F/K/C/G/E của mục 6, tự nhặt chìa khi vào K, không tiêu thụ chìa, không có reset trong đồ thị đi bộ.

1. Nêu đường thắng từ S0.
2. Nêu một đường đến state không đi tiếp được.
3. Ghi số state đạt được và danh sách state mắc kẹt.
4. Thêm `C → F` rồi chạy lại.
5. Nếu chỉ từ chối ghi checkpoint ở C0, robot hiện tại có tự ra khỏi C không?

Có thể dùng `audit` trong chương trình để kiểm tra đáp án, nhưng hãy tự giải thích ý nghĩa kết quả.

### Bài 3: viết chính sách khôi phục có bảo toàn vật phẩm

Một snapshot hợp lệ của bản đồ đã sửa nằm tại middle:

```text
player = { place: C, hasKey: true }
world  = { keyPresent: false }
```

Sau đó robot tới E, vận tốc thành `[8, -3]`, hành động là `watering`. Cấu hình hiện tại `reducedMotion = true`. Đây là yêu cầu thử lại đầu tiên của phiên; adapter chấp nhận.

Viết state ngay sau khôi phục: place, inventory, vật phẩm thế giới, vận tốc, hành động, số yêu cầu thử lại và cấu hình. Nêu chuỗi đầu vào `true, false, true` qua `readAction` sau khôi phục sẽ trả gì.

### Bài 4: thứ tự kích hoạt và vòng đời

Xét độc lập một Run đang ở C của bản đồ đã sửa, body có chìa, active middle. Đặt:

```text
epoch = 4
life = 9
lastActivationSeq = 12
```

Lần lượt gửi:

1. `{epoch:4, life:9, id:"middle", seq:12}`.
2. `{epoch:4, life:9, id:"entry", seq:13}`.
3. `{epoch:4, life:9, id:"middle", seq:13}`.
4. `{epoch:4, life:8, id:"middle", seq:14}`.

Chỉ xét kiểm tra trong chương trình. Yêu cầu nào thành công? Sau đó nhận retry, life tăng lên 10 và khôi phục xong; callback cũ mang life 9 có được ghi checkpoint không? Vì sao không đủ nếu chỉ kiểm tra seq?

### Bài 5: lỗi điểm neo và lỗi backend

Mỗi ca dưới đây bắt đầu từ một Run riêng của bản đồ đã sửa. Run đã kích hoạt middle khi có chìa.

- Ca A: `blocked("middle") = true`, entry không bị chặn, apply chấp nhận.
- Ca B: cả hai điểm neo không bị chặn nhưng apply luôn trả `false` và không tạo tác dụng phụ.
- Ca C: trong apply, scene được đánh dấu đã rời bằng `leaveScene()` rồi callback trả `true`.

Nêu status và quyền điều khiển. Với A, nêu cặp chìa trong inventory/thế giới. Với B, có được báo “khôi phục thành công” không? Với C, có được đưa phase về PLAYING không?

### Bài 6: kết luận từ một tập quan sát nhỏ

Có bốn lượt A/B/C/D của cùng build và policy:

| Lượt | Tổng từ thất bại đến ranh giới | Outcome |
|---|---:|---|
| A | 24 s | Có đủ mốc |
| B | 30 s | Có đủ mốc |
| C | Chưa có mốc ranh giới | Người tham gia chọn dừng |
| D | 18 s | Có đủ mốc |

Tính trung bình trên các lượt có đủ mốc. Viết một câu báo cáo đúng, một câu báo cáo sai cần tránh và hai câu hỏi tiếp theo giúp phân biệt chi phí hệ thống với phần lặp đường. Không suy đoán lý do người C dừng nếu chưa có thông tin họ cho phép sử dụng.

<details>
<summary>Đáp án và giải thích để tự đối chiếu</summary>

**Bài 1.** Lựa chọn `4 s`; khôi phục sau lựa chọn `5 s`; lặp `21 s`; tổng tương lai `30 s`. Thời gian lịch sử từ checkpoint đến thất bại là `25 s`. `4 + 5 + 21 = 30`; cộng thêm 25 sẽ trộn tiến trình quá khứ với thời gian quay lại tương lai, không phải một phân rã thời gian hợp lệ. `worldReady = 247` nằm trước `controlReady = 249`; hai giây cuối vẫn thuộc khôi phục tới khi bật điều khiển.

**Bài 2.** Đường thắng là `S0 → F0 → K1 → F1 → C1 → G1 → E1`. Đường `S0 → F0 → C0` đến ngõ cụt. Bản đầu có 9 state đạt được và chỉ C0 mắc kẹt. Thêm `C → F` vẫn 9 state, nhưng tập mắc kẹt rỗng. Từ chối checkpoint chỉ giữ snapshot cũ; robot đang ở C0 vẫn ở đó. Cần lối quay lại hoặc một thao tác phục hồi rõ ràng về mốc trước, với dữ liệu khôi phục đã định nghĩa.

**Bài 3.** Sau khôi phục: `place = C`, `hasKey = true`, `keyPresent = false`, `velocity = [0,0]`, `action = idle`, `retryRequests = 1` và `reducedMotion = true`. Cấu hình không nằm trong snapshot tiến trình. Ba lần đọc `true, false, true` lần lượt trả `false, false, true`: lần giữ cũ bị chặn, lần thả chỉ tái trang bị cổng, lần nhấn sau được chấp nhận. Đây là cổng rearm, không phải bộ phân tích mọi cạnh nhấn/thả của một engine.

**Bài 4.** Yêu cầu 1 thất bại vì seq không tăng. Yêu cầu 2 thất bại: vừa không ở điểm entry vừa không cho tự lùi về hạng thấp; chỉ một điều kiện này cũng đủ. Yêu cầu 3 thành công và cập nhật lastActivationSeq thành 13. Yêu cầu 4 sai life nên thất bại. Sau retry, callback life 9 vẫn bị từ chối dù seq lớn hơn: nó thuộc vòng đời trước. Seq chỉ có ý nghĩa trong phạm vi danh tính đã quy định, không thay cho epoch/life.

**Bài 5.** A trả `restored/entry`, inventory không có chìa và chìa xuất hiện lại ở K. Phase là PLAYING nhưng gameplay action còn chờ rearm; “có phase chơi” và “đã nhận nút đang giữ” khác nhau. B trả `needs-recovery`, giữ RECOVERY và khóa gameplay input; không báo thành công. Body trong bộ nhớ không bị thay bằng một nửa snapshot. C trả `stale` và phase vẫn EXITED: kiểm tra token sau callback không cho completion cũ hồi sinh scene. Backend thật vẫn phải tự dọn các tài nguyên/tác dụng phụ ngoài bộ nhớ mà nó đã tạo; token không phải rollback phổ quát.

**Bài 6.** Trung bình là `(24 + 30 + 18) / 3 = 24 s`. Báo cáo đúng: “Ba lượt có đủ mốc quay lại ranh giới có trung bình 24 giây; một lượt dừng trước mốc nên không có tổng thời gian quay lại.” Báo cáo sai: “Trung bình của cả bốn lượt là 18 giây” do gán lượt C bằng 0. Hai câu hỏi hữu ích là: “Sau khi chọn thử lại, bao lâu mới bật lại điều khiển?” và “Sau khi bật lại điều khiển, người chơi phải lặp những bước đã biết nào?” Cần dữ liệu phân rã để trả lời; tổng đơn lẻ chưa cho biết nút thắt.

</details>

## 13. Câu hỏi tự kiểm tra

Trước khi áp dụng vào dự án, hãy tự trả lời:

1. Nếu mốc chỉ lưu trong RAM, câu thông báo nào không nên dùng?
2. Một điểm đứng không chồng tường nhưng thiếu chìa bắt buộc có phải checkpoint hợp lệ không?
3. Nếu giữ inventory hiện hành nhưng reset toàn bộ đồ thế giới, phải giải quyết bất biến nào?
4. Đường thắng từ S0 có chứng minh C0 tiếp tục được không?
5. Vì sao tăng life ngay khi nhận thử lại, thay vì chờ khi tải xong?
6. Vì sao không nhận input đang giữ ngay sau khôi phục?
7. Callback trả true có đủ để khẳng định người chơi đã thấy và hiểu cảnh không?
8. Khi không còn ứng viên khôi phục hợp lệ, hệ thống phải thể hiện trạng thái gì?

Một câu trả lời tốt phải chỉ ra điều kiện và hành vi quan sát được, không chỉ dùng các từ “an toàn”, “ổn định” hoặc “trải nghiệm tốt”. Nếu chưa trả lời được một câu, quay lại bảng chính sách hoặc hợp đồng tương ứng rồi sửa một tình huống kiểm thử cụ thể.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. Không dùng “Đã lưu lên thiết bị” hay hứa giữ tiến trình sau khi đóng ứng dụng. Chỉ có cam kết trong RAM, nên câu “Điểm thử lại đã cập nhật trong lượt” phản ánh đúng mức bảo đảm.
2. Chưa thể kết luận chỉ từ hình học. Nếu trạng thái thiếu chìa không có đường lấy lại chìa hoặc thao tác phục hồi đã định nghĩa thì mốc không hợp lệ; trên bản đồ có C → F, thiếu chìa vẫn có thể tiếp tục. Phải kiểm tra cả tiến trình và quyền điều khiển.
3. Phải giữ bất biến vật phẩm bắt buộc có đúng nguồn hợp lệ, không nhân đôi và không biến mất. Nếu giữ chìa hiện hành nhưng tạo lại chìa ở K, reset đơn giản sẽ phá bảo toàn; cần chính sách world tương ứng và danh tính vật phẩm.
4. Không. Đường thắng chỉ chứng minh tồn tại một chuỗi lựa chọn từ S0; nhánh S0 → F0 → C0 vẫn mắc kẹt. Kiểm tra ngược trên toàn tập state đạt được phân biệt hai thuộc tính đó.
5. Tăng life ngay khi nhận thử lại làm callback hành động của lượt trước hết hiệu lực trong suốt giai đoạn khôi phục. Nếu chờ tải xong mới tăng, callback cũ có thể ghi state trong khoảng chuyển tiếp; epoch và request vẫn cần để phân biệt scene và yêu cầu.
6. Nút xác nhận thử lại có thể vẫn đang được giữ khi scene chơi xuất hiện. Chờ thả rồi nhấn lại tránh biến cùng một cử chỉ thành hành động mới; đây là hàng rào rearm, không tự thay thế bộ đọc cạnh input của engine.
7. Không. Giá trị true chỉ có nghĩa theo hợp đồng adapter; trong demo nó chấp nhận đề xuất số học. Physics, camera/HUD đã trình bày và người chơi đã nhận biết là các mốc khác, cần kiểm tra hoặc quan sát riêng.
8. Giữ RECOVERY, khóa gameplay input và trình bày lựa chọn phục hồi có thể thao tác. Không phát thông báo thành công, không ghép player mới với world cũ và không chạy vòng thử vô hạn, vì chưa có một trạng thái chơi đầy đủ được chấp nhận.

</details>

## 14. Bộ ca kiểm tra cho nguyên mẫu

| Nhóm | Ca cần chạy | Kết quả mong đợi của chính sách trong bài |
|---|---|---|
| Điểm bắt đầu | Scene mới, cấu hình đã tùy chỉnh | Vào đúng S; không đảo cấu hình |
| Tiến trình | Middle có chìa, thử lại | C và cặp có chìa/không còn chìa thế giới |
| Tiến trình | Middle chưa chìa trên bản đồ có lối quay lại | C và cặp chưa chìa/chìa ở K; vẫn đi lấy được |
| Phiên bản | Snapshot contentVersion cũ | Không ghép dữ liệu; thử entry hợp lệ |
| Hình học | Điểm middle bị chiếm | Thử entry theo giới hạn của adapter |
| Backend | Mọi ứng viên bị từ chối | RECOVERY; không mở input |
| Vòng đời | Cùng completion gửi hai lần | Chỉ lần đầu có thể áp dụng |
| Vòng đời | Rời scene khi đang khôi phục | Completion cũ không đưa phase về chơi |
| Input | Giữ xác nhận qua biên thử lại | Chặn đến khi thả và nhấn lại |
| Tài nguyên | Thử lại 100 lần | Không nhân đôi/mất chìa; không tích callback |
| Giao diện | Checkpoint trong lượt, chưa ghi tệp | Câu chữ không hứa ghi bền vững |
| Đo lường | Không có frontierReached | Null/censored, không gán 0 |

Các ca đầu chạy được một phần trong chương trình thuần. Các ca hình học, camera, font, thiết bị và quan sát con người phải được nối vào engine hoặc buổi thử thật; cột mong đợi là kế hoạch chấp nhận, không phải kết quả đã thực hiện.

## 15. Checklist nghiệm thu

- [ ] Phân biệt điểm vào, checkpoint trong lượt, điểm thử lại cục bộ và bản lưu bền vững; thông báo đúng mức cam kết.
- [ ] Snapshot ghi đúng schema, levelId, contentVersion và checkpointId; dữ liệu không tương thích bị từ chối trước khi áp dụng.
- [ ] Inventory và world được khôi phục cùng một snapshot; chìa bắt buộc không đồng thời tồn tại hai nơi hoặc mất cả hai nguồn.
- [ ] Vận tốc, hành động, callback và phản hồi tạm thời cũ được đặt lại/vô hiệu; cấu hình hỗ trợ và bộ đếm phiên không bị snapshot quay ngược.
- [ ] Kiểm thử đồ thị chưa sửa trả đúng 9 state và C0 mắc kẹt; thêm C → F trả 9 state và tập mắc kẹt rỗng.
- [ ] Mọi checkpoint thực tế có kiểm tra hình học, vận động và khả năng tiếp tục trên world sau khôi phục, không chỉ kiểm tra tọa độ.
- [ ] Một owner điều phối thử lại; epoch/life/request chặn completion cũ, lặp và completion đến sau khi rời scene.
- [ ] Kích hoạt tự động không tự hạ hạng checkpoint; sự kiện trùng hoặc seq không tăng không ghi snapshot mới.
- [ ] Điểm neo bị chiếm hoặc snapshot lỗi dẫn tới fallback đã xác thực; khi backend từ chối mọi ứng viên, RECOVERY vẫn khóa gameplay input.
- [ ] Giữ nút xác nhận qua khôi phục không tự phát hành động; phép thử true → false → true chỉ chấp nhận lần nhấn mới cuối cùng.
- [ ] Camera/HUD/âm thanh nhận đúng vòng đời mới; xác nhận có thông tin ngoài màu sắc và không hứa ghi bền vững khi chưa ghi thiết bị.
- [ ] Mốc thời gian dùng cùng clock/đơn vị; lượt chưa tới frontier giữ null/outcome; báo riêng kiểm thử mô hình, kiểm tra engine và quan sát người thật.

## 16. Tài liệu tham khảo

Các nguồn sau đã được mở đối chiếu khi biên soạn. Số liệu nhà kính, bản đồ sáu nơi, chính sách giữ/reset, code và các đáp án là mô hình tự xây dựng của bài, không phải benchmark hoặc mã lấy nguyên từ nguồn. Chọn tài liệu khớp phiên bản dự án khi tích hợp.

1. [Godot 4.5: Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html) — nhận diện đối tượng/trạng thái cần lưu và tuần tự hóa; không thay cho thiết kế ghi bền vững, migration hay recovery.
2. [Godot 4.5: SceneTree](https://docs.godotengine.org/en/4.5/classes/class_scenetree.html) — vòng đời scene, đổi scene và tín hiệu `scene_changed`.
3. [Godot 4.5: Node](https://docs.godotengine.org/en/4.5/classes/class_node.html) — vòng đời node, xử lý cập nhật và reset nội suy khi dịch chuyển.
4. [Godot 4.5: CharacterBody2D](https://docs.godotengine.org/en/4.5/classes/class_characterbody2d.html) — hợp đồng vận tốc, di chuyển và trạng thái va chạm của bộ điều khiển 2D.
5. [Godot 4.5: Singletons (Autoload)](https://docs.godotengine.org/en/4.5/tutorials/scripting/singletons_autoload.html) — giữ manager/trạng thái qua scene; không đồng nghĩa lưu qua lần đóng ứng dụng.
6. [Xbox Accessibility Guideline 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) — lựa chọn hỗ trợ, độ khó và hạn chế mất tiến trình; cần đối chiếu với trò chơi thật.
7. [Node.js: Assert](https://nodejs.org/api/assert.html) — các phép khẳng định dùng trong harness; tài liệu trực tuyến có thể hiển thị phiên bản Node khác runtime đã dùng cho bài.
