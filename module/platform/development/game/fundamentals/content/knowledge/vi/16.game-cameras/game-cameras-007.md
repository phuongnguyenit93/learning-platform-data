# Rung camera, chuyển cảnh và hiệu ứng theo sự kiện

> **Trọng tâm bài học:** Thiết kế rung và chuyển góc máy như phản hồi trình bày có vòng đời, đồng hồ và ngân sách rõ ràng, không cho chúng thay đổi luật chơi hoặc chiếm quyền ghi camera ngoài ý muốn. **Nguyên tắc cốt lõi:** mỗi khung phải ghép độ lệch hữu hạn vào một tư thế cơ sở sạch; giới hạn kết quả cuối, chống phát lặp và giữ đủ thông tin khi người chơi tắt chuyển động.

## Mục tiêu học tập

- Phân biệt camera cơ sở với độ lệch trình bày, đồng thời chứng minh rung không tích lũy vào trạng thái theo dõi.
- Biến một sự kiện có mã định danh và thời điểm thành hiệu ứng hữu hạn, không phụ thuộc số lần vẽ.
- Phối hợp nhiều yêu cầu bằng giới hạn tổng, ưu tiên và chống phát lại.
- Tạo chuyển góc máy có thời hạn, xử lý ngắt giữa chừng mà không lấy nhầm tư thế đã rung làm điểm xuất phát.
- Giải thích hành vi khi tạm dừng, đổi cảnh, dữ liệu đến muộn hoặc bật giảm chuyển động.
- Viết kiểm thử cho bất biến kỹ thuật và chỉ rõ phần nào vẫn cần kiểm thử hình ảnh, hiệu năng và trải nghiệm.

## 1. Bối cảnh và kiến thức chuẩn bị

Trong một trò chơi chăm vườn, chiếc giỏ vừa đặt xuống bàn có thể được nhấn bằng một nhịp rung ngắn; cánh cổng vừa mở có thể được giới thiệu bằng một góc máy rộng hơn. Cả hai đều là **phản hồi trình bày**. Chúng không được thay vị trí nhân vật, phát lại phần thưởng hay khiến người chơi mất quyền điều khiển mà không biết vì sao.

Bài học xây dựng một hệ thống nhỏ có thể giải thích được: sự kiện tạo yêu cầu hiệu ứng, bộ điều phối chọn góc máy cơ sở, bộ trộn giới hạn rung và lớp hiển thị ghép kết quả. Ví dụ dùng trò chơi phi bạo lực, JavaScript tự chứa và các kiểm thử số học; không cần cài engine để học cơ chế.

Cần biết vector hai chiều, nội suy tuyến tính, đơn vị giây, vòng lặp cập nhật và vai trò của một camera trực giao. Góc trong chương trình là radian; kích thước thế giới không phải pixel. Chưa cần biết shader hoặc thư viện camera cụ thể.

Bài không thay thế thiết kế camera bám mục tiêu, xử lý vật cản hay đánh giá say chuyển động chuyên sâu. Các cơ chế đó vẫn có thể từ chối một yêu cầu hiệu ứng không phù hợp.

## 2. Ba thứ trông giống chuyển động nhưng có hợp đồng khác nhau

| Lớp | Trả lời câu hỏi | Ví dụ | Có được ghi vào trạng thái trò chơi không? |
|---|---|---|---|
| Camera cơ sở | Người chơi cần nhìn vùng nào? | Bám người làm vườn, giới thiệu nhà kính | Không thay trạng thái vật lý; có trạng thái riêng của hệ camera |
| Chuyển góc máy | Ai đang sở hữu bố cục, chuyển sang đâu? | Từ góc chơi sang góc giới thiệu cánh cổng | Chỉ đổi trạng thái điều phối góc máy |
| Hiệu ứng trình bày | Nhấn cảm giác thế nào mà không phá bố cục? | Nhịp rung khi đặt giỏ xuống bàn | Không |
| Phản hồi thông tin | Sự kiện có ý nghĩa gì? | Nhãn “Giỏ đã được đặt”, biểu tượng mục tiêu | Đọc dữ kiện đã xác nhận, không phát sinh lại luật chơi |

Một cánh cổng mở là sự kiện của thế giới. Camera có thể không rung, người chơi vẫn phải nhận ra cổng đã mở và đi tiếp được. Đặt “mở cổng” vào callback kết thúc hiệu ứng là đảo ngược quan hệ phụ thuộc: tắt hiệu ứng sẽ làm hỏng trò chơi.

### 2.1. Không cộng dồn vào camera đã rung

Gọi tư thế cơ sở ở khung hiện tại là B(t), độ lệch hiệu ứng là E(t). Mỗi khung cần tính mới:

**P(t) = compose(B(t), E(t))**

Không dùng P(t − dt) như B(t), cũng không làm “vị trí camera += nhiễu”. Cách cộng dồn sau khiến tổng các mẫu ngẫu nhiên thành một bước đi ngẫu nhiên, còn bộ bám mục tiêu phải cố đuổi theo chính sai số do hiệu ứng tạo ra.

Tách biến và quyền ghi là biện pháp đáng tin hơn việc ghi nhớ phải trừ rung cũ. Một tác vụ theo dõi ghi basePose; một tác vụ trình bày đọc basePose và ghi renderPose. HUD đặt ở lớp màn hình riêng, không làm con của node mang rung nếu không chủ ý.

### 2.2. Thứ tự là một lựa chọn thiết kế

Một pipeline 2D có thể là:

1. Đọc tư thế nhân vật đã nội suy cho thời điểm vẽ.
2. Giải camera cơ sở và giới hạn bố cục.
3. Giải chuyển góc đang hoạt động.
4. Lấy mẫu các hiệu ứng tại cùng thời điểm trình bày.
5. Áp tùy chọn người chơi và giới hạn tổng.
6. Kiểm tra khả năng hiển thị/biên vùng chơi của tư thế cuối.
7. Ghi camera hiển thị đúng một lần.

Nếu giới hạn ở bước 2 bị vô hiệu bởi rung ở bước 4, cần sửa bước 6 hoặc dự trữ khoảng biên. Không mặc định một công cụ confiner luôn giới hạn được mọi noise/impulse đặt sau nó. Cũng không di chuyển camera xuyên vật cản chỉ vì hiệu ứng được gọi là “trình bày”.


```mermaid
flowchart TD
  A["Sự kiện thế giới đã xác nhận"] --> B["Ánh xạ profile và đồng hồ"]
  B --> C{"Đúng phiên, thời điểm và id mới?"}
  C -->|Không| D["Bỏ hiệu ứng, không bỏ thông tin"]
  C -->|Có| E["Xét ưu tiên và giới hạn số nguồn"]
  E --> F["Lấy mẫu theo tuổi và seed"]
  T["Đồng hồ trình bày đơn điệu"] --> F
  F --> G["Trộn và giới hạn vector, roll"]
  G --> H["Áp lựa chọn chuyển động"]
  I["Chủ sở hữu và blend cơ sở"] --> J["Compose từ basePose sạch"]
  H --> J
  J --> K["Giải ràng buộc hiển thị cuối"]
  K --> L["Ghi renderPose một lần"]
```

Sơ đồ tách luồng sự kiện khỏi việc lấy mẫu từng khung. Nhánh bỏ hiệu ứng không được hoàn tác trạng thái thế giới hay xóa phản hồi thông tin.

## 3. Thiết kế sự kiện trước khi chỉnh độ rung

Sự kiện nên mô tả **điều đã xảy ra**, không bắt mọi nơi trong trò chơi tự sửa transform camera. Ví dụ “basket:42 đã đặt vào bàn tại 12,4 giây của cảnh garden-A”, thay vì “camera hãy tăng x thêm một đoạn”.

Một bộ chuyển đổi ánh xạ sự kiện sang profile. Hệ luật chơi không cần biết profile dùng biên độ bao nhiêu. Nhờ đó có thể thay cách trình bày theo thiết bị, theo người chơi hoặc theo góc nhìn chia màn hình.

### 3.1. Hợp đồng tối thiểu của yêu cầu hiệu ứng

| Trường | Đơn vị/ý nghĩa | Lỗi cần chặn |
|---|---|---|
| scene | Mã phiên cảnh, không chỉ tên bản đồ | Sự kiện cảnh cũ tác động cảnh mới |
| id | Mã duy nhất và bất biến trong phiên | Một callback được nhận hai lần |
| at | Giây trên đồng hồ trình bày đã chọn | Nhầm mili-giây, nhầm đồng hồ |
| duration | Giây, hữu hạn và dương | Hiệu ứng không bao giờ kết thúc |
| amplitude | Tỉ lệ chiều cao viewport | Nhầm pixel với đơn vị thế giới |
| roll | Radian, không phải độ | Góc xoay lớn hơn dự định nhiều lần |
| frequency | Ô nhiễu lấy mẫu mỗi giây trong ví dụ | Điều chỉnh theo số khung thay vì thời gian |
| seed | Số nguyên không dấu 32-bit | Phát lại không tái lập được |
| priority | Chính sách ưu tiên trình bày | Đánh đồng với độ quan trọng của luật chơi |

