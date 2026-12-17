# Truyền đạt nhân vật, trạng thái và mục tiêu theo người chơi

> **Trọng tâm bài học:** Thiết kế lớp truyền đạt để từng người trong một phiên chơi cục bộ nhận đúng danh tính, trạng thái đã xác nhận và mục tiêu của mình, dù dùng chung hay chia màn hình.
> **Nguyên tắc cốt lõi:** Gameplay sở hữu sự thật; HUD chỉ chiếu dữ liệu theo đúng chủ thể và đời sử dụng, giữ thông tin cần hành động đọc lại được, đồng thời bổ sung chữ, dấu hình và kênh phù hợp thay vì phụ thuộc riêng vào màu hoặc toast.

## Mục tiêu học tập

- Thiết kế dấu hiệu nhận diện còn hiểu được khi bỏ màu và khi nhân vật đổi diện mạo.
- Tách dữ liệu của đội, của vị trí tham gia và của một thực thể nhân vật cụ thể.
- Chiếu cùng một snapshot gameplay sang HUD dùng chung hoặc các HUD theo viewport mà không sao chép quyền sở hữu gameplay.
- Chặn thông báo và tác vụ dựng hình cũ sau khi đổi người, tái sử dụng nhân vật, đổi viewport hoặc mở lại giao diện.
- Phân biệt thông tin bền cần đọc lại với thông báo thoáng qua có thể hết hạn.
- Lập bộ thử gồm kiểm thử mô hình, kiểm thử engine và quan sát người chơi, không đánh đồng ba loại bằng chứng này.

Hai người ngồi trước cùng một màn hình không có nghĩa là họ cùng nhìn một giao diện theo cùng một cách. Một người có thể đang đọc mục tiêu, người kia vừa đổi nhân vật; một người nhận được rung, người kia không dùng tay cầm; cả hai cùng nghe tiếng báo nhưng chưa biết tiếng đó dành cho ai. Trong màn hình chia, một bảng đúng số liệu nhưng đặt nhầm nửa màn hình vẫn là một bảng sai đối với người chơi.

Bài này xây dựng lớp truyền đạt cho trò chơi cục bộ hai người bằng ba câu hỏi:

1. **Đây là ai?** Phân biệt vị trí tham gia, người đang giữ vị trí ấy và nhân vật trong thế giới.
2. **Điều gì đang đúng?** Đọc trạng thái đã được xác nhận, không suy diễn từ hiệu ứng hoặc nút vừa bấm.
3. **Tôi hoặc đội cần làm gì tiếp theo?** Nêu rõ chủ thể, hành động, đối tượng và tiến độ.

Ví dụ xuyên suốt là trò chơi hợp tác **Nhà kính nhỏ**. Hai người điều khiển robot chăm cây, tưới hai khu vườn và quan sát tiến độ chung. Mô hình JavaScript cuối bài chỉ tạo dữ liệu trình bày, hình chữ nhật và thông điệp có ý nghĩa. Nó không kết nối tay cầm, không dựng UI, không phát âm thanh, không đọc màn hình và không chứng nhận khả năng tiếp cận.

## 1. Bối cảnh, kiến thức đầu vào và phạm vi

Kiến thức cần có: biến và đối tượng, mảng, hàm thuần, sự kiện, tọa độ màn hình cơ bản và ý niệm một trạng thái gameplay có nguồn quản lý chính. Bạn không cần cài engine để chạy ví dụ số học. Khi tích hợp, hãy khóa phiên bản engine và hệ UI; cách nhiều viewport nhận input hoặc nhiều event system quản lý focus khác nhau theo công cụ.

**Phạm vi:** truyền đạt nhân vật, trạng thái và mục tiêu trong chơi nhiều người cục bộ. Bài không thiết kế lại thuật toán ghép tay cầm, camera bám theo, mô hình kinh tế hoặc save/load. Các thành phần đó cung cấp định danh và sự thật đã xác nhận cho UI.

## 2. Năm loại danh tính thường bị gộp nhầm

Giả sử bảng HUD ghi “P2 · Nắng”. Chữ P2 là vị trí tham gia, Nắng là tên hiển thị được game cấp cho nhân vật hiện tại. Cả hai đều không phải bằng chứng về tài khoản hay người thật ngoài đời.

| Khái niệm | Ví dụ | Khi nào có thể đổi? | UI dùng để làm gì? |
|---|---|---|---|
| Phiên chơi | garden-1 | Mở vòng chơi khác | Loại thông tin của vòng trước |
| Vị trí tham gia | P1, P2 | Theo chính sách lobby | Giữ nhãn ổn định, vùng HUD và vai trò |
| Đời tham gia tại vị trí | P2, occupant 1 | Người cũ rời, người mới nhận vị trí | Không chuyển toast cũ sang người mới |
| Thực thể nhân vật | sun, actorGen 1 | Đổi hoặc tái tạo robot | Không gắn tác vụ cũ vào thân thể mới |
| Thiết bị và lần ghép | Một tay cầm được ghép với P2 | Mất kết nối, ghép lại | Chỉ phục vụ tuyến input và glyph thích hợp |

Một vị trí có thể giữ nguyên trong khi đổi thiết bị. Một robot được pool có thể giữ cùng chuỗi ID nhưng có đời thực thể mới. Một người có thể chọn robot khác mà vẫn là P2. Không dùng một biến kiểu `currentPlayer` toàn cục để đồng thời biểu diễn cả năm việc.

### 2.1. Nhãn nhìn thấy và khóa nội bộ không cùng nhiệm vụ

Khóa nội bộ cần ổn định và phân biệt được. Nhãn nhìn thấy cần dễ đọc. Không để người chơi phải nhớ `actorGen=17`; không dùng tên “Nắng” làm khóa cho bảng điểm vì hai nhân vật có thể trùng tên.

Một thẻ nhận diện có thể gồm:

- **P2**: số vị trí được nhắc lại trong HUD, trên nhân vật và trong lời nhắc.
- **Hình vuông**: dấu hình học ổn định, không phụ thuộc riêng vào sắc màu.
- **Nắng**: tên hiển thị giúp người chơi kết nối với robot họ chọn.
- Một màu tùy chọn: tăng tốc nhận biết nhưng không mang ý nghĩa duy nhất.

Nếu hình vuông đang được dùng cho P2, việc đổi trang phục không được âm thầm biến nó thành biểu tượng khác trong một bảng mà vẫn giữ hình vuông ở bảng còn lại. Bộ nhận diện nên có một nguồn dữ liệu trình bày chung.

### 2.2. Đổi người không nhất thiết xóa tiến độ vị trí

Có hai chính sách đều có thể hợp lý:

- Vị trí P2 là vai trò chăm khu Đông; người mới nhận vai trò tiếp tục phần việc đang dang dở.
- Phần việc gắn với người tham gia; người mới vào nhận một nhiệm vụ mới.

Phải chọn và giải thích rõ. Ví dụ trong bài chọn chính sách thứ nhất để kiểm tra một ca khó: số tiến độ vẫn đúng, nhưng tên và đời tham gia đã đổi, vì vậy toast cá nhân của người cũ phải biến mất. Đây không phải quy tắc mặc định của engine và không có nghĩa là hồ sơ cá nhân hay phần thưởng được chuyển cho người khác.

## 3. Xếp thông tin theo quyết định, không theo nơi thuận tiện để đặt widget

Một màn hình đầy đủ thông tin chưa chắc giúp quyết định nhanh hơn. Hãy viết câu hỏi người chơi cần trả lời trước khi thêm thanh hoặc biểu tượng.

| Quyết định | Thông tin tối thiểu | Chủ thể | Cách giữ sẵn để đọc lại |
|---|---|---|---|
| Tôi đang điều khiển robot nào? | P1/P2, tên, dấu nhận diện trên robot | Một vị trí | Nhãn ổn định và thao tác “Xem trạng thái của tôi” |
| Vì sao robot chưa làm việc? | Mất điều khiển, hết năng lượng hoặc đang chờ | Một vị trí | Dòng trạng thái có nghĩa, không chỉ đổi màu |
| Tôi cần tới đâu? | Hành động, khu đích và điều kiện cần | Một nhiệm vụ | Thẻ mục tiêu và bản tổng quan |
| Bạn cùng chơi đã xong chưa? | Trạng thái phần việc có chủ thể | Đồng đội | Tóm tắt đồng đội, không cần toàn bộ bảng chỉ số |
| Cả đội còn bao nhiêu việc? | Tiến độ chung và điều kiện hoàn tất | Cả đội | Một bảng chung hoặc bản sao read-only có nguồn thống nhất |

Trong Nhà kính nhỏ, “Tưới khu Đông: 1/3” rõ hơn “33%” vì phần trăm không chỉ ra việc gì đang được đếm. “P2 · Cần nạp năng lượng” rõ hơn “Không thể thực hiện” vì câu sau thiếu chủ thể lẫn nguyên nhân.

Cũng không nên đưa mọi số liệu nội bộ lên HUD. `revision`, `lastSeq` và mã phân phối sự kiện hữu ích cho gỡ lỗi; chúng không phải thông tin mặc định cần cho quyết định chăm cây. Có thể lưu chúng trong bảng chẩn đoán riêng.

### 3.1. Mục tiêu chung không phải tổng tùy tiện của hai thanh cá nhân

Trong ví dụ, khu Tây cần 2 lượt tưới hợp lệ, khu Đông cần 3. Hai tập công việc tách biệt, nên:

`team.done = west.done + east.done`

`team.target = 2 + 3 = 5`

Đây là **hợp đồng riêng của ví dụ**. Nếu cả hai cùng tưới một cây, cộng hai bộ đếm cá nhân có thể đếm đôi một sự thật. Trong trường hợp đó, nguồn gameplay phải đếm cây hoàn thành duy nhất và xuất tiến độ đội riêng. UI không có nhiệm vụ “đoán” cách cộng từ hai thẻ đang hiển thị.

Các số đếm cần đơn vị: lượt tưới, cây hoàn tất, giây còn lại hoặc nhiệm vụ đã nhận. Không đổi mẫu số mà giữ cùng nhãn “tiến độ” khiến người chơi tưởng công sức bị mất.

### 3.2. Ưu tiên trạng thái phải là chính sách rõ ràng

Một robot có thể đồng thời hết năng lượng, đã xong phần việc và bị mất điều khiển. Nếu mỗi hệ thống tự sửa cùng dòng chữ, dòng cuối phụ thuộc thứ tự callback.

Ví dụ này ưu tiên:

1. Mất điều khiển.
2. Đã xong phần việc.
3. Cần nạp năng lượng.
4. Đang chăm vườn.

Đây là thứ tự cho **dòng tóm tắt**, không phải xóa các dữ kiện còn lại. Thẻ vẫn giữ số năng lượng và tiến độ. Nếu P2 mất điều khiển sau khi hoàn tất, dòng ưu tiên cho biết vì sao P2 hiện không phản hồi; tiến độ 3/3 vẫn chứng minh việc đã xong.

Đừng dùng ưu tiên hiển thị để sửa luật gameplay. Một dòng thông báo về lỗi thiết bị không tự chứng minh rằng mô phỏng đã tạm dừng; đó là chính sách do bộ điều phối phiên quyết định.

## 4. Xây dựng ngôn ngữ nhận diện xuyên qua các lớp giao diện

Người chơi không nên giải mã lại P1/P2 mỗi khi nhìn từ nhân vật sang góc màn hình. Bộ nhận diện cần đi qua ít nhất ba điểm: nhân vật, HUD và lời nhắc tương tác.

