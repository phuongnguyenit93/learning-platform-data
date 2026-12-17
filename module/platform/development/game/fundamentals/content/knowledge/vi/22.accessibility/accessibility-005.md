# Phụ đề, chú thích âm thanh và hiển thị người nói

> **Trọng tâm bài học:** Thiết kế phụ đề lời thoại, chú thích âm thanh và nhãn người nói công khai như một luồng thông tin có thời gian, ngữ nghĩa và quyền sở hữu rõ ràng, để người chơi không phải đoán sự kiện từ âm thanh.
> **Nguyên tắc cốt lõi:** Lấy mẫu chữ từ cùng đồng hồ nội dung và chỉ nhận snapshot hợp lệ của phiên hiện tại; kiểm thử logic không thay thế việc đo font, thời điểm trình bày và khả năng nhận thông tin trên bản game thật.

## Mục tiêu học tập

- Phân biệt văn bản lời nói, mô tả âm thanh có ý nghĩa, bản chép lời và mô tả hình ảnh; chọn đúng đầu vào thay vì lấy tên file âm thanh làm câu hiển thị.
- Thiết kế dữ liệu cue với thời gian, bản dịch, nhãn người nói công khai, kênh truyền và bối cảnh; không làm lộ danh tính hoặc thông tin chưa được trò chơi cho biết.
- Lấy mẫu phụ đề theo một đồng hồ nội dung có hợp đồng rõ ràng, xử lý pause, seek, tải chậm và chuyển cảnh mà không phát lại câu cũ.
- Kiểm soát số khối chữ đồng thời, phát hiện tranh chấp thông tin thiết yếu và phân biệt cảnh báo nội dung với phép đo khả năng đọc thật.
- Cung cấp tùy chọn độc lập cho lời thoại, âm thanh ngoài lời, người nói và kiểu chữ; giữ thông tin nền tảng không phụ thuộc âm lượng.
- Viết kiểm thử biên thời gian, dữ liệu không hợp lệ, callback cũ, đổi ngôn ngữ, Unicode và đầu ra xác định; mô tả giới hạn của các kiểm thử đó.

Một dòng chữ xuất hiện đúng chính tả vẫn có thể là phụ đề tồi. Người chơi nhìn thấy “Đã xong rồi” nhưng không biết ai nói, việc gì đã xong, âm thanh đó đến từ đâu hoặc câu ấy có còn thuộc cảnh hiện tại không. Ngược lại, chép mọi tiếng lá xào xạc thành một thông báo mới có thể khiến thông tin quan trọng biến mất trong một dòng chữ chạy liên tục.

Bài này xây dựng một hệ thống văn bản có nghĩa tương ứng với lời thoại và âm thanh của trò chơi. Ví dụ xuyên suốt là nhà kính hư cấu: Lan hướng dẫn chăm luống cây, Robot Vườn trả lời, chuông báo bình nước và vòi phun phát tín hiệu. Không có trò chuyện người dùng trực tiếp, thu âm, nhận dạng giọng nói hay dịch vụ bên ngoài trong chương trình mẫu.

Mục đích không phải biến mọi người chơi thành người đọc thật nhanh. Ta cần chuyển được thông tin cần thiết, cho họ kiểm soát cách nhận thông tin, và biết chính xác điều gì đã được kiểm tra bằng mã, điều gì vẫn cần thử trên bản game thật.

## 1. Bối cảnh, phạm vi và kiến thức cần có

Kiến thức cần có: mảng, đối tượng, hàm thuần, số nguyên thời gian, sự kiện và trạng thái. Không cần engine để chạy ví dụ. Node.js 20 trở lên được dùng cho mã JavaScript; môi trường phải có dữ liệu ICU hỗ trợ tiếng Việt và `Intl.Segmenter`. Nếu nền tảng đích khác, kiểm tra lại các API ấy, không âm thầm đổi phép đếm ký tự.

Bài không hướng dẫn làm hệ thống ASR hay tạo lời nói. Với lời thoại đã kịch bản hóa, một luồng nội dung được biên tập và đối chiếu với bản âm thanh cuối thường là điểm xuất phát có thể kiểm soát. Lời thoại trực tiếp của người dùng là bài toán khác: độ trễ, quyền riêng tư, đồng ý thu âm, sai số nhận dạng và hỗ trợ nền tảng đều phải được thiết kế riêng.

## 2. Bốn lớp văn bản dễ bị gọi nhầm

### 2.1. Phụ đề lời thoại không bao trọn thông tin âm thanh

Trong bài này, dùng quy ước làm việc:

| Lớp | Câu hỏi được trả lời | Ví dụ tự tạo trong nhà kính |
| --- | --- | --- |
| Phụ đề lời thoại | Nhân vật nói gì? | Lan: Hạt giống đã được kiểm tra. |
| Chú thích âm thanh | Âm thanh có ý nghĩa gì ngoài lời nói? | [Vòi phun bật — bên trái] |
| Bản chép lời | Có thể đọc lại nội dung theo trình tự ở đâu? | Danh sách câu thoại của đoạn giới thiệu |
| Mô tả hình ảnh bằng âm thanh | Thông tin chỉ có trong hình được truyền qua âm thanh thế nào? | Một kênh thuyết minh riêng mô tả thay đổi hình ảnh |