Profile mẫu bên dưới là quyết định giảng dạy, **không phải ngưỡng bảo đảm thoải mái hay an toàn sức khỏe**. Không lấy một con số nhỏ trong bài làm bằng chứng cho mọi màn hình, người chơi hay trò chơi.

| Sự kiện phi bạo lực | Phản hồi chính | Rung tùy chọn | Chuyển góc |
|---|---|---|---|
| Đặt giỏ lên bàn | Hoạt ảnh giỏ, âm thanh, nhãn xác nhận | Một nhịp ngắn, không bắt buộc | Không |
| Cổng nhà kính mở | Cổng chuyển động, biểu tượng đường đi | Có thể bỏ hoàn toàn | Chỉ giới thiệu nếu không cướp quyền điều khiển bất ngờ |
| Hoàn thành luống cây | Biểu tượng hoàn tất, thông tin tiến độ | Không cần | Giữ góc chơi |
| Thang nâng dừng | Chỉ báo trạng thái và âm thanh | Nhịp nhẹ nếu người chơi đã cho phép | Giữ nhân vật/đường đi rõ |
| Người chơi yêu cầu xem toàn vườn | Nhãn chế độ và nút trở lại | Không | Blend có thể bỏ qua hoặc cut theo tùy chọn |

### 3.2. Một lần nhận, một lần quyết định

Chống lặp thuộc về bộ nhận, không thuộc về hàm tạo nhiễu. Hai mẫu bằng nhau không có nghĩa hai sự kiện bị lặp; cùng một sự kiện có thể được lấy mẫu hàng trăm lần. Cần phân biệt:

- **Nhận lặp:** cùng mã sự kiện được gửi lại. Không thêm hiệu ứng thứ hai.
- **Lấy mẫu lại:** vẽ thêm một khung ở cùng hoặc thời điểm sau. Không phát thêm sự kiện.
- **Sự kiện hợp lệ mới:** cùng loại nhưng mã khác. Được xét theo ngân sách.
- **Rollback/phát lại mô phỏng:** cần chính sách của cầu nối mô phỏng–trình bày, không được mù quáng phát lại mọi callback đã nhìn thấy.

Trong ví dụ, mã sự kiện và thời điểm của nó bất biến. Nếu phía gửi dùng lại một id cho hành động khác hoặc sửa thời điểm để né chống lặp, hợp đồng đã hỏng. Một client nhiều người chơi còn phải kiểm tra quyền nguồn gửi, giới hạn tốc độ và ánh xạ thời gian; ví dụ này không phải giao thức mạng.

## 4. Đồng hồ, đường bao và nhiễu liên tục

### 4.1. Chọn rõ hiệu ứng có tiếp tục khi tạm dừng không

Ba đồng hồ thường xuất hiện:

- Thời gian mô phỏng: có thể tạm dừng hoặc đổi tốc độ.
- Thời gian trình bày: tiến theo chính sách của ứng dụng.
- Thời gian thực đơn điệu: đo khoảng thời gian thực, không phải giờ lịch.

Bài dùng một đồng hồ trình bày đơn điệu được truyền vào. Nếu trò chơi muốn tạm dừng cả rung, giữ nguyên đồng hồ này trong lúc pause. Nếu menu vẫn cần hoạt ảnh độc lập, dùng đồng hồ khác cho menu, không lén cập nhật nửa hệ thống theo giờ thực và nửa còn lại theo giờ trò chơi.

Không dùng giờ lịch làm đồng hồ hiệu ứng. Việc chỉnh đồng hồ hệ thống không nên khiến rung quay ngược hoặc đột nhiên hết hạn. Ví dụ từ chối thời điểm nhỏ hơn lần trước; khởi động một phiên cảnh mới thì tạo một bộ nhận mới.

Một sự kiện đến trễ vẫn lấy tuổi **now − at**, không bắt đầu lại từ tuổi 0. Bắt đầu lại sẽ làm chậm phản hồi một cách không nhất quán. Ví dụ chấp nhận độ trễ tối đa 0,25 giây; hết cửa sổ thì bỏ hiệu ứng nhưng không hoàn tác sự kiện thế giới.

### 4.2. Đường bao hữu hạn

Đặt u = (t − t0) / D với D > 0. Trong khoảng 0 ≤ u ≤ 1, dùng:

**envelope(u) = sin²(πu)**

Ngoài khoảng đó, hiệu ứng bằng 0. Giá trị và đạo hàm của đường bao đều bằng 0 tại hai đầu. Đây là một nhịp mềm, mạnh nhất ở giữa, không phải mô hình lực vật lý hay bắt buộc cho mọi hiệu ứng. Một cú nhấn tức thì có thể cần attack ngắn hơn decay; khi đó phải thiết kế lại đường bao và kiểm tra chuyển tiếp.

Với biên độ A và hàm nhiễu liên tục n(t), một trục có giá trị A · envelope(u) · n(t). Chương trình không tích phân nhiễu vào vị trí, chỉ đánh giá một độ lệch tại thời điểm hiện tại.

### 4.3. Nhiễu không đồng nghĩa với gọi random mỗi khung

Nếu mỗi khung gọi random mới, tần suất đổi hướng tăng theo tốc độ vẽ. Hai máy nhìn thấy hai chuyển động khác nhau; việc ghi log và tái hiện cũng khó hơn.

Ví dụ tạo giá trị băm cho từng điểm trên một lưới thời gian, sau đó nội suy smoothstep giữa hai điểm. Seed và kênh x/y/roll tạo các chuỗi khác nhau. Đây là **value noise tự viết cho bài học**, không tự nhận là Perlin noise hay thuật toán chính xác của engine.

Tần số trong profile là tốc độ đi qua ô nhiễu, không phải tần số nhấp nháy màn hình. Nhiễu nội suy này không được chứng minh là band-limited. Tốc độ khung thấp vẫn có thể gây cảm giác giật hoặc alias; phải kiểm tra hình ảnh ở tốc độ mục tiêu, không xem giới hạn 20 trong hàm kiểm tra đầu vào là chứng nhận chất lượng hay sức khỏe.

## 5. Trộn nhiều hiệu ứng mà không khuếch đại mất kiểm soát

Cộng các hiệu ứng là bước dễ, giới hạn kết quả mới là phần quan trọng.

Với rung hai chiều, giới hạn từng thành phần x và y độc lập tạo một hình vuông; ở đường chéo, độ dài có thể lớn hơn giới hạn một trục √2 lần. Ví dụ dùng giới hạn vector tròn:

- Nếu độ dài v ≤ M: giữ nguyên.
- Nếu độ dài v > M: nhân toàn bộ vector với M / độ dài v.

Độ xoay được giới hạn riêng. Sau đó mới nhân cường độ do người chơi chọn. Vì cường độ nằm trong [0,1], giới hạn cuối không bị tăng.

Trong bài, M = 0,004 chiều cao viewport; tại viewport cao 1080 pixel, độ dịch tâm màn hình có giới hạn 4,32 pixel trước nhân strength. Đây là tỉ lệ hình học, không phải bảo đảm cảm giác tương đương trên điện thoại và màn hình lớn.

### 5.1. Giới hạn số hiệu ứng và chính sách thay thế

Ví dụ giữ tối đa tám hiệu ứng đang sống:

- Còn chỗ thì nhận.
- Đã đủ thì hiệu ứng ưu tiên cao hơn thay một hiệu ứng ưu tiên thấp nhất.
- Ưu tiên bằng nhau không liên tục đẩy hiệu ứng cũ ra; giữ những hiệu ứng được nhận trước.
- Yêu cầu bị bỏ vì ngân sách vẫn được ghi nhận chống lặp để không thử chen vào mỗi khung.
- Kết quả được giới hạn tổng dù tất cả tám hiệu ứng cùng pha.

Ưu tiên không có nghĩa “bỏ giới hạn vì sự kiện này quan trọng”. Sự kiện quan trọng cần phản hồi rõ hơn, không nhất thiết nhiều chuyển động hơn.

Đột ngột thay một hiệu ứng có thể làm độ lệch nhảy dù mỗi hiệu ứng riêng có đường bao mượt. Bộ giới hạn cứng cũng không bảo đảm đạo hàm liên tục tại ranh giới. Bản sản phẩm có thể crossfade trọng số, gộp sự kiện theo cửa sổ ngắn hoặc dùng bộ giới hạn mềm. Cần giữ giới hạn cuối và kiểm thử lại, không thêm smoothing rồi vô tình kéo dài hiệu ứng không giới hạn.

### 5.2. Bộ nhớ chống lặp cũng phải có giới hạn

Nếu lưu mọi id mãi mãi, một phiên chơi dài sẽ làm bộ nhớ tăng. Ví dụ chỉ giữ id trong cửa sổ nhận trễ. Khi now − at > 0,25 giây, sự kiện đó đã quá cũ để được nhận, nên có thể xóa dấu chống lặp của nó.