### 4.1. Nhãn trên nhân vật

Nhãn thế giới nên tránh che đầu robot, vật thể tương tác và đường đi ngay trước mặt. Nhưng “đặt cao hơn 20 pixel” không phải lời giải phổ quát: camera zoom, cỡ chữ và viewport khác nhau làm kết quả thay đổi.

Một chính sách thực tế:

- Robot của người xem có nhãn tự nhận diện nổi bật và ổn định.
- Đồng đội có số vị trí và dấu hình ngắn gọn.
- Khi hai nhãn chồng nhau, dùng bố cục tách có giới hạn hoặc chuyển phần giải thích vào HUD.
- Khi robot ra khỏi vùng nhìn, chỉ dẫn mép màn hình phải nêu chủ thể và hướng; không giả vờ đó là nhãn nằm đúng trên robot.
- Hiệu ứng đánh dấu “Tìm tôi” là tùy chọn, có phương án tĩnh nếu giảm chuyển động.

Nhãn phải theo thực thể đã được xác nhận thuộc vị trí, không theo “robot được tạo gần nhất”. Khi một tác vụ đo chữ hoặc tải portrait hoàn tất muộn, nó phải kiểm tra token trước khi gắn vào widget.

### 4.2. HUD và bảng tổng quan

Trong màn hình dùng chung, giữ thứ tự P1 trước P2 theo quy tắc đọc nhất quán thay vì đảo thẻ theo tọa độ robot. Robot có thể chạy vòng quanh nhau; thẻ đảo trái phải liên tục khiến người chơi theo dõi nhầm.

Trong màn hình chia, thẻ chính của mỗi người gắn với vùng nhìn của họ. Một tóm tắt đồng đội có thể xuất hiện, nhưng phải gắn nhãn “Đồng đội P1”, không dùng cùng chữ “Bạn” cho cả hai.

Bảng tổng quan cần đọc được trạng thái hiện tại ngay cả khi người chơi bỏ lỡ mọi toast trước đó. Nó không nên xây dựng bằng cách cộng dồn các dòng thông báo đã xem.

### 4.3. Đại từ phụ thuộc ngữ cảnh

“Tưới khu Đông” trong vùng riêng P2 có thể hiểu được, nhưng “Bạn đã xong” phát qua loa chung sẽ gây mơ hồ. Câu dùng chung nên có chủ thể: “P2 · Nắng đã xong phần việc”.

Với chỉ dẫn theo từng viewport:

- “Bạn” chỉ dùng khi có `viewerSlot` rõ ràng.
- “Bên trái” cần xác định theo thế giới, theo camera hay theo màn hình.
- Khi camera xoay, hướng chỉ dẫn phải được chiếu lại từ cùng dữ kiện, không thay thế tùy tiện định danh khu.
- Trong bản dịch, tên vị trí và tên nhân vật là tham số, không nối cứng theo một trật tự từ duy nhất.

Tất cả người trong phòng vẫn nhìn thấy một màn hình vật lý. Tách vùng nhìn không tạo tính riêng tư. Không dựa vào split-screen để bảo vệ thông tin cá nhân hoặc tạo một chế độ “thông tin bí mật” mà thiết kế luật không tính đến việc người chơi nhìn phần màn hình của nhau.

## 5. Trạng thái bền, thông báo thoáng qua và kênh phát không thay thế nhau

Phân biệt ba lớp:

- **Sự thật gameplay:** P2 đã tưới 1/3 khu Đông.
- **Thông báo có nghĩa:** “P2 · Nắng · Đã tưới một luống.”
- **Đầu ra trình bày:** một dòng toast, âm báo tùy chọn hoặc đoạn đọc có chủ thể.

Không để việc hoàn tất animation toast làm tăng điểm. Tắt âm, đóng HUD hoặc đổi viewport không được làm thay đổi số lượt tưới.

### 5.1. Khi mở lại HUD

Trình tự đúng là lấy baseline hiện tại, tạo lại thẻ từ baseline và bắt đầu nhận thông tin mới. Những thông báo đã xảy ra trước baseline không cần phát lại như sự kiện mới.

Ví dụ, baseline đã có 5/5. HUD hiển thị ngay 5/5 và trạng thái hoàn tất. Nó không phát năm tiếng tưới để “tái dựng” lịch sử. Nếu người chơi muốn xem nhật ký, đó là chức năng bền riêng với nhãn lịch sử, không phải luồng toast trực tiếp.

### 5.2. Thông báo có người nhận

Một thông báo cần chỉ ra ít nhất:

- Phiên chơi.
- Thứ tự thông báo trong luồng đã định.
- Revision gameplay mà thông báo dựa vào.
- Thời điểm phát hành trong miền thời gian trình bày đã khai báo.
- Người nhận: cả đội hoặc tổ hợp vị trí, đời tham gia, thực thể và nhiệm vụ.
- Loại ngữ nghĩa đã được game cho phép.

Mã trong bài dùng một luồng thông báo tăng dần cho toàn phiên. Gói tới trước snapshot liên quan trả `WAIT_SNAPSHOT`; nó chưa bị đánh dấu đã nhận. Bộ xuất phải đưa snapshot tới trước hoặc thử lại trong thời hạn. UI không giữ hàng chờ tương lai vô hạn.

Gói thông báo cũ hơn số thứ tự đã xử lý bị bỏ. Điều này cố ý chọn **thoáng qua có thứ tự, không phát lại** thay vì cam kết giao đủ hoặc “đúng một lần” qua mọi lỗi. Nếu gói số 3 đến trước số 2, số 2 đến muộn sẽ bị bỏ. Sự thật cần thiết vẫn có trong snapshot.

### 5.3. Giới hạn hàng đợi là một quyết định thiết kế

Ví dụ giữ tối đa 6 toast trong dữ liệu và tuổi dưới 3.000 ms. Đây là giới hạn minh họa, không phải chuẩn thời lượng đọc. Trên máy thật, tốc độ đọc, narration, ngôn ngữ và cỡ chữ có thể cần một chính sách khác.

Thông tin cần hành động như “P2 mất điều khiển” không chỉ tồn tại trong hàng chờ này. Nó là trạng thái bền trên thẻ và có thể đọc lại. Nếu hàng đợi bỏ một toast “đã tưới”, tiến độ vẫn chính xác. Nếu bỏ thông báo làm người chơi không còn biết cách tiếp tục, phân loại dữ liệu ban đầu đã sai.

Thời gian của toast là đồng hồ trình bày đơn điệu, không phải tick mô phỏng. Người chơi mở bảng pause có thể cần đọc cảnh báo trong khi mô phỏng dừng. Ví dụ giả định toàn bộ bên phát và bên nhận cùng tiến trình, cùng miền mili giây; không áp dụng trực tiếp timestamp này cho máy mạng hoặc đồng hồ hệ thống có thể bị chỉnh.

## 6. Từ một thế giới chung tới nhiều vùng nhìn

Tách **nguồn trạng thái**, **view model** và **widget**. Có thể có một nguồn gameplay, hai view model theo người xem và nhiều bản widget dựng hình. Số camera không quyết định số bộ tiến trình hoặc bộ tính điểm.

Sơ đồ dưới chỉ ra đường dữ liệu và điểm từ chối, không mô tả mọi API engine:

```mermaid
flowchart TD
    A["Gameplay xác nhận trạng thái"] --> B["Snapshot đầy đủ có phiên và revision"]
    B --> C{"Đúng schema và bất biến?"}
    C -->|Không| D["Giữ dữ liệu trước, báo lỗi tích hợp"]
    C -->|Có| E{"Revision và baseline hợp lệ?"}
    E -->|Xung đột cùng revision| F["Dừng hiển thị như dữ liệu mới; xin baseline"]
    E -->|Hợp lệ| G["View model bất biến"]
    H["Chính sách shared hoặc split"] --> I["Bố cục và token đời view"]
    G --> I
    I --> J["Thẻ P1 và P2 theo owner"]
    K["Thông báo có thứ tự và người nhận"] --> L{"Còn hạn, đúng đời và nhiệm vụ?"}
    L -->|Có| M["Toast cá nhân hoặc một toast đội"]
    L -->|Không| N["Bỏ transient; trạng thái vẫn đọc lại được"]
    J --> O["Renderer, narration, âm hoặc haptic tùy chọn"]
    M --> O
```

### 6.1. Tọa độ cần ghi rõ nguồn gốc

Kế hoạch số học dùng gốc góc trên trái, x tăng sang phải, y tăng xuống. Tất cả hình chữ nhật trong kế hoạch là pixel logic của cùng một bề mặt trình bày. Không trộn pixel cửa sổ vật lý với tọa độ UI sau scale hoặc tọa độ của SubViewport.

Khi chia dọc một bề mặt rộng 1.281, dùng 640 và 641 thay vì làm tròn hai bên thành 641. Khi vùng chung cao 32 được dành ở trên:

- View P1: `x=0, y=32, w=640, h=689` trên bề mặt cao 721.
- View P2: `x=640, y=32, w=641, h=689`.
- Với padding 8, vùng thẻ P2: `x=648, y=40, w=625, h=673`.

Đây là kiểm tra hình học. Chữ tiếng Việt, stroke biểu tượng và focus ring còn có kích thước dựng thật. Một hình chữ nhật nằm trong viewport không chứng minh mọi glyph vừa khít.

### 6.2. Nội dung chung có thể sao chép đọc, nhưng đầu ra thoáng qua không nhất thiết sao chép phát

Một thẻ mục tiêu đội trong mỗi vùng nhìn có thể giúp cả hai đọc. Tuy nhiên nếu mỗi viewport cùng phát một tiếng “đội hoàn tất”, loa chung có thể phát hai lần. Chọn chủ thể phát rõ ràng:

- Bảng đội: dữ liệu đọc có thể chia sẻ.
- Toast đội: một lớp chung phát một bản.
- Toast P2: gắn P2; trong split chỉ nằm ở view P2, trong shared vẫn mang nhãn P2.
- Haptic P2: nếu có, chỉ qua tuyến thiết bị hiện đang thuộc P2, sau kiểm tra đời ghép ở backend.
- Narration chung: có chính sách xếp hàng và đọc tên vị trí; hai văn bản có đích không đồng nghĩa hai giọng có thể phát đồng thời mà hiểu được.

Ví dụ chỉ tạo chuỗi thông điệp. Nó không triển khai bộ trộn âm, scheduler narration, driver haptic hay thử tính hiểu được khi nhiều người cùng nghe.

### 6.3. Khi không đủ chỗ

Không thu nhỏ mọi thành phần xuống bất kể cỡ chữ người chơi chọn. Một fallback có thể giữ nhãn P1/P2, tình trạng chính và tiến độ ngắn; phần giải thích mục tiêu và thao tác mở chi tiết phải còn đường truy cập.

Mã chỉ trả cờ `needsDetail` khi vùng dự kiến nhỏ hơn ngân sách thiết kế `280×180` nhân scale. Nó **không tự dựng chế độ chi tiết** và không đo font. Adapter chưa có màn chi tiết phải coi cờ này là yêu cầu chưa đáp ứng, không được tuyên bố UI đã dùng được. Nếu không thể cung cấp nội dung cần thiết một cách rõ ràng, cần cho đổi bố cục hoặc giữ ở màn cấu hình phù hợp thay vì ép tiếp tục với HUD bị cắt.