Tên gọi “captions” và “subtitles” thay đổi theo vùng và sản phẩm. Vì vậy, đừng chỉ ghi “Subtitles: On” rồi để người chơi đoán có cả tiếng chuông hay không. Tài liệu W3C WAI giải thích sự khác biệt về thuật ngữ và vai trò của văn bản đồng bộ với âm thanh. Khi thiết kế menu, nên đặt nhãn theo nội dung thực sự được bật: “Lời thoại”, “Âm thanh quan trọng”, “Âm thanh môi trường”. [W3C WAI: Captions/Subtitles](https://www.w3.org/WAI/media/av/captions/).

Một tiếng chuông có thể cho biết bình nước đã đầy. Nếu chỉ người nghe được chuông mới biết lúc dừng, phần chơi vẫn phụ thuộc âm thanh dù tất cả câu thoại đã có chữ. Ngược lại, một hiệu ứng gió không ảnh hưởng lựa chọn nào có thể chỉ cần một mô tả nền theo đoạn, không phải một dòng mới ở mỗi lần phát sample.

### 2.2. “Có liên quan” là quyết định nội dung, không phải ngưỡng âm lượng

Lập bảng kiểm kê theo thông tin, không theo danh sách clip:

| Tín hiệu | Điều người nghe biết | Tương đương văn bản | Cần giải pháp ngoài phụ đề? |
| --- | --- | --- | --- |
| Lan giải thích luống nào đã tưới | Trạng thái và nhiệm vụ kế tiếp | Giữ đúng nội dung lời thoại | Có: nhật ký mục tiêu nếu cần nhớ lâu |
| Chuông bình nước | Tài nguyên vừa sẵn sàng | [Bình nước đã đầy] | Có: trạng thái bình trên HUD |
| Vòi phun bên trái | Một hệ thống đang hoạt động trong vùng đó | [Vòi phun bật — bên trái] | Có thể có biểu tượng vùng nếu hữu ích |
| Nhạc thay nhịp theo giai đoạn | Giai đoạn mới bắt đầu | [Nhạc chuyển nhịp khi mở khu mới] nếu có giá trị thông tin | Có: tiêu đề giai đoạn, không chỉ nhạc |
| Một lớp lá nền lặp vô hạn | Không có thông tin quyết định mới | Có thể gộp mô tả nền theo bối cảnh | Không cần spam mỗi lần lặp |

Hai âm thanh khác nhau có thể biểu đạt cùng một sự kiện. Không vì vậy mà ghép chúng tùy tiện: “Vòi phun bật” và “Vòi phun tắt” không phải một nhóm “âm thanh nước” vô nghĩa. Tương đương phải giữ phân biệt mà trò chơi mong người chơi dùng.

Âm thanh bị tắt trong bộ trộn không đồng nghĩa thông tin phải mất. Khi người chơi kéo âm lượng xuống không, luồng caption có thể tiếp tục. Nhưng cũng không nên làm lộ một sự kiện vốn không thuộc phạm vi hiểu biết của nhân vật. Quyền biết đến từ luật trải nghiệm, không lấy trực tiếp từ việc mixer có cấp được voice hay không.

### 2.3. Không dùng bản chép lời thay cho tín hiệu đúng lúc

Một bảng đọc lại sau cảnh hữu ích cho câu chuyện, thuật ngữ và người chơi bỏ lỡ câu. Nó không thay được thông tin cần đúng khoảnh khắc, chẳng hạn “Vòi phun vừa bật” khi đang giải câu đố theo trạng thái.

Ngược lại, kéo dài phụ đề một câu cũ trên HUD mãi mãi không tạo ra bản chép lời có thể tra cứu. Cần hai hợp đồng:

1. Cue đúng thời điểm có vòng đời ngắn, đồng bộ nội dung.
2. Bản đọc lại có điều hướng, ngữ cảnh và chính sách lưu giữ riêng.

Trong game không nối mạng, bản đọc lại vẫn có thể chứa thông tin cá nhân nếu bao gồm tên do người chơi nhập. Với chat hoặc giọng nói thật, không coi “tiện cho debug” là lý do ghi lại toàn bộ cuộc trò chuyện. Ví dụ của bài chỉ dùng các câu hư cấu đã biên tập.

## 3. Ai nói, nói qua đâu và người chơi được phép biết gì?

### 3.1. Danh tính kỹ thuật khác nhãn công khai

Trong dữ liệu gameplay, một đối tượng có thể mang ID nội bộ `bot_garden_742`. Nhãn giao diện nên là “Robot Vườn”, không phải ID ấy. Một nhân vật chưa được giới thiệu có thể cần nhãn “Giọng nói chưa rõ”, dù engine đã biết tên thật.

Tách ít nhất ba khái niệm:

- **Nguồn nội bộ:** dùng nối sự kiện, vòng đời và tham chiếu đối tượng.
- **Nhãn công khai:** chuỗi đã được biên tập, bản địa hóa, được phép xuất hiện tại cue này.
- **Cách trình bày:** vị trí, màu phụ, biểu tượng hoặc kiểu khung; không tự thay đổi sự thật của nhãn.

Không tra tên thật ngay trong renderer rồi hy vọng người viết nội dung nhớ tắt một cờ. Tốt hơn là cue đã chọn đúng `speakerKey` công khai. Khi một danh tính được tiết lộ, cue sau có thể dùng key mới. Dữ liệu cũ vẫn phản ánh điều đã được biết ở thời điểm đó.

### 3.2. Có tên nhưng vẫn chưa rõ nguồn

“Lan: Vòi phun đang bật” có thể xuất phát từ người đứng cạnh, từ bộ đàm hoặc từ thông báo được phát lại. Những khác biệt ấy đôi khi mang nghĩa. Dùng mô tả ngắn có thật trong nội dung, chẳng hạn “Lan (qua bộ đàm)”.

Hướng trái/phải cũng cần hệ quy chiếu:

- “Bên trái” trên màn hình hiện tại khác phía tây của bản đồ.
- Cảnh nhìn từ góc khác có thể đảo vị trí trên màn hình.
- Nguồn không rõ hướng thì không nên dựng một mũi tên giả.
- Cue từ một bản ghi không nên nhận vị trí thời gian thực của nhân vật hiện đang ở nơi khác.

Chương trình mẫu dùng các nhãn hướng đã được xác định cho cảnh thử, không tính không gian 3D. Khi nối engine, lớp chuyển đổi có trách nhiệm cung cấp nhãn hợp lệ theo góc nhìn thực tế. Không suy tọa độ thật từ câu chữ.

### 3.3. Không gắn nghĩa duy nhất vào màu

Hai người nói khác nhau có thể được tô hai màu, nhưng khi ảnh bị giảm màu, độ tương phản thấp hoặc người chơi không phân biệt hai màu ấy, ai đang nói vẫn phải rõ. Một nhãn tên bằng chữ là một kênh phân biệt trực tiếp.

Bài chọn lặp nhãn trên **mỗi thẻ thoại**, thay vì nhớ ai vừa nói để bỏ nhãn. Cách này hơi tốn chỗ nhưng bền với seek, mở lại giao diện và hai người nói chồng nhau. Đây là lựa chọn của ví dụ, không phải quy tắc bắt mọi game phải lặp tên từng câu. Hướng dẫn Xbox hiện hành nói về xác định người nói, tín hiệu bổ sung, truy cập tùy chọn trước nội dung đầu tiên và khả năng cấu hình caption. [Xbox XAG 104: Subtitles & captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions).

Cho phép người chơi ẩn nhãn người nói là một lựa chọn giao diện; hãy giải thích tác động và giữ khả năng bật lại. Đừng biến tùy chọn đó thành việc xóa danh tính khỏi dữ liệu gốc, khiến nhật ký hoặc phương án khác không còn có thể dùng thông tin ấy.

## 4. Thời gian, chia câu và ngân sách đọc

### 4.1. Dùng một miền thời gian có tên

Một cue là một khoảng thời gian, không phải “hiện 180 frame”:

- `startMs`: mốc bắt đầu theo mili giây của **đồng hồ nội dung**.
- `endMs`: mốc kết thúc theo cùng đồng hồ.
- Cue hoạt động khi `startMs <= timeMs && timeMs < endMs`.

Khoảng nửa mở `[start, end)` giúp hai câu nối nhau không cùng xuất hiện chỉ vì cùng chạm một mốc. Nếu A kết thúc ở 2.600 ms và B bắt đầu ở 2.600 ms thì mẫu tại 2.600 chỉ có B.

Không trộn mili giây `Date.now()`, giây của audio context và tick mô phỏng. Cần ánh xạ có nguồn gốc nếu hệ thống có nhiều đồng hồ. Cutscene tạm dừng và audio vẫn chạy là một lỗi quyền sở hữu trước khi là lỗi phụ đề.

Một mô hình lấy mẫu thuần từ thời gian nội dung có ưu điểm:

- Pause: lấy lại cùng mốc, cue không trôi.
- Seek: tính tập cue ở mốc mới, không phát lần lượt các câu đã bỏ qua.
- Đổi tốc độ: bộ phát cập nhật thời gian nội dung; hệ caption không tự cộng lần nữa.
- Frame bị hụt: không lệch tích lũy do cộng `delta` tại hai nơi.

Nó không tự bảo đảm thời điểm hiển thị vật lý. Lệnh đã lấy mẫu ở đúng 500 ms có thể lên màn hình muộn do render, bộ đệm hoặc thread. Kiểm tra tích hợp cần đối chiếu đồng hồ và hình/âm thanh thực tế, không chỉ log.

### 4.2. Khoảng hoạt động không bằng thời gian thật đã đọc

Nếu cue có khoảng 3 giây nhưng game chỉ vẽ được nó trong 0,8 giây vì overlay che, ta không có bằng chứng người chơi được nhìn 3 giây. Nên phân biệt:

- Thời lượng tác giả định.
- Thời gian hệ điều khiển chọn cue.
- Thời gian renderer báo đã trình bày.
- Khả năng nhận ra và hiểu của người tham gia thử.

Các tầng không tự chứng minh cho nhau. Một giá trị `rendered=true` cũng chưa phải bằng chứng đã đọc hiểu. Thử nghiệm với người chơi cần cho phép dừng, ghi rõ nhiệm vụ và cách thu dữ liệu tối thiểu; không ép họ tiếp tục khi mệt.

### 4.3. Đếm gì khi xem một câu có quá dài?

Một phép rà sơ bộ có thể lấy:

`mật độ = số cụm tự vị hiển thị / (thời lượng cue theo giây)`

Cụm tự vị, gần với một đơn vị người đọc thấy là một ký tự, không đồng nghĩa byte, UTF-16 code unit hoặc bề rộng pixel. Dấu tiếng Việt ở dạng ghép có thể gồm nhiều code point. Ví dụ dùng `Intl.Segmenter` để đếm cụm tự vị. Renderer vẫn phải đo font, wrap và vùng chữ thật.

Ngưỡng 24 cụm/giây và cue ngắn hơn 1.000 ms trong bộ kiểm tra dưới đây là **ngưỡng cảnh báo do bài tự chọn**, không phải tiêu chuẩn phổ quát hay tốc độ đọc bảo đảm. Nhãn người nói và mô tả nguồn cũng chiếm ngân sách đọc, nên phép rà tính cả chúng. Bản dịch dài hơn phải được biên tập lại ở cấp câu và thời gian, không chỉ thu nhỏ font.

Các chỉ dẫn số dòng hoặc độ dài của một bộ hướng dẫn cụ thể cần được kiểm tra theo đúng nền tảng, phiên bản và phạm vi. Không lấy “mỗi dòng dưới N ký tự” làm chứng nhận chữ chắc chắn vừa một vùng trên mọi màn hình.

### 4.4. Chia theo nghĩa trước, wrap theo số đo sau

Một câu biên tập tốt:

- Không tách tên và phần câu mà tên đó chỉ rõ.
- Không để một từ phủ định xuất hiện quá muộn làm đảo nghĩa.
- Không đổi tên người nói giữa một thẻ đang chạy.
- Không cắt ngang một cụm quan trọng chỉ để đạt số ký tự.
- Không hiện trước lời kết luận mà âm thanh hoặc câu chuyện chưa nói tới.

Có thể lưu xuống dòng có chủ ý trong bản dịch, nhưng đó là gợi ý tác giả, không giấy phép cắt chữ khi vùng hẹp. Khi font lớn khiến không vừa, giải pháp có thể là tách lại cue, dời vùng, cho ngắt dòng khác hoặc cung cấp chế độ hội thoại chờ người chơi. Không tự kéo dài cue vào một lượt nói khác rồi gọi đó là “hỗ trợ đọc”.

Hướng dẫn biên tập W3C bàn về nội dung âm thanh có liên quan, nhãn người nói và chia tại cụm có nghĩa. Những quyết định câu, thời gian và ngân sách trong nhà kính dưới đây là thiết kế tự tạo của bài. [W3C WAI: Transcribing Audio to Text](https://www.w3.org/WAI/media/av/transcribing/).

## 5. Từ sự kiện có nghĩa đến khối chữ ổn định

### 5.1. Không đoán từ tên clip

Tên tài nguyên `water_short_03_final2` chỉ có ích cho người làm nội dung. Nó không cho biết vòi nào, sự kiện đang bắt đầu hay kết thúc, hoặc người chơi có cần biết hay không.

Một cue nên tham chiếu văn bản được biên tập:

| Trường | Vai trò | Điều không được suy diễn |
| --- | --- | --- |
| `id` | Định danh duy nhất của cue trong track | Không phải số lượt renderer gọi hàm |
| `kind` | `dialogue`, `effect` hoặc `music` | Không phải channel vật lý của audio |
| `textKey` | Khóa bản dịch nội dung | Không dùng ID làm bản dịch hiển thị |
| `speakerKey` | Nhãn người nói công khai tại cue này | Không tự tra tên bí mật của entity |
| `transport` | Nói trực tiếp hay qua bộ đàm | Không suy từ hiệu ứng âm thanh bị lọc |
| `direction` | Nhãn nguồn được lớp cảnh cung cấp | Không tự xem “trái” là tọa độ thế giới |
| `startMs/endMs` | Khoảng theo đồng hồ nội dung | Không cộng thời gian UI riêng lần nữa |
| `priority` | Ưu tiên tương đối trong mô hình | Không bảo đảm ai cũng đọc được |
| `essential` | Thông tin không được lặng lẽ mất | Không được đổi thành false để làm audit xanh |

Trong hệ thống dữ liệu thật, còn có version của nội dung, locale, bối cảnh cutscene hoặc lời thoại động. Bài dùng một catalog hữu hạn và một track đã biên tập, không tải remote và không nhập markup từ người dùng.

### 5.2. Hai loại thời điểm cần hai cơ chế

**Track có sẵn:** cutscene hoặc hội thoại kịch bản có thể tìm cue theo vị trí phát. Việc tua ngược không phải sự kiện mới cần chống trùng mãi mãi; đó là xem lại cùng nội dung.

**Cue động:** tiếng chuông bình nước xuất hiện khi simulation xác nhận bình đầy. Cần ID sự kiện, phiên cảnh, thời điểm nguồn và đường ánh xạ sang đồng hồ trình bày. Nếu chỉ gắn “hiện bây giờ 3 giây” khi một gói tin cũ đến, tín hiệu có thể nói sai trạng thái hiện tại.

Đừng nhập cả hai thành một hàng đợi FIFO duy nhất. Một câu thoại đáng lẽ xuất hiện cách đây 30 giây không nên đợi xong tiếng lá rồi mới hiện cạnh một nhân vật khác. Tùy loại, hoặc tái tạo từ track tại mốc hiện tại, hoặc loại dữ liệu quá hạn có ghi nhận, hoặc giữ một trạng thái bền và cung cấp thông tin mới nhất.

### 5.3. Quy trình đề nghị

```mermaid
flowchart TD
    A["Nội dung được biên tập và gắn nhãn công khai"] --> B["Kiểm tra schema và catalog của locale"]
    B --> C{"Cue và khoảng thoại hợp lệ?"}
    C -- "Không" --> D["Từ chối bản thay thế, giữ track đã nhận"]
    C -- "Có" --> E["Biên dịch snapshot bất biến"]
    E --> F{"Ticket còn thuộc cảnh hiện tại?"}
    F -- "Không" --> G["Bỏ kết quả tải cũ"]
    F -- "Có" --> H["Lấy mẫu theo đồng hồ nội dung"]
    H --> I["Lọc theo tùy chọn từng nhóm"]
    I --> J["Ưu tiên có thứ tự và giới hạn thẻ"]
    J --> K{"Mất cue thiết yếu?"}
    K -- "Có" --> L["Báo lỗi nội dung, cần sửa hoặc phương án bền"]
    K -- "Không" --> M["Tạo mô hình chữ thuần và nhãn nguồn"]
    L --> M
    M --> N["Renderer đo chữ, bố cục, trình bày"]
    N --> O["Kiểm thử bản build và người dùng tự nguyện"]
```

Sơ đồ không có cạnh từ renderer về cộng điểm hoặc mở cửa. Caption mô tả một sự kiện đã được luật game quyết định, không nắm quyền quyết định ấy. Tắt caption không được làm bình nước ngừng đầy.

### 5.4. Ưu tiên không thay thế việc cung cấp thông tin

Ví dụ cho tối đa ba thẻ đồng thời và tối đa hai cue thoại chồng nhau. Thẻ là một **đơn vị ngữ nghĩa**, không phải một dòng đã được đo bằng pixel.

- Hai câu thoại ưu tiên trước hiệu ứng.
- Hiệu ứng có ưu tiên lớn hơn được xét trước.
- Cùng mức thì xét mốc bắt đầu rồi ID để có kết quả xác định.
- Cue không được chọn không bị dồn sang tương lai.
- Mọi cue bị bỏ khỏi tập chọn được đưa vào `overflow`; nếu nó thiết yếu thì có `essentialOverflow=true`.

Đây là cơ chế phát hiện và tạo đầu ra hữu hạn, **không phải cách xử lý hoàn chỉnh để bảo đảm tiếp cận**. Nếu bình đầy đúng lúc hai người nói và một tín hiệu quan trọng khác, báo tràn là bằng chứng đội nội dung phải sửa: dời câu thoại không trọng yếu, gộp thông tin thật sự tương đương, tăng vùng theo layout đã thử, hoặc giữ trạng thái bình đầy ở HUD. Không coi “chương trình không crash” là đủ.

Không nên ưu tiên theo âm lượng tuyệt đối. Tiếng hướng dẫn nhỏ vẫn có thể quan trọng hơn bản nhạc lớn. Cũng không tự cắt một câu thoại đang đọc giữa chừng để nhường chỗ cho một tiếng nền mới nếu trải nghiệm không được thiết kế cho việc đó.

## 6. Tùy chọn hữu ích phải thay đổi được và dự đoán được

Một menu có thể gồm:

| Tùy chọn | Ý nghĩa nên mô tả rõ | Cần kiểm tra |
| --- | --- | --- |
| Lời thoại | Hiện lời nói đã biên tập | Bao gồm câu đầu tiên trước lúc người chơi vào menu |
| Âm thanh ngoài lời | Hiện chuông, vòi phun và các âm có nghĩa | Vẫn hoạt động khi âm lượng bằng 0 |
| Nhạc có ý nghĩa | Hiện thay đổi âm nhạc mang thông tin | Không spam mỗi nhịp |
| Tên người nói | Hiện nhãn công khai và giữ được nhận diện bằng chữ | Không chỉ dựa màu |
| Cỡ chữ | Thay đổi bề ngoài, không xóa nội dung | Vùng an toàn, dấu tiếng Việt, wrap thật |
| Nền chữ | Điều chỉnh độ đục nền | Cảnh sáng/tối, UI sau chữ, tương phản thật |
| Vị trí/vùng | Nếu có, cho chọn nơi phù hợp | Không che nút xác nhận, mục tiêu hoặc vùng tương tác |
| Xem trước | Dùng chính nội dung và cấu hình hiện tại | Không dùng một renderer khác “đẹp hơn bản thật” |

Không gọi toàn bộ menu là “Chế độ dành cho người khiếm thính” rồi khóa các giá trị còn lại. Một người có thể cần chữ lớn nhưng không cần nhạc nền, người khác cần mọi âm quan trọng nhưng muốn bỏ nhãn tên. Không suy khả năng hay chẩn đoán của họ từ cấu hình.

Các giá trị mặc định và tùy chọn nền tảng cần được giải quyết có thứ tự. Một chính sách khả dĩ:

1. Cấu hình đã lưu rõ ràng trong game được ưu tiên.
2. Nếu chưa có, nhập các thuộc tính nền tảng mà SDK công khai hỗ trợ và tương thích.
3. Chỗ không có dữ liệu dùng mặc định có giải thích; cho bật trước đoạn mở đầu.
4. Cho phép thay đổi trong lúc chơi và xem trước.
5. Nếu lưu thất bại, phân biệt “đang áp dụng trong phiên” với “đã lưu cho lần sau”.

Mẫu chỉ kiểm tra và truyền hai thuộc tính phong cách: `sizePercent` và `backgroundOpacity`. Nó không vẽ hay lưu bền chúng. Tại runtime, bật/tắt một nhóm chỉ lọc lại cue đang hoạt động; không khởi động lại đồng hồ và không phát lại toàn bộ track. Nếu bật lại ở giữa câu, chính sách của mẫu là hiện phần cue hiện tại còn hoạt động. Lựa chọn khác như bắt đầu từ câu kế tiếp phải được mô tả và thử.

Nhãn tùy chọn cần được bản địa hóa riêng. Đừng cho phép người dùng thay đổi ngôn ngữ rồi để preview vẫn dùng tên người nói cũ vì cache chỉ keyed theo cue ID. Hệ thống cache thật cần bao gồm locale, version nội dung và phiên trình bày; chương trình dưới đây biên dịch lại toàn bộ snapshot khi thay locale.

## 7. Ví dụ hoàn chỉnh: hai lời thoại và một tiếng chuông

### 7.1. Bối cảnh và đầu vào đầy đủ

Một đoạn nhà kính dài 6.000 ms có các cue tự tạo sau. Tất cả mốc thuộc một đồng hồ `greenhouse-scene`. Chuỗi được chọn từ catalog tiếng Việt hoặc tiếng Anh; không có dịch tự động.

| ID | Nhóm | Khoảng ms | Người/nguồn | Nội dung tiếng Việt rút gọn | Ưu tiên | Thiết yếu |
| --- | --- | --- | --- | --- | --- | --- |
| `d1` | Lời thoại | [0, 2600) | Lan, qua bộ đàm | Hạt giống đã được kiểm tra. | 2 | Có |
| `s1` | Hiệu ứng | [500, 1700) | Bên trái | [Vòi phun bật] | 2 | Có |
| `d2` | Lời thoại | [2600, 5600) | Robot Vườn | Mình sẽ tưới luống bên phải. | 2 | Có |
| `d3` | Lời thoại | [2800, 5200) | Giọng nói chưa rõ | Bình nước ở cạnh bảng gỗ. | 1 | Có |
| `s2` | Hiệu ứng | [2900, 4100) | Phía sau | [Bình nước đã đầy] | 3 | Có |
| `s3` | Hiệu ứng | [3000, 4200) | Không chỉ hướng | [Máy bơm đang chạy] | 1 | Không |
| `m1` | Nhạc | [0, 6000) | Không chỉ hướng | [Nhạc nền đổi tiết tấu] | 0 | Không |

Thông tin “Giọng nói chưa rõ” là nhãn công khai có chủ ý. Không có trường chứa tên thật của người đó trong đầu ra mẫu.

Đầu ra mong đợi:

- Tại 1.000 ms: `d1, s1, m1` được chọn.
- Tại đúng 2.600 ms: `d1` đã kết thúc, `d2` bắt đầu; nhạc vẫn có.
- Tại 3.000 ms: `d2, d3, s2` được chọn; `s3` và `m1` thuộc tập tràn nhưng đều không thiết yếu.
- Khi tắt thoại tại 3.000 ms: ba thẻ còn lại là `s2, s3, m1`, không còn tên nhân vật thoại.
- Seek về 1.000 ms: trở lại đúng tập tại mốc đó; không hiện mọi cue trong khoảng vừa nhảy.
- Chuyển sang phiên cảnh mới: ticket cũ không thể ghi đè track hoặc lấy mẫu cho cảnh mới.
- Nếu thêm một hiệu ứng thiết yếu khác vào đoạn cao điểm, audit phải báo tràn thông tin thiết yếu, không tự đổi cờ để giấu lỗi.

### 7.2. Vì sao chọn thiết kế này?

**Lấy mẫu thay vì bật/tắt bằng frame.** Cảnh có thể pause hoặc seek. Tập cue theo khoảng giúp việc tua không phụ thuộc lịch sử lời gọi.

**Biên dịch trước và thay snapshot nguyên khối.** Một bản dịch thiếu hoặc một khoảng sai không được để nửa track tiếng Việt, nửa track tiếng Anh xuất hiện. Bản thay thế phải hợp lệ toàn bộ rồi mới nhận.

**Ticket phiên cảnh.** Tải A chậm, chuyển sang B, A mới trả về là tình huống bình thường của tác vụ bất đồng bộ. So sánh ticket trước khi dùng dữ liệu, không đoán bằng tên file giống nhau.

**Giữ nhãn công khai trong cue.** Danh tính có thể thay đổi theo diễn tiến câu chuyện. Không để renderer tự chọn tên thật từ entity nội bộ.

**Ưu tiên có thứ tự nhưng không che mất thất bại.** Bộ chọn có giới hạn nên đầu ra hữu hạn; audit giữ lại danh sách bị loại và trạng thái thiết yếu để sửa nội dung.

**Kiểu chữ chỉ là thông số đầu ra.** Mô hình có thể chứng minh giá trị 150% được truyền đi, không thể chứng minh font thực sự lớn hơn 1,5 lần hoặc rằng người đọc nhìn rõ. Phần renderer phải xác nhận riêng.

### 7.3. Các nhánh ngoại lệ

- Ba cue thoại chồng nhau: từ chối track. Lựa chọn này thuộc miền hỗ trợ của ví dụ; dự án cần hội thoại đông người phải thiết kế layout và chính sách khác.
- Chuỗi locale thiếu: từ chối, không hiện khóa kỹ thuật và không bịa lời nói.
- Tham số tùy chọn sai kiểu: từ chối toàn bộ bản cập nhật, giữ cấu hình cũ.
- Kết quả tải cũ: bỏ qua trước khi biên dịch, không để dữ liệu thuộc cảnh cũ làm hỏng cảnh mới.
- Cue hợp lệ nhưng quá dày hoặc quá nhanh: trả chẩn đoán, không tuyên bố nội dung tốt.
- Cue sai sau một cue đúng trong cùng batch: không nhận một phần batch.
- Lỗi font hoặc không vừa trên bản build: đây là lỗi tích hợp cần xử lý ngoài mô hình; không có phép đếm số ký tự nào tự sửa nó.

## 8. Chương trình chạy được: snapshot caption có kiểm thử

Sao chép toàn bộ khối JavaScript sau vào một file tùy chọn trên máy học tập, chẳng hạn `captions.js`, rồi chạy `node captions.js`. Không cần package ngoài. Trong quy trình tự động của bài, mã được chạy trực tiếp từ bộ nhớ và từ Markdown đã lưu, không tạo dự án engine.

Hợp đồng hẹp: tối đa 64 cue, mốc nguyên trong [0, 600.000] ms, không quá hai cue thoại đồng thời. Mỗi chuỗi nội dung có một hoặc hai dòng đã biên tập. Đầu ra là chữ thuần cùng metadata; chương trình không đo pixel, không phát âm thanh, không tạo transcript lưu bền và không bảo đảm bố cục tiếp cận.

```javascript
"use strict";

// Node.js 20+, ICU with vi support; no package, audio or engine required.
const segmenter = new Intl.Segmenter("vi", { granularity: "grapheme" });
const graphemes = text => [...segmenter.segment(text)].length;
const clone = value => JSON.parse(JSON.stringify(value));
const isPlain = value => value !== null &&
  typeof value === "object" && Object.getPrototypeOf(value) === Object.prototype;
function must(condition, message) {
  if (!condition) throw new Error(message);
}
function exact(object, keys, label) {
  must(isPlain(object), label + ": plain object required");
  const actual = Object.keys(object).sort();
  must(JSON.stringify(actual) === JSON.stringify([...keys].sort()),
    label + ": unexpected/missing field");
}
function integer(value, min, max, label) {
  must(Number.isSafeInteger(value) && value >= min && value <= max,
    label + ": integer outside domain");
}
function id(value, label) {
  must(typeof value === "string" && /^[a-z0-9][a-z0-9_.:-]{0,63}$/.test(value),
    label + ": invalid identifier");
}
function plainText(value, label) {
  must(typeof value === "string" && value.trim().length > 0,
    label + ": nonempty text required");
  must(!/[\u0000-\u001f\u007f]/u.test(value),
    label + ": control character");
  must(graphemes(value) <= 200, label + ": text budget");
  return value.normalize("NFC");
}
function freezeDeep(value) {
  if (value !== null && typeof value === "object" && !Object.isFrozen(value)) {
    Object.values(value).forEach(freezeDeep);
    Object.freeze(value);
  }
  return value;
}
const CATALOG = freezeDeep({
  vi: {
    lan: ["Lan"],
    robot: ["Robot Vườn"],
    unidentified: ["Giọng nói chưa rõ"],
    seed: ["Hạt giống đã được kiểm tra."],
    water: ["Mình sẽ tưới luống bên phải."],
    bottle: ["Bình nước ở cạnh bảng gỗ."],
    sprinkler: ["[Vòi phun bật]"],
    bell: ["[Bình nước đã đầy]"],
    pump: ["[Máy bơm đang chạy]"],
    music: ["[Nhạc nền đổi tiết tấu]"],
    long: ["Một câu cố ý rất dài để kiểm tra cảnh báo mật độ chữ."]
  },
  en: {
    lan: ["Lan"],
    robot: ["Garden Robot"],
    unidentified: ["Unidentified voice"],
    seed: ["The seeds have been checked."],
    water: ["I will water the bed on the right."],
    bottle: ["The watering can is beside the wooden sign."],
    sprinkler: ["[Sprinkler starts]"],
    bell: ["[Watering can is full]"],
    pump: ["[Pump running]"],
    music: ["[Background music changes rhythm]"],
    long: ["A deliberately long sentence for the text-density warning."]
  }
});
const SOURCE = freezeDeep({
  vi: { radio: "qua bộ đàm", left: "bên trái", right: "bên phải",
    behind: "phía sau" },
  en: { radio: "over radio", left: "left", right: "right", behind: "behind" }
});
const DEFAULTS = freezeDeep({
  dialogue: true, effects: true, music: true, showSpeaker: true,
  sizePercent: 100, backgroundOpacity: 80
});
function preferences(current, patch) {
  must(isPlain(patch), "preferences: plain patch required");
  must(Object.keys(patch).every(key => Object.hasOwn(DEFAULTS, key)),
    "preferences: unknown key");
  const next = { ...current, ...patch };
  for (const key of ["dialogue", "effects", "music", "showSpeaker"]) {
    must(typeof next[key] === "boolean", "preferences: boolean required");
  }
  integer(next.sizePercent, 100, 200, "sizePercent");
  integer(next.backgroundOpacity, 0, 100, "backgroundOpacity");
  return freezeDeep(next);
}
function lookup(locale, key) {
  id(key, "catalog key");
  must(Object.hasOwn(CATALOG, locale) &&
    Object.hasOwn(CATALOG[locale], key), "missing translation: " + key);
  const lines = CATALOG[locale][key];
  must(Array.isArray(lines) && lines.length >= 1 && lines.length <= 2,
    "catalog: one or two authored lines");
  return lines.map(line => plainText(line, key));
}
const CUE_KEYS = [
  "id", "kind", "textKey", "speakerKey", "transport", "direction",
  "startMs", "endMs", "priority", "essential"
];
function compile(cues, locale) {
  must(typeof locale === "string" && Object.hasOwn(CATALOG, locale),
    "unsupported locale");
  must(Array.isArray(cues) && cues.length <= 64, "track: bounded array required");
  const seen = new Set();
  const result = cues.map(cue => {
    exact(cue, CUE_KEYS, "cue");
    id(cue.id, "cue.id");
    must(!seen.has(cue.id), "duplicate cue");
    seen.add(cue.id);
    must(["dialogue", "effect", "music"].includes(cue.kind), "cue.kind");
    must(["direct", "radio"].includes(cue.transport), "cue.transport");
    must(["none", "left", "right", "behind"].includes(cue.direction),
      "cue.direction");
    integer(cue.startMs, 0, 600000, "startMs");
    integer(cue.endMs, 1, 600000, "endMs");
    must(cue.endMs > cue.startMs, "empty/reversed interval");
    integer(cue.priority, 0, 3, "priority");
    must(typeof cue.essential === "boolean", "cue.essential");
    const lines = lookup(locale, cue.textKey);
    let speaker = "";
    if (cue.kind === "dialogue") {
      must(cue.essential, "dialogue is essential in this model");
      speaker = lookup(locale, cue.speakerKey).join(" ");
    } else {
      must(cue.speakerKey === null && cue.transport === "direct",
        "non-dialogue source contract");
    }
    return freezeDeep({
      id: cue.id, kind: cue.kind, lines: [...lines], speaker,
      transport: cue.transport, direction: cue.direction,
      startMs: cue.startMs, endMs: cue.endMs,
      priority: cue.priority, essential: cue.essential
    });
  }).sort((a, b) => a.startMs - b.startMs || a.id.localeCompare(b.id, "en"));
  // A new overlap can begin only at a cue start. Endpoints are half-open.
  for (const start of new Set(result.map(cue => cue.startMs))) {
    const dialogueCount = result.filter(cue => cue.kind === "dialogue" &&
      cue.startMs <= start && start < cue.endMs).length;
    must(dialogueCount <= 2, "more than two simultaneous dialogue cues");
  }
  return freezeDeep({ locale, cues: result });
}
function enabled(cue, prefs) {
  return cue.kind === "dialogue" ? prefs.dialogue :
    cue.kind === "effect" ? prefs.effects : prefs.music;
}
function compare(a, b) {
  const ranks = { dialogue: 0, effect: 1, music: 2 };
  return ranks[a.kind] - ranks[b.kind] ||
    b.priority - a.priority || a.startMs - b.startMs ||
    a.id.localeCompare(b.id, "en");
}
function card(cue, locale, prefs) {
  const labels = SOURCE[locale];
  const speaker = prefs.showSpeaker ? cue.speaker : "";
  const sourceParts = [];
  if (cue.transport === "radio") sourceParts.push(labels.radio);
  if (cue.direction !== "none") sourceParts.push(labels[cue.direction]);
  const source = sourceParts.join(", ");
  const prefix = [speaker, source ? "(" + source + ")" : ""]
    .filter(Boolean).join(" ");
  return {
    id: cue.id, kind: cue.kind, speaker, source,
    lines: [...cue.lines],
    // Render as plain text, not HTML / BBCode / other rich text.
    plain: (prefix ? prefix + ": " : "") + cue.lines.join("\n"),
    sizePercent: prefs.sizePercent,
    backgroundOpacity: prefs.backgroundOpacity
  };
}
function select(snapshot, timeMs, prefs) {
  const active = snapshot.cues.filter(cue =>
    cue.startMs <= timeMs && timeMs < cue.endMs && enabled(cue, prefs)
  ).sort(compare);
  const chosen = active.slice(0, 3);
  const overflow = active.slice(3).map(cue => ({
    id: cue.id, essential: cue.essential
  }));
  return {
    cards: chosen.map(cue => card(cue, snapshot.locale, prefs)),
    overflow,
    essentialOverflow: overflow.some(item => item.essential)
  };
}
class CaptionSession {
  #token = 0;
  #revision = 0;
  #prefRevision = 0;
  #context = null;
  #snapshot = null;
  #prefs = DEFAULTS;
  begin(context) {
    exact(context, ["scene", "clock"], "context");
    id(context.scene, "scene");
    id(context.clock, "clock");
    must(this.#token < Number.MAX_SAFE_INTEGER, "ticket exhausted");
    this.#token += 1;
    this.#revision = 0;
    this.#context = freezeDeep({ ...context });
    this.#snapshot = null; // No old scene text while the new track loads.
    return this.#token;
  }
  commit(ticket, cues, locale) {
    if (ticket !== this.#token || this.#context === null) return false;
    const next = compile(cues, locale); // Throws before changing live state.
    must(this.#revision < Number.MAX_SAFE_INTEGER, "revision exhausted");
    this.#snapshot = next;
    this.#revision += 1;
    return true;
  }
  setPreferences(patch) {
    const next = preferences(this.#prefs, patch);
    must(this.#prefRevision < Number.MAX_SAFE_INTEGER, "preference revision");
    this.#prefs = next;
    this.#prefRevision += 1;
  }
  frame(ticket, timeMs) {
    if (ticket !== this.#token || this.#context === null) {
      return { status: "stale", cards: [] };
    }
    integer(timeMs, 0, 600000, "timeMs");
    const common = {
      ticket, revision: this.#revision, prefRevision: this.#prefRevision,
      context: { ...this.#context }, timeMs
    };
    if (this.#snapshot === null) {
      return { ...common, status: "loading", cards: [] };
    }
    return {
      ...common, status: "ready", locale: this.#snapshot.locale,
      ...select(this.#snapshot, timeMs, this.#prefs)
    };
  }
  audit(ticket) {
    if (ticket !== this.#token || this.#snapshot === null) return null;
    // Full intended content, independent of the user's current opt-outs.
    const density = this.#snapshot.cues.map(cue => {
      const rendered = card(cue, this.#snapshot.locale, DEFAULTS);
      const ms = cue.endMs - cue.startMs;
      const count = graphemes(rendered.plain.replace(/\n/g, " "));
      const rate = count * 1000 / ms;
      return {
        id: cue.id, authoredMs: ms, graphemes: count,
        graphemesPerSecond: Number(rate.toFixed(2)),
        review: ms < 1000 || rate > 24
      };
    });
    const overflow = [];
    for (const timeMs of [...new Set(this.#snapshot.cues.map(c => c.startMs))]
      .sort((a, b) => a - b)) {
      const view = select(this.#snapshot, timeMs, DEFAULTS);
      if (view.overflow.length > 0) {
        overflow.push({ timeMs, ...view });
      }
    }
    return {
      density, overflow,
      hasEssentialOverflow: overflow.some(view => view.essentialOverflow),
      // These words matter: no pixel or human-reading certification here.
      evidence: "authored-interval-and-model-selection-only"
    };
  }
}
function cue(idValue, kind, textKey, startMs, endMs, options = {}) {
  return {
    id: idValue, kind, textKey, speakerKey: null,
    transport: "direct", direction: "none",
    startMs, endMs, priority: 0, essential: false, ...options
  };
}
const TRACK = [
  cue("d1", "dialogue", "seed", 0, 2600,
    { speakerKey: "lan", transport: "radio", priority: 2, essential: true }),
  cue("s1", "effect", "sprinkler", 500, 1700,
    { direction: "left", priority: 2, essential: true }),
  cue("d2", "dialogue", "water", 2600, 5600,
    { speakerKey: "robot", priority: 2, essential: true }),
  cue("d3", "dialogue", "bottle", 2800, 5200,
    { speakerKey: "unidentified", priority: 1, essential: true }),
  cue("s2", "effect", "bell", 2900, 4100,
    { direction: "behind", priority: 3, essential: true }),
  cue("s3", "effect", "pump", 3000, 4200, { priority: 1 }),
  cue("m1", "music", "music", 0, 6000)
];
let checks = 0;
function check(condition, message) {
  checks += 1;
  if (!condition) throw new Error("TEST " + checks + ": " + message);
}
function equal(actual, expected, message) {
  check(JSON.stringify(actual) === JSON.stringify(expected), message);
}
function rejects(fn, message) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  check(threw, message);
}
const ids = frame => frame.cards.map(item => item.id);
const s = new CaptionSession();
const t = s.begin({ scene: "garden-1", clock: "greenhouse-scene" });
equal(s.frame(t, 0).status, "loading", "no stale text during load");
check(s.commit(t, TRACK, "vi"), "valid track commit");
equal(ids(s.frame(t, 1000)), ["d1", "s1", "m1"], "early scene");
equal(ids(s.frame(t, 2600)), ["d2", "m1"], "half-open boundary");
equal(ids(s.frame(t, 3000)), ["d2", "d3", "s2"], "priority selection");
equal(s.frame(t, 3000).overflow.map(x => x.id), ["s3", "m1"], "overflow");
check(!s.frame(t, 3000).essentialOverflow, "only optional overflow");
check(s.frame(t, 1000).cards[0].plain.startsWith("Lan (qua bộ đàm): "),
  "speaker and transport are plain labels");
check(s.frame(t, 3000).cards[1].speaker === "Giọng nói chưa rõ",
  "public label, not hidden identity");
check(s.frame(t, 1000).cards[1].source === "bên trái", "source label");
equal(s.frame(t, 1000), s.frame(t, 1000), "pause is same content sample");
equal(ids(s.frame(t, 5999)), ["m1"], "last active millisecond");
equal(ids(s.frame(t, 6000)), [], "end is excluded");
equal(ids(s.frame(t, 1000)), ["d1", "s1", "m1"], "seek reconstructs directly");

s.setPreferences({ dialogue: false });
equal(ids(s.frame(t, 3000)), ["s2", "s3", "m1"], "independent categories");
check(s.audit(t).density.some(row => row.id === "d1"), "audit ignores opt-out");
s.setPreferences({ dialogue: true, showSpeaker: false, sizePercent: 175,
  backgroundOpacity: 100 });
check(s.frame(t, 1000).cards[0].speaker === "", "speaker choice");
check(s.frame(t, 1000).cards[0].source === "qua bộ đàm", "source still present");
check(s.frame(t, 1000).cards.every(c => c.sizePercent === 175), "style metadata");
const beforePreferences = s.frame(t, 1000);
rejects(() => s.setPreferences({ music: false, sizePercent: 0 }),
  "invalid preference patch rejected atomically");
equal(s.frame(t, 1000), beforePreferences, "old preferences preserved");
rejects(() => s.setPreferences({ effects: "false" }), "no truthy coercion");
rejects(() => s.setPreferences({ opacity: 0 }), "unknown preference field");
s.setPreferences({ ...DEFAULTS });

const before = s.frame(t, 1000);
const invalid = clone(TRACK);
invalid[invalid.length - 1].endMs = -1;
rejects(() => s.commit(t, invalid, "en"), "late invalid cue rejects whole batch");
equal(s.frame(t, 1000), before, "track remains intact after failed compile");
rejects(() => s.commit(t, [...TRACK, clone(TRACK[0])], "vi"), "duplicate id");
rejects(() => s.commit(t, TRACK, "xx"), "unsupported locale");
const missing = clone(TRACK);
missing[0].textKey = "not-in-catalog";
rejects(() => s.commit(t, missing, "vi"), "missing translation");
const extra = clone(TRACK);
extra[0].debugSecret = "must-not-pass";
rejects(() => s.commit(t, extra, "vi"), "schema rejects unknown fields");
const three = [...clone(TRACK),
  cue("d4", "dialogue", "seed", 3000, 3300,
    { speakerKey: "lan", essential: true })];
rejects(() => s.commit(t, three, "vi"), "unsupported triple dialogue overlap");
const pressure = [...clone(TRACK),
  cue("s4", "effect", "bell", 3000, 4000,
    { priority: 2, essential: true })];
check(s.commit(t, pressure, "vi"), "valid but crowded track");
check(s.frame(t, 3100).essentialOverflow, "essential loss is exposed");
check(s.audit(t).hasEssentialOverflow, "full intended-content audit");
check(s.commit(t, TRACK, "vi"), "restore baseline");
const textOut = s.frame(t, 1000);
textOut.cards[0].lines[0] = "external mutation";
textOut.context.scene = "external";
check(s.frame(t, 1000).cards[0].lines[0] !== "external mutation",
  "outbound array mutation isolated");
check(s.frame(t, 1000).context.scene === "garden-1", "context isolation");
const mutable = clone(TRACK);
s.commit(t, mutable, "vi");
mutable[0].textKey = "long";
check(s.frame(t, 1000).cards[0].lines[0] === CATALOG.vi.seed[0],
  "inbound cue mutation isolated");
equal(graphemes("ắ"), graphemes("a\u0306\u0301"), "Vietnamese grapheme");
equal(graphemes("a\u0306\u0301"), 1, "composed display unit");
const short = [cue("fast", "effect", "long", 0, 500, { essential: true })];
s.commit(t, short, "vi");
check(s.audit(t).density[0].review, "short/dense cue requires review");

// Deterministic sampling and validation across independent orders.
const a = new CaptionSession(), b = new CaptionSession();
const ta = a.begin({ scene: "garden-1", clock: "greenhouse-scene" });
const tb = b.begin({ scene: "garden-1", clock: "greenhouse-scene" });
a.commit(ta, TRACK, "vi");
b.commit(tb, [...TRACK].reverse(), "vi");
for (let ms = 0; ms <= 6000; ms += 10) {
  const left = a.frame(ta, ms), right = b.frame(tb, ms);
  equal(left, right, "track order invariant at " + ms);
  check(left.cards.length <= 3, "bounded cards");
  check(new Set(ids(left)).size === left.cards.length, "unique visible cue");
  const active = TRACK.filter(c => c.startMs <= ms && ms < c.endMs);
  check(left.cards.every(c => active.some(raw => raw.id === c.id)),
    "never show an inactive/future cue");
}
for (const value of [-1, 600001, 0.5, NaN, Infinity, "1000"]) {
  rejects(() => a.frame(ta, value), "clock domain");
}
for (let i = 0; i < 40; i += 1) {
  const bad = clone(TRACK);
  bad[i % bad.length].startMs = -(i + 1);
  const view = a.frame(ta, 1000);
  rejects(() => a.commit(ta, bad, "vi"), "invalid track " + i);
  equal(a.frame(ta, 1000), view, "failed track has no partial effects");
}
const old = s.begin({ scene: "garden-2", clock: "greenhouse-scene" });
const current = s.begin({ scene: "garden-3", clock: "greenhouse-scene" });
check(!s.commit(old, null, "bad"), "stale callback rejected before use");
equal(s.frame(old, 1000), { status: "stale", cards: [] }, "old ticket sample");
equal(s.frame(current, 1000).status, "loading", "new scene clear");
check(s.commit(current, TRACK, "en"), "current locale commit");
check(s.frame(current, 1000).cards[0].plain.startsWith("Lan (over radio): "),
  "locale applied to all source labels");
s.commit(current, TRACK, "vi");
const final = s.frame(current, 3000);
console.log(JSON.stringify({
  checks,
  at1000: ids(s.frame(current, 1000)),
  at2600: ids(s.frame(current, 2600)),
  at3000: ids(final),
  overflow3000: final.overflow,
  firstLine: s.frame(current, 1000).cards[0].plain,
  essentialOverflow: s.audit(current).hasEssentialOverflow,
  evidence: s.audit(current).evidence
}, null, 2));
```


Kết quả quan trọng khi chạy toàn bộ ví dụ:

```json
{
  "checks": 2535,
  "at1000": ["d1", "s1", "m1"],
  "at2600": ["d2", "m1"],
  "at3000": ["d2", "d3", "s2"],
  "overflow3000": [
    { "id": "s3", "essential": false },
    { "id": "m1", "essential": false }
  ],
  "firstLine": "Lan (qua bộ đàm): Hạt giống đã được kiểm tra.",
  "essentialOverflow": false,
  "evidence": "authored-interval-and-model-selection-only"
}
```

### 8.1. Những gì bài kiểm thử thật sự xác nhận

Các khẳng định kiểm tra hợp đồng logic, gồm:

- Khởi tạo cảnh mới không để chữ cảnh cũ còn trong snapshot.
- Cue bắt đầu đúng biên bao gồm, kết thúc đúng biên loại trừ.
- Mẫu lặp tại cùng thời gian có cùng kết quả khi trạng thái cấu hình không đổi.
- Đảo thứ tự nhập cue không đổi kết quả lựa chọn.
- Đầu ra tối đa ba thẻ và không chứa cue tương lai hoặc đã hết hạn.
- Input hoặc output bị caller sửa không làm biến dạng snapshot đã nhận.
- Sai schema, locale thiếu, ID trùng, khoảng đảo hoặc nhiều hơn hai thoại đồng thời không được nhận nửa chừng.
- Tùy chọn sai không cập nhật một phần.
- Ticket cũ không thể nhận kết quả tải vào cảnh mới.
- Nhãn người nói và nguồn cùng đổi theo locale khi nhận snapshot mới.
- Tràn thông tin thiết yếu được đưa ra ngoài thay vì chỉ ghi một dòng console rồi bỏ.
- Hai biểu diễn Unicode của một ký tự tiếng Việt có số cụm tự vị như nhau.

Số 2.535 là số lần assert trong harness này, không phải số người đã đọc hiểu hay số cấu hình thiết bị đã được chứng nhận. Vòng lặp theo thời gian giúp soi biên lựa chọn, không mô phỏng thị giác.

### 8.2. Những giới hạn cố ý

**Tính toán:** với tối đa 64 cue, lọc toàn mảng và quét các mốc bắt đầu đủ đơn giản để kiểm tra. Đây không phải kết luận hiệu năng của một đoạn phim dài hàng giờ. Hệ thống lớn có thể dùng chỉ mục khoảng, nhưng phải giữ nguyên kết quả khi seek và tại các biên.

**Dữ liệu:** schema kiểm tra giá trị của dữ liệu nội bộ đã biên tập, không phải sandbox an toàn để thực thi đối tượng JavaScript không tin cậy. File ngoài cần parser, giới hạn kích thước và quy trình kiểm tra riêng trước khi thành đối tượng. Không đưa code hoặc getter từ nguồn ngoài vào mô hình.

**Chữ:** mọi output là plain text. Nếu engine hiểu BBCode, HTML hay một hệ markup khác, adapter phải tắt hoặc escape đúng hệ ấy. Đừng lấy tên người nói do người dùng nhập rồi gắn thẳng vào cú pháp rich text.

**Tải:** ticket xử lý thứ tự callback ở lớp mô hình. Nó không tự hủy I/O, giải phóng tài nguyên audio, tháo node UI hoặc quản lý thread. Chủ sở hữu cảnh vẫn phải làm các việc đó.

**Đọc:** giới hạn “một hoặc hai dòng tác giả” không dự đoán số dòng cuối sau wrap; ba thẻ không có nghĩa sáu dòng thực tế luôn vừa. Những thứ đó phải đo và thử trên build mục tiêu.

**Thông tin:** audit có thể báo tràn nhưng không tự tạo bản thay thế tương đương. Đội nội dung phải sửa cảnh hoặc thêm phương án bền, rồi kiểm tra lại. Không đổi `essential` chỉ để vượt bài test.

**Ngôn ngữ:** ví dụ từ chối locale/key không có thay vì tự fallback. Một dự án dùng fallback cần chỉ rõ đơn vị thay thế: cả track, từng cue hay nhãn nguồn; tránh ghép nhiều ngôn ngữ trong một câu mà người chơi không biết. Giữ chính sách đó nhất quán giữa preview và runtime.

## 9. Tích hợp vào cutscene, hội thoại động và engine

### 9.1. Chủ sở hữu phải rõ

Một cách phân công:

| Lớp | Chịu trách nhiệm | Không chịu trách nhiệm |
| --- | --- | --- |
| Nội dung | Lời nói đúng bản cuối, cue, nhãn công khai, bản dịch | Không tự sửa simulation |
| Bộ phát cảnh | Đồng hồ, pause, seek, tốc độ và kết thúc | Không đoán ý nghĩa từ chuỗi |
| Bộ điều khiển caption | Snapshot, khoảng, tùy chọn, chọn tập thẻ | Không bảo đảm pixel và hiểu biết người đọc |
| Renderer | Font, shaping, wrap, nền, safe area, đo/vẽ thật | Không đặt lại thời điểm câu nói |
| Lớp kiểm tra trải nghiệm | Xác minh thông tin, thao tác, độ rõ và quyền dừng thử | Không thay thế kiểm tra logic từng biên |
| Lưu cài đặt | Phiên bản dữ liệu, áp dụng/lưu, báo lỗi | Không coi áp dụng trong RAM là lưu bền |

Khi hai lớp đều giữ timer riêng, sau một lần pause rất dễ có thoại đúng nhưng chữ sai. Ưu tiên một nguồn thời gian; mỗi frame renderer nhận mốc từ nguồn đó, ticket và revision của track, cùng revision tùy chọn. Nếu kết quả đo layout bất đồng bộ trả về muộn, chỉ áp dụng khi các revision vẫn khớp.

### 9.2. Chuyển cảnh và tải locale không phải cùng một hành động

Trong mẫu:

- `begin` chuyển phiên cảnh, xóa snapshot để tránh chữ cũ trong lúc tải mới.
- `commit` cho cùng ticket có thể thay toàn bộ locale của cùng track nếu hợp lệ.
- `commit` lỗi giữ track trước đó trong cùng phiên.
- `commit` thành công tăng revision, để kết quả layout/cache cũ được nhận diện là cũ.
- Đổi tùy chọn tăng `prefRevision`; không được tái sử dụng bố cục cũ chỉ vì ID cue không đổi.

Nếu muốn đổi ngôn ngữ mà không làm gián đoạn câu đang đọc, cần một chính sách sản phẩm: áp dụng ở ranh giới cue, áp dụng ngay có giữ thời điểm, hoặc hỏi người chơi. Mẫu áp dụng ngay khi commit thành công; không nói đây là lựa chọn phù hợp cho mọi hội thoại.

Khi chuyển sang cảnh khác rồi quay lại, sử dụng ticket mới dù tên scene giống cũ. Danh tính phiên khác tên tài nguyên. Một callback giữ chuỗi “garden-1” không đủ để phân biệt lần vào nhà kính hôm trước và lần vừa khởi động lại.

### 9.3. WebVTT là định dạng trao đổi, không tự làm toàn bộ game caption

Với đoạn video tuyến tính, có thể xuất cue sang WebVTT. Ví dụ tự tạo sau diễn tả một dòng thoại có chú giải giọng và một cue âm thanh:

```vtt
WEBVTT

intro-1
00:00.000 --> 00:02.600
<v Lan>Hạt giống đã được kiểm tra.</v>

sprinkler-1
00:00.500 --> 00:01.700
[Vòi phun bật — bên trái]
```

Đây là minh họa cấu trúc, không phải parser hoặc exporter đã được kiểm tra của chương trình. Trong WebVTT, voice span là một kiểu annotation của cue. Không được giả định mọi player tự vẽ tên “Lan” thành tiền tố nhìn thấy được chỉ vì có `<v Lan>`; kiểm tra hành vi và quy tắc style của player dùng thật. Nếu tên là thông tin cần truyền, xác nhận nó thật sự hiển thị bằng cách phù hợp với pipeline đó.

Bản WebVTT đang được dẫn là Candidate Recommendation Draft ngày 20-05-2026. Kiểm tra phiên bản và hỗ trợ implementation trước khi dựa vào thuộc tính nâng cao; không gọi một bản nháp là bảo đảm tương thích mọi browser. [W3C: WebVTT](https://www.w3.org/TR/webvtt/).

Không lấy thẳng `plain` của ví dụ rồi nhét vào WebVTT hoặc HTML mà bỏ qua escape. Chữ thuần, markup WebVTT và markup UI có quy tắc khác nhau. Xuất timecode cũng cần quy định làm tròn, thứ tự và giữ đầu-cuối hợp lệ; không dùng dấu phẩy của SRT như thể mọi định dạng giống nhau.

Trong game tự vẽ UI, cue động không nhất thiết cần đi qua file VTT. Vẫn nên duy trì cấu trúc nội dung có thể kiểm tra và chuyển đổi, thay vì nhúng câu chữ rải trong hàm phát sound.

### 9.4. Điểm nối với engine

Với Godot hoặc một engine tương tự:

1. Nối đồng hồ của bộ phát/cutscene vào bộ lấy mẫu.
2. Dùng Control hoặc thành phần chữ phù hợp để dựng các thẻ được chọn.
3. Chọn font có glyph và shaping cần thiết; kiểm tra dấu tiếng Việt và fallback.
4. Cho renderer plain text hoặc escape theo chế độ markup.
5. Đọc số đo vùng chữ sau khi áp dụng theme, scaling và bản dịch.
6. Hòa giải vùng caption với HUD và menu; không để nó che nút thoát.
7. Đổi locale bằng pipeline tài nguyên nhất quán, làm mất hiệu lực cache cũ.
8. Khi scene kết thúc, tháo listener, bỏ ticket cũ và dọn node.

Tài liệu Godot về quốc tế hóa giải thích việc chọn locale, chuyển key thành bản dịch và tài nguyên theo ngôn ngữ. Nó không triển khai lớp cue của bài, và mã JavaScript không phải API Godot. [Godot 4.5: Internationalizing games](https://docs.godotengine.org/en/4.5/tutorials/i18n/internationalizing_games.html).

Không bắt phụ đề phụ thuộc vào việc một voice có thật sự được thiết bị phát ra. Một số sự kiện cần text dù audio bị mute hoặc budget voice hết. Nhưng cũng cần phân biệt “trò chơi đã phát sinh một sự kiện được phép biết” với “renderer đoán một sự kiện âm thanh đã xảy ra”. Nếu backend hủy cả một lời thoại trước khi bắt đầu do cảnh thay đổi, track đi kèm cũng cần hủy theo cùng giao dịch nội dung.

### 9.5. Bản ghi và phát lại

Nếu dự án có ghi hình hoặc replay:

- Xác định caption được nhúng vào ảnh hay được lưu như track có thể bật/tắt.
- Nếu chỉ nhúng chữ, người xem không thay được kiểu chữ hoặc ngôn ngữ đã ghi.
- Nếu giữ track riêng, phải đồng bộ timeline, locale/version và quyền truy cập nội dung.
- Tua replay không nên gửi sự kiện gameplay hoặc phát lại một toast thành tích như sự kiện mới.
- Không tự thêm dữ liệu trò chuyện riêng vào bản ghi công khai.
- Kiểm tra tiêu đề người nói công khai trong replay theo mốc nội dung, không theo trạng thái mới nhất của hồ sơ nhân vật.

Mẫu chưa có cơ chế replay hay persistence; nó chỉ cho thấy lấy mẫu theo thời gian có thể là nền tảng. Giữ được một mảng cue trong RAM không chứng minh dữ liệu đã được lưu hoặc xuất đúng.

## 10. Quy trình biên tập và kiểm tra có thể lặp lại

### 10.1. Gói nội dung nên đi cùng bản âm thanh cuối

Một lỗi thường gặp là phụ đề bám kịch bản trước thu âm, còn diễn viên đã đổi một câu trong bản cuối. Có thể giữ được ý chính nhưng sai phủ định, tên vật hoặc đơn vị. Khi một câu được thay:

- Định danh cue giữ hay đổi phải được quyết định theo lịch sử nội dung, không tự đánh số theo thứ tự file.
- Bản dịch tương ứng được đánh dấu cần xem lại.
- Khoảng cue và điểm ngắt được đối chiếu lại.
- Nhãn người nói, kênh truyền và giới hạn tiết lộ được kiểm tra lại.
- Kiểm thử câu đố hoặc mục tiêu dùng câu ấy được chạy lại.

ASR có thể hỗ trợ bản nháp; không dùng trạng thái “máy đã tạo” thay cho đối chiếu nghĩa và thời điểm. Với lời nói không nghe rõ, không nên bịa một câu chắc chắn chỉ để tránh ô trống. W3C WAI lưu ý văn bản tự động cần được hiệu chỉnh cho chính xác; điều này là nguyên tắc nội dung, không phải chứng nhận cho một dịch vụ ASR cụ thể. [W3C WAI: Captions/Subtitles](https://www.w3.org/WAI/media/av/captions/).

### 10.2. Ma trận thử tối thiểu cho ca nhà kính

| Ca thử | Thao tác/dữ kiện | Kết quả cần quan sát | Bằng chứng nào còn thiếu nếu chỉ chạy Node? |
| --- | --- | --- | --- |
| Bắt đầu lần đầu | Khởi chạy không đi qua menu trước | Có cách nhận chữ của câu đầu | Bản build thật và luồng truy cập menu |
| Mute | Audio bus bằng 0 | Cue có nghĩa vẫn theo chính sách | Âm lượng và audio backend thật |
| Pause | Giữ vị trí phát ở 1.000 ms | Cùng các cue, không tự hết hạn | Pause đồng thời của hình/âm thanh |
| Seek | Nhảy 3.500 về 1.000 ms | Đúng cue ở mốc mới, không chạy bù | Video/audio seek và render latency |
| Đổi locale | Nhận snapshot en rồi vi | Nội dung, tên, nguồn cùng đổi | Font, shaping và asset tải thật |
| Cảnh mới | Callback cũ trả về sau `begin` mới | Không chữ cảnh cũ | Cleanup thread/listener ở engine |
| Chữ lớn | Tăng 100 lên 200% | Đủ chữ, không che điều khiển | Số đo font và layout thực |
| Cảnh bận | Hai thoại, hai âm thiết yếu | Audit phát hiện tràn; nội dung được sửa | Người chơi có nhận đủ thông tin không |
| Nguồn chưa rõ | Cue chưa tiết lộ nhân vật | Nhãn công khai giữ bí mật | Toàn bộ nhánh câu chuyện |
| Hướng đổi | Camera xoay hoặc layout đổi | Nguồn không chỉ sai hướng | Geometry/camera adapter |
| Tín hiệu thay thế | Tắt âm, thử một nhiệm vụ cụ thể | Người chơi vẫn biết điều cần biết | Thử nghiệm tự nguyện với người dùng |
| Mở lại menu | Trở về giữa một cue | Không reset thời gian hoặc lặp câu theo hàng đợi | Focus và input thật |
| Mất asset/bản dịch | Track thay thế lỗi | Không nhận một phần, có đường phục hồi | Giao diện báo lỗi nội dung trên build |
| Đọc lại | Tìm câu đã nói trước đó | Có ngữ cảnh và thao tác thoát rõ | Transcript và điều hướng chưa có trong mẫu |

Đừng yêu cầu người thử tắt thiết bị hỗ trợ họ cần chỉ để “giống bài test”. Cho họ chọn cấu hình, giải thích mục đích, giữ quyền dừng và không ghi thông tin chẩn đoán không cần thiết. Một người chơi thành công cũng chưa đại diện cho mọi nhu cầu.

### 10.3. Một biên bản kết luận ngắn nhưng trung thực

Một báo cáo đủ tốt có thể ghi:

- **Build và locale:** số build cụ thể, vi-VN, loại font và gói dữ liệu.
- **Tình huống:** nhận biết bình đầy khi audio muted, hai lời thoại cùng hoạt động.
- **Cấu hình:** cỡ chữ, nền, vị trí, viewport, input và các phương án hỗ trợ đã dùng.
- **Thực tế:** thời điểm ready được đo ở renderer; cue nào bị che hoặc thiếu; người thử có hoàn thành nhiệm vụ và có dừng hay không.
- **Kết luận hẹp:** “Trong cấu hình này, nhãn bình đầy bị hai thẻ thoại che; đã tăng vùng HUD trạng thái và cần thử lại”.
- **Không kết luận:** “Game đã tiếp cận cho mọi người”, “đã đạt WCAG” hoặc “tốc độ đọc đủ cho tất cả”.

WCAG 2.2 là tiêu chuẩn cho nội dung web; tiêu chí về caption của media đồng bộ có phạm vi cụ thể. Dùng nó đúng phần áp dụng của một sản phẩm web, không tự mở rộng thành chứng nhận cho toàn bộ game native. Hướng dẫn Understanding là phần giải thích, không thay nguyên văn tiêu chí và yêu cầu conformance. [WCAG 2.2: Captions (Prerecorded)](https://www.w3.org/TR/WCAG22/#captions-prerecorded).

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa cụ thể |
| --- | --- | --- |
| Mọi thoại có chữ nhưng câu đố vẫn cần nghe | Chỉ kiểm kê dialogue, bỏ âm có nghĩa | Liệt kê thông tin cần để quyết định; thêm caption và trạng thái bền cho chuông bình |
| Tên thật xuất hiện trước lúc giới thiệu | Renderer tra entity thay vì nhãn công khai | Dùng cue trước tiết lộ; chỉ truyền key công khai của thời điểm đó |
| Hai người nói cùng màu bị nhầm | Màu là kênh duy nhất | Tắt màu thử; thêm nhãn tên hoặc hình thức chữ có nghĩa |
| Chuyển cảnh rồi câu cũ hiện lại | Callback không kiểm ticket phiên | Tạo A, chuyển B, cho A trả muộn; bỏ kết quả trước commit |
| Đổi ngôn ngữ nhưng tên vẫn cũ | Cache theo cue ID, thiếu locale/revision | Đổi cả nhãn nguồn và speaker; làm mất hiệu lực cache khi commit mới |
| Pause xong chữ đã chạy hết | UI timer dùng thời gian thực còn audio pause | Lấy mẫu từ một đồng hồ nội dung; thử giữ nguyên mốc |
| Tua nhanh làm hiện một loạt câu | Hàng đợi sự kiện cũ bị chạy bù | Tái tạo tập cue hiện hành bằng khoảng; không duyệt phát mọi cue đã vượt |
| Cue cuối frame bị nháy đôi | Điều kiện kết thúc dùng `<=` | Chuyển sang khoảng nửa mở và kiểm đúng mốc chung |
| Chữ nhỏ dần mỗi bản dịch | Dùng thu nhỏ làm chiến lược overflow duy nhất | Chia lại cue/biên tập/wrap; đo lại vùng với cấu hình lớn |
| Đếm “ký tự” đạt nhưng vẫn mất dấu | Đếm byte/code unit hoặc font thiếu glyph | Thử chuỗi tiếng Việt, grapheme và font thật; không coi phép đếm là số đo pixel |
| Tiếng nền đẩy mất bình đầy | Ưu tiên theo clip/âm lượng hoặc bỏ tràn không báo | Ưu tiên ngữ nghĩa; audit essential overflow; giữ trạng thái bình ở HUD |
| Câu hợp lệ đầu batch hiện, câu lỗi phía sau mất | Commit tuần tự thay vì chuẩn bị snapshot | Biên dịch toàn bộ trước rồi thay nguyên khối |
| Caption dừng khi tắt audio | Lấy sự kiện từ callback phát voice | Phát sinh semantic cue từ luật nội dung, độc lập mixer theo chính sách |
| Nhãn “bên trái” sai khi camera đổi | Trộn hướng thế giới và màn hình | Ghi rõ hệ quy chiếu, cập nhật adapter hoặc bỏ chỉ hướng khi không chắc |
| Tùy chọn “đã lưu” mất sau khởi động | Chỉ áp dụng trong bộ nhớ | Tách applied/saved và xử lý lỗi persistence; mẫu chưa có phần này |
| Phụ đề tốt trong preview nhưng lỗi runtime | Hai pipeline font/layout khác nhau | Dùng cùng tài nguyên và renderer; thử đúng scene cuối |
| Số assert cao bị dùng làm chứng nhận | Nhầm kiểm tra model với trải nghiệm | Ghi rõ bằng chứng, loại test và giới hạn; thử build/người dùng riêng |
| Tiền tố tạo markup hoặc chèn tag | Dùng rich text cho chuỗi không escape | Render plain text hoặc escape đúng định dạng; không dùng sanitizer của hệ khác |

## 12. Bài thực hành

Các bài độc lập, không tiếp tục trạng thái từ bài trước. Mỗi bài dùng bản chương trình gốc trừ chỗ đề yêu cầu thay dữ liệu. Đầu ra cần gồm kết quả dự đoán, cách kiểm tra và giới hạn điều có thể kết luận.

### Bài 1 — Hai câu gặp nhau tại một mốc

Tạo một phiên mới, tiếng Việt, tùy chọn mặc định, track chỉ có:

- `a` thoại của Lan, key `seed`, [1.000, 2.000), essential true, priority 0.
- `b` thoại của Robot Vườn, key `water`, [2.000, 4.000), essential true, priority 0.
- `m` nhạc key `music`, [0, 5.000), essential false, priority 0.

Các trường còn lại dùng mặc định của hàm `cue`, trừ speaker của thoại.

Viết mảng ID được chọn tại 999, 1.000, 1.999, 2.000 và 4.000 ms. Sau khi lấy mẫu ở 4.000, tua về 1.000; có phải tăng hoặc xóa bộ đếm “đã hiện cue a” để thấy a không? Viết ít nhất sáu assert cho các kết quả ấy.

### Bài 2 — Đếm đọc không phải đo chữ

Xét cue `d1` nguyên gốc, tiếng Việt, nhãn người nói bật. Dùng chính `card` và `graphemes` của bài, thay xuống dòng bằng dấu cách như `audit`.

1. Tìm số cụm tự vị hiển thị và mật độ trong 2.600 ms.
2. Nếu rút cùng cue xuống 500 ms, mật độ thay đổi thế nào, có cảnh báo không?
3. Giải thích vì sao hai chuỗi `"ắ"` và `"a\u0306\u0301"` không thể được kiểm chiều rộng bằng phép `length`.
4. Nêu hai kiểm tra thật vẫn phải làm với font tiếng Việt ở cỡ lớn.

Không giả định người chơi đọc được một tốc độ nào từ kết quả số học.

### Bài 3 — Tắt nhóm không có nghĩa nội dung không bị mất

Khởi tạo lại TRACK nguyên gốc và thêm:

`s4` effect key `bell`, [3.000, 4.000), direction none, priority 2, essential true, speakerKey null, transport direct.

Tại 3.100 ms, viết tập chọn và tập tràn đúng thứ tự. Sau đó tắt `effects`, không đổi track. So sánh `frame(...).essentialOverflow` với `audit(...).hasEssentialOverflow`. Vì sao hai kết quả khác nhau mà không mâu thuẫn? Đề xuất một cách sửa nội dung không sửa cờ essential thành false.

### Bài 4 — Kết quả tải cũ và một lần đổi locale lỗi

Tạo session mới. Gọi `begin` cho scene-a rồi `begin` cho scene-b, cùng clock `greenhouse-scene`. Giữ hai ticket a và b.

1. `commit(a, TRACK, "vi")` phải trả gì? Scene b đang ở trạng thái nào?
2. `commit(b, TRACK, "en")` thành công. Ghi revision và một dòng đầu tại 1.000 ms.
3. Thử `commit(b, [{...TRACK[0], endMs: 0}], "vi")` và bắt lỗi. Locale/revision đang hoạt động có đổi không?
4. Nhận `commit(b, TRACK, "vi")` hợp lệ. Revision thay thế thế nào?
5. Một kết quả đo layout từ revision trước vừa trả về. Adapter phải so sánh những giá trị nào trước khi áp dụng?

Không cần thật sự chạy mạng để tái hiện thứ tự gọi này; cũng không được kết luận code đã hủy I/O thực.

### Bài 5 — Sửa một cue biên tập sai nghĩa

Trong một đoạn hội thoại tự tạo, âm thanh cuối nói:

“Chưa tưới luống này. Hãy dùng bình ở cạnh bảng gỗ.”

Người nói đang ẩn danh và qua bộ đàm. Bản nháp caption là:

“Lan: Tưới luống này nhé. Bình nước đã đầy!”

Hãy viết lại:

- Nhãn người nói công khai và kênh truyền phù hợp.
- Nội dung chữ đúng thông tin được cung cấp, không bịa sự kiện bình đầy.
- Một phương án chia hai cue theo cụm nghĩa; **chưa có dữ liệu thời gian audio nên không được bịa timecode đạt chuẩn**.
- Cách kiểm thời điểm, phủ định, font và hai câu chồng lên nhau khi có bản thu cuối.
- Một mô tả âm thanh ngoài lời chỉ thêm nếu thật sự có sự kiện ấy trong đoạn được nghe.

Sản phẩm là bảng nội dung chờ căn thời gian và kế hoạch kiểm, không phải file hoàn tất có timecode giả.

### Bài 6 — Giảm tràn bằng cách có thể kiểm

Tạo một phiên mới với tùy chọn DEFAULTS, TRACK nguyên gốc và cue `s4` effect key `bell`, [3.000, 4.000), priority 2, essential true; các trường còn lại dùng mặc định của hàm `cue`. Giả sử đội nội dung được phép dời `s4` sang [4.100, 5.000) mà vẫn đúng sự kiện trong phiên bản cảnh đã chỉnh. Không đổi cue khác hoặc cờ essential.

1. So sánh audit trước/sau; viết tập chọn tại 4.099 và 4.100 ms.
2. Thêm một cue thoại thứ ba `d4` [3.000, 3.300), key seed, speaker lan, essential true. Vì sao bộ biên dịch phải từ chối dù bộ chọn vẫn có thể lấy ba thẻ?
3. Nêu rõ kết luận nào có thể rút từ việc hết essential overflow và kết luận nào chưa được phép.
4. Đề xuất phương án khác nếu không được dời âm thanh thật: trạng thái bình trên HUD, tổ chức lại thoại hoặc khu vực chữ được thử thật. Chỉ ra kiểm thử lại tương ứng.

<details>
<summary>Tự đối chiếu bài tập</summary>

**Bài 1.** Theo thứ tự ưu tiên của mẫu:

| Mốc ms | ID |
| --- | --- |
| 999 | m |
| 1.000 | a, m |
| 1.999 | a, m |
| 2.000 | b, m |
| 4.000 | m |
| Seek về 1.000 | a, m |

Không cần “xóa đã thấy”; cue được lấy mẫu theo khoảng. Một bộ lịch sử cho transcript là thành phần khác, không được làm mất cue khi tua lại.

**Bài 2.** Dòng đầy đủ `Lan (qua bộ đàm): Hạt giống đã được kiểm tra.` có 45 cụm tự vị trong môi trường hỗ trợ của ví dụ. Mật độ là 45 / 2,6 ≈ 17,31 cụm/giây, không bị cờ review của mô hình. Nếu thời lượng là 500 ms: 90 cụm/giây, vừa quá ngưỡng cảnh báo 24, vừa ngắn hơn 1.000 ms. Hai biểu diễn của ắ đều là một cụm tự vị; chuỗi dạng ghép có nhiều code unit hơn. Vẫn phải thử font/shaping có dấu, đo vùng và số dòng sau wrap ở cỡ người chơi chọn. Con số 17,31 không chứng minh người dùng đọc được.

**Bài 3.** Tập chọn tại 3.100 là `d2, d3, s2`. Tràn theo thứ tự: `s4, s3, m1`; trong đó s4 thiết yếu nên cờ là true. Sau tắt effects, frame còn `d2, d3, m1` và không có tràn; cờ frame false. Audit vẫn dùng toàn bộ nội dung dự định với DEFAULTS nên còn true. Một kết quả mô tả lựa chọn của người dùng hiện tại, một kết quả kiểm độ phủ của track. Không được dựa vào việc người dùng tắt cả kênh để kết luận thiết kế đã đủ thông tin.

**Bài 4.** Commit a trả false, b còn loading. Commit b tiếng Anh tạo revision 1; dòng đầu là `Lan (over radio): The seeds have been checked.`. Bản tiếng Việt lỗi ném exception trước khi thay snapshot; locale en và revision 1 giữ nguyên. Bản tiếng Việt hợp lệ tăng thành revision 2. Adapter cần so ticket phiên, revision track và revision tùy chọn; nếu đo bố cục phụ thuộc viewport/font hay một version renderer khác, thêm những identity đó ở lớp tích hợp. Model không tự quản lý phần đo ấy.

**Bài 5.** Nhãn có thể là “Giọng nói chưa rõ (qua bộ đàm)”. Giữ “Chưa tưới luống này.” ở cue thứ nhất và “Hãy dùng bình ở cạnh bảng gỗ.” ở cue thứ hai là một phương án chia theo nghĩa. Chưa có dữ liệu thời gian, không thể khẳng định mỗi câu đúng 2 giây hay tổng 4 giây là đủ. Loại tên Lan chưa được tiết lộ, giữ từ phủ định, bỏ câu bình đầy bị bịa. Với bản thu cuối, đối chiếu nội dung/lúc nói, nghe/nghỉ giữa cụm và thử cỡ chữ thực. Không tự thêm [Chuông bình đầy] chỉ vì trong game tồn tại âm thanh đó ở nơi khác.

**Bài 6.** Audit track cũ true; sau dời s4 false. Tại 4.099 ms chọn `d2, d3, s2`; tại 4.100 chọn `d2, d3, s4`. s2 kết thúc ở 4.100 nên không trùng s4 tại mốc ấy. Thêm d4 gây ba thoại cùng hoạt động nên nằm ngoài hợp đồng của compiler, phải từ chối nguyên track. Hết tràn chỉ chứng minh không bỏ cue thiết yếu bởi bộ chọn ba thẻ ở các mốc được audit. Chưa chứng minh font vừa, chữ xuất hiện vật lý đúng lúc, mật độ hợp lý, người chơi nhận biết hoặc hiểu. Nếu bổ sung HUD bình đầy, phải thử tình huống audio muted, chú ý đúng trạng thái bền và không đếm thao tác chuẩn bị thành bình đã đầy.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một game có phụ đề cho mọi câu thoại vẫn có thể bỏ mất thông tin âm thanh cần để chơi?
2. Nhãn người nói công khai khác ID entity và tên thật trong cốt truyện ở điểm nào?
3. Khoảng nửa mở giúp xử lý hai cue nối nhau như thế nào?
4. Pause và seek khác nhau ở đầu vào nhưng giống nhau ở nguyên tắc lấy mẫu nào?
5. Vì sao đổi cỡ chữ không nên làm reset đồng hồ cue?
6. Audit essential overflow có thể false mà trải nghiệm vẫn không tiếp cận ở những chỗ nào?
7. Ticket, revision track và revision tùy chọn giải quyết ba loại dữ liệu cũ nào?
8. Trước khi tuyên bố một caption có thể đọc được, cần bổ sung loại bằng chứng gì ngoài số assert của Node?

Hãy trả lời bằng một tình huống tái hiện được, không chỉ định nghĩa. Ví dụ cho câu 7 nên nêu rõ một callback cảnh cũ, một kết quả layout locale cũ và một kết quả đo trước khi tăng font. Nếu không tự xây dựng được tình huống, hãy quay lại hợp đồng đầu vào/đầu ra của chương trình.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

**Câu 1.** Phụ đề lời thoại chỉ truyền phần được nói. Nếu chuông báo bình đầy không có lời, người tắt âm vẫn thiếu một dữ kiện để quyết định dừng tưới; cần caption đúng ngữ nghĩa và trạng thái bình trên HUD nếu thông tin phải tồn tại lâu. Thử bằng nhiệm vụ nhận biết bình đầy khi audio muted, không chỉ kiểm số dòng thoại.

**Câu 2.** ID entity là danh tính kỹ thuật, còn nhãn công khai là thông tin câu chuyện cho phép người chơi biết tại cue đó. Một entity đã có tên nội bộ vẫn phải hiện “Giọng nói chưa rõ” trước thời điểm giới thiệu. Dùng cue trước/sau tiết lộ và kiểm cả hai locale; renderer không được tự tra tên thật hiện tại để thay nhãn của câu cũ.

**Câu 3.** Tại mốc A kết thúc cũng là mốc B bắt đầu, điều kiện start ≤ t < end loại A và nhận B. Ví dụ ở 2.600 ms, d1 không còn nhưng d2 đã có, nên không có một lần chồng thẻ giả chỉ do hai đầu mút trùng nhau. Vẫn cho phép chồng thật khi các khoảng nội dung thực sự giao nhau.

**Câu 4.** Pause lấy lại cùng mốc; seek đổi sang mốc khác. Cả hai đều tính tập cue từ thời gian nội dung hiện hành, không từ số lần đã nhận callback hoặc bộ đếm “đã thấy”. Tua 3.500 về 1.000 ms phải cho d1, s1, m1, không chạy bù chuỗi câu đã vượt qua và không cần xóa lịch sử để câu được hiện lại.

**Câu 5.** Cỡ chữ thuộc trình bày, không nắm quyền dịch đồng hồ nội dung. Tăng font giữa d1 cần tạo bố cục mới cho phần cue còn hoạt động, giữ nguyên mốc lấy mẫu và cập nhật revision tùy chọn. Nếu reset đồng hồ, người chơi có thể thấy câu cũ lặp hoặc lệch tiếng; nếu tái dùng phép đo cũ, chữ lớn có thể bị cắt.

**Câu 6.** false chỉ nói bộ chọn không bỏ cue thiết yếu trong tập/mốc mà audit xét với chính sách đã định. Font thiếu dấu, chữ bị overlay che, mật độ đọc quá cao, hướng nguồn sai hoặc người chơi không nhận ra thông tin vẫn có thể tồn tại. Đối chiếu model, renderer và nhiệm vụ thực tế riêng; không biến một cờ xanh thành kết luận tiếp cận toàn sản phẩm.

**Câu 7.** Ticket bỏ callback của lần vào cảnh cũ; revision track bỏ phép đo dựa trên bản dịch/snapshot cũ; revision tùy chọn bỏ phép đo trước khi tăng font hoặc đổi nền. Tái hiện lần lượt A trả muộn sau B, layout en trả sau commit vi, và layout 100% trả sau chọn 200%. Nếu phép đo còn phụ thuộc font, viewport hay renderer version, adapter phải kiểm thêm danh tính đó; ba số của model không tự bao phủ dữ liệu ngoài hợp đồng.

**Câu 8.** Cần thử trên build đích: đúng lời và nhãn công khai, font có dấu/shaping, wrap/vùng an toàn ở cỡ lớn, caption không che thao tác, và thời điểm trình bày đối chiếu với audio/cutscene. Sau đó đánh giá nhiệm vụ với người tham gia tự nguyện, cấu hình phù hợp và quyền dừng, chỉ thu dữ liệu cần thiết. Assert Node xác nhận logic lấy mẫu, không chứng minh mọi người đã thấy, đọc hoặc hiểu chữ.

</details>

## 14. Checklist nghiệm thu

- [ ] Có bảng kiểm kê lời thoại và âm thanh có nghĩa, không chỉ danh sách asset.
- [ ] Có nhãn người nói công khai không tiết lộ sớm và phương án phân biệt không chỉ dựa màu.
- [ ] Mọi khoảng cue dùng cùng miền thời gian và điều kiện nửa mở.
- [ ] Chuyển cảnh, pause, seek, đổi tốc độ và đổi locale có test tách biệt.
- [ ] Snapshot mới chỉ được nhận sau khi toàn bộ dữ liệu hợp lệ; lỗi không tạo trạng thái nửa mới nửa cũ.
- [ ] Tùy chọn lời thoại/âm thanh/nhạc tách biệt và không phụ thuộc mute.
- [ ] Giá trị cỡ chữ/nền truyền tới renderer được xác nhận trên bản build, không chỉ trên mô hình.
- [ ] Có giới hạn và báo tràn thông tin thiết yếu; mọi tràn được xử lý bằng nội dung hoặc phương án tương đương.
- [ ] Có preview thực tế, đường bật trước nội dung đầu và đường phục hồi cấu hình.
- [ ] Các câu tiếng Việt được thử với font thật, dấu, wrap, vùng hẹp và cỡ lớn.
- [ ] Có phân biệt thời lượng tác giả, mô hình chọn, renderer hiển thị và người dùng hiểu.
- [ ] Bản đọc lại, ghi hình và lưu cấu hình có chủ sở hữu cùng chính sách riêng nếu sản phẩm cung cấp.
- [ ] Bằng chứng test ghi rõ môi trường và phạm vi; không gắn nhãn đạt chuẩn chỉ vì script pass.
- [ ] Không ghi âm, transcript trò chuyện hoặc thông tin nhạy cảm ngoài nhu cầu và quyền cho phép.

## 15. Tài liệu tham khảo

Các nguồn dưới đây được mở kiểm tra khi soạn bài ngày 17-12-2026. Chúng hỗ trợ thuật ngữ, API hoặc phạm vi tiêu chuẩn. Dữ kiện nhà kính, schema, ngưỡng rà 24 cụm/giây, giới hạn ba thẻ và toàn bộ chương trình là mô hình tự xây dựng của bài, không phải thuật toán bắt buộc của các nguồn.

1. [Xbox XAG 104 — Subtitles & captions](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-104-subtitles-captions): hướng dẫn trò chơi về lời thoại, âm thanh và nhãn nguồn. Dùng trang hiện hành; bản Microsoft Learn cũ đã ghi là archive.
2. [W3C WAI — Captions/Subtitles](https://www.w3.org/WAI/media/av/captions/): phân biệt thuật ngữ theo vùng và nội dung văn bản đồng bộ.
3. [W3C WAI — Transcribing Audio to Text](https://www.w3.org/WAI/media/av/transcribing/): công việc biên tập, mức thông tin và tính chính xác của bản chữ.
4. [W3C — WCAG 2.2, Captions (Prerecorded)](https://www.w3.org/TR/WCAG22/#captions-prerecorded): tiêu chí và phạm vi media đồng bộ trên web; không phải chứng nhận tự động cho game native.
5. [W3C — WebVTT](https://www.w3.org/TR/webvtt/): cú pháp và mô hình cue cho timed text; phiên bản được mở là Candidate Recommendation Draft ngày 20-05-2026.
6. [Godot 4.5 — Internationalizing games](https://docs.godotengine.org/en/4.5/tutorials/i18n/internationalizing_games.html): locale, tài nguyên ngôn ngữ và khóa bản dịch; kiểm tra theo phiên bản engine dự án.
7. [TC39 — ECMA-402, Intl.Segmenter](https://tc39.es/ecma402/#sec-intl-segmenter-constructor): API phân đoạn văn bản dùng trong phép rà cụm tự vị. Kiểm tra ICU/locale thực tế của runtime, không suy số đo pixel từ kết quả phân đoạn.