Dung lượng journal là 128 id. Khi đầy, ví dụ trả về seen-capacity, không âm thầm xóa id mới nhất và mở cửa cho lặp lại. Đây là chính sách trình bày bảo thủ; trạng thái cổng/giỏ vẫn do mô phỏng quyết định. Sản phẩm cần số liệu số lần bị bỏ và có thể gộp sự kiện, thay vì tăng vô hạn dung lượng.

## 6. Chuyển góc máy là thay quyền sở hữu bố cục

### 6.1. Blend không phải lúc nào cũng tốt hơn cut

Blend tạo các tư thế trung gian. Đường từ A đến B có thể xuyên tường, nhìn vào vùng chưa dựng, làm nhân vật biến mất hoặc đi qua góc nhìn gây khó chịu. Hai điểm đầu cuối hợp lệ không chứng minh mọi điểm giữa hợp lệ.

Cut chuyển ngay sang góc mới. Nó có thể hợp lý khi đổi phòng, teleport hoặc người chơi yêu cầu giảm chuyển động. Crossfade hình ảnh cần hai ảnh/camera và quản lý màu, alpha, độ phân giải; không nên nhầm nó với việc nội suy một camera qua không gian.

Quyết định theo tình huống:

- Cùng khu vực, đường đi ngắn và đã kiểm tra bố cục: có thể blend.
- Đổi vùng xa hoặc đường trung gian không hợp lệ: cut hoặc một chuyển cảnh có che chắn, không cố lerp xuyên thế giới.
- Góc giới thiệu không bắt buộc: có thể bỏ qua và giữ góc chơi.
- Đang cần điều khiển chính xác: tránh thay đổi góc bất ngờ; hiển thị tín hiệu thay thế.
- Người chơi bật giảm chuyển động: dùng chính sách đã thiết kế trước, không chỉ giảm thời lượng để camera lao nhanh hơn.

### 6.2. Nội suy theo thời gian tuyệt đối

Với thời lượng D, u = clamp((t − t0)/D, 0, 1). Trọng số smoothstep:

**w = u²(3 − 2u)**

Vị trí x/y nội suy theo w. Góc chọn chênh lệch có hướng ngắn nhất trong miền tương đương modulo 2π, không lerp trực tiếp từ 170° đến −170° qua 0°. Trong 3D phải dùng biểu diễn và nội suy quay phù hợp, thường là quaternion; không suy từ bài 2D rằng có thể lerp ba góc Euler tùy ý.

Ví dụ nội suy log chiều cao vùng nhìn trực giao. Từ 10 đến 40, ở nửa trọng số được 20, không phải 25: hệ số phóng thay đổi đối xứng theo tỉ lệ. Đây là lựa chọn thiết kế cho scale dương, không là luật bắt buộc với FOV phối cảnh. Nội suy FOV hoặc tiêu cự cần hợp đồng quang học khác và kiểm tra trải nghiệm riêng.

### 6.3. Ngắt giữa chừng phải chụp camera cơ sở hiện tại

Nếu đang chuyển A → B mà yêu cầu C xuất hiện:

1. Lấy mẫu blend cũ tại đúng thời điểm ngắt.
2. Chụp tư thế cơ sở đó, **không chụp camera cuối đã rung**.
3. Hủy blend cũ.
4. Bắt đầu từ ảnh chụp cơ sở đến C.
5. Quyết định riêng các hiệu ứng đang sống: giữ, hạ hoặc xóa.

Cách này liên tục về vị trí/scale tại điểm ngắt, nhưng không bảo đảm liên tục vận tốc. Smoothstep mới bắt đầu với vận tốc 0, nên có thể thấy một nhịp khựng khi góc cũ đang di chuyển. Nếu sản phẩm đòi hỏi liền mạch vận tốc, cần lưu vận tốc và dùng đường cong/hệ động lực phù hợp; không gắn nhãn C1 cho cơ chế chỉ liên tục vị trí.

Ví dụ giữ đích blend là một snapshot cố định. Nếu góc đích bám một nhân vật đang chạy, cần một hợp đồng đích động riêng. Đọc lại đích động mỗi khung không tương đương blend hai snapshot và có thể làm thay đổi vận tốc, bố cục lẫn điều kiện kết thúc.

### 6.4. Chủ sở hữu phải có vòng đời

Một cảnh giới thiệu được cấp token sở hữu camera. Khi kết thúc, bị bỏ qua hoặc node bị hủy, token phải được trả. Không để callback cũ trả lại góc chơi sau khi một chủ sở hữu mới đã chiếm camera.

Các yêu cầu nên có độ ưu tiên, khả năng ngắt, thời hạn và lý do. Những phần đó thuộc bộ điều phối sản phẩm; lớp BaseBlend trong mã dưới chỉ giải toán cho **một blend đã được bộ điều phối lựa chọn**. Nó không tự giải mọi tranh chấp cutscene, menu, góc chơi và chế độ chụp ảnh.

## 7. Sản phẩm mẫu: đưa một nhịp nhấn vào khu vườn

Người chơi đặt một giỏ táo lên bàn trong khu vườn. Cổng nhà kính mở sau khi một nhiệm vụ khác hoàn tất. Hai sự kiện độc lập không cộng dồn trạng thái nhiệm vụ.

### 7.1. Dữ kiện đầu vào

- Phiên cảnh: garden-A; đồng hồ trình bày tính bằng giây.
- Camera trực giao ban đầu: x = 10, y = 20, angle = 0, viewHeight = 10 đơn vị thế giới.
- Viewport minh họa: cao 1080 pixel; không suy pixel density vật lý từ số này.
- Sự kiện đặt giỏ: id basket:1, at = 0, duration = 0,5 giây.
- Profile: amplitude = 0,002 chiều cao viewport; roll = 0,001 radian; frequency = 8; seed = 12345.
- Tổng dịch chuyển bị chặn ở 0,004 chiều cao viewport; tổng roll bị chặn ở 0,003 radian.
- Mặc định giảm chuyển động bật, rollStrength = 0. Khi kiểm thử số học chủ động dùng reducedMotion = false, strength = 1, rollStrength = 1 để quan sát đầy đủ phép tính.
- Góc giới thiệu độc lập để kiểm thử: từ (0,0), góc 170°, viewHeight 10 đến (8,4), góc −170°, viewHeight 40 trong 1 giây.

### 7.2. Kết quả mong đợi

Sản phẩm bàn giao là chương trình tự chứa ở mục 8: `ShakeBus`, `BaseBlend`, `compose` và bộ kiểm thử, kèm JSON kết quả ngay sau mã. Chạy nguyên khối phải báo `checks: 563`, tạo mẫu rung đã giới hạn và điểm giữa blend như dữ kiện dưới đây; đây là đầu ra số học, không phải một cảnh đã render. Adapter của engine tiếp nhận đầu ra này theo mục 8.2, đồng thời giữ phản hồi thông tin độc lập.

- Sự kiện đầu được nhận, bản gửi lặp không sinh hiệu ứng mới.
- Tại lúc bắt đầu và sau 0,5 giây, rung bằng 0.
- Tại cùng một thời điểm 0,2 giây, lịch vẽ 30/60/90/120/144 Hz cho cùng kết quả số học nếu cùng sự kiện đã được nhận.
- Ở giữa blend: x = 4, y = 2, hướng tương đương 180°, viewHeight = 20.
- Bật giảm chuyển động xóa các rung đang sống ngay; bật lại không làm sống lại sự kiện cũ.
- Tư thế cơ sở ban đầu không bị compose sửa.
- Dữ kiện sai, thời gian đảo chiều hoặc sự kiện của phiên cảnh khác không âm thầm tạo chuyển động.

### 7.3. Vì sao chọn như vậy?

1. **Tách sự kiện khỏi luật chơi:** tắt rung không làm mất trạng thái “giỏ đã được đặt”; có thể kiểm thử luật chơi không cần camera.
2. **Chuẩn hóa theo chiều cao viewport:** cấu hình có ý nghĩa hình học khi đổi độ phân giải; vẫn cần kiểm thử cảm giác trên thiết bị thật.
3. **Seed và tuổi hiệu ứng:** có thể tái hiện chuyển động từ log, không phải giữ toàn bộ các mẫu random từng khung.
4. **Ngân sách vector và số lượng:** nhiều sự kiện cùng lúc không làm dịch chuyển tăng không giới hạn hay bộ nhớ tăng mãi.
5. **Snapshot blend chưa rung:** hiệu ứng nhất thời không lây thành sai số dài hạn của hệ camera.
6. **Mặc định yên và lựa chọn riêng:** người chơi không cần chịu thử rung để tìm chỗ tắt; roll có công tắc riêng.

### 7.4. Những nhánh ngoại lệ phải giải thích được

- Sự kiện đến sau 0,3 giây: bị stale dù hiệu ứng gốc dài 0,5 giây; phản hồi thông tin vẫn hiện nếu cần.
- Sự kiện có thời điểm tương lai: bị future; cầu nối phải xếp lịch bên ngoài, không giữ vô hạn trong bus.
- Tám hiệu ứng đang sống: yêu cầu ưu tiên thấp bị bỏ, ưu tiên cao có thể thay một yêu cầu yếu hơn.
- Journal đầy: bỏ hiệu ứng mới, ghi số liệu; không bỏ sự kiện thế giới.
- Cut sang phòng mới: clear hiệu ứng ở phiên cũ và tạo bus mới với mã phiên mới; callback cũ bị chặn.
- Giảm chuyển động đang bật: yêu cầu được đánh dấu đã tiêu thụ nhưng không tạo rung.
- Góc camera sát biên bản đồ: adapter cần giảm/loại bỏ rung hoặc có khoảng dự trữ; chương trình số học không tự bảo đảm vùng nhìn cuối hợp lệ.