## 7. Input gợi ý, kênh tiếp cận và quyền sở hữu giao diện

Câu “Nhấn A để tưới” phải dựa trên mapping của đúng vị trí. P1 dùng bàn phím, P2 dùng tay cầm thì một glyph toàn cục không thể đúng cho cả hai. Khi người chơi đổi thiết bị hoặc remap:

1. Xác nhận tuyến input mới ở hệ ghép thiết bị.
2. Tăng đời ghép hoặc token trình bày tương ứng.
3. Tạo lại glyph từ hành động ngữ nghĩa như `interact`, không từ chuỗi cứng.
4. Hủy tác vụ tải glyph cũ nếu token không còn đúng.
5. Không cho cú bấm vừa đóng hộp thoại đồng thời trở thành lượt tưới ngoài thế giới.

Chỉ đổi hình ảnh nút không đổi quyền điều khiển. Một callback click phải mang owner của panel và được router xác nhận; nó không nên hỏi biến “người vừa tác động cuối cùng” ngay lúc chạy.

### 7.1. Thông tin ngoài màu không tự thành thông tin ngoài thị giác

P2 có chữ “P2”, hình vuông và màu vàng thì không phụ thuộc riêng vào màu. Nhưng cả ba vẫn là hình ảnh. Người không nhìn được màn hình cần một cách lấy đủ danh tính, trạng thái và mục tiêu qua kênh phù hợp, chẳng hạn thao tác đọc trạng thái có chủ thể.

Ngược lại, thêm tiếng bíp không thay thế được phụ đề hoặc chữ trạng thái cho người chơi không nghe âm. Một rung ngắn không tự giải thích rằng “P2 hết năng lượng, tới trạm nạp khu Đông”. Không đếm số kênh rồi kết luận mọi nhu cầu đã được đáp ứng.

Trong thiết kế thật, cần lập ma trận thông tin × kênh × người nhận. Kiểm tra cả kết hợp nhu cầu: nếu một phương án chỉ dùng chữ và phương án khác chỉ dùng narration, chúng chưa tạo ra tuyến đầy đủ cho người đồng thời không dùng được hình ảnh lẫn âm thanh. Có thể cần thiết bị hoặc cách tương tác chuyên biệt ngoài phạm vi nguyên mẫu; hãy ghi rõ giới hạn thay vì che nó bằng “đa phương thức”.

### 7.2. Không buộc người chơi nhớ toast

Chức năng `readOwn("P2")` ở ví dụ chỉ tạo một đoạn văn trạng thái hiện tại. Nó không phát âm thật. Một bản tích hợp có thể đưa đoạn văn qua bộ đọc phù hợp, nhưng cần thử:

- Cách P2 kích hoạt mà không chiếm input của P1.
- Cách dừng, nghe lại và ưu tiên thông tin.
- Hành vi khi hai người cùng yêu cầu đọc.
- Tốc độ và độ dài câu tiếng Việt.
- Trạng thái chuyển tiếp trong khi đang đọc.

Đừng đọc lại toàn bộ bảng mỗi frame. Dùng việc người chơi yêu cầu, thay đổi có ý nghĩa hoặc chính sách thông báo có hạn mức. Giữ đường đọc đầy đủ để tránh phải nhớ lịch sử đã nghe.


## 8. Hợp đồng dữ liệu: snapshot đầy đủ và tác vụ có đời

Có thể triển khai UI bằng callback hoặc bằng cập nhật định kỳ. Điều quan trọng là mỗi frame dựng từ một tập dữ kiện nhất quán, không lấy năng lượng trước commit và tiến độ sau commit rồi ghép thành “trạng thái hiện tại”.

### 8.1. Snapshot thuộc quyền quản lý gameplay

Mô hình dùng một snapshot đầy đủ với các nhóm:

- `session`, `revision`: ngữ cảnh và phiên bản sự thật.
- `noticeSeq`: thông báo mới nhất đã được bên phát công bố tại snapshot này.
- `team`: phần việc chung.
- `players`: hai bản ghi P1/P2, mỗi bản có đời tham gia, thực thể, tên, kết nối, năng lượng và mục tiêu.

Snapshot được kiểm tra trước khi thay bản đang dùng. Một ID bị trùng, năng lượng lớn hơn sức chứa, tiến độ vượt đích hoặc tổng đội không đúng hợp đồng sẽ bị từ chối. Không kẹp số âm về 0 để giấu lỗi tích hợp: hành động ấy có thể làm UI trông hợp lệ trong khi che một trạng thái gameplay sai.

Giá trị là số nguyên trong miền mô hình. Những bộ đếm và revision dùng miền 0 đến 1.000.000; giá trị được yêu cầu dương có cận dưới 1. Thời điểm trình bày là mili giây nguyên an toàn của JavaScript, không dùng ngày giờ lịch. Kích thước bề mặt giới hạn tới 16.384 và ít nhất 160 mỗi chiều trong bộ lập kế hoạch. Các miền này để kiểm thử hữu hạn, không phải giới hạn hay khuyến nghị hiệu năng của engine.

`normalize` tạo bản sao có cấu trúc chuẩn và đóng băng. Bên gửi thay object cũ sau đó không được làm đổi UI. Mô hình nhận các object dữ liệu thông thường do cùng chương trình tạo; nó không phải parser an toàn cho object thực thi có getter, Proxy hoặc đầu vào không tin cậy tùy ý.

### 8.2. Snapshot đầy đủ có thể bỏ qua revision trung gian

Nếu UI nhận revision 1 rồi revision 3, nó vẫn có đủ trạng thái ở 3. Không cần cộng lại mọi sự kiện từ 2 để tính tiến độ. Đây là lợi thế của chiếu giá trị tuyệt đối.

Cùng revision nhưng nội dung khác là một lỗi khác hẳn “gói trùng”:

- Cùng nội dung chuẩn hóa: `DUPLICATE`, không tạo hiệu ứng mới.
- Nội dung khác: `CONFLICT`, đánh dấu view không còn đáng tin.
- Sau xung đột, chỉ một baseline mới từ nguồn được xác nhận mới cho tiếp tục hiển thị bình thường.

`bind` đại diện cho thao tác đăng ký hoặc tái đồng bộ có chủ đích với nguồn chính. Nó không tự tìm nguồn đúng. Tích hợp thật phải lấy baseline hiện tại qua cơ chế bàn giao phù hợp. Mã từ chối baseline lùi revision hoặc lùi watermark trong cùng phiên; tên phiên mới phải là một phiên thật, không đổi chuỗi tùy tiện để né kiểm tra.

### 8.3. Token dựng hình không phải định danh người chơi

Token gồm phiên, đời binding UI, phiên bản bố cục và revision. Khi tải portrait, đo chữ hoặc chuẩn bị một tác vụ bất đồng bộ, lưu token **lúc bắt đầu**. Trước khi tác vụ hoàn tất, gọi `current(token)`.

Nếu viewport đổi từ trái sang trên, bố cục đã khác dù P2 chưa đổi tên. Nếu UI đóng rồi mở lại, một token mới cũng cần thiết dù snapshot có cùng revision. Việc so sánh duy nhất actor ID sẽ bỏ lọt cả hai.

Ví dụ bảo vệ ở mức toàn frame: mọi revision mới đều làm token cũ hết hạn. Đây là cách bảo thủ dễ kiểm thử, có thể bỏ đi kết quả đo vốn vẫn dùng được. Tối ưu cache theo cỡ chữ, ngôn ngữ hoặc nội dung là bước sau, phải tách rõ dữ liệu có thể tái sử dụng khỏi quyền ghi vào một đời widget.

Token là dấu nhất quán trong cùng tiến trình, không phải chứng thực người dùng hoặc cơ chế bảo mật. Backend gameplay vẫn phải xác nhận quyền thực hiện lệnh; một panel hiển thị “P2” không tự có quyền sửa dữ liệu P2.

## 9. Sản phẩm mẫu: hai robot, một đội và hai kiểu vùng nhìn

### 9.1. Đầu vào và sản phẩm

Robot Mầm ở P1 phụ trách khu Tây gồm 2 phần việc. Robot Nắng ở P2 phụ trách khu Đông gồm 3 phần việc. Ban đầu cả hai kết nối, lần lượt có năng lượng 4/4 và 3/3. Phiên là `garden-1`.

Sản phẩm cần tạo:

- Một thông điệp tiến độ đội có đơn vị.
- Hai thẻ nhận diện/trạng thái/mục tiêu từ cùng snapshot.
- Một kế hoạch shared, chia dọc hoặc chia ngang.
- Một bản ghi toast đội ở lớp chung của mỗi frame; phát âm một-lần cần dispatcher riêng.
- Thông báo cá nhân chỉ đi tới chủ thể còn hợp lệ.
- Token cho phép adapter bỏ kết quả dựng từ đời cũ.

Bảng dưới là dữ kiện kiểm thử do bài tự xây dựng, không phải kết quả quan sát người thật:

| Mốc | Snapshot hoặc thao tác | Kỳ vọng |
|---|---|---|
| A | Bind revision 1, noticeSeq 0 | Đội 0/5; P1/P2 có thẻ riêng |
| B | Snapshot đầy đủ revision 3: P1 1/2, P2 1/3, noticeSeq 2 | Đội 2/5, không cần UI tái hiện revision 2 |
| C | Toast P2 seq 1 rồi nhận lại seq 1 | Một toast P2, không đổi tiến độ |
| D | Đổi shared sang chia dọc 1.281×721 | P1 trái, P2 phải; token shared cũ hết hiệu lực |
| E | Revision 4: P1 2/2, P2 3/3, noticeSeq 3; toast đội seq 3 | Đội 5/5, một bản ghi toast chung thay vì mỗi view một bản |
| F | P2 được nhận bởi đời tham gia mới; actorGen tăng, tên Mai; tiến độ vai trò giữ nguyên | Tên thẻ mới; toast cho Nắng cũ bị bỏ |
| G | Chỉ chia đôi 480×270 ở scale 2 | Cờ cần màn chi tiết, không tuyên bố văn bản vừa chỗ |
| H | Hai snapshot khác nhau cùng revision | Banner chờ đồng bộ, không tiếp tục trình bày như dữ liệu mới |

`noticeSeq` không phải số lượt tưới. Một commit có thể sinh nhiều, một hoặc không sinh toast. Khi ba lượt còn lại được xác nhận, bên gameplay có thể chỉ xuất một thông báo “đội hoàn tất”. Các thẻ luôn lấy số thật từ snapshot.

### 9.2. Vì sao chọn các quyết định này?

**Giữ vị trí ổn định:** P1/P2 không đổi chỗ khi robot di chuyển. Người chơi có một mốc đối chiếu xuyên suốt.

**Cho trạng thái sống độc lập với toast:** Sau khi tắt toast hoặc mở lại HUD, đội vẫn là 5/5 và mục tiêu từng người vẫn đúng. Hiệu ứng không là sổ cái gameplay.

**Có đời tham gia và đời actor:** Mai có thể dùng cùng vị trí P2 và một robot tái sử dụng ID `sun`. Toast cho Nắng không được tự động đổi tên thành Mai chỉ vì callback nhìn tên hiện tại.

**Tách thông báo đội:** Một lớp chung chịu trách nhiệm một lần phát. Số view không vô tình nhân âm báo hoặc narration.