## 8. Ví dụ JavaScript tự chứa và kiểm thử

Lưu khối mã dưới thành một tệp JavaScript nếu tự thực hành, rồi chạy bằng Node.js. Mã không cần thư viện ngoài, không truy cập mạng, không điều khiển GPU. Các tên lớp là của ví dụ, không phải API có sẵn trong Unity hoặc Godot.

ShakeBus chỉ trả một độ lệch; BaseBlend chỉ trả tư thế cơ sở. Hàm compose ghép chúng mà không sửa đầu vào. Thứ tự gọi và đồng hồ là trách nhiệm của adapter trong vòng lặp trò chơi.

```javascript
"use strict";

const clamp = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
const smooth = u => u * u * (3 - 2 * u);
const mix = (a, b, u) => a + (b - a) * u;

function finite(x, name) {
  if (!Number.isFinite(x)) throw new TypeError(name + " must be finite");
  return x;
}
function textId(x, name) {
  if (typeof x !== "string" || !x || x.length > 80) {
    throw new TypeError(name + " must be a short nonempty string");
  }
  return x;
}
function hash32(x) {
  x = Math.imul(x ^ (x >>> 16), 0x7feb352d);
  x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
  return (x ^ (x >>> 16)) >>> 0;
}
function noise(seed, phase, channel) {
  const i = Math.floor(phase);
  const point = k => {
    const h = hash32((seed >>> 0) ^
      Math.imul(k, 0x9e3779b1) ^ Math.imul(channel, 0x85ebca6b));
    return h / 0xffffffff * 2 - 1;
  };
  return mix(point(i), point(i + 1), smooth(phase - i));
}
function limitVector(x, y, maxLength) {
  const n = Math.hypot(x, y);
  const scale = n > maxLength ? maxLength / n : 1;
  return { x: x * scale, y: y * scale };
}
function pose(p) {
  const out = {
    x: finite(p.x, "pose.x"), y: finite(p.y, "pose.y"),
    angle: finite(p.angle, "pose.angle"),
    viewHeight: finite(p.viewHeight, "pose.viewHeight")
  };
  if (out.viewHeight <= 0) throw new RangeError("positive viewHeight required");
  return out;
}
const angleDelta = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));

class BaseBlend {
  constructor(initial) {
    this.current = pose(initial);
    this.blend = null;
    this.lastTime = -Infinity;
  }
  sample(now) {
    finite(now, "now");
    if (now < this.lastTime) throw new RangeError("time reversed");
    this.lastTime = now;
    const b = this.blend;
    if (b) {
      const u = clamp((now - b.at) / b.duration, 0, 1);
      const w = smooth(u);
      this.current = {
        x: mix(b.from.x, b.to.x, w),
        y: mix(b.from.y, b.to.y, w),
        angle: b.from.angle + angleDelta(b.from.angle, b.to.angle) * w,
        viewHeight: Math.exp(mix(Math.log(b.from.viewHeight),
                                Math.log(b.to.viewHeight), w))
      };
      if (u === 1) {
        this.current = { ...b.to };
        this.blend = null;
      }
    }
    return { ...this.current };
  }
  start(target, now, duration) {
    const to = pose(target);
    finite(duration, "duration");
    if (duration < 0 || duration > 3) throw new RangeError("duration outside [0,3]");
    const from = this.sample(now); // Unshaken base only.
    if (duration === 0) {
      this.current = { ...to };
      this.blend = null;
    } else {
      this.blend = { from, to, at: now, duration };
    }
    return this.sample(now);
  }
}

class ShakeBus {
  constructor(scene, preferences = {}) {
    this.scene = textId(scene, "scene");
    this.active = [];
    this.seen = new Map();
    this.lastTime = -Infinity;
    this.maxLateness = 0.25;
    this.maxSeen = 128;
    this.capacity = 8;
    this.preferences = {
      reducedMotion: true, strength: 0.35, rollStrength: 0,
      ...preferences
    };
    this.setPreferences(this.preferences);
  }
  setPreferences(p) {
    if (typeof p.reducedMotion !== "boolean") throw new TypeError("reducedMotion");
    this.preferences = {
      reducedMotion: p.reducedMotion,
      strength: clamp(finite(p.strength, "strength"), 0, 1),
      rollStrength: clamp(finite(p.rollStrength, "rollStrength"), 0, 1)
    };
    if (p.reducedMotion || this.preferences.strength === 0) this.clear();
  }
  clear() {
    this.active = []; // Keep recent IDs: a cut must not replay old events.
  }
  advance(now) {
    finite(now, "now");
    if (now < this.lastTime) throw new RangeError("time reversed");
    this.lastTime = now;
    this.active = this.active.filter(e => now < e.at + e.duration);
    for (const [id, at] of this.seen) {
      if (now - at > this.maxLateness) this.seen.delete(id);
    }
  }
  ingest(raw, now) {
    this.advance(now);
    textId(raw.id, "event.id");
    if (raw.scene !== this.scene) return "wrong-scene";
    const at = finite(raw.at, "event.at");
    if (at > now) return "future";
    if (now - at > this.maxLateness) return "stale";
    if (this.seen.has(raw.id)) return "duplicate";
    const duration = finite(raw.duration, "event.duration");
    const amplitude = finite(raw.amplitude, "event.amplitude");
    const roll = finite(raw.roll, "event.roll");
    const frequency = finite(raw.frequency, "event.frequency");
    const priority = finite(raw.priority, "event.priority");
    const seed = finite(raw.seed, "event.seed");
    if (duration <= 0 || duration > 0.6 || amplitude < 0 ||
        roll < 0 || frequency <= 0 || frequency > 20 ||
        !Number.isInteger(seed) || seed < 0 || seed > 0xffffffff) {
      throw new RangeError("invalid event profile");
    }
    if (now >= at + duration) return "expired";
    if (this.seen.size >= this.maxSeen) return "seen-capacity";
    this.seen.set(raw.id, at);
    if (this.preferences.reducedMotion || this.preferences.strength === 0) {
      return "muted";
    }
    const e = {
      id: raw.id, at, duration, frequency, seed,
      amplitude: Math.min(amplitude, 0.004),
      roll: Math.min(roll, 0.003),
      priority: clamp(priority, 0, 100)
    };
    if (this.active.length >= this.capacity) {
      let weakest = 0;
      for (let i = 1; i < this.active.length; i++) {
        // On equal priority, preserve earlier accepted events.
        if (this.active[i].priority < this.active[weakest].priority) weakest = i;
      }
      if (e.priority <= this.active[weakest].priority) return "dropped";
      this.active.splice(weakest, 1);
    }
    this.active.push(e);
    return "accepted";
  }
  sample(now) {
    this.advance(now);
    if (this.preferences.reducedMotion || this.preferences.strength === 0) {
      return { x: 0, y: 0, roll: 0 };
    }
    let x = 0, y = 0, roll = 0;
    for (const e of this.active) {
      const age = now - e.at;
      if (age < 0) continue;
      const u = age / e.duration;
      // Zero value and zero envelope slope at both endpoints.
      const envelope = Math.sin(Math.PI * u) ** 2;
      const phase = age * e.frequency;
      x += e.amplitude * envelope * noise(e.seed, phase, 1);
      y += e.amplitude * envelope * noise(e.seed, phase, 2);
      roll += e.roll * envelope * noise(e.seed, phase, 3);
    }
    const v = limitVector(x, y, 0.004);
    return {
      x: v.x * this.preferences.strength,
      y: v.y * this.preferences.strength,
      roll: clamp(roll, -0.003, 0.003) * this.preferences.strength *
            this.preferences.rollStrength
    };
  }
}
function compose(base, effect) {
  // Local camera right/up axes; x,y effects are fractions of viewport height.
  const c = Math.cos(base.angle), s = Math.sin(base.angle);
  const dx = effect.x * base.viewHeight;
  const dy = effect.y * base.viewHeight;
  return {
    x: base.x + c * dx - s * dy,
    y: base.y + s * dx + c * dy,
    angle: base.angle + effect.roll,
    viewHeight: base.viewHeight
  };
}

// A nonviolent event: a basket settles onto a garden table.
const prefs = { reducedMotion: false, strength: 1, rollStrength: 1 };
const event = (id = "basket:1", at = 0, extra = {}) => ({
  id, scene: "garden-A", at, duration: 0.5,
  amplitude: 0.002, roll: 0.001, frequency: 8,
  priority: 10, seed: 12345, ...extra
});
let checks = 0;
function check(condition, message) {
  checks++;
  if (!condition) throw new Error("FAIL: " + message);
}
function near(a, b, message) {
  check(Math.abs(a - b) <= 1e-10, message);
}
function throws(fn, message) {
  let didThrow = false;
  try { fn(); } catch { didThrow = true; }
  check(didThrow, message);
}

const bus = new ShakeBus("garden-A", prefs);
check(bus.ingest(event(), 0) === "accepted", "first event");
check(bus.ingest(event(), 0) === "duplicate", "deduplicate");
near(Math.hypot(bus.sample(0).x, bus.sample(0).y), 0, "zero attack");
const demo = bus.sample(0.25);
check(Math.hypot(demo.x, demo.y) <= 0.004 + 1e-12, "vector cap");
near(bus.sample(0.5).x, 0, "zero after end");
check(bus.active.length === 0, "expired effects removed");
throws(() => bus.sample(0.49), "reject reversed time");
throws(() => bus.sample(NaN), "reject invalid time");

const muted = new ShakeBus("garden-A");
check(muted.ingest(event(), 0) === "muted", "quiet default");
near(muted.sample(0.2).x, 0, "quiet output");
muted.setPreferences(prefs);
near(muted.sample(0.21).x, 0, "unmute cannot revive event");
check(muted.ingest(event(), 0.21) === "duplicate", "muted event consumed");

const many = new ShakeBus("garden-A", prefs);
for (let i = 0; i < 8; i++) {
  check(many.ingest(event("basket:" + i), 0) === "accepted", "capacity fill");
}
check(many.ingest(event("low", 0, { priority: 1 }), 0) === "dropped", "drop low");
check(many.ingest(event("high", 0, { priority: 20 }), 0) === "accepted", "replace");
check(many.active.length === 8, "bounded active count");
for (let i = 0; i <= 250; i++) {
  const e = many.sample(i / 500);
  check(Math.hypot(e.x, e.y) <= 0.004 + 1e-12, "translation budget");
  check(Math.abs(e.roll) <= 0.003 + 1e-12, "roll budget");
}

function atRate(hz) {
  const b = new ShakeBus("garden-A", prefs);
  b.ingest(event(), 0);
  for (let i = 1; i / hz < 0.2; i++) b.sample(i / hz);
  return b.sample(0.2);
}
const reference = atRate(30);
for (const hz of [60, 90, 120, 144]) {
  const actual = atRate(hz);
  near(actual.x, reference.x, "same-time x independent of frame count");
  near(actual.y, reference.y, "same-time y independent of frame count");
  near(actual.roll, reference.roll, "same-time roll independent of frame count");
}
const test = new ShakeBus("garden-A", prefs);
check(test.ingest(event("other", 0, { scene: "garden-B" }), 0) === "wrong-scene",
      "scope event to scene");
check(test.ingest(event("late", -0.3), 0) === "stale", "late event rejected");
check(test.ingest(event("future", 0.1), 0) === "future", "no future queue");
check(test.ingest(event("expired", -0.1, { duration: 0.05 }), 0) === "expired",
      "expired event rejected");
throws(() => test.ingest(event("bad", 0, { duration: 0 }), 0), "duration validation");
throws(() => test.ingest(event("nan", 0, { amplitude: NaN }), 0), "NaN profile");
test.ingest(event("ok"), 0);
test.clear();
near(test.sample(0.1).x, 0, "cut clears effect");
check(test.ingest(event("ok"), 0.1) === "duplicate", "cut keeps dedup");
for (let i = 0; i < 128; i++) {
  test.ingest(event("extra:" + i), 0.1);
}
check(test.seen.size === 128, "bounded recent journal");
check(test.ingest(event("overflow"), 0.1) === "seen-capacity", "journal overflow");
test.sample(0.251);
check(test.seen.size === 0, "journal expiry");
check(test.ingest(event("ok"), 0.251) === "stale", "expired ID cannot replay");

const original = { x: 10, y: 20, angle: 0, viewHeight: 10 };
const copied = JSON.stringify(original);
const visual = compose(original, { x: 0.004, y: -0.003, roll: 0.002 });
near(visual.x, 10.04, "world conversion x");
near(visual.y, 19.97, "world conversion y");
check(JSON.stringify(original) === copied, "base untouched");

const blend = new BaseBlend({ x: 0, y: 0, angle: 170 * Math.PI / 180, viewHeight: 10 });
blend.start({ x: 8, y: 4, angle: -170 * Math.PI / 180, viewHeight: 40 }, 0, 1);
const middle = blend.sample(0.5);
near(middle.x, 4, "blend center");
near(middle.y, 2, "blend center y");
near(middle.viewHeight, 20, "log-scale midpoint");
near(middle.angle, Math.PI, "shortest angular path");
const interrupted = blend.start({ x: 2, y: 3, angle: 0, viewHeight: 5 }, 0.5, 0.5);
near(interrupted.x, middle.x, "interruption is position-continuous");
near(interrupted.viewHeight, middle.viewHeight, "interruption lens continuity");
near(blend.sample(1).x, 2, "exact completion");
near(blend.sample(1).viewHeight, 5, "exact target lens");
const cut = blend.start(original, 1, 0);
near(cut.x, original.x, "zero-duration cut");
throws(() => blend.start(original, 1, -1), "negative duration rejected");
throws(() => new BaseBlend({ ...original, viewHeight: 0 }), "invalid lens");
console.log(JSON.stringify({
  checks,
  demo: Object.fromEntries(Object.entries(demo).map(([k, v]) => [k, +v.toFixed(6)])),
  midpoint: {
    x: middle.x, y: middle.y, angleDegrees: Math.round(middle.angle * 180 / Math.PI),
    viewHeight: +middle.viewHeight.toFixed(6)
  }
}, null, 2));
```

Kết quả khi chạy nguyên khối mã:

```json
{
  "checks": 563,
  "demo": {
    "x": -0.000431,
    "y": -0.001504,
    "roll": 0.000929
  },
  "midpoint": {
    "x": 4,
    "y": 2,
    "angleDegrees": 180,
    "viewHeight": 20
  }
}
```

Giá trị demo x/y là tỉ lệ chiều cao viewport; roll là radian. Với chiều cao 1080 pixel, mẫu demo dịch tâm khoảng −0,466 pixel theo x và −1,624 pixel theo y trước phép đổi trục. Dấu dịch ảnh nhìn thấy còn ngược với hướng di chuyển tâm camera. Không dùng số đã làm tròn trong JSON làm chuẩn so sánh chính xác; các assertion dùng giá trị chưa làm tròn.

### 8.1. Đọc chương trình theo các ranh giới

**ingest** quyết định yêu cầu có được tham gia hay không. **sample** không phát sự kiện, chỉ lấy mẫu những yêu cầu đã được chấp nhận. **setPreferences** áp dụng chính sách người chơi; nếu tắt hẳn chuyển động, nó xóa hiệu ứng đang sống. **compose** không biết id, ưu tiên hay tuổi của sự kiện.

**advance** xóa hiệu ứng hết hạn và id hết cửa sổ chống lặp. Nó không “cập nhật nhiễu thêm một bước” nên số lần gọi không tích lũy sai số vị trí. Các hàm lấy mẫu vẫn có trạng thái quản lý vòng đời và từ chối thời gian đi ngược; chúng không phải hàm cho phép truy vấn ngẫu nhiên toàn bộ lịch sử.

Kiểm thử cùng thời điểm ở nhiều tốc độ khung chỉ chứng minh tính độc lập của phép lấy mẫu khi có cùng lịch nhận sự kiện. Nếu một máy nhận sự kiện quá muộn và máy khác nhận đúng lúc, kết quả có thể khác theo chính sách nhận trễ. Đừng mở rộng kết quả này thành tuyên bố mọi client mạng sẽ hiển thị giống nhau.

### 8.2. Cách ghép vào vòng lặp của trò chơi

Một adapter điển hình thực hiện:

1. Chuyển các sự kiện mô phỏng đã xác nhận thành yêu cầu profile, ánh xạ sang cùng đồng hồ.
2. Chọn chủ sở hữu camera; khi nhận lệnh chuyển, gọi start một lần, không gọi lại mỗi khung.
3. Lấy base = blend.sample(now).
4. Lấy effect = bus.sample(now).
5. Tạo renderPose = compose(base, effect).
6. Giải ràng buộc hiển thị cuối theo engine; ghi camera hiển thị.
7. Vẽ UI không rung và hiển thị phản hồi thông tin.

Nếu start bị gọi mỗi khung, mốc bắt đầu luôn được đặt lại; blend có thể không bao giờ tới đích. Nếu camera engine có một bộ smoothing khác sau adapter, thời lượng nhìn thấy không còn đúng thời lượng của BaseBlend. Cần chọn rõ lớp nào chịu trách nhiệm làm mượt.

Trong một khung có cả cut và sự kiện đặt giỏ, phải quy định thứ tự. Chính sách dễ giải thích là: xử lý đổi phiên/cut trước, xóa hiệu ứng cũ, rồi chỉ xét sự kiện có đúng mã phiên mới. Không phụ thuộc thứ tự callback ngẫu nhiên của scene graph.

### 8.3. Những điều ví dụ chưa làm