**Validate trước publish:** Khi kế hoạch bố cục mới không hợp lệ, không để view rơi vào trạng thái nửa cũ nửa mới. Khi snapshot xung đột, phải báo thiếu chắc chắn thay vì chọn gói tới cuối.

**Chọn bỏ toast đến muộn:** Điều này giảm lượng thông tin lỗi thời. Trạng thái và bảng đọc lại chịu trách nhiệm cho nội dung cần thiết. Không áp dụng cùng chính sách bỏ qua cho phần thưởng, điều kiện thắng hoặc yêu cầu xác nhận.

### 9.3. Các trường hợp không có trong mô hình

Không có pool thiết bị, multiplayer mạng, parser save, xác thực tài khoản hay thuật toán camera. `connection` là sự thật đã được hệ thiết bị xác nhận trước khi snapshot tới UI. Không gọi đổi trạng thái này là đã kiểm thử ngắt tay cầm thật.

Tương tự, tên và chuỗi tiếng Việt chỉ là dữ liệu. Chúng chưa đi qua font, line breaking, căn lề, narration hay bộ rung. Kế hoạch hợp lệ cần được nối tới adapter, rồi thử trên build và thiết bị đích.

## 10. Ví dụ JavaScript chạy được

Dùng Node.js có `node:assert/strict` và `Object.hasOwn`. Lưu toàn bộ khối dưới thành `local-hud.js` rồi chạy `node local-hud.js`. Chương trình tự chứa, không cài gói ngoài, không mở mạng và không thay tệp lưu.

Dữ liệu mô hình dùng ID `west/east`, còn thẻ hiển thị qua bảng từ vựng `khu Tây/khu Đông`. Khi làm bản địa hóa thật, thay bảng một ngôn ngữ này bằng catalog có tham số; không dịch ID lưu trong trạng thái.


```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
const eq = (a, b) => { assert.deepEqual(a, b); checks++; };
const ok = x => { assert.ok(x); checks++; };
const bad = f => { assert.throws(f); checks++; };
const copy = x => JSON.parse(JSON.stringify(x));
const deepFreeze = x => {
  if (x && typeof x === "object") {
    Object.values(x).forEach(deepFreeze);
    Object.freeze(x);
  }
  return x;
};
function need(x, message) { if (!x) throw Error(message); }
function object(x) {
  need(x && typeof x === "object" && !Array.isArray(x), "object");
}
function fields(x, keys) {
  object(x);
  eqKeys(Object.keys(x).sort(), [...keys].sort());
}
function eqKeys(a, b) {
  need(JSON.stringify(a) === JSON.stringify(b), "fields");
}
function nat(x, max = 1000000) {
  need(Number.isSafeInteger(x) && x >= 0 && x <= max, "integer");
}
function id(x) {
  need(typeof x === "string" && /^[a-z][a-z0-9-]{0,23}$/.test(x), "id");
}
function label(x) {
  need(typeof x === "string" && x.trim() === x &&
    [...x].length >= 1 && [...x].length <= 32 &&
    !/[\u0000-\u001f\u007f]/u.test(x), "label");
}
const SLOT = ["P1", "P2"];
const BED = { west: "khu Tây", east: "khu Đông" };
function slot(x) { need(SLOT.includes(x), "slot"); }
function positive(x) { nat(x); need(x > 0, "positive"); }
function normalize(raw) {
  fields(raw, ["session", "revision", "noticeSeq", "team", "players"]);
  id(raw.session); positive(raw.revision); nat(raw.noticeSeq);
  fields(raw.team, ["done", "target"]);
  nat(raw.team.done); positive(raw.team.target);
  need(Array.isArray(raw.players) && raw.players.length === 2, "two players");
  const players = raw.players.map(p => {
    fields(p, ["slot", "occupant", "actor", "actorGen", "name",
      "connection", "energy", "capacity", "task"]);
    slot(p.slot); positive(p.occupant); id(p.actor);
    positive(p.actorGen); label(p.name);
    need(["connected", "disconnected"].includes(p.connection), "connection");
    nat(p.energy); positive(p.capacity);
    need(p.energy <= p.capacity, "energy range");
    fields(p.task, ["id", "bed", "done", "target"]);
    id(p.task.id); id(p.task.bed); nat(p.task.done); positive(p.task.target);
    need(Object.hasOwn(BED, p.task.bed), "known bed label");
    need(p.task.done <= p.task.target, "task range");
    return {
      slot: p.slot, occupant: p.occupant, actor: p.actor,
      actorGen: p.actorGen, name: p.name, connection: p.connection,
      energy: p.energy, capacity: p.capacity,
      task: { id: p.task.id, bed: p.task.bed,
        done: p.task.done, target: p.task.target }
    };
  }).sort((a, b) => a.slot.localeCompare(b.slot));
  need(players[0].slot === "P1" && players[1].slot === "P2", "unique slots");
  need(players[0].actor !== players[1].actor, "unique actors");
  need(players[0].task.id !== players[1].task.id, "unique tasks");
  need(players[0].task.bed !== players[1].task.bed, "distinct beds");
  need(raw.team.done === players.reduce((n, p) => n + p.task.done, 0),
    "team done");
  need(raw.team.target === players.reduce((n, p) => n + p.task.target, 0),
    "team target");
  return deepFreeze({
    session: raw.session, revision: raw.revision, noticeSeq: raw.noticeSeq,
    team: { done: raw.team.done, target: raw.team.target }, players
  });
}
function layout(mode, width, height, scale) {
  need(["shared", "split-v", "split-h"].includes(mode), "mode");
  nat(width, 16384); nat(height, 16384);
  need(width >= 160 && height >= 160, "viewport too small");
  need([1, 1.5, 2].includes(scale), "scale");
  const header = 32 * scale;
  const area = { x: 0, y: header, w: width, h: height - header };
  let views;
  if (mode === "shared") {
    views = [{ id: "all", owner: null, rect: area }];
  } else if (mode === "split-v") {
    const left = Math.floor(width / 2);
    views = [
      { id: "v1", owner: "P1",
        rect: { x: 0, y: header, w: left, h: area.h } },
      { id: "v2", owner: "P2",
        rect: { x: left, y: header, w: width - left, h: area.h } }
    ];
  } else {
    const top = Math.floor(area.h / 2);
    views = [
      { id: "v1", owner: "P1",
        rect: { x: 0, y: header, w: width, h: top } },
      { id: "v2", owner: "P2",
        rect: { x: 0, y: header + top, w: width, h: area.h - top } }
    ];
  }
  for (const v of views) {
    const slots = v.owner ? [v.owner] : SLOT;
    const pad = 8 * scale;
    const column = v.rect.w / slots.length;
    v.cards = slots.map((s, i) => {
      const w = column - 2 * pad;
      const h = v.rect.h - 2 * pad;
      need(w > 0 && h > 0, "no card area");
      return {
        slot: s,
        rect: { x: v.rect.x + i * column + pad,
          y: v.rect.y + pad, w, h },
        needsDetail: w < 280 * scale || h < 180 * scale
      };
    });
  }
  return { mode, width, height, scale, header, views };
}
const KIND = {
  watered: "Đã tưới một luống.",
  finished: "Đã hoàn thành phần việc.",
  teamFinished: "Cả đội đã hoàn thành."
};
function normalizeNotice(raw) {
  fields(raw, ["session", "revision", "seq", "atMs", "kind", "who"]);
  id(raw.session); positive(raw.revision); positive(raw.seq); nat(raw.atMs, Number.MAX_SAFE_INTEGER);
  need(Object.hasOwn(KIND, raw.kind), "kind");
  if (raw.who === "team") {
    need(raw.kind === "teamFinished", "team kind");
  } else {
    fields(raw.who, ["slot", "occupant", "actor", "actorGen", "task"]);
    slot(raw.who.slot); positive(raw.who.occupant); id(raw.who.actor);
    positive(raw.who.actorGen); id(raw.who.task);
    need(raw.kind !== "teamFinished", "player kind");
  }
  return deepFreeze(copy(raw));
}
class GardenHUD {
  constructor() {
    this.binding = 0;
    this.layoutVersion = 0;
    this.now = 0;
    this.snapshot = null;
    this.healthy = false;
    this.lastSeq = 0;
    this.queue = [];
    this.plan = deepFreeze(layout("shared", 1280, 720, 1));
  }
  clock(ms) {
    nat(ms, Number.MAX_SAFE_INTEGER); need(ms >= this.now, "clock moved backward");
    this.now = ms;
    this.queue = this.queue.filter(n => ms - n.atMs < 3000);
  }
  bind(raw) {
    const next = normalize(raw);
    if (this.snapshot && next.session === this.snapshot.session) {
      need(next.revision >= this.snapshot.revision, "old baseline");
      need(next.noticeSeq >= this.snapshot.noticeSeq, "old notice baseline");
    }
    this.binding++;
    this.snapshot = next;
    this.lastSeq = next.noticeSeq;
    this.baselineRevision = next.revision;
    this.queue = [];
    this.healthy = true;
    return "BOUND";
  }
  accept(raw) {
    const next = normalize(raw);
    need(this.snapshot, "not bound");
    if (next.session !== this.snapshot.session) return "WRONG_SESSION";
    if (!this.healthy) return "NEEDS_REBIND";
    if (next.revision < this.snapshot.revision) return "STALE";
    if (next.revision === this.snapshot.revision) {
      if (JSON.stringify(next) === JSON.stringify(this.snapshot))
        return "DUPLICATE";
      this.healthy = false;
      this.queue = [];
      return "CONFLICT";
    }
    need(next.noticeSeq >= this.snapshot.noticeSeq, "notice watermark regression");
    this.snapshot = next;
    this.queue = this.queue.filter(n => this.matches(n));
    return "APPLIED";
  }
  setLayout(mode, width, height, scale = 1) {
    const next = layout(mode, width, height, scale);
    this.plan = deepFreeze(next);
    this.layoutVersion++;
  }
  matches(n) {
    if (n.who === "team")
      return this.snapshot.team.done === this.snapshot.team.target;
    return this.snapshot.players.some(p =>
      p.slot === n.who.slot && p.occupant === n.who.occupant &&
      p.actor === n.who.actor && p.actorGen === n.who.actorGen &&
      p.task.id === n.who.task &&
      (n.kind !== "finished" || p.task.done === p.task.target));
  }
  notice(raw, atNow) {
    const n = normalizeNotice(raw);
    this.clock(atNow);
    need(this.snapshot, "not bound");
    if (n.session !== this.snapshot.session) return "WRONG_SESSION";
    if (!this.healthy) return "NEEDS_REBIND";
    if (n.seq <= this.lastSeq) return "OLD_SEQ";
    if (n.revision <= this.baselineRevision) return "OLD_BASELINE";
    if (n.revision > this.snapshot.revision ||
        n.seq > this.snapshot.noticeSeq) return "WAIT_SNAPSHOT";
    need(n.atMs <= this.now, "future timestamp");
    this.lastSeq = n.seq; // Retire an expired/stale-audience transient too.
    if (this.now - n.atMs >= 3000) return "EXPIRED";
    if (!this.matches(n)) return "OLD_AUDIENCE";
    this.queue.push(n);
    if (this.queue.length > 6) this.queue.shift();
    return "QUEUED";
  }
  token() {
    need(this.snapshot, "not bound");
    return deepFreeze({
      session: this.snapshot.session,
      binding: this.binding,
      layout: this.layoutVersion,
      revision: this.snapshot.revision
    });
  }
  current(t) {
    return this.healthy && this.snapshot !== null &&
      JSON.stringify(t) === JSON.stringify(this.token());
  }
  card(p, geometry) {
    const shape = p.slot === "P1" ? "Hình tròn" : "Hình vuông";
    const status = p.connection === "disconnected" ? "Mất điều khiển" :
      p.task.done === p.task.target ? "Xong phần việc" :
      p.energy === 0 ? "Cần nạp năng lượng" : "Đang chăm vườn";
    return {
      slot: p.slot,
      occupant: p.occupant,
      actor: p.actor,
      actorGen: p.actorGen,
      identity: p.slot + " · " + p.name + " · " + shape,
      status,
      energy: p.energy + "/" + p.capacity,
      objective: "Tưới " + BED[p.task.bed] + ": " +
        p.task.done + "/" + p.task.target,
      ...geometry
    };
  }
  message(n) {
    if (n.who === "team") return "Cả đội · " + KIND[n.kind];
    const p = this.snapshot.players.find(p => p.slot === n.who.slot);
    return p.slot + " · " + p.name + " · " + KIND[n.kind];
  }
  frame(atNow) {
    this.clock(atNow);
    need(this.snapshot, "not bound");
    const token = this.token();
    if (!this.healthy)
      return deepFreeze({ token, valid: false,
        banner: "Thông tin không nhất quán. Đang chờ đồng bộ lại.",
        views: [], commonNotices: [] });
    const current = this.queue.filter(n => this.matches(n));
    const views = this.plan.views.map(v => ({
      id: v.id, owner: v.owner, rect: copy(v.rect),
      cards: v.cards.map(g => {
        const p = this.snapshot.players.find(x => x.slot === g.slot);
        return this.card(p, copy(g));
      }),
      notices: current.filter(n => n.who !== "team" &&
        (!v.owner || n.who.slot === v.owner)).map(n => ({
          seq: n.seq, slot: n.who.slot, text: this.message(n)
        }))
    }));
    return deepFreeze({
      token, valid: true,
      common: "Cả đội: " + this.snapshot.team.done + "/" +
        this.snapshot.team.target + " lượt tưới",
      // A single root overlay, not copied into each split view.
      commonNotices: current.filter(n => n.who === "team")
        .map(n => ({ seq: n.seq, text: this.message(n) })),
      views
    });
  }
  readOwn(slotId) {
    slot(slotId); need(this.healthy, "stale information");
    const p = this.snapshot.players.find(p => p.slot === slotId);
    const c = this.card(p, {});
    return c.identity + ". " + c.status + ". Năng lượng " +
      c.energy + ". " + c.objective + ". Cả đội " +
      this.snapshot.team.done + "/" + this.snapshot.team.target + ".";
  }
}
function base() {
  return {
    session: "garden-1", revision: 1, noticeSeq: 0,
    team: { done: 0, target: 5 },
    players: [
      { slot: "P1", occupant: 1, actor: "moss", actorGen: 1,
        name: "Mầm", connection: "connected", energy: 4, capacity: 4,
        task: { id: "water-west", bed: "west", done: 0, target: 2 } },
      { slot: "P2", occupant: 1, actor: "sun", actorGen: 1,
        name: "Nắng", connection: "connected", energy: 3, capacity: 3,
        task: { id: "water-east", bed: "east", done: 0, target: 3 } }
    ]
  };
}
function advance(s, { rev = s.revision + 1, seq = s.noticeSeq,
  p1 = s.players[0].task.done, p2 = s.players[1].task.done } = {}) {
  const n = copy(s);
  n.revision = rev; n.noticeSeq = seq;
  n.players[0].task.done = p1; n.players[1].task.done = p2;
  n.team.done = p1 + p2;
  return n;
}
function event(s, seq, who = "P2", atMs = 100, kind = "watered") {
  const p = s.players.find(p => p.slot === who);
  return {
    session: s.session, revision: s.revision, seq, atMs,
    kind: who === "team" ? "teamFinished" : kind,
    who: who === "team" ? "team" :
      { slot: p.slot, occupant: p.occupant,
        actor: p.actor, actorGen: p.actorGen, task: p.task.id }
  };
}
const h = new GardenHUD();
let s = base();
eq(h.bind(s), "BOUND");
const t0 = h.token();
s.players[0].name = "Đã sửa ngoài HUD";
eq(h.frame(0).views[0].cards[0].identity, "P1 · Mầm · Hình tròn");
bad(() => { h.snapshot.players[0].energy = 99; });
eq(h.frame(0).common, "Cả đội: 0/5 lượt tưới");
eq(h.frame(0).views[0].cards.length, 2);
ok(h.current(t0));
s = advance(base(), { rev: 3, seq: 2, p1: 1, p2: 1 });
eq(h.accept(s), "APPLIED");
eq(h.current(t0), false);
eq(h.accept(copy(s)), "DUPLICATE");
const reordered = { ...s, team: { target: 5, done: 2 },
  players: [...s.players].reverse().map(p => ({
    ...Object.fromEntries(Object.entries(p).reverse()),
    task: Object.fromEntries(Object.entries(p.task).reverse())
  })) };
eq(h.accept(reordered), "DUPLICATE");
eq(h.accept(base()), "STALE");
let broken = copy(s); broken.players[1].slot = "P1";
const before = JSON.stringify(h.snapshot);
bad(() => h.accept(broken));
eq(JSON.stringify(h.snapshot), before);
eq(h.healthy, true);
const n = event(s, 1, "P2", 100);
eq(h.notice(n, 100), "QUEUED");
eq(h.notice(n, 101), "OLD_SEQ");
eq(h.frame(101).views[0].notices.length, 1);
const viewToken = h.token();
h.setLayout("split-v", 1281, 721);
eq(h.current(viewToken), false);
let f = h.frame(102);
eq(f.views.map(v => v.cards.map(c => c.slot)), [["P1"], ["P2"]]);
eq(f.views.map(v => v.notices.length), [0, 1]);
eq(f.views[1].cards[0].objective, "Tưới khu Đông: 1/3");
s = advance(s, { seq: 3, p1: 2, p2: 3 });
eq(h.accept(s), "APPLIED");
eq(h.notice(event(s, 3, "team", 200), 200), "QUEUED");
f = h.frame(200);
eq(f.commonNotices.length, 1);
eq(f.views.every(v => !("commonNotices" in v)), true);
eq(f.common, "Cả đội: 5/5 lượt tưới");
eq(f.views[1].cards[0].status, "Xong phần việc");
ok(h.readOwn("P2").includes("Nắng"));
const stale = event(s, 4, "P2", 201, "finished");
s = advance(s, { seq: 5 });
s.players[1].occupant = 2;
s.players[1].actorGen = 2;
s.players[1].name = "Mai";
eq(h.accept(s), "APPLIED");
eq(h.notice(stale, 201), "OLD_AUDIENCE");
eq(h.frame(201).views[1].notices.length, 0);
const future = event({ ...s, revision: s.revision + 1 }, 5, "P2", 205);
eq(h.notice(future, 205), "WAIT_SNAPSHOT");
eq(h.lastSeq, 4);
s = advance(s, { seq: 5 });
eq(h.accept(s), "APPLIED");
eq(h.notice(event(s, 5, "P2", 205), 205), "QUEUED");
eq(h.frame(3205).views[1].notices.length, 0);
bad(() => h.frame(3204));
let conflict = copy(s); conflict.players[1].energy = 1;
eq(h.accept(conflict), "CONFLICT");
eq(h.frame(3205).valid, false);
eq(h.accept(advance(s)), "NEEDS_REBIND");
const oldBinding = h.token();
eq(h.bind(s), "BOUND");
eq(h.current(oldBinding), false);
eq(h.notice(event(s, 5, "P2", 205), 3205), "OLD_SEQ");
eq(h.frame(3205).views[1].notices.length, 0);
const state0 = JSON.stringify(h.snapshot);
bad(() => h.accept({ ...s, extra: true }));
eq(JSON.stringify(h.snapshot), state0);
let disconnected = advance(s);
disconnected.players[1].connection = "disconnected";
eq(h.accept(disconnected), "APPLIED");
eq(h.frame(3205).views[1].cards[0].status, "Mất điều khiển");
eq(h.frame(3205).views[1].cards[0].identity, "P2 · Mai · Hình vuông");
h.setLayout("split-v", 480, 270, 2);
eq(h.frame(3205).views.every(v => v.cards[0].needsDetail), true);
const stableToken = h.token();
bad(() => h.setLayout("split-v", 159, 270, 2));
ok(h.current(stableToken)); // Validate layout before publishing it.
const oldSession = h.token();
const other = base(); other.session = "garden-2";
eq(h.bind(other), "BOUND");
eq(h.current(oldSession), false);
eq(h.notice(event(s, 6, "P2", 3205), 3205), "WRONG_SESSION");
eq(h.accept(s), "WRONG_SESSION");
for (const mode of ["shared", "split-v", "split-h"]) {
  for (const width of [480, 961, 1281]) {
    for (const height of [270, 721]) {
      for (const scale of [1, 1.5, 2]) {
        const p = layout(mode, width, height, scale);
        for (const v of p.views) {
          ok(v.rect.x >= 0 && v.rect.y >= p.header);
          ok(v.rect.x + v.rect.w <= width);
          ok(v.rect.y + v.rect.h <= height);
          for (const c of v.cards) {
            ok(c.rect.x >= v.rect.x && c.rect.y >= v.rect.y);
            ok(c.rect.x + c.rect.w <= v.rect.x + v.rect.w + 1e-9);
            ok(c.rect.y + c.rect.h <= v.rect.y + v.rect.h + 1e-9);
          }
        }
      }
    }
  }
}
const long = new GardenHUD();
let ls = base(); long.bind(ls);
for (let i = 1; i <= 500; i++) {
  ls = advance(ls, { seq: i });
  eq(long.accept(ls), "APPLIED");
  eq(long.notice(event(ls, i, i % 2 ? "P1" : "P2", 0), 0), "QUEUED");
  ok(long.queue.length <= 6);
  eq(long.frame(0).common, "Cả đội: 0/5 lượt tưới");
}
eq(long.queue.length, 6);
eq(long.notice(event(ls, 1, "P1", 0), 0), "OLD_SEQ");
eq(long.frame(3000).views[0].notices.length, 0);
bad(() => normalize({ ...base(), team: { done: 1, target: 5 } }));
let wrong = base(); wrong.players[0].energy = 5;
bad(() => normalize(wrong));
wrong = base(); wrong.players[1].task.bed = "west";
bad(() => normalize(wrong));
const result = {
  capturedCompletedPlayer: f.views[1].cards[0].identity,
  completedTeam: f.common,
  commonNoticeCopies: f.commonNotices.length,
  queueAfterExpiry: long.queue.length,
  tests: checks
};
console.log(JSON.stringify(result, null, 2));

```

Kết quả của khối chạy trên:

```json
{
  "capturedCompletedPlayer": "P2 · Nắng · Hình vuông",
  "completedTeam": "Cả đội: 5/5 lượt tưới",
  "commonNoticeCopies": 1,
  "queueAfterExpiry": 0,
  "tests": 2656
}
```

`capturedCompletedPlayer` đọc frame đã chụp tại mốc đội hoàn tất, trước khi P2 đổi đời tham gia. Nó không tuyên bố Nắng còn là người đang giữ P2 ở cuối toàn bộ các phép thử. Bản frame được đóng băng nên giữ đúng ý nghĩa lịch sử của lần chụp; adapter phải dùng token để biết nó còn được phép ghi lên UI hiện tại hay không.