- Không dựng cảnh, không render Mermaid, không đánh giá độ dễ chịu của chuyển động.
- Không xử lý va chạm camera 3D, giới hạn bản đồ, UI picking hay thuật toán culling.
- Không bảo đảm liên tục vận tốc khi hiệu ứng bị thay thế hay blend bị ngắt.
- Không xác thực nguồn sự kiện mạng, không có rollback hoặc khôi phục snapshot.
- Không tối ưu cấp phát cho hàng nghìn camera; tạo object và filter ở đây ưu tiên sự rõ ràng.
- Không kiểm chứng chống nhấp nháy bằng phân tích ảnh.
- Không chịu trách nhiệm chọn chủ sở hữu camera hoặc trả token khi scene bị hủy.
- Không bảo vệ mọi tình huống số thực cực đoan; adapter cần giới hạn miền giá trị thế giới thực tế, không truyền tọa độ gần giới hạn biểu diễn IEEE-754.

## 9. Vùng nhìn cuối, con trỏ và hiệu ứng ngoài rung

### 9.1. Rung sau confinement có thể lộ vùng ngoài bản đồ

Giả sử tâm camera cơ sở đã nằm đúng ở mép hợp lệ. Dịch tâm thêm một chút có thể làm xuất hiện phần ngoài nền vẽ. Có một số lựa chọn:

- Dự trữ margin bằng biên độ rung tối đa khi giải tâm cơ sở.
- Giảm biên độ theo khoảng cách đến biên.
- Giải ràng buộc trên tư thế cuối.
- Dịch một ảnh render có vùng overscan, chấp nhận chi phí vẽ thêm.
- Tắt hiệu ứng ở tình huống không thể vừa giữ bố cục vừa giữ biên.

Mỗi lựa chọn có hệ quả. Clamp cuối có thể làm rung bất đối xứng. Overscan cần bảo đảm ảnh có dữ liệu thật, không kéo giãn mép. Rung roll làm các góc viewport quét ra xa; chỉ dùng margin theo dịch chuyển tâm là chưa đủ. Ví dụ mặc định roll bằng 0 nhưng vẫn không tự giải bounds.

Tài liệu Camera2D của Godot nêu offset có thể vượt các giới hạn; đây là lý do phải kiểm tra tư thế cuối khi tích hợp, không suy rằng limit của node luôn phủ mọi thành phần trình bày. [Godot Camera2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html)

### 9.2. Con trỏ không nên chọn sai vì hai hệ camera khác nhau

Nếu người chơi bấm lên một luống cây đang thấy, phép chuyển screen-to-world cần thống nhất với hình ảnh dùng để tương tác. Dùng basePose để raycast trong khi đang vẽ renderPose có thể tạo sai lệch. Ngược lại, nếu thiết kế muốn một vùng chọn cố định độc lập với rung, phải thể hiện điều đó rõ và kiểm thử.

Có thể giữ vùng tương tác/HUD không rung, hoặc vô hiệu rung lúc thao tác kéo chính xác. Không cần buộc mọi thao tác nhận ảnh hưởng camera để đạt “nhất quán” nếu kết quả khiến trò chơi khó dùng hơn. Cần một hợp đồng tương tác rõ thay vì vô tình dùng camera thuận tiện nhất.

### 9.3. Hiệu ứng theo sự kiện không chỉ là camera

Một sự kiện có thể phát nhiều phản hồi: nhãn, biểu tượng, âm thanh, chuyển động vật thể, độ rung tay cầm nếu được hỗ trợ. Mỗi kênh có lựa chọn riêng; âm thanh cũng không nên là con đường duy nhất truyền thông tin.

Tránh dùng thay đổi FOV, roll, nhấp nháy sáng toàn màn hình hoặc motion blur làm phản hồi mặc định không thể tắt. Một hiệu ứng “nhẹ” trong trình soạn thảo có thể chiếm toàn bộ trường nhìn trên màn hình lớn.

Tránh nối camera shake vào mọi hạt hoặc mọi callback va chạm lặp theo physics tick. Dùng sự kiện miền có ý nghĩa, chống lặp và gộp phản hồi khi phù hợp. Tính quan trọng của một sự kiện không phụ thuộc số collider của vật thể.

## 10. Giảm chuyển động và giữ thông tin khi tắt hiệu ứng

Giảm chuyển động không có nghĩa xóa phản hồi. Khi tắt rung và chuyển góc không thiết yếu:

- Vẫn hiện “Cổng nhà kính đã mở” cùng biểu tượng hướng đi hoặc trạng thái mục tiêu.
- Giữ camera chơi ổn định; nếu cần đổi phòng, dùng chuyển cảnh có chủ ý.
- Cho phép bỏ qua phần giới thiệu không thiết yếu.
- Giữ HUD ổn định và đặt điều khiển tắt hiệu ứng ở nơi truy cập được trước khi hiệu ứng xuất hiện.
- Lưu lựa chọn và áp dụng ngay, kể cả khi một hiệu ứng đang sống.
- Không tự bật lại rung vì người chơi đổi chất lượng đồ họa hoặc vào cảnh mới.

WCAG 2.2 SC 2.3.3 nói về khả năng tắt chuyển động không thiết yếu phát sinh từ tương tác trong nội dung web. Bài mượn nguyên tắc này làm cơ sở thiết kế lựa chọn; nó không tuyên bố chỉ thêm một công tắc là cả trò chơi đạt chứng nhận WCAG. [W3C: Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)

Trên web, có thể dùng prefers-reduced-motion làm tín hiệu mặc định, sau đó cho phép người chơi quản lý lựa chọn trong ứng dụng. Cần xử lý cả thay đổi tùy chọn trong phiên và phân biệt lựa chọn tự động theo hệ thống với lựa chọn người chơi đã lưu. Media query không tự sửa camera WebGL: ứng dụng phải đưa lựa chọn đó vào bộ điều phối hiệu ứng. [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)

Nhấp nháy và chuyển động là hai vấn đề khác nhau. Tắt rung không chứng minh một overlay sáng nhấp nháy đã đạt yêu cầu. SC 2.3.1 có điều kiện liên quan số lần nháy và ngưỡng flash chung/đỏ; không rút gọn thành quy tắc “dưới một tần số bất kỳ là luôn an toàn”. Ví dụ này không tạo flash, và sản phẩm vẫn phải đánh giá nội dung cuối bằng phương pháp thích hợp. [W3C: Three Flashes or Below Threshold](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

Những con số amplitude/roll/duration trong bài là miền học tập để kiểm tra kỹ thuật. Khả năng tiếp nhận chuyển động khác nhau giữa người chơi. Không dùng một số người thử không thấy khó chịu để xóa quyền lựa chọn của những người khác.

## 11. Ánh xạ sang engine mà không nhân đôi cơ chế

### 11.1. Unity và Cinemachine

Cinemachine có mô hình nguồn Impulse và Listener để phản ứng với sự kiện. Khi dùng nó, có thể để bus miền phát một yêu cầu đã được chống lặp rồi gọi cơ chế Impulse của engine. Không đồng thời chạy cả ShakeBus dịch transform lẫn một Listener khác nếu chưa chủ ý thiết kế tổng độ lệch; hai hệ giới hạn riêng không tạo ra một giới hạn tổng chung. [Unity: Cinemachine Impulse](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineImpulse.html)

Cinemachine có cấu hình blend cho cặp góc máy và đường cong/thời lượng. Cần đối chiếu phiên bản đang khóa trong dự án, thử đúng cặp chuyển cảnh và xác nhận chính sách khi ngắt; lớp BaseBlend trong bài chỉ minh họa toán học riêng, không hứa khớp mọi chi tiết của Cinemachine. [Unity: Cinemachine Blender Settings](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineBlending.html)

Kiểm tra ai là người ghi transform cuối: Brain, một script LateUpdate, một timeline hay một hệ custom. Nhiều người ghi cùng transform trong một khung dễ tạo giật do thứ tự thực thi, không phải vì hàm nhiễu “chưa đủ mượt”.

### 11.2. Godot và camera 2D tự viết

Có thể tách camera rig cơ sở khỏi offset trình bày. Khi dùng Camera2D, đọc hành vi của offset, smoothing, limits và process callback ở đúng phiên bản. Không chỉ nhìn vị trí node rồi cho rằng đó là tâm ảnh thực sau tất cả smoothing và giới hạn. [Godot Camera2D 4.5](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html)

Cần kiểm tra trục y, hướng góc, zoom và cách pixel snapping của dự án. Ví dụ dùng trục thế giới y hướng lên và camera local right/up; engine 2D có thể dùng quy ước khác. Chuyển đơn vị trong adapter, không rải các hệ số đổi dấu trong mọi nơi phát sự kiện.

Đối với pixel art, dịch dưới pixel có thể làm rung mép hoặc mất nét. Snap cuối có thể tạo bước nhảy và xóa nhiều mẫu nhỏ. Không sửa bằng tăng biên độ một cách mù quáng; cần chọn cách dựng hình, scale và phản hồi phù hợp phong cách.

## 12. Kiểm chứng theo lớp

### 12.1. Kiểm thử số học

Chương trình đi kèm kiểm tra:

- Giá trị đầu/cuối và việc dọn hiệu ứng hết hạn.
- Chống lặp, phân phiên cảnh, dữ kiện sai và thời gian đi ngược.
- Trần vector/roll khi nhiều hiệu ứng trộn.
- Tính nhất quán tại cùng thời điểm dưới nhiều lịch vẽ.
- Tắt/bật giảm chuyển động không hồi sinh sự kiện cũ.
- Giới hạn bộ nhớ journal và active.
- Snapshot blend, scale dương, đường góc ngắn và ngắt liên tục vị trí.
- Tư thế cơ sở không bị sửa trong compose.

Đó là bằng chứng về cơ chế được kiểm tra, không phải kết quả benchmark hay đánh giá trải nghiệm.

### 12.2. Kiểm thử tích hợp với cảnh tối giản

Tạo nền kẻ ô, một vật thể đánh dấu, một HUD cố định và bộ phát sự kiện thủ công. Quan sát basePose và renderPose riêng. Bắt đầu không có noise, không có smoothing, không có hậu kỳ; thêm từng lớp để xác định lớp tạo lỗi.

Các ca nên chạy:

1. Không sự kiện: ảnh không có chuyển động phụ.
2. Một giỏ: đúng một nhịp, tự hết.
3. Nhiều sự kiện cùng lúc: không vượt biên hình học đã quy định.
4. Pause giữa nhịp: hành vi đúng đồng hồ đã chọn.
5. Cut đúng lúc hiệu ứng còn sống: không lây offset sang góc mới.
6. Thay đích giữa blend: không nhảy vị trí ngoài cut chủ động.
7. Vào lại cùng bản đồ nhưng phiên mới: sự kiện phiên cũ không lọt.
8. Tắt rung khi đang rung: đầu ra phụ bằng 0 ngay.
9. Đổi độ phân giải, aspect và zoom: đơn vị vẫn đúng.
10. Sát mép bản đồ, vật cản và vùng tương tác: hình ảnh lẫn thao tác vẫn hợp lệ.

### 12.3. Kiểm thử hiệu năng và trải nghiệm

Đo số hiệu ứng sống, số yêu cầu bị bỏ theo lý do, số id lưu, thời gian xử lý và cấp phát. Không cần log id mỗi khung; có thể ghi các mốc tiếp nhận/bỏ/chuyển chủ sở hữu. Tránh thu dữ liệu cá nhân nếu không cần cho chẩn đoán.

Thử trên thiết bị mục tiêu ở tốc độ vẽ thấp và cao, cửa sổ nhỏ/lớn, nhiều aspect. Kiểm tra UI, vùng chọn, mép nền, motion blur, TAA và pixel snapping nếu có. Từng lớp hậu kỳ có thể thay cảm nhận hoặc để lại bóng ảnh, dù giá trị rung số học đúng.

Thử với người chơi có lựa chọn tắt/giảm hiệu ứng sẵn, không buộc họ chịu một bài kiểm tra gây khó chịu. Ghi nhận liệu thông tin còn rõ khi không có chuyển động. Không xem hiệu ứng đẹp trong video quảng bá là bằng chứng nó phù hợp khi chơi lâu.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Camera trôi dần dù nhân vật đứng yên | Cộng nhiễu vào transform đã có rung | Ghi basePose riêng; mỗi khung compose lại từ base |
| Máy nhiều FPS rung nhanh hơn | Random hoặc phase tăng theo khung | Đổi sang thời gian/seed; so cùng thời điểm ở các lịch vẽ |
| Một hành động rung nhiều lần | Callback trùng hoặc nhiều collider phát cùng ý nghĩa | Tạo id sự kiện miền; chống lặp tại bus |
| Tắt rung rồi bật lại thấy một nhịp cũ | Chỉ nhân đầu ra bằng 0 nhưng vẫn giữ hiệu ứng | Xóa active khi tắt; sự kiện muted vẫn được tiêu thụ |
| Đổi cảnh rồi góc mới rung | Thiếu mã phiên hoặc callback chưa hủy | Phiên cảnh mới, hủy đăng ký, kiểm tra scope |
| Blend không bao giờ tới đích | Gọi start liên tục mỗi frame | Chỉ gọi khi lệnh thay đổi; dùng sample trong frame |
| Ngắt blend bị lệch rồi lâu mới hồi | Chụp renderPose đã rung làm điểm đầu | Chụp basePose tại thời điểm ngắt |
| Nhảy góc xa khi từ 170° sang −170° | Nội suy góc tuyến tính không wrap | Dùng chênh lệch ngắn modulo 2π |
| Nhiều sự kiện làm rung quá mạnh | Chỉ giới hạn từng nguồn | Giới hạn tổng sau trộn, rồi áp strength |
| Rung đường chéo mạnh hơn | Clamp x/y riêng và tưởng là trần độ dài | Giới hạn vector theo norm |
| Lộ mép đen ở biên bản đồ | Rung sau giới hạn, thiếu overscan | Kiểm tra tư thế cuối, giảm effect hoặc dự trữ biên |
| Bấm một cây nhưng chọn cây bên cạnh | Picking dùng pose khác ảnh đang nhìn | Thống nhất hợp đồng screen-to-world hoặc tắt rung khi thao tác |
| Trở lại góc cũ sau khi cảnh giới thiệu đã hủy | Callback/timer cũ còn quyền ghi | Token sở hữu và kiểm tra thế hệ trước khi trả camera |
| Giảm chuyển động nhưng vẫn nháy sáng | Gom mọi vấn đề vào một công tắc rung | Đánh giá flash riêng và bỏ phản hồi nhấp nháy không cần thiết |
| Camera hơi giật dù noise liên tục | Thay nguồn đột ngột, limiter cứng, snap pixel hoặc hai smoothing | Tắt từng lớp, xem base/effect/final; xử lý đúng ranh giới gây lỗi |

Không phải lỗi nào cũng chữa bằng thêm damping. Damping có thể che triệu chứng trong một ca nhưng kéo dài độ trễ và tạo một trạng thái khó reset khi đổi cảnh.

## 14. Bài thực hành

Mỗi bài là một ca độc lập. Không mang trạng thái bus hoặc đồng hồ từ bài trước sang bài sau.

### Bài 1: Đơn vị và giới hạn tổng

Viewport cao 1440 pixel, giới hạn vector chuẩn hóa 0,004, strength = 0,5. Hai hiệu ứng tại cùng thời điểm cộng thành vector (0,006; 0,008), chưa áp strength.

Tính độ dài trước giới hạn, vector sau giới hạn, vector sau strength và độ dịch pixel cuối. Nêu vì sao clamp từng trục về ±0,004 không thực hiện cùng hợp đồng.

### Bài 2: Nhận trễ và chống lặp

Một bus mới cho phiên `garden-A` dùng `reducedMotion = false`, `strength = 1`, `rollStrength = 1` và maxLateness = 0,25. Mỗi yêu cầu dùng profile của hàm `event` ở mục 8, chỉ thay id, at và duration theo bảng kê dưới đây; không có yêu cầu nào khác. Nhận theo đúng thứ tự:

- id a, at = 1,00, duration = 0,50; nhận tại 1,10.
- Cùng yêu cầu a; nhận lại tại 1,15.
- id b, at = 0,80, duration = 0,50; nhận tại 1,16.
- id c, at = 1,30, duration = 0,50; nhận tại 1,20.
- id d, at = 1,00, duration = 0,05; nhận tại 1,20.

Cho biết kết quả nhận của từng yêu cầu và giải thích vì sao d không được nhận dù còn trong cửa sổ độ trễ.

### Bài 3: Đổi tùy chọn giữa hiệu ứng

Tạo bus chủ động cho phép chuyển động, nhận một hiệu ứng dài 0,5 giây ở t = 0. Lấy mẫu t = 0,1. Bật reducedMotion tại thời điểm đó, lấy mẫu t = 0,15; sau đó tắt reducedMotion và lấy mẫu t = 0,2. Không gửi sự kiện mới.

Đầu ra phụ ở hai lần lấy mẫu sau là gì? Sửa một phiên bản sai chỉ nhân đầu ra với 0 khi mute và giải thích lỗi hồi sinh. Yêu cầu nộp kiểm thử thất bại trước sửa, thành công sau sửa.

### Bài 4: Blend và ngắt

Camera cơ sở từ (0,0), viewHeight 8 chuyển đến (12,6), viewHeight 32 trong 2 giây, bắt đầu t = 0, dùng smoothstep và nội suy log scale như mã. Ở t = 1, bắt đầu blend mới đến (2,4), viewHeight 8 trong 1 giây.

Tính điểm xuất phát mới và điểm tại t = 1,5. Góc giữ 0. Nêu điều gì liên tục tại t = 1, điều gì chưa được bảo đảm liên tục, và vì sao không dùng renderPose đã rung làm điểm đầu.

### Bài 5: Ngân sách, ưu tiên và phản hồi thay thế

Một bus mới của phiên `garden-A` cho phép chuyển động (`reducedMotion = false`, `strength = 1`, `rollStrength = 1`), capacity = 2 để dễ quan sát. Mỗi yêu cầu dùng profile của hàm `event` ở mục 8, at = 0, duration = 0,5 giây. Nhận lần lượt tại now = 0: A ưu tiên 10, B ưu tiên 20, C ưu tiên 10, D ưu tiên 30, khác id; không có yêu cầu nào khác.

Liệt kê active sau mỗi lần nhận theo chính sách trong bài. Một phiên bản trò chơi hiện chỉ dùng rung báo cổng mở. Đề xuất ít nhất hai kênh thông tin thay thế để tắt rung vẫn biết trạng thái, không bắt buộc tăng âm lượng hay dùng màu làm dấu hiệu duy nhất.

### Bài 6: Suy giảm theo khoảng cách và giới hạn của bằng chứng

Thiết kế bộ ánh xạ riêng cho một chiếc thang nâng trong vườn. Nguồn ở (0,0), bán kính ảnh hưởng minh họa R = 10 đơn vị. Hệ số g(d) = max(0, 1 − d/R)². Profile gốc amplitude 0,002; người quan sát ở (6,0). Tính amplitude sau suy giảm.

Nêu cần ghi rõ d đo từ nguồn đến đâu, vì sao split-screen phải tính riêng từng người quan sát, và tại sao kiểm thử số học này không chứng minh thoải mái chuyển động hoặc không xuyên vật cản. Không thêm rung vào mô phỏng vật lý.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1.** Độ dài ban đầu là 0,01. Hệ số giới hạn bằng 0,004/0,01 = 0,4, nên vector thành (0,0024; 0,0032). Nhân strength 0,5 được (0,0012; 0,0016). Nhân 1440 pixel được (1,728; 2,304) pixel, độ dài 2,88 pixel. Clamp từng trục ban đầu thành (0,004; 0,004), độ dài khoảng 0,005657 trước strength, vượt trần vector 0,004 và đổi hướng vector ban đầu.

**Bài 2.** a lần đầu accepted; a lần hai duplicate. b stale vì trễ 0,36 giây. c future vì at > now. d expired vì nó kết thúc ở 1,05 và đang nhận tại 1,20; cửa sổ nhận trễ chỉ là điều kiện cần, không làm hiệu ứng đã hết sống lại. Các lời gọi có now tăng nên không vi phạm đồng hồ.

**Bài 3.** Cả t = 0,15 và t = 0,2 đều cho x = y = roll = 0. Khi mute, active được xóa. Bật lại không tạo sự kiện nên không có gì để lấy mẫu. Ở bản sai, hiệu ứng còn active và có thể phát ra phần đuôi tại 0,2. Kiểm thử phải xác nhận active rỗng hoặc không hồi sinh, không chỉ kiểm tra đúng lúc mute.

**Bài 4.** t = 1 có u = 0,5 và w = 0,5; vị trí (6,3), viewHeight = √(8·32) = 16. Đây là điểm đầu blend mới. t = 1,5 lại có w = 0,5; vị trí (4; 3,5), viewHeight = √(16·8) ≈ 11,3137085. Vị trí và scale liên tục lúc ngắt; vận tốc không được bảo đảm vì blend mới khởi đầu với đạo hàm trọng số bằng 0. Nếu dùng pose đã rung, độ lệch thoáng qua bị giữ trong điểm đầu của blend mới.

**Bài 5.** Sau A: [A]. Sau B: [A,B]. C bị dropped vì không cao hơn ưu tiên thấp nhất 10, nên vẫn [A,B]. D thay A, còn [B,D]. Có thể dùng hình cổng đổi trạng thái, nhãn “Cổng đã mở”, biểu tượng/đường chỉ hướng có nhãn, âm thanh đi kèm văn bản. Không chỉ dùng một thay đổi màu hoặc một âm thanh làm toàn bộ thông tin.

**Bài 6.** d = 6 nên g = (1 − 0,6)² = 0,16; amplitude = 0,00032 chiều cao viewport. Cần chọn người nghe hiệu ứng là nhân vật, vị trí camera hay một điểm tham chiếu khác và giữ nhất quán. Mỗi viewport có người quan sát, tùy chọn và ngân sách riêng. Công thức này chỉ ánh xạ khoảng cách thành hệ số; nó không mô phỏng che chắn, không làm camera tránh tường và không đánh giá sức khỏe người chơi.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao phải tách basePose và renderPose ngay cả khi rung rất nhỏ?
2. Vì sao thời gian hết hiệu ứng không nên được quyết định bằng số khung?
3. Một id bị xóa khỏi journal có chắc có thể được nhận lại không?
4. “Cùng thời điểm cho cùng mẫu” có tương đương “mọi client mạng nhìn giống nhau” không?
5. Một blend có hai đầu hợp lệ có chắc đường đi hợp lệ không?
6. Vì sao bật reducedMotion không nên chỉ rút ngắn thời lượng pan?
7. Nếu đã clamp từng hiệu ứng, vì sao còn cần clamp tổng?
8. Những kiểm thử nào cần làm ngoài 563 checks trong ví dụ?

<details>
<summary>Gợi ý đối chiếu câu trả lời</summary>

1. Độ lệch không được tích lũy vào trạng thái theo dõi; cần có một nguồn cơ sở sạch để đổi góc, reset và kiểm thử.
2. Số khung trong một khoảng thời gian thay đổi giữa máy và khi tải thay đổi. Tuổi và đường bao phải theo đồng hồ đã chọn.
3. Không. Trong ví dụ, id hết cửa sổ đồng nghĩa sự kiện có thời điểm gốc đó sẽ bị stale. Hợp đồng vẫn cấm dùng lại id với thời điểm giả khác.
4. Không. Chính sách nhận, độ trễ, dữ kiện và thời điểm mô phỏng có thể khác. Kiểm thử chỉ cô lập phép lấy mẫu với cùng đầu vào.
5. Không. Các góc trung gian có thể xuyên vật cản, lộ vùng ngoài hoặc làm mất bố cục.
6. Cùng quãng đường trong ít thời gian hơn có thể làm chuyển động nhanh hơn. Cần bỏ chuyển động không thiết yếu hoặc chọn cut/phản hồi khác có chủ ý.
7. Nhiều nguồn hợp lệ riêng vẫn có thể cộng thành tổng quá lớn; giới hạn vector và roll cuối mới thực hiện hợp đồng đầu ra.
8. Kiểm thử engine và quyền ghi transform, biên/vật cản, UI/picking, đổi cảnh/pause, độ phân giải/aspect, hậu kỳ, thiết bị thật, hiệu năng và trải nghiệm với quyền tắt hiệu ứng.

</details>

## 16. Checklist nghiệm thu

- [ ] Sự kiện thế giới hoàn tất độc lập với hiệu ứng camera.
- [ ] Sự kiện có mã phiên, id bất biến và đồng hồ/đơn vị rõ.
- [ ] Rung được lấy mẫu từ tuổi, không tích lũy vào vị trí.
- [ ] Có giới hạn số hiệu ứng, bộ nhớ chống lặp và tổng độ lệch.
- [ ] Có hành vi rõ cho future, stale, expired và overflow.
- [ ] Một bộ phận duy nhất ghi camera hiển thị cuối.
- [ ] Blend bị ngắt từ basePose, không từ renderPose.
- [ ] Có chính sách chủ sở hữu, cut, đổi cảnh và callback cũ.
- [ ] Giảm chuyển động áp dụng ngay và không hồi sinh hiệu ứng.
- [ ] Tắt hiệu ứng vẫn giữ thông tin cần thiết để chơi.
- [ ] Bounds, vật cản, HUD và phép chọn đối tượng được kiểm tra trên tư thế cuối.
- [ ] Không nhầm kiểm thử số học với kiểm thử hình ảnh/sức khỏe.
- [ ] Các giá trị profile được thử trên thiết bị mục tiêu và có thể giảm/tắt.
- [ ] Mỗi thay đổi vào limiter, envelope hoặc chính sách thay thế đều có kiểm thử hồi quy.

## 17. Tài liệu tham khảo

Các liên kết được đối chiếu khi soạn bài. Chọn đúng phiên bản engine/package đang dùng. Mã và bộ dữ kiện khu vườn là ví dụ độc lập của bài, không phải bản sao hệ thống nội bộ hay kết quả hiệu năng của các nguồn sau.

1. [Unity: Cinemachine Impulse](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineImpulse.html) — Mô hình nguồn và listener cho rung phát sinh từ sự kiện.
2. [Unity: Cinemachine Blender Settings](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineBlending.html) — Cấu hình blend cho các góc máy, đường cong và thời lượng.
3. [Godot 4.5: Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html) — Offset, giới hạn, smoothing và sự khác nhau giữa node với tâm ảnh thực.
4. [W3C: Understanding SC 2.3.3 Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) — Lý do hỗ trợ lựa chọn tắt chuyển động tương tác không thiết yếu trong nội dung web.
5. [W3C: Understanding SC 2.3.1 Three Flashes or Below Threshold](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html) — Flash có điều kiện đánh giá riêng, không được suy từ biên độ rung.
6. [MDN: prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion) — Tín hiệu lựa chọn giảm chuyển động từ nền tảng cho ứng dụng web.