### 10.1. Những gì bộ thử đã kiểm tra

- Bên gửi sửa object đầu vào không sửa được bản snapshot UI đã giữ.
- Snapshot sai bị từ chối trước khi thay trạng thái; xung đột cùng revision có hành vi riêng.
- Giá trị đội là phép chiếu tuyệt đối, không tăng thêm vì nhận toast trùng.
- Shared có hai thẻ; split có đúng thẻ của owner trong từng view.
- Thông báo P2 không xuất vào view P1.
- Thông báo đội ở một lớp chung, không được chép vào mỗi view.
- Thông báo cho đời tham gia/actor/nhiệm vụ cũ bị bỏ.
- Kết quả dựng dùng token cũ bị nhận ra sau đổi revision, bố cục hoặc binding.
- 54 tổ hợp mode/kích thước/scale có các hình chữ nhật nằm trong bề mặt đã khai báo.
- 500 lần snapshot và thông báo không làm hàng đợi vượt 6; hết hạn thì hết toast nhưng dữ liệu bền còn nguyên.

Bộ thử không mô phỏng việc tưới. Các snapshot hợp lệ giả định đã được gameplay xác nhận. Nó cũng không thử hình chữ nhật giao nhau với font, bàn tay che cảm ứng hoặc khoảng cách nhìn trên TV. Đừng đổi tên một assertion dữ liệu thành “người chơi luôn nhận ra P2”.

Một giới hạn quan trọng: `commonNoticeCopies=1` đếm bản ghi trên **một frame**, không đếm số lần âm đã phát trong cả phiên. Danh sách toast là dữ liệu đang hiện; renderer cập nhật widget theo seq thay vì tạo một widget mới mỗi frame. Dispatcher âm/narration một-lần cần watermark riêng theo phiên và luồng ngữ nghĩa, không gọi phát lại mỗi lần đọc danh sách này. Đổi viewport không được reset watermark đầu ra chung. Bộ thử ở đây không triển khai hoặc xác minh dispatcher âm đó.

### 10.2. Hợp đồng gói trễ cần đọc đúng

Một thông báo có seq cao hơn chưa chắc được nhận ngay:

- Nếu snapshot liên quan chưa đến, `WAIT_SNAPSHOT` và không tăng `lastSeq`.
- Nếu timestamp nằm tương lai trong cùng miền đồng hồ, đó là lỗi tích hợp.
- Nếu thông báo đã đủ tuổi 3.000 ms, nó bị retire và không hiện.
- Nếu chỉ đích đã hết đời, nó bị retire và không đổi tên để chuyển sang người mới.
- Nếu seq đã qua, không phát lại dù panel vừa được dựng lại.

Việc “retire” thông báo hết hạn không xóa lịch sử gameplay. Bộ phát không được dùng `lastSeq` của UI làm bằng chứng rằng người chơi đã hiểu thông tin hoặc một phần thưởng đã được giao. Tên hàm `notice` và kết quả `QUEUED` chỉ xác nhận mô hình đã nhận một transient để trình bày.

### 10.3. Cách đặt token ở ranh giới bất đồng bộ

Mẫu dưới là mã tích hợp minh họa, không có trong bộ assertion và không phải adapter cho một engine cụ thể:

```javascript
async function refreshPortrait(bridge, loadPortrait, renderer) {
  const issued = bridge.token();
  const snapshot = bridge.snapshot;
  const portrait = await loadPortrait(snapshot.players[1].actor);
  if (!bridge.current(issued)) return;
  renderer.setP2Portrait(portrait);
}
```

Trong sản phẩm, `loadPortrait` còn cần xử lý lỗi, giới hạn công việc đang chờ và hủy khi phù hợp. Nếu kết quả được cache dùng chung, cache có thể nhận tài nguyên đã tải xong; nhưng việc gắn tài nguyên ấy vào widget vẫn phải kiểm tra đời view. Hủy request là tối ưu, kiểm tra token mới là điều kiện nhất quán cần thiết.

Không truyền `bridge.snapshot` vào nơi được phép sửa gameplay. Object bị đóng băng giúp tránh sửa nhầm trong ví dụ, không thay cho thiết kế module hoặc quyền quản lý dữ liệu trong engine.

## 11. Đưa kế hoạch vào engine mà không đánh mất owner

Tạo một adapter có trách nhiệm rõ ràng: nhận frame hợp lệ, ánh xạ vùng nhìn, cập nhật nhãn bằng API văn bản thường, đặt focus và phát các kênh được phép. Adapter không tự sửa tiến độ hoặc tự suy chủ thể từ tọa độ hiện tại.

### 11.1. Godot: viewport, CanvasLayer và tuyến input

Trong Godot 4.5, SubViewport cung cấp bề mặt render riêng và có thể dùng để dựng nhiều góc nhìn. Tuyến input của SubViewport cần được cấu hình; không suy rằng mọi input tự đến đúng các node con chỉ vì chúng đang nhìn thấy trên màn hình. [Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html)

Một CanvasLayer gắn với một viewport cụ thể; nếu HUD phải dựng trong nhiều viewport thì cần instance phù hợp cho từng nơi. Một node UI đơn lẻ không thể vừa có hai parent vừa giữ hai trạng thái focus độc lập. Có thể chia sẻ dữ liệu view model, không nhất thiết chia sẻ cùng instance widget. [CanvasLayer](https://docs.godotengine.org/en/4.5/classes/class_canvaslayer.html)

Với input, dùng action ngữ nghĩa và quyết định chỗ GUI được nhận sự kiện trước gameplay. Tài liệu phân biệt các bước nhận và xử lý InputEvent; đó là nền tảng để không cho thao tác đóng bảng trạng thái đi tiếp thành tương tác ngoài vườn. Ghép thiết bị với vị trí vẫn là trách nhiệm khác cần kiểm thử riêng. [Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html)

Những điều phải thử trong project:

- View P2 nằm bên phải nhưng input trỏ đã được đổi sang hệ tọa độ nào?
- Khi chuyển sang chia ngang, vùng click được cập nhật cùng revision bố cục chưa?
- Mở chi tiết P2 có vô hiệu hóa nhầm input P1 không?
- Đổi scene có tháo các kết nối sự kiện của HUD cũ không?
- Khi CanvasLayer bị ẩn, listener dữ liệu có còn tích lũy toast không?
- Bản UI chung và UI riêng có cùng hiển thị một tiến độ đã xác nhận không?

Không sao chép y nguyên lớp JavaScript vào script engine rồi coi đó là xong adapter. Mô hình không quản lý cây node, vùng focus, texture portrait hoặc audio listener.

### 11.2. Unity Input System: từng UI có vùng điều khiển

Tài liệu Input System 1.14 mô tả nhiều UI cục bộ được điều khiển riêng thông qua các Actions và UI Input Module phù hợp. Khi dùng MultiplayerEventSystem, `playerRoot` giới hạn vùng phân cấp UI mà event system ấy xử lý. Đây là ranh giới hữu ích để P2 không điều hướng nhầm bảng của P1. [MultiplayerEventSystem](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.UI.MultiplayerEventSystem.html)

Cách cấu hình còn phụ thuộc hệ UI và phiên bản. Tài liệu UI support cũng chỉ ra việc UI và gameplay cùng nhận một loại input cần được giải quyết có chủ đích, không có một phép suy luận chung rằng UI hiện ra là gameplay tự ngừng nhận nút. [UI support](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/UISupport.html#multiplayer-uis)

Khi dựng prefab cho mỗi người, tránh biến tĩnh lưu một `selectedButton` chung. Mỗi UI owner có vùng chọn và cơ chế hoàn trả focus của nó. Một menu pause toàn phiên lại là ngữ cảnh chung; quyền mở, đóng và thứ tự xác nhận phải được thiết kế riêng, không để bốn event system cùng sửa một cửa sổ mà không có bộ điều phối.

Các lớp engine giúp định tuyến, không chứng minh rằng một người thật chỉ dùng đúng một thiết bị, hoặc thiết bị trở lại sau khi rút vẫn nhận cùng ID. Trong bài này, không có phép thử phần cứng nào được thực hiện.

### 11.3. Dữ liệu ngữ nghĩa trước tài nguyên hiệu ứng

Dữ liệu `status = disconnected` hoặc `objective = water-east` nên được chuyển thành thông điệp bởi một nơi có ngữ cảnh người xem và ngôn ngữ. Đừng gắn ý nghĩa duy nhất trong tên texture “yellow_warning_2”.

Có thể dùng một bảng trình bày:

| Ý nghĩa | Văn bản mẫu | Dấu hình hoặc cách trình bày | Kênh tùy chọn |
|---|---|---|---|
| P1 | P1 · Mầm | Hình tròn, viền rõ | Đọc danh tính có chủ thể |
| P2 | P2 · Nắng | Hình vuông, viền khác hình | Đọc danh tính có chủ thể |
| Mất điều khiển | P2 mất điều khiển | Biểu tượng đứt liên kết kèm chữ | Âm có chủ thể nếu được bật |
| Hết năng lượng | P1 cần nạp năng lượng | Biểu tượng bình rỗng kèm chữ | Thông điệp đọc lại |
| Hoàn tất đội | Cả đội: 5/5 lượt tưới | Dấu hoàn tất có nhãn | Một lần phát ở kênh chung |

Bảng này không phải kết quả đánh giá tiếp cận. Nó chỉ làm rõ thông tin nào không được mất khi một texture, màu hoặc âm thanh không sử dụng được.

## 12. Kiểm tra theo ba tầng bằng chứng

### 12.1. Tầng mô hình và dữ liệu

Chạy chương trình, rồi thêm các biến thể:

- Đổi thứ tự bản ghi P1/P2 trong snapshot: nội dung chuẩn hóa phải không đổi.
- Gửi hai đời actor dùng cùng ID: chỉ đời hiện tại có quyền nhận toast cá nhân.
- Gửi snapshot đầy đủ cách nhau nhiều revision: số đếm tuyệt đối vẫn đúng.
- Gửi sai tổng đội: từ chối, không sửa bằng phép cộng “chữa cháy” trong widget.
- Đổi tên P2 khi một tác vụ portrait cũ đang chờ: token cũ không được ghi.
- Thay nhiệm vụ giữ cùng nhân vật: thông báo của task ID trước không trở thành xác nhận task mới.
- Giữ thời gian ở 2.999 rồi 3.000 ms: kiểm tra đúng biên hết hạn.
- Đẩy 500 thông báo: bộ nhớ hàng đợi không tăng theo số phút chơi.

Đây là bằng chứng về hợp đồng mô hình trong miền đầu vào đã khai báo. Các phép thử không chứng minh mọi dữ liệu có thể có đều đã được xét.

### 12.2. Tầng engine, thiết bị và dựng hình

Tạo một build nhỏ đúng nền tảng dự kiến, không chỉ xem trong editor:

1. Hai vùng nhìn có nhãn P1/P2 hiện rõ trước khi cho điều khiển.
2. Hai người di chuyển đổi chỗ trong thế giới; thẻ HUD không đổi owner.
3. Mở/đóng bảng chi tiết P2 bằng thiết bị P2; P1 không bị chuyển focus.
4. Dùng bố cục chia ngang và chia dọc ở tỷ lệ lẻ, cỡ chữ lớn và vùng an toàn thực tế.
5. Bỏ màu để kiểm tra nhãn/dấu hình, tắt âm để kiểm tra thông tin cần thiết còn đọc được.
6. Nếu có narration, kiểm tra tuyến đầy đủ khi không nhìn màn hình, không chỉ thêm một tiếng báo.
7. Nếu có haptic, rút/đổi thiết bị trong lúc hiệu ứng còn chờ; không gửi sang thiết bị vừa được người khác nhận.
8. Đổi scene và mở lại HUD nhiều lần: không nhân subscription hoặc phát lại thông báo đội.
9. Dùng tên tiếng Việt như “Nắng”, “Mầm”, “Mai” và chuỗi mục tiêu dài, kiểm tra dấu không bị cắt.
10. Lưu log có phiên, revision và token nhưng không thu tên thật hoặc thông tin thiết bị không cần thiết.

Trong lần soạn bài này, các bước dựng hình và thiết bị trên **chưa được chạy**. Chúng là kế hoạch kiểm thử cho người tích hợp. Một con số “tests=2656” không thay cho các bước đó.

### 12.3. Tầng quan sát người chơi

Dùng tác vụ cụ thể thay cho câu hỏi chung “UI có rõ không?”:

- Sau khi vào phiên, chỉ đúng robot đang thuộc vị trí của mình.
- Nói bằng lời việc tiếp theo cần làm và khu phải đến.
- Khi đồng đội mất điều khiển, phân biệt phần việc đã xong với trạng thái điều khiển hiện tại.
- Sau khi bỏ lỡ toast, tìm lại tiến độ đội và phần việc riêng.
- Sau khi đổi từ shared sang split, tìm lại đúng mục tiêu mà không được người thử chỉ hộ.
- Khi có tùy chọn hỗ trợ, đổi cách nhận thông tin mà không mất tiến độ.

Xin đồng ý trước, cho dừng hoặc bỏ tác vụ mà không coi đó là thất bại của người chơi. Ghi quan sát và cách giải thích thành hai cột. “Nhìn sang P1 trước khi đọc P2” là quan sát; “không hiểu hình vuông” là giả thuyết cần kiểm tra tiếp.

Với số người ít, không kết luận tỷ lệ đại diện toàn bộ người chơi. Một lỗi gắn toast sai owner có thể được tái hiện bằng code; một vấn đề nhận diện cần thêm bằng chứng từ build, bối cảnh và người sử dụng. Sửa từng giả thuyết rồi thử lại tình huống liên quan.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa và phép thử |
|---|---|---|
| P2 nhận đúng số nhưng nhìn thẻ P1 | Màu là dấu nhận diện duy nhất hoặc thứ tự thẻ đảo theo vị trí robot | Nhắc P1/P2 và dấu hình ổn định; cho robot đổi chỗ rồi đối chiếu owner |
| Toast “Bạn đã xong” không rõ dành cho ai | Thiếu ngữ cảnh người xem trên loa/lớp chung | Đưa chủ thể vào dữ liệu ngữ nghĩa; kiểm tra cả shared và split |
| Điểm tăng hai lần khi chia màn hình | Mỗi widget tự xử lý sự kiện như một lệnh gameplay | Tính điểm ở nguồn chính, UI chiếu tuyệt đối; tạo hai view và gửi gói trùng |
| Tên Mai hiện trong toast vốn của Nắng | Callback tra tên mới từ slot nhưng không kiểm tra đời tham gia | Gắn occupant và actor generation lúc phát hành; nhận P2 mới trước khi callback chạy |
| HUD đã đổi chia ngang, portrait nhảy về góc cũ | Chỉ kiểm tra actor, bỏ đời view và layout | Token gồm binding/layout/revision; hoàn tất tác vụ cũ sau đổi bố cục phải bị bỏ |
| Bỏ lỡ toast là không biết mục tiêu nữa | Dùng transient làm nơi lưu thông tin cần hành động | Thẻ/bảng mục tiêu đọc lại từ snapshot; mở HUD sau toàn bộ sự kiện vẫn hiểu được |
| Nút bấm trên bảng P2 làm robot P1 di chuyển | Tuyến input/focus hoặc biến player toàn cục | Tách owner panel và router; dùng từng thiết bị thao tác bảng riêng |
| Tăng cỡ chữ khiến mục tiêu biến mất | Scale tất cả nhưng không có reflow/chi tiết | Đo build thật, thêm fallback có đường truy cập; `needsDetail` phải được xử lý |
| Hai âm báo hoàn tất chồng lên nhau | Kênh đội được phát trong từng viewport | Một dispatcher/lớp chung chịu trách nhiệm; đếm yêu cầu đầu ra trên build |
| Chỉ thêm hình vào màu rồi nói đã hỗ trợ người không nhìn | Gộp “không dựa vào màu” với “không dựa vào thị giác” | Xác định thông tin đầy đủ theo nhu cầu và đường lấy lại trạng thái; ghi rõ ca chưa hỗ trợ |
| Cùng revision có hai nội dung, UI âm thầm chọn bản sau | Chưa có chính sách xung đột | `CONFLICT`, chờ baseline từ nguồn đúng; không hiển thị số như thông tin mới |
| Màn hình mở lại phát hàng loạt lịch sử | Không phân biệt baseline hiện tại với sự kiện sau baseline | Bind watermark, dựng trạng thái hiện tại; nhật ký lịch sử là giao diện riêng |
| Đổi nhiệm vụ vẫn nghe xác nhận nhiệm vụ trước | Người nhận chỉ có player ID | Thêm task identity và không tái sử dụng task ID trong cùng phiên; thử thay task lúc toast đang chờ |
| Log debug có nhiều chi tiết nhưng người chơi không hiểu | Trộn chẩn đoán nội bộ với câu trả lời cần để chơi | Giữ bảng debug riêng; UI trả lời ai, trạng thái gì, làm gì tiếp |

Việc thêm kiểm tra không có nghĩa là mọi lỗi cần trở thành popup. Lỗi schema có thể báo cho người phát triển và đưa giao diện về trạng thái chờ rõ ràng. Người chơi không cần đọc stack trace; họ cần biết thông tin hiện tại chưa sẵn sàng và có lựa chọn hợp lý.

## Bài thực hành

Mỗi bài độc lập, khởi tạo `new GardenHUD()` và `base()` mới nếu không nêu khác. Dùng các helper trong ví dụ; không dùng kết quả cuối của bộ thử chính làm trạng thái ngầm.

### Bài 1. Xác định chủ thể và ưu tiên

Bind baseline, rồi nhận `advance(base(), {rev:2, seq:0, p1:1, p2:2})`. Trong bản cập nhật, đặt năng lượng P1 bằng 0 và kết nối P2 thành `disconnected`.

Viết ra thông điệp đội, danh tính, trạng thái và mục tiêu của cả hai. Sau đó gọi frame hai lần mà không có snapshot mới. Số đếm có được đổi không? Nêu vì sao trạng thái kết nối và tiến độ cần cùng hiện.

**Sản phẩm:** bảng kết quả và ít nhất bốn assertion trên dữ liệu, không sửa luật gameplay để “tự nạp năng lượng”.

### Bài 2. Chia vùng nhìn có kích thước lẻ

Dùng `split-v`, bề mặt 1.281×721, scale 1. Tính vùng header, hai viewport và hình chữ nhật thẻ mỗi người. Chuyển sang `split-h` với cùng số đo.

Một tác vụ tải portrait đã chụp token trước lần chuyển bố cục. Nó hoàn tất sau lần chuyển. Quyết định có được apply và giải thích cận phải/cận dưới để không hở hoặc tràn do làm tròn.

**Sản phẩm:** bốn hình chữ nhật viewport, hai hình chữ nhật thẻ khi chia dọc và một kiểm tra token.

### Bài 3. Biên hết hạn và snapshot tới sau

Khởi tạo baseline revision 1 và gọi `setLayout("split-v", 1280, 720, 1)`. Nhận revision 2, noticeSeq 2, P1 1/2 và P2 2/3. Đưa thông báo seq 1 cho P2 với `atMs=0` vào thời điểm 0; dùng loại `watered` cho cả ba thông báo trong bài.

- Đọc frame ở 2.999 ms và 3.000 ms.
- Ở 3.000 ms nhận seq 2 cho P1, vẫn có `atMs=0`.
- Ở 3.010 ms nhận seq 3 cho P2 với `atMs=3010` nhưng thông báo dựa trên revision 3, trong khi HUD mới có revision 2.
- Nhận snapshot revision 3, noticeSeq 3, giữ số tiến độ, rồi thử lại thông báo seq 3.

Cho biết mã trả về, `lastSeq` sau mỗi lần nhận và số toast trong view P2 khi chia màn hình. Không cho số tiến độ tăng vì retry thông báo.

**Sản phẩm:** bảng thời gian và giải thích tại sao `WAIT_SNAPSHOT` không retire gói.

### Bài 4. Đổi đời P2 trong khi còn toast

Bind baseline. Nhận revision 2, noticeSeq 1, P1 1/2, P2 2/3, rồi queue toast seq 1 cho P2 ở thời điểm 100 ms.

Tạo snapshot revision 3, noticeSeq 3, giữ tiến độ vai trò nhưng đặt `occupant=2`, `actorGen=2`, tên “Mai” cho P2. Một toast seq 2 có `atMs=100` được tạo từ snapshot revision 2 cho Nắng trước lúc đổi, nhưng tới sau snapshot mới ở 101 ms. Seq 3 được tạo từ P2 mới với `atMs=102` và nhận ở 102 ms. Cả hai dùng loại `watered`; seq 2 giữ tuple cũ dù snapshot mới đã công bố noticeSeq 3.

Dự đoán thẻ và mã nhận hai toast. Nêu ít nhất hai thông tin không được lấy từ “người đang ở slot lúc callback chạy”.

**Sản phẩm:** assertion rằng toast cũ không đổi tên thành Mai và P1 không bị đổi thông tin.

### Bài 5. Xung đột không phải gói trùng

Sau baseline, nhận một snapshot revision 2 hợp lệ. Gửi lại bản sao y hệt. Tiếp đó gửi bản cũng revision 2 nhưng năng lượng P2 khác, vẫn trong miền hợp lệ.

Phân biệt mã trả về và frame ở hai trường hợp. Gửi tiếp snapshot revision 3 bằng `accept` có tự phục hồi không? Chọn baseline xác nhận mới revision 3 và bind lại. Thử bind baseline revision 1 lần nữa.

**Sản phẩm:** một chuỗi kiểm tra `DUPLICATE`, `CONFLICT`, `NEEDS_REBIND` và từ chối baseline lùi. Ghi rõ bên nào chịu trách nhiệm cung cấp baseline đúng.

### Bài 6. Không đủ chỗ không có nghĩa là được cắt mục tiêu

Dùng split dọc 480×270, scale 2. Tính vùng thẻ P1/P2 và giá trị `needsDetail`. Đề xuất một đường mở chi tiết có owner, focus và thao tác quay lại, giữ nội dung cần biết khi tắt âm hoặc bỏ màu.

Hãy liệt kê ba phép thử cần làm trong engine để biến kế hoạch số học thành UI có thể dùng, cùng một nhu cầu mà việc thêm hình và chữ vẫn chưa giải quyết được.

**Sản phẩm:** số đo, hợp đồng adapter và giới hạn bằng chứng; không ghi “đạt tiếp cận” dựa vào cờ hoặc assertion hình học.

<details>
<summary>Đáp án và cách đối chiếu sáu bài</summary>

**Bài 1.** Đội là “Cả đội: 3/5 lượt tưới”. P1 là “P1 · Mầm · Hình tròn”, trạng thái “Cần nạp năng lượng”, mục tiêu “Tưới khu Tây: 1/2”. P2 là “P2 · Nắng · Hình vuông”, trạng thái “Mất điều khiển”, mục tiêu “Tưới khu Đông: 2/3”. Hai lần frame giữ nguyên 3/5 vì không có commit mới. Mất điều khiển không phủ định hai lượt đã làm; ngược lại, 2/3 không giải thích vì sao P2 hiện không phản hồi.

**Bài 2.** Header cao 32. Chia dọc: P1 `(0,32,640,689)`, P2 `(640,32,641,689)`. Thẻ P1 `(8,40,624,673)`, thẻ P2 `(648,40,625,673)`. Chia ngang dùng phần cao 689: view trên `(0,32,1281,344)`, view dưới `(0,376,1281,345)`. Tổng chiều rộng hoặc chiều cao chính xác bằng phần sẵn có; phần lẻ giao cho view sau. Token chụp trước `setLayout` không còn current nên tác vụ không apply. Hình chữ nhật thường hiểu theo miền nửa mở ở cận phải/dưới để tránh cùng một pixel biên thuộc hai vùng hit-test, nhưng adapter phải thống nhất quy ước với engine.

**Bài 3.** Seq 1 được `QUEUED`, lastSeq 1. Tại 2.999 ms nó còn; tại 3.000 ms tuổi đúng cận nên không còn. Seq 2 trả `EXPIRED` và lastSeq thành 2. Seq 3 đầu tiên trả `WAIT_SNAPSHOT`, lastSeq vẫn 2. Sau snapshot revision 3/noticeSeq 3, lần thử lại trả `QUEUED`, lastSeq 3, view P2 có một toast mới. Tiến độ luôn 3/5 trong chuỗi này. Retire ngay ở WAIT sẽ làm lần retry bị coi là cũ dù UI chưa có trạng thái mà thông báo dựa vào.

**Bài 4.** Sau snapshot mới, thẻ P2 là “P2 · Mai · Hình vuông”, tiến độ khu Đông vẫn 2/3 theo chính sách giữ vai trò. Toast seq 1 đang trong hàng bị lọc vì chỉ đích cũ. Seq 2 trả `OLD_AUDIENCE` và được retire. Seq 3 cho tuple mới có thể queue nếu còn hạn và snapshot đã công bố seq 3. Giữ danh tính người nhận lúc phát hành, gồm đời tham gia, actor generation và task ID; không chỉ tra tên hiện tại khi callback chạy. P1 và tiến độ đội không đổi vì xử lý transient.

**Bài 5.** Bản y hệt trả `DUPLICATE`, không tạo hiệu ứng mới và vẫn healthy. Nội dung khác cùng revision trả `CONFLICT`; frame có `valid=false`, banner chờ đồng bộ và không có view dữ liệu mới. `accept` revision 3 khi ấy trả `NEEDS_REBIND`. Bộ điều phối lấy baseline hiện tại từ nguồn chính, rồi `bind` revision 3. Bản revision 1 sau đó bị từ chối. Dùng gói tới sau cùng làm “nguồn thật” mà không có hợp đồng sẽ chỉ giấu lỗi đồng nhất phiên bản.

**Bài 6.** Header 64; phần dưới cao 206. Mỗi view rộng 240. Padding là 16; thẻ P1 `(16,80,208,174)`, thẻ P2 `(256,80,208,174)`. Cả hai `needsDetail=true` vì nhỏ hơn ngân sách 560×360 tại scale 2. Cần giữ nhãn/tiến độ ngắn, cung cấp thao tác mở chi tiết của đúng owner, focus ban đầu rõ và quay lại đúng thẻ, không làm P1 điều khiển panel P2. Thử font tiếng Việt và reflow thật, input/focus thật và thông tin khi tắt âm/bỏ màu. Chữ+hình vẫn không là tuyến không thị giác; nếu đó là yêu cầu, cần có kênh lấy đủ thông tin và kiểm tra riêng. Nếu chưa có màn chi tiết, tính năng fallback còn thiếu chứ không phải đã hoàn thành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “nửa bên phải” không đủ làm định danh P2?
2. Khi cùng một ID actor được tái sử dụng, trường nào trong ví dụ ngăn tác vụ cũ đi vào đời mới?
3. Vì sao giữ tiến độ vai trò P2 không có nghĩa là phải giữ toast cá nhân của người đã rời?
4. Một snapshot đầy đủ có thể bỏ qua revision trung gian; vì sao một thông báo revision tương lai lại cần đợi?
5. Nếu hai người cùng nhìn thấy thông báo đội, vì sao không nên để cả hai viewport tự phát âm?
6. Cờ `needsDetail` chứng minh điều gì và không chứng minh điều gì?
7. Tại sao mã có thể bỏ toast tới muộn mà vẫn phải giữ mục tiêu hiện tại đọc lại được?
8. Kiểm tra bỏ màu và tắt âm đã đủ chứng minh một người không nhìn, không nghe có tuyến thông tin hoàn chỉnh chưa?

<details>
<summary>Gợi ý đối chiếu</summary>

1. Bố cục có thể đổi dọc/ngang hoặc dùng chung; vị trí giao diện là kết quả chiếu, còn P2 là vai trò tham gia ổn định.
2. `actorGen` cùng session/occupant/task xác định đúng đời người nhận; token binding/layout/revision bảo vệ đời công việc dựng UI.
3. Tiến độ có thể thuộc vai trò theo luật, còn toast mô tả một hành động đã xảy ra với một chủ thể xác định. Không đổi tên quá khứ để gắn cho người mới.
4. Snapshot đầy đủ cung cấp đủ số liệu tuyệt đối. Thông báo tương lai chưa có cơ sở trạng thái tại view; nhận ngay có thể tuyên bố một việc trước khi nguồn liên quan sẵn sàng.
5. Loa và narration có thể dùng chung. Một semantic event cần chính sách phát chung, không nhân theo số renderer.
6. Nó phát hiện vùng số học nhỏ hơn ngân sách do ví dụ đặt. Nó không đo glyph, số dòng, focus, khả năng hiểu hoặc khả năng tiếp cận.
7. Transient phục vụ chú ý tức thời và có thể hết hạn. Mục tiêu là trạng thái cần cho hành động, không được mất chỉ vì người chơi nhìn chỗ khác.
8. Chưa. Chữ và biểu tượng đều là thị giác; âm và narration vẫn là thính giác. Phải xét yêu cầu kết hợp và ghi rõ tuyến chưa hỗ trợ, không suy từ số kênh.

</details>

## Checklist nghiệm thu

Các mục về engine, thiết bị và quan sát dưới đây là điều kiện cho bản tích hợp, không phải kết quả đã được bộ thử Node.js xác nhận. Đánh dấu chưa đạt hoặc chưa thử nếu chưa có bằng chứng tương ứng.

- [ ] Đối chiếu nhãn trong thế giới, thẻ HUD và lời nhắc: P1/P2, tên và dấu hình chỉ cùng một chủ thể, kể cả khi bỏ màu hoặc hai robot đổi chỗ.
- [ ] Thử snapshot đảo thứ tự P1/P2, sai tổng đội và bị sửa từ bên ngoài: thứ tự chuẩn ổn định, dữ liệu sai bị từ chối, bản đã nhận không bị đổi.
- [ ] Kiểm tra ưu tiên mất điều khiển → xong phần việc → hết năng lượng; cả trạng thái lẫn tiến độ có chủ thể và không phủ định lẫn nhau.
- [ ] Đối chiếu shared, split dọc và split ngang với kích thước lẻ: thẻ đúng owner, các viewport phủ kín phần sau header và không tràn biên.
- [ ] Cho toast hết hạn rồi mở lại HUD: mục tiêu, đơn vị và tiến độ hiện tại vẫn đọc lại được từ snapshot, không phát lại lịch sử như sự kiện mới.
- [ ] Thử tuổi 2.999/3.000 ms, hàng đợi trên 6 mục và thông báo tương lai: hết hạn đúng cận, hàng có chặn, WAIT_SNAPSHOT không retire trước khi có snapshot phù hợp.
- [ ] Đổi occupant, actor generation hoặc task trong lúc toast đang chờ: thông báo cũ bị bỏ, không đổi tên thành người mới và không làm tăng tiến độ.
- [ ] Hoàn tất tác vụ portrait cũ sau đổi layout, revision hoặc rebind: token cũ không được apply; snapshot xung đột đưa UI về chờ baseline xác nhận.
- [ ] Trên build đích, thử glyph theo mapping từng vị trí và mở/đóng chi tiết bằng input của owner; thao tác P2 không đổi focus hay điều khiển của P1.
- [ ] Thử chữ tiếng Việt, cỡ chữ lớn và vùng an toàn trên build: khi needsDetail bật phải có màn chi tiết thật hoặc phương án đổi bố cục, không chỉ cắt mục tiêu.
- [ ] Đếm yêu cầu phát thông báo đội tại adapter chung và kiểm tra thông tin khi tắt âm/bỏ màu; ghi riêng tuyến không thị giác hoặc kết hợp nhu cầu còn thiếu.
- [ ] Lưu riêng kết quả assertion mô hình, kiểm thử engine/thiết bị và quan sát người chơi có đồng ý; không ghi đạt tiếp cận, đã thử phần cứng hoặc mọi nhu cầu được hỗ trợ khi chưa có bằng chứng.

## Tài liệu tham khảo

Các liên kết dưới được đối chiếu khi biên soạn. Chúng hỗ trợ API hoặc nguyên tắc được dẫn; tuple danh tính, dữ kiện nhà kính, giới hạn 6 toast, tuổi 3.000 ms, kế hoạch hình chữ nhật và bộ assertion là thiết kế giảng dạy độc lập của bài, không phải quy tắc mặc định của các công cụ.

1. [Godot 4.5: Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html): bề mặt dựng hình riêng và đường nhận input khi dùng SubViewport.
2. [Godot 4.5: CanvasLayer](https://docs.godotengine.org/en/4.5/classes/class_canvaslayer.html): CanvasLayer thuộc một viewport, cần instance phù hợp trong bố cục nhiều viewport.
3. [Godot 4.5: Using InputEvent](https://docs.godotengine.org/en/4.5/tutorials/inputs/inputevent.html): luồng nhận, xử lý và tiêu thụ sự kiện; đối chiếu trước khi nối GUI với gameplay.
4. [Unity Input System 1.14: MultiplayerEventSystem](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.UI.MultiplayerEventSystem.html): phạm vi UI của từng người qua playerRoot.
5. [Unity Input System 1.14: UI support, Multiplayer UIs](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/UISupport.html#multiplayer-uis): cách nhiều UI và input được cấu hình theo hệ UI; phải khóa phiên bản dự án.
6. [Xbox XAG 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): phân tích thông tin quan trọng và các cách truyền đạt thay thế, thay vì dựa vào một dấu hiệu duy nhất.
7. [Xbox XAG 101: Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): cơ sở để kiểm tra kích thước, trình bày và tùy chỉnh chữ trên build thật.
8. [Xbox XAG 109: Objective clarity](https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/109): đối chiếu cách giữ mục tiêu dễ hiểu và có thể tìm lại. Các hướng dẫn này không thay cho đánh giá với người chơi và nền tảng đích.
