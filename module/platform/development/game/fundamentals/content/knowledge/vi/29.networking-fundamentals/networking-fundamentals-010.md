# Lựa chọn thư viện mạng phù hợp nguyên mẫu

> **Trọng tâm bài học:** biến yêu cầu của nguyên mẫu thành hồ sơ có phiên bản, dùng bằng chứng để loại phương án không đáp ứng rồi mới so sánh điểm số, công tích hợp và ngân sách dữ liệu.
> **Nguyên tắc cốt lõi:** điểm cao không bù được một cổng bắt buộc thất bại hoặc chưa xác nhận; lựa chọn chỉ là đề xuất tạm thời gắn với đúng nền tảng, cấu hình và điều kiện xem xét lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thư viện truyền dữ liệu, lớp đồng bộ trạng thái, mô hình thẩm quyền và dịch vụ vận hành.
- Chuyển yêu cầu nguyên mẫu thành các điều kiện bắt buộc có bằng chứng, thay vì bắt đầu bằng bảng xếp hạng thương hiệu.
- So sánh các họ giải pháp phổ biến bằng tài liệu chính thức theo phiên bản và nền tảng cụ thể.
- Ước lượng băng thông theo đơn vị rõ ràng, nhận diện phần chưa được đo.
- Viết bảng quyết định có trọng số mà điểm cao không thể che lấp một điều kiện bắt buộc thất bại.
- Chỉ ra khi nào cần thử nghiệm bổ sung, đổi phạm vi hoặc xem xét lại quyết định.

## 1. Bối cảnh và phạm vi

Một thư viện mạng tốt cho bản thử nghiệm không nhất thiết là thư viện có nhiều tính năng nhất. Nó phải giúp nhóm kiểm tra **đúng giả thuyết về trải nghiệm chơi**, trên đúng nền tảng, trong thời gian và nguồn lực đang có. Một lựa chọn nổi tiếng nhưng không chạy được trên bản Web đã cam kết vẫn là lựa chọn sai; một transport gửi dữ liệu tốt nhưng để nhóm tự viết toàn bộ đồng bộ trạng thái có thể vượt ngân sách của nguyên mẫu.

Bài này đặt việc chọn thư viện vào quá trình phát triển trò chơi: xác định luật và bên quyết định trạng thái, chọn nền tảng thử nghiệm, so sánh phương án, lập ngân sách sơ bộ rồi lưu quyết định có thể xem xét lại. Ví dụ thực hành chỉ chạy thuật toán đánh giá trong bộ nhớ. Nó không kết nối máy chủ, không đăng nhập dịch vụ và không đo hiệu năng của bất kỳ sản phẩm mạng nào.

**Kiến thức nền:** vòng lặp cập nhật, trạng thái trò chơi, sự kiện và câu lệnh điều khiển; hiểu sơ bộ client, server, độ trễ và mất kết nối. Mã minh họa dùng JavaScript chạy bằng Node.js có mô-đun tích hợp `node:assert/strict`; không cài thêm package.

**Giới hạn:** đây là bài lựa chọn công nghệ cho nguyên mẫu trò chơi hợp lệ, không phải hướng dẫn vận hành hệ thống trực tuyến thực tế. Phần bài tập không cấu hình tài khoản, gửi lưu lượng, thử tải mạng hay xử lý thông tin người chơi thật.

## 2. Trước khi chọn tên thư viện, hãy tách các lớp vấn đề

Câu “thư viện này hỗ trợ multiplayer” chưa trả lời đủ câu hỏi cần thiết. Nó có thể nói về một trong nhiều lớp rất khác nhau.

| Lớp | Câu hỏi nó giải quyết | Điều không nên tự suy ra |
|---|---|---|
| Transport | Hai đầu chuyển byte hoặc thông điệp bằng cách nào? | Đã có quy tắc trò chơi, nội suy và khôi phục trạng thái |
| Tuần tự hóa và giao thức ứng dụng | Cấu trúc dữ liệu được mã hóa, đặt tên và hiểu ra sao? | Hai thư viện cùng dùng WebSocket sẽ hiểu nhau |
| Đồng bộ trạng thái | Thực thể nào được nhân bản, thuộc tính nào thay đổi, khi nào gửi? | Mọi sự kiện nhất thời đều được giữ lại như nhật ký |
| Thẩm quyền trạng thái | Ai có quyền chấp nhận lệnh và tạo trạng thái cuối cùng? | Dùng UDP hay TCP tự quyết định ai làm chủ luật chơi |
| Phiên chơi và kết nối | Người chơi tìm phòng, vào lại và nhận trạng thái ban đầu ra sao? | Tự có chuyển chủ phòng hoặc phục hồi sau lỗi tiến trình |
| Dịch vụ triển khai | Tiến trình chạy ở đâu, có relay hoặc lưu trữ nào? | Thư viện miễn phí đồng nghĩa chi phí vận hành bằng không |
| Quan sát và công cụ | Nhóm biết tại sao các máy lệch nhau bằng cách nào? | Bản demo chạy được đồng nghĩa lỗi có thể tái hiện và chẩn đoán |

**Transport và thẩm quyền là hai trục độc lập.** Một trò chơi dùng WebSocket vẫn có thể có server quyết định luật. Một thư viện có UDP không ngăn bạn vô tình để client sửa trạng thái chung. Phải ghi rõ lệnh nào là đề nghị, bên nào kiểm tra luật và bản trạng thái nào được xem là kết quả.

Ví dụ trò chơi chăm vườn hợp tác: client gửi “muốn tưới ô số 7”; bên có thẩm quyền kiểm tra ô đất còn tồn tại, lượng nước và lượt hành động, rồi cập nhật trạng thái. Lựa chọn thư viện cần hỗ trợ cách tổ chức đó, nhưng luật “tốn bao nhiêu nước” vẫn thuộc mã trò chơi.

Một relay chuyển tiếp dữ liệu không mặc nhiên là server mô phỏng trò chơi. Tương tự, khả năng sở hữu đối tượng trong framework không tự giải quyết chính sách quyết định kết quả của mọi cơ chế. Đừng thay bản thiết kế bằng tên một tính năng.

### 2.1. Đừng chọn rộng hơn câu hỏi cần kiểm chứng

Nguyên mẫu có thể chỉ cần trả lời: “Bốn người cùng chăm một khu vườn, nhận kết quả hành động từ một nơi thống nhất, có thấy phối hợp thú vị không?” Nó chưa cần hệ thống mùa giải, thị trường vật phẩm hay hàng nghìn phòng.

Tuy vậy, các ràng buộc làm thay đổi kiến trúc phải xuất hiện từ đầu:

- Có bắt buộc chạy trong trình duyệt không?
- Có cần tiến trình có thẩm quyền độc lập với máy người chơi không?
- Khi một người rời phòng, những người còn lại phải tiếp tục hay được phép quay về màn hình chờ?
- Người vào muộn nhận trạng thái hiện tại hay được yêu cầu bắt đầu phòng mới?
- Mã gameplay có phải dùng lại cho bản phát hành dự kiến không?

Chấp nhận “chưa hỗ trợ vào lại” có thể hợp lý cho buổi thử nghiệm nội bộ nếu đã nói rõ. Ghi “có reconnect” nhưng thực chất tạo một nhân vật mới, mất tiến trình và không ai biết điều đó thì không hợp lý.

## 3. Lập hồ sơ yêu cầu trước khi chấm điểm

Dùng một hồ sơ có phiên bản. Thay đổi nền tảng, luật thẩm quyền hoặc ngân sách phải tạo phiên bản yêu cầu mới; bằng chứng cũ không tự động được chuyển sang.

### 3.1. Tình huống xuyên suốt: Khu vườn bốn người

Đây là **dữ kiện giả định phục vụ học tập**, không phải thông số của một sản phẩm mạng:

| Hạng mục | Yêu cầu của nguyên mẫu |
|---|---|
| Mục tiêu trải nghiệm | Kiểm tra phối hợp trong một khu vườn chung |
| Quy mô phiên | Tối đa 4 client; tiến trình quyết định trạng thái được tính riêng |
| Nền tảng bắt buộc | Windows và bản chạy trên trình duyệt được nhóm chọn, có ghi phiên bản |
| Nhịp gameplay | Hoạt động hợp tác chậm; không yêu cầu mô phỏng đối kháng phản xạ cao |
| Thẩm quyền | Một tiến trình có thẩm quyền quyết định trạng thái khu vườn |
| Mất kết nối | Trả về giao diện rõ ràng; phương án vào lại hoặc bắt đầu lại phải được kiểm chứng đúng cam kết |
| Thời gian tích hợp | Không quá 5 ngày công, gồm build mục tiêu và khả năng chẩn đoán cơ bản |
| Ngân sách egress | Không quá 400.000 bit/giây ở server theo mô hình ước lượng bên dưới |
| Ngân sách ingress | Không quá 160.000 bit/giây ở server theo cùng mô hình |
| Chấp nhận tạm thời | Điểm tối thiểu 70/100; chênh lệch dẫn đầu tối thiểu 5 điểm |
| Hạn bằng chứng | Tối đa 14 ngày tại mốc đánh giá; đây là chính sách ví dụ, không phải chuẩn chung |

“Windows và Web” vẫn cần được cụ thể hóa trong hồ sơ thực: bản engine, backend biên dịch, hệ điều hành, trình duyệt mục tiêu và cách phục vụ bản build. Một lần chạy trong editor không đủ thay thế bằng chứng trên bản build đích.

Giới hạn ngày công phải bao gồm phần nhóm phải tự làm: đóng gói dữ liệu, màn hình lỗi, lưu bản build dùng thử, tái hiện kết nối lại, tài liệu bàn giao. Không chỉ tính số dòng để gửi được thông điệp đầu tiên.

### 3.2. Đổi yêu cầu mơ hồ thành tiêu chí nghiệm thu

| Phát biểu mơ hồ | Phát biểu có thể kiểm tra |
|---|---|
| “Hỗ trợ Web” | Bản build đúng engine/package chạy được trên trình duyệt đã chọn, kết nối đúng server của phương án |
| “Đồng bộ tốt” | Người vào phòng nhận trạng thái ban đầu; cập nhật sau đó đúng luật và đúng thứ tự quan sát cần thiết |
| “Có reconnect” | Mô tả rõ định danh phiên, dữ liệu được giữ hay mất, kết quả hiển thị và đường bắt đầu lại |
| “Dễ debug” | Có thể đối chiếu mã phiên, số thứ tự trạng thái và lý do từ chối lệnh trong bản thử nghiệm |
| “Rẻ” | Biết phần tự vận hành, phần thuê dịch vụ, đơn vị tính và công việc con người được tính vào |
| “Không khóa chặt” | Liệt kê chính xác phần mã và dữ liệu phải thay khi đổi thư viện |

Không yêu cầu mọi dự án có cùng chính sách. Yêu cầu phải phù hợp mục tiêu học được từ buổi chơi thử.

## 4. Dùng cổng bắt buộc trước, điểm số sau

Một bảng trọng số chỉ có nghĩa khi các phương án đã đáp ứng các ràng buộc không thể bù trừ. Không nên cho một thư viện “bù” việc không hỗ trợ nền tảng bắt buộc bằng tài liệu đẹp.

### 4.1. Năm nhóm bằng chứng bắt buộc

| Cổng | Bằng chứng cần có trong dự án thật | Lý do giữ riêng |
|---|---|---|
| `platform` | Ma trận engine/package/backend/nền tảng và bản build tương ứng | Tuyên bố hỗ trợ chung có thể không đúng tổ hợp của nhóm |
| `authority` | Sơ đồ bên quyết định trạng thái; luồng lệnh và kiểm tra luật | Vận chuyển thành công không chứng minh mô hình gameplay đúng |
| `version` | Phiên bản/commit phụ thuộc, SDK tương thích, giao thức dữ liệu | Cập nhật một package có thể thay điều kiện tích hợp |
| `terms` | Ghi nhận giấy phép đúng bản, thông báo phải giữ; điều kiện dịch vụ nếu dùng | Quyền dùng mã, hỗ trợ thương mại và quyền dùng dịch vụ là các vấn đề khác nhau |
| `recovery` | Bằng chứng đường mất kết nối, tham gia lại hoặc bắt đầu lại đúng phạm vi đã hứa | Không đánh đồng “socket nối lại” với “phiên chơi đã phục hồi” |

Mỗi cổng nhận một trong ba kết quả:

- **PASS:** có bằng chứng phù hợp phạm vi và còn hiệu lực.
- **FAIL:** có bằng chứng cho thấy yêu cầu hiện tại không được đáp ứng.
- **UNKNOWN:** thiếu bằng chứng, bằng chứng quá cũ hoặc không đúng phiên bản/phạm vi.

`UNKNOWN` không phải là một nửa điểm PASS. Nó là việc chưa đủ cơ sở để quyết định. Với ví dụ này, một FAIL đang hợp lệ loại phương án khỏi vòng chọn; không có FAIL nhưng có UNKNOWN thì giữ ở trạng thái chờ xác minh.

Nếu bằng chứng FAIL đã cũ, thuật toán minh họa trả về UNKNOWN, chứ không tự cho phép dùng lại. Người phụ trách vẫn phải điều tra lịch sử lỗi và có bằng chứng mới trước khi đi tiếp.

### 4.2. Bằng chứng phải gắn với yêu cầu và bản cấu hình

Một mục bằng chứng tối thiểu nên ghi:

1. Mã và phiên bản hồ sơ yêu cầu.
2. Mã cấu hình phương án; bao gồm bản thư viện, transport và thiết lập liên quan.
3. Thời điểm kiểm tra.
4. Kết quả PASS, FAIL hoặc UNKNOWN.
5. Vị trí bản build, báo cáo hay tài liệu làm căn cứ.
6. Người chịu trách nhiệm xác nhận và phạm vi kết luận.

Mã minh họa chỉ kiểm tra năm nhóm dữ liệu đầu ở dạng đơn giản; nó **không đọc hoặc xác minh nội dung báo cáo**. Chuỗi ký tự đặt tên báo cáo không phải bằng chứng tự thân. Trong dự án, việc xác nhận vẫn do quy trình có người chịu trách nhiệm thực hiện.

### 4.3. Thứ tự đánh giá

```mermaid
flowchart TD
    A["Hồ sơ yêu cầu có phiên bản"] --> B["Thu thập bằng chứng từng cổng"]
    B --> C{"Có FAIL hợp lệ hoặc vượt ngân sách?"}
    C -- Có --> D["REJECT: loại theo yêu cầu hiện tại"]
    C -- Không --> E{"Có UNKNOWN hoặc bằng chứng hết hạn?"}
    E -- Có --> F["HOLD: cần xác minh đúng khoảng trống"]
    E -- Không --> G["Chấm điểm phần có thể đánh đổi"]
    G --> H{"Đủ điểm và đủ cách biệt?"}
    H -- Không --> I["Không chọn hoặc thử nghiệm phân biệt"]
    H -- Có --> J["Chọn tạm thời và ghi điều kiện xem xét lại"]
```

Ngân sách là điều kiện cứng, được kiểm tra cùng các cổng trước khi quyết định trạng thái. Vì vậy một phương án có bằng chứng chưa đủ **và** vượt ngân sách vẫn bị REJECT, không chỉ HOLD. Sơ đồ tách phần chấm điểm để làm rõ rằng thứ hạng không cứu được lỗi bắt buộc.

## 5. So sánh các họ giải pháp bằng tài liệu gốc

Không bắt đầu bằng câu “A nhanh hơn B” nếu chưa có tải, nền tảng và phép đo. Bảng này chỉ mô tả **vai trò và câu hỏi tích hợp**, không phải xếp hạng sản phẩm.

Các trang chính thức được đối chiếu ngày **17/12/2026**. Những phiên bản ghi dưới đây là phiên bản của tài liệu đã đọc, **không phải khẳng định đó là bản mới nhất** hoặc bản đã cài trong dự án.

| Họ giải pháp | Điều tài liệu giúp xác định | Việc nhóm vẫn phải quyết định |
|---|---|---|
| Godot high-level multiplayer + peer phù hợp | API cấp cao gắn với SceneTree; lựa chọn peer/transport phải phù hợp mục tiêu chạy | Cấu trúc node nhân bản, thẩm quyền, vòng đời scene, đường Web và bản export cụ thể |
| Unity Netcode for GameObjects (NGO) + Unity Transport (UTP) | NGO là lớp mạng cấp cao cho GameObject/MonoBehaviour; UTP là phần vận chuyển | Tổ hợp engine/package, đối tượng mạng, thứ tự khởi tạo, build đích và cách vận hành server |
| Mirror + transport được chọn | Có các lựa chọn transport khác nhau; tên Mirror không tự xác định một giao thức duy nhất | Chọn transport theo nền tảng, ngữ nghĩa dữ liệu, lifecycle và công cụ đội ngũ |
| Colyseus room + schema/state | Mô hình phòng và đồng bộ trạng thái do server thay đổi, client theo dõi/đề nghị hành động | Đặt luật trong server, ánh xạ schema, vòng đời phòng và giao diện engine/client |

Nguồn trực tiếp: [Godot 4.5 high-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html), [NGO 2.7](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/index.html), [Mirror transports](https://mirror-networking.gitbook.io/docs/manual/transports), [Colyseus state](https://docs.colyseus.io/state).

### 5.1. Godot: phù hợp engine không thay thế kiểm tra nền tảng

Tài liệu Godot 4.5 phân biệt API mạng cấp cao và các lựa chọn dùng cho Web. Trình duyệt không cho dự án dùng socket TCP/UDP thô như một ứng dụng native; WebSocket và WebRTC là những đường khác cần xem xét theo API hỗ trợ. Vì vậy, bản native chạy tốt chưa chứng minh đường Web của cùng thiết kế đã hoạt động. Xem [giới hạn và mô hình API trong tài liệu chính thức](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html).

Về quyết định dự án: nếu nhóm đã có gameplay trong Godot, sự gắn kết với scene có thể giảm việc ánh xạ thực thể. Nhưng cần kiểm tra việc đổi scene, đối tượng tồn tại trước/sau khi vào phòng và cách dữ liệu gameplay tránh phụ thuộc quá sâu vào API mạng. Đây là đánh giá kiến trúc của nhóm, không phải điểm số có sẵn từ tài liệu.

### 5.2. Unity: ghép đúng lớp và đúng tổ hợp phiên bản

Trang NGO 2.7 mô tả cách dùng với GameObject/MonoBehaviour và nêu các điều kiện phiên bản/nền tảng. Dùng nó để xác định phạm vi cần kiểm tra, không để suy ra mọi package Unity đều tương thích với nhau. Thông tin console có thể nằm trong kênh dành cho nhà phát triển được cấp quyền; một trang công khai không phải chứng nhận dự án đã đủ điều kiện phát hành console. Xem [tài liệu NGO theo phiên bản](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/index.html).

Một bẫy quan trọng: UTP hỗ trợ đường WebSocket cho WebGL, nhưng tài liệu 2.6 nói đây **không phải thư viện WebSocket tổng quát**; hai phía phải hiểu giao thức UTP. Với trang HTTPS còn có yêu cầu phù hợp về kết nối bảo mật. Không kết luận rằng một server WebSocket tùy ý sẽ kết nối được với client UTP. Xem [Unity Transport 2.6: WebSocket](https://docs.unity3d.com/Packages/com.unity.transport@2.6/manual/websockets.html).

Với nguyên mẫu, kết quả cần lưu không phải chỉ “Unity có hỗ trợ WebGL” mà là “bản engine X, NGO Y, UTP Z, cấu hình server S, bản build B đã được xác nhận cho mục tiêu P”. Bài học này không cài hoặc chạy các package đó.

### 5.3. Mirror: transport là một phần của quyết định

Tài liệu Mirror liệt kê KCP dựa trên UDP, Telepathy dựa trên TCP và Simple Web Sockets cho WebGL; có lựa chọn multiplex để phục vụ các loại kết nối khác nhau. Điều đó cho thấy “dùng Mirror” vẫn chưa đủ để đóng cổng nền tảng. Cần ghi transport và cấu hình thực sự đã chọn. Xem [danh mục transport chính thức](https://mirror-networking.gitbook.io/docs/manual/transports).

Nếu bản native và Web dùng các đường khác nhau, kế hoạch thử nghiệm phải chỉ rõ chúng hội tụ vào cùng trạng thái server ra sao. Không lấy khả năng tích hợp trên giấy làm bằng chứng rằng mọi bộ tính năng đi kèm sẽ có cùng hành vi trên mọi đường truyền.

### 5.4. Colyseus: trạng thái được đồng bộ không đồng nghĩa nhật ký sự kiện

Tài liệu state của Colyseus được đọc ở nhánh tài liệu hiển thị v0.18. Nó mô tả server thay đổi state, client nhận bản ban đầu và các thay đổi theo chu kỳ patch; schema giữa các đầu phải tương thích về cách mã hóa. Bản vá trạng thái là cách truyền trạng thái mới, không phải lời hứa rằng mọi thay đổi thoáng qua sẽ được phát thành từng sự kiện độc lập. Xem [tài liệu state chính thức](https://docs.colyseus.io/state).

Ví dụ thiết kế của nhóm: “ô đất đang ướt” có thể nằm trong state, còn hiệu ứng âm thanh “vừa tưới xong” cần được định nghĩa riêng về thời điểm hiển thị. Việc chọn room/schema có thể thuận tiện cho nhóm quen TypeScript và server, nhưng lợi thế đó phải được kiểm tra trong engine/client thật của nhóm.

### 5.5. Giấy phép, hỗ trợ và dịch vụ: ba bảng kiểm khác nhau

Không viết “mã nguồn mở nên dùng thế nào cũng được”. Kiểm tra bản LICENSE và NOTICE của **đúng phiên bản/commit được đưa vào bản phân phối**, cùng phụ thuộc liên quan. Ví dụ đường dẫn LICENSE trên kho Colyseus được đọc có nội dung MIT tại thời điểm kiểm tra; đường dẫn nhánh thay đổi vẫn không thay thế một bản ghi theo commit. Xem [LICENSE trong kho chính thức](https://github.com/colyseus/colyseus/blob/master/LICENSE).

Tách rõ:

- **Giấy phép mã nguồn:** cho phép điều gì và có nghĩa vụ kèm bản phân phối nào?
- **Cam kết hỗ trợ:** có ai cam kết thời gian phản hồi hay chỉ có tài liệu/cộng đồng? Không tự suy ra từ lượng sao.
- **Điều kiện dịch vụ:** nếu thuê hosting/relay hay tính năng quản lý, điều kiện sử dụng, dữ liệu, hạn mức và thanh toán là gì?

Không có mức giá, cam kết hỗ trợ hay kết luận pháp lý nào được chứng nhận bởi ví dụ trong bài. Nếu quy trình của tổ chức cần duyệt pháp lý hoặc mua sắm, người có trách nhiệm phải xác nhận trước khi đánh dấu cổng `terms` là PASS. Không cần đăng ký tài khoản hoặc gửi dữ liệu người chơi chỉ để lập danh sách câu hỏi này.

## 6. Tạo ngân sách có đơn vị trước khi tranh luận “nhẹ” hay “nặng”

Băng thông là một ràng buộc có thể ước lượng sớm, nhưng cần nêu mô hình.

Giả sử một server có thẩm quyền gửi cùng bản snapshot tới từng client; tổng số client là N. Mỗi snapshot gồm payload S byte và phần bao gói giả định H byte, gửi Fs lần mỗi giây. Mỗi client gửi input I byte cộng H byte, Fi lần mỗi giây. Dùng hệ số dự phòng M.

```text
server_egress_bps = (S + H) × Fs × N × 8 × M
server_ingress_bps = (I + H) × Fi × N × 8 × M
```

Đây là tổng qua ranh giới server trong mô hình một server và N client. “Egress” là server gửi ra; “ingress” là server nhận vào. Chúng không phải hai con số của một client và cũng không phải tổng toàn bộ các chặng của một dịch vụ relay.

### 6.1. Thay số của nguyên mẫu

| Biến | Giá trị giả định |
|---|---:|
| N | 4 client |
| S | 300 byte payload snapshot |
| I | 40 byte payload input |
| H | 60 byte bao gói quy ước cho mỗi thông điệp |
| Fs | 20 snapshot/giây/client |
| Fi | 30 input/giây/client |
| M | 1,5 |

```text
Egress = (300 + 60) × 20 × 4 × 8 × 1,5 = 345.600 bit/giây
Ingress = (40 + 60) × 30 × 4 × 8 × 1,5 = 144.000 bit/giây
```

Giới hạn 400.000 và 160.000 bit/giây được đáp ứng **trong mô hình giả định**. Khoảng trống tương ứng là 54.400 và 16.000 bit/giây. Không gọi khoảng trống này là kết quả benchmark hay năng lực tối đa của thư viện.

Nếu giữ nguyên mọi biến và tăng N lên 8:

```text
Egress = 691.200 bit/giây > 400.000
Ingress = 288.000 bit/giây > 160.000
```

Phương án vượt cả hai ngân sách. Hành động tiếp theo là điều chỉnh yêu cầu hoặc thiết kế có bằng chứng, không chỉ tăng điểm “tối ưu” trong bảng.

### 6.2. Mô hình này chưa tính những gì?

60 byte không phải kích thước header cố định của TCP, UDP, WebSocket, TLS hoặc thư viện cụ thể. Nó là một ô giả định phải được thay bằng dữ liệu phù hợp. Hệ số 1,5 cũng không đảm bảo bao phủ mọi tình huống.

Cần tách riêng khi kiểm chứng thật:

- Dữ liệu vào phòng, vào lại và tải trạng thái đầy đủ.
- Heartbeat, thông điệp phiên, dữ liệu phát sinh từ cơ chế tin cậy và các lớp giao thức.
- Tần suất thay đổi thực, cách gom gói, nén, phân mảnh và số người nhận quan tâm.
- CPU mã hóa/giải mã, cấp phát bộ nhớ, bộ nhớ đỉnh, thời gian khung hình.
- Lưu trữ, log, băng thông giữa các dịch vụ và cách nhà cung cấp tính tiền.
- Tình huống rời phòng hoặc nhiều người vào cùng lúc.

Không nhân 8 lần thứ hai nếu dữ liệu đầu vào đã là bit/giây. Không đổi “kB” và “KiB” giữa chừng mà không ghi quy ước. Không kết luận một thư viện hiệu quả hơn chỉ từ công thức dùng chung cho tất cả phương án.

## 7. Chấm điểm phần có thể đánh đổi

Sau khi các cổng bắt buộc đạt, có thể dùng trọng số để thảo luận phần mềm hơn. Điểm 0–5 là đánh giá có lý do; nó không phải số đo tự nhiên chính xác.

| Tiêu chí | Trọng số | Điểm 5 nên biểu thị điều gì trong phạm vi nguyên mẫu? |
|---|---:|---|
| `integration` | 30 | Tích hợp vào engine và pipeline hiện có với ít việc bổ sung đã biết |
| `state` | 25 | Ánh xạ trạng thái, tham gia phiên và vòng đời dữ liệu hợp thiết kế |
| `debug` | 20 | Dễ quan sát, tái hiện và giải thích sự khác biệt trạng thái |
| `exit` | 15 | Chi phí thay thế và ranh giới mã/dữ liệu rõ, có đường chuyển đổi khả thi |
| `learning` | 10 | Nhóm có thể hiểu và bảo trì phần dùng thực sự trong thời gian cho phép |

```text
Điểm tổng = Σ(trọng số × điểm 0..5) / 5
Tổng trọng số = 100
```

“Nhóm quen thư viện” có thể làm giảm ngày công và tăng `learning`, nhưng không nên được tính lặp nhiều lần mà không lý giải. Nếu cùng một thuận lợi được dùng cho ba cột, hãy ghi rõ ba khía cạnh khác nhau hoặc giảm độ chi tiết của bảng.

Mỗi điểm cần có ghi chú: ai chấm, dựa trên bản thử nào, điều gì có thể làm điểm đổi. Thang 0–5 chỉ hữu ích khi nhóm thống nhất ý nghĩa; không cho điểm 4,7 để tạo vẻ chắc chắn giả.

### 7.1. Bốn phương án giả lập, không phải bốn thương hiệu

Mã sắp dùng tạo bốn adapter giả bằng dữ liệu trong bộ nhớ. Tên của chúng **không ánh xạ một-một** sang Godot, Unity, Mirror hoặc Colyseus và không khẳng định một sản phẩm có/thiếu tính năng.

| Mã giả lập | integration | state | debug | exit | learning | Ngày công | Ghi chú cổng |
|---|---:|---:|---:|---:|---:|---:|---|
| `native-web` | 5 | 4 | 4 | 3 | 4 | 3 | Tất cả PASS trong fixture |
| `room-ts` | 3 | 5 | 4 | 4 | 3 | 5 | Tất cả PASS trong fixture |
| `transport-only` | 5 | 5 | 5 | 5 | 5 | 3 | Chưa có bằng chứng recovery |
| `native-only` | 5 | 5 | 5 | 5 | 5 | 3 | FAIL nền tảng |

Với `native-web`: (30×5 + 25×4 + 20×4 + 15×3 + 10×4)/5 = 83.

Với `room-ts`: (30×3 + 25×5 + 20×4 + 15×4 + 10×3)/5 = 77.

Hai phương án còn lại cùng 100 điểm nhưng không đủ điều kiện được chọn. Đó là mục đích của việc tách cổng bắt buộc và điểm số.

### 7.2. Luật quyết định của ví dụ

1. Kiểm tra hình dạng và miền giá trị đầu vào; dữ liệu sai cấu trúc bị từ chối bằng lỗi.
2. Đánh giá cổng, độ mới, phạm vi bằng chứng, ngày công và hai ngân sách.
3. FAIL hoặc vượt ngân sách → `REJECT`.
4. Không FAIL nhưng có khoảng trống bằng chứng → `HOLD`.
5. Đủ cổng nhưng dưới 70 điểm → `BELOW_SCORE`.
6. Không còn ứng viên đủ điều kiện → `NO_SELECTION`.
7. Hai ứng viên dẫn đầu chênh dưới 5 điểm → `TARGETED_SPIKE`, chưa chọn ai.
8. Trường hợp còn lại → `PROVISIONAL`: lựa chọn tạm thời để chuẩn bị quyết định của nhóm.

`TARGETED_SPIKE` là một thử nghiệm nhỏ nhằm phân biệt đúng yếu tố còn chưa rõ, không phải yêu cầu làm hai sản phẩm hoàn chỉnh. Nếu bằng điểm, thứ tự chữ cái chỉ ổn định thứ tự nội bộ; không được dùng để giả vờ có người thắng.

## 8. Ví dụ hoàn chỉnh: kiểm toán quyết định trong bộ nhớ

**Đầu vào và hợp đồng đầu ra:** dùng hồ sơ `garden-web-4p / requirements-r1` ở mục 3, bốn ứng viên giả lập ở mục 7, trọng số tổng 100 và mốc `2026-12-17T00:00:00Z`. Sản phẩm là một chương trình độc lập, tự kiểm tra dữ liệu/các nhánh biên và in báo cáo JSON đầy đủ để đưa vào bản ghi quyết định ở mục 11; không cần chuẩn bị tệp bằng chứng thật. Kết quả gốc phải là `PROVISIONAL`, `winner = "native-web"`, điểm 83/77 và ước lượng egress/ingress 345.600/144.000 bit/giây.

**Nhánh không chọn:** bằng chứng thiếu hoặc sai phạm vi giữ ứng viên ở `HOLD`; FAIL hợp lệ hoặc vượt ngân sách thành `REJECT`; nếu không còn ứng viên đủ điều kiện thì kết quả là `NO_SELECTION` với `winner = null`. Khi hai ứng viên dẫn đầu chênh dưới 5 điểm, chương trình trả `TARGETED_SPIKE` thay vì ép một người thắng. Các assertion dưới đây kiểm tra các nhánh đó; mục 8.2 phân tích lý do thiết kế.

Chạy toàn bộ khối dưới bằng Node.js trong môi trường học tập. Không cần khóa API, tài khoản, package bên ngoài hoặc kết nối mạng. Bạn có thể lưu riêng mã ví dụ thành tệp khi tự học rồi chạy bằng Node; quy trình biên soạn bài không tạo thêm tệp chương trình.

Những chuỗi bắt đầu bằng `SYNTHETIC/` là nhãn giả cho kiểm thử. Chúng không trỏ tới báo cáo thật. Các mốc ngày, điểm, ngân sách và chính sách hết hạn đều là fixture phục vụ tái hiện.

```javascript
"use strict";
const assert = require("node:assert/strict");
const DAY = 86400000;
const AS_OF = Date.parse("2026-12-17T00:00:00Z");
const copy = x => JSON.parse(JSON.stringify(x));
const own = (o,k) => Object.prototype.hasOwnProperty.call(o,k);
const GATES = ["platform","authority","version","terms","recovery"];
const CRITERIA = ["integration","state","debug","exit","learning"];
const weights = {integration:30,state:25,debug:20,exit:15,learning:10};

function check(ok, message) {
  if (!ok) throw new Error(message);
}
function finite(x,lo,hi,name) {
  check(Number.isFinite(x) && x>=lo && x<=hi, "invalid "+name);
}
function integer(x,lo,hi,name) {
  finite(x,lo,hi,name);
  check(Number.isInteger(x),"integer "+name);
}
function object(x,name) {
  check(x!==null && typeof x==="object" && !Array.isArray(x), "object "+name);
}
function exactKeys(x, keys,name) {
  object(x,name);
  check(Object.keys(x).length===keys.length &&
    keys.every(k=>own(x,k)), "keys "+name);
}
function text(x,name) {
  check(typeof x==="string" && x.length>0 && x.length<=200,"text "+name);
}
function validateProfile(p) {
  exactKeys(p,["id","revision","asOf","maxAgeDays","minScore",
    "minGap","maxEffortDays","maxEgressBps","maxIngressBps"],"profile");
  text(p.id,"profile.id"); text(p.revision,"profile.revision");
  finite(p.asOf,0,Number.MAX_SAFE_INTEGER,"asOf");
  integer(p.maxAgeDays,0,365,"maxAgeDays");
  finite(p.minScore,0,100,"minScore");
  finite(p.minGap,0,100,"minGap");
  finite(p.maxEffortDays,0,1000,"maxEffortDays");
  finite(p.maxEgressBps,0,1e12,"maxEgressBps");
  finite(p.maxIngressBps,0,1e12,"maxIngressBps");
}
function validateWeights(w) {
  exactKeys(w,CRITERIA,"weights");
  for (const k of CRITERIA) integer(w[k],0,100,k);
  check(CRITERIA.reduce((s,k)=>s+w[k],0)===100,"weight sum");
}
function bandwidth(b) {
  exactKeys(b,["players","snapshotPayloadBytes","inputPayloadBytes",
    "envelopeBytes","snapshotHz","inputHz","margin"],"bandwidth");
  integer(b.players,1,64,"players");
  integer(b.snapshotPayloadBytes,0,1000000,"snapshotPayloadBytes");
  integer(b.inputPayloadBytes,0,1000000,"inputPayloadBytes");
  integer(b.envelopeBytes,0,1000000,"envelopeBytes");
  finite(b.snapshotHz,0,1000,"snapshotHz");
  finite(b.inputHz,0,1000,"inputHz");
  finite(b.margin,1,10,"margin");
  return {
    egressBps:(b.snapshotPayloadBytes+b.envelopeBytes)*
      b.snapshotHz*b.players*8*b.margin,
    ingressBps:(b.inputPayloadBytes+b.envelopeBytes)*
      b.inputHz*b.players*8*b.margin
  };
}
function evaluate(candidate,p,w) {
  validateProfile(p); validateWeights(w);
  exactKeys(candidate,["id","revision","evidence","ratings",
    "effortDays","traffic"],"candidate");
  text(candidate.id,"candidate.id"); text(candidate.revision,"candidate.revision");
  exactKeys(candidate.evidence,GATES,"evidence");
  exactKeys(candidate.ratings,CRITERIA,"ratings");
  finite(candidate.effortDays,0,1000,"effortDays");
  for (const k of CRITERIA) integer(candidate.ratings[k],0,5,"rating."+k);
  const failed=[], unknown=[];
  for (const k of GATES) {
    const e=candidate.evidence[k];
    exactKeys(e,["result","profileId","profileRevision",
      "candidateRevision","checkedAt","artifact"],"evidence."+k);
    check(["PASS","FAIL","UNKNOWN"].includes(e.result),"result");
    text(e.profileId,"profileId"); text(e.profileRevision,"profileRevision");
    text(e.candidateRevision,"candidateRevision");
    finite(e.checkedAt,0,Number.MAX_SAFE_INTEGER,"checkedAt");
    text(e.artifact,"artifact");
    const sameScope=e.profileId===p.id && e.profileRevision===p.revision &&
      e.candidateRevision===candidate.revision;
    const age=p.asOf-e.checkedAt;
    const fresh=age>=0 && age<=p.maxAgeDays*DAY;
    if (!sameScope || !fresh) unknown.push(k+":STALE_OR_OTHER_SCOPE");
    else if (e.result==="FAIL") failed.push(k+":FAIL");
    else if (e.result==="UNKNOWN") unknown.push(k+":UNKNOWN");
  }
  const estimate=bandwidth(candidate.traffic);
  if (candidate.effortDays>p.maxEffortDays) failed.push("effort:OVER");
  if (estimate.egressBps>p.maxEgressBps) failed.push("egress:OVER");
  if (estimate.ingressBps>p.maxIngressBps) failed.push("ingress:OVER");
  const score=CRITERIA.reduce((s,k)=>s+w[k]*candidate.ratings[k],0)/5;
  // Failed gates take precedence; UNKNOWN is never a pass.
  const status=failed.length ? "REJECT" : unknown.length ? "HOLD" :
    score<p.minScore ? "BELOW_SCORE" : "ELIGIBLE";
  return {id:candidate.id,status,score,failed,unknown,...estimate};
}
function decide(candidates,p,w) {
  validateProfile(p); validateWeights(w);
  check(Array.isArray(candidates) && candidates.length>0 &&
    candidates.length<=32,"candidate count");
  const ids=new Set();
  for(const c of candidates) {
    text(c.id,"candidate.id");
    check(!ids.has(c.id),"duplicate id"); ids.add(c.id);
  }
  const rows=candidates.map(c=>evaluate(c,p,w));
  const eligible=rows.filter(r=>r.status==="ELIGIBLE").sort((a,b)=>
    b.score-a.score || (a.id<b.id ? -1 : a.id>b.id ? 1 : 0));
  if(!eligible.length) return {action:"NO_SELECTION",winner:null,rows};
  if(eligible.length>1 && eligible[0].score-eligible[1].score<p.minGap)
    return {action:"TARGETED_SPIKE",winner:null,rows};
  return {action:"PROVISIONAL",winner:eligible[0].id,rows};
}
const profile={
  id:"garden-web-4p",revision:"requirements-r1",asOf:AS_OF,
  maxAgeDays:14,minScore:70,minGap:5,maxEffortDays:5,
  maxEgressBps:400000,maxIngressBps:160000
};
const traffic={
  players:4,snapshotPayloadBytes:300,inputPayloadBytes:40,
  envelopeBytes:60,snapshotHz:20,inputHz:30,margin:1.5
};
function makeCandidate(id,ratings,effortDays=3) {
  const revision="fixture-r1";
  return {id,revision,ratings,effortDays,traffic:copy(traffic),
    evidence:Object.fromEntries(GATES.map(k=>[k,{
      result:"PASS",profileId:profile.id,profileRevision:profile.revision,
      candidateRevision:revision,checkedAt:AS_OF,
      artifact:"SYNTHETIC/"+id+"/"+k
    }]))};
}
const a=makeCandidate("native-web",{
  integration:5,state:4,debug:4,exit:3,learning:4
});
const b=makeCandidate("room-ts",{
  integration:3,state:5,debug:4,exit:4,learning:3
},5);
const c=makeCandidate("transport-only",{
  integration:5,state:5,debug:5,exit:5,learning:5
});
c.evidence.recovery.result="UNKNOWN";
const d=makeCandidate("native-only",{
  integration:5,state:5,debug:5,exit:5,learning:5
});
d.evidence.platform.result="FAIL";
const plans=[a,b,c,d];
let checks=0;
function eq(actual,expected) {checks++;assert.deepStrictEqual(actual,expected);}
function ok(value) {checks++;assert.ok(value);}
function throws(fn) {checks++;assert.throws(fn);}
const before=JSON.stringify({plans,profile,weights});
const answer=decide(plans,profile,weights);
eq(answer.action,"PROVISIONAL"); eq(answer.winner,"native-web");
eq(answer.rows.map(r=>[r.id,r.status,r.score]),[
  ["native-web","ELIGIBLE",83],["room-ts","ELIGIBLE",77],
  ["transport-only","HOLD",100],["native-only","REJECT",100]
]);
eq(bandwidth(traffic),{egressBps:345600,ingressBps:144000});
eq(JSON.stringify({plans,profile,weights}),before);
eq(decide([d,c],profile,weights).winner,null);
eq(decide([d,c],profile,weights).action,"NO_SELECTION");
const tie=copy(b);tie.ratings.integration=4;
eq(decide([a,tie],profile,weights).action,"TARGETED_SPIKE");
const stale=copy(a);
stale.evidence.platform.checkedAt=AS_OF-15*DAY;
eq(evaluate(stale,profile,weights).status,"HOLD");
const edge=copy(a);
edge.evidence.platform.checkedAt=AS_OF-14*DAY;
eq(evaluate(edge,profile,weights).status,"ELIGIBLE");
const future=copy(a);future.evidence.platform.checkedAt=AS_OF+1;
eq(evaluate(future,profile,weights).status,"HOLD");
const changed=copy(a);changed.revision="fixture-r2";
eq(evaluate(changed,profile,weights).unknown.length,5);
const eight=copy(a);eight.traffic.players=8;
eq(evaluate(eight,profile,weights).status,"REJECT");
eq(bandwidth(eight.traffic),{egressBps:691200,ingressBps:288000});
const low=copy(a);low.ratings=Object.fromEntries(CRITERIA.map(k=>[k,0]));
eq(evaluate(low,profile,weights).status,"BELOW_SCORE");
const costly=copy(a);costly.effortDays=5.01;
eq(evaluate(costly,profile,weights).status,"REJECT");
throws(()=>decide([a,a],profile,weights));
throws(()=>decide([],profile,weights));
throws(()=>decide(plans,profile,{...weights,integration:31}));
throws(()=>evaluate({...a,ratings:{...a.ratings,state:6}},profile,weights));
throws(()=>bandwidth({...traffic,margin:0.9}));
throws(()=>bandwidth({...traffic,players:4.5}));
throws(()=>bandwidth({...traffic,inputHz:NaN}));
const other=copy(a);other.evidence.terms.profileRevision="requirements-r2";
eq(evaluate(other,profile,weights).status,"HOLD");
const missing=copy(a);delete missing.evidence.terms;
throws(()=>evaluate(missing,profile,weights));
const malformed=copy(a);malformed.evidence.terms.result="pass";
throws(()=>evaluate(malformed,profile,weights));
// All 24 input orders preserve the recommendation, not necessarily row order.
function permutations(xs) {
  if(!xs.length) return [[]];
  return xs.flatMap((x,i)=>permutations(xs.filter((_,j)=>i!==j))
    .map(rest=>[x,...rest]));
}
for(const order of permutations(plans)) {
  const r=decide(order,profile,weights);
  eq(r.action,"PROVISIONAL"); eq(r.winner,"native-web");
}
// Increasing a single rated criterion cannot reduce its score.
for(const key of CRITERIA) {
  for(let value=0;value<5;value++) {
    const x=copy(a),y=copy(a);
    x.ratings[key]=value;y.ratings[key]=value+1;
    ok(evaluate(y,profile,weights).score>=evaluate(x,profile,weights).score);
  }
}
// Every gate, not only the first one, can hold/reject independently.
for(const gate of GATES) {
  for(const result of ["UNKNOWN","FAIL"]) {
    const x=copy(a);x.evidence[gate].result=result;
    eq(evaluate(x,profile,weights).status,result==="FAIL"?"REJECT":"HOLD");
  }
}
// A tie is never secretly broken by alphabetical ID.
const equalA=copy(a),equalB=copy(a);equalB.id="aaa";
eq(decide([equalB,equalA],profile,weights).action,"TARGETED_SPIKE");
const strict=copy(profile);strict.maxEgressBps=345600;
eq(evaluate(a,strict,weights).status,"ELIGIBLE");
strict.maxEgressBps=345599;
eq(evaluate(a,strict,weights).status,"REJECT");
console.log(JSON.stringify({
  action:answer.action,winner:answer.winner,
  rows:answer.rows.map(({id,status,score})=>({id,status,score})),
  estimate:bandwidth(traffic),checks
},null,2));

```

### 8.1. Kết quả mong đợi

```json
{
  "action": "PROVISIONAL",
  "winner": "native-web",
  "rows": [
    {"id":"native-web","status":"ELIGIBLE","score":83},
    {"id":"room-ts","status":"ELIGIBLE","score":77},
    {"id":"transport-only","status":"HOLD","score":100},
    {"id":"native-only","status":"REJECT","score":100}
  ],
  "estimate": {"egressBps":345600,"ingressBps":144000},
  "checks":112
}
```

Định dạng khoảng trắng có thể khác bảng rút gọn trên. Mảng `rows` giữ thứ tự đầu vào để đối chiếu; nó **không** phải bảng xếp hạng theo điểm. Chỉ các ứng viên `ELIGIBLE` được sắp trong bước quyết định. Các phương án HOLD và REJECT vẫn hiển thị điểm nhằm giải thích, không để đưa trở lại vòng chọn.

112 là số lần gọi assertion của chương trình, không phải 112 lần thử trên mạng. Trong số đó có 48 assertion cho 24 hoán vị thứ tự đầu vào: mỗi hoán vị kiểm tra hành động và ứng viên được đề xuất. Thử lại trên engine, trình duyệt, thiết bị hay dịch vụ thật nằm ngoài bằng chứng của chương trình này.

### 8.2. Các quyết định thiết kế đáng chú ý

**Thứ nhất, đầu vào sai bị dừng rõ ràng.** Tổng trọng số sai, điểm ngoài 0–5, trường thiếu/thừa, số không hữu hạn hoặc ID trùng đều không được tự sửa lặng lẽ. Trong công cụ quyết định, mặc định “điền 0” cho dữ kiện thiếu có thể biến lỗi thu thập bằng chứng thành một con số có vẻ hợp lệ.

**Thứ hai, điểm số và trạng thái đủ điều kiện là hai kết quả riêng.** Tăng điểm một tiêu chí không làm giảm điểm tổng khi trọng số không âm, nhưng cũng không biến cổng FAIL thành PASS. Thuộc tính đơn điệu về điểm được kiểm tra độc lập với điều kiện đủ để chọn.

**Thứ ba, độ mới là khoảng thời gian có định nghĩa.** Tuổi bằng chứng là `asOf - checkedAt` theo mili giây. Mốc 14 ngày trong ví dụ nghĩa là 14×24 giờ, không phải một phép so sánh ngày lịch theo múi giờ. Đúng 14 ngày còn hợp lệ; quá mốc đó hoặc mang thời điểm tương lai thì thành UNKNOWN.

**Thứ tư, phiên bản là một phần của phạm vi.** Bằng chứng phải khớp cả mã/phiên bản hồ sơ và phiên bản cấu hình ứng viên. Đổi cấu hình từ `fixture-r1` sang `fixture-r2` mà giữ báo cáo cũ khiến cả năm cổng thành chưa xác nhận. Mã không tự đoán một thay đổi là “nhỏ đến mức chắc không sao”.

**Thứ năm, biên ngân sách dùng phép so sánh rõ ràng.** Giới hạn có nghĩa “không quá”: bằng ngưỡng được chấp nhận; vượt một bit/giây trong mô hình cũng bị từ chối. Đây là kiểm tra công thức, không khẳng định phép đo mạng thật có độ chính xác một bit/giây.

**Thứ sáu, hòa điểm là thông tin hữu ích.** Mục tiêu không phải ép xuất hiện người thắng. Khi điểm sát nhau, nhóm cần thử nghiệm phân biệt vào yếu tố làm thay đổi quyết định, hoặc xem lại tính hữu ích của trọng số.

### 8.3. Những điều bộ chấm này không thể chứng minh

- Không xác minh rằng đường dẫn bằng chứng tồn tại hoặc nội dung của nó đúng.
- Không xác thực người chấm; không phải hệ thống phê duyệt có chữ ký.
- Không phát hiện việc ai đó thay yêu cầu nhưng cố tình giữ nguyên nhãn phiên bản. Nhãn chỉ có giá trị khi quy trình quản lý cấu hình được tuân thủ.
- Không kiểm tra thư viện nào đã được cài, điều kiện pháp lý đã được phê duyệt hay nền tảng nào đã được build.
- Không mô phỏng độ trễ, jitter, mất gói, reconnect thật hoặc hành vi nhân bản đối tượng.
- Không tính giá dịch vụ hay dự báo dung lượng server.
- Không chứng minh mô hình thẩm quyền của trò chơi là đúng chỉ vì trường `authority` chứa PASS.

Trong vài assertion, bản sao của hồ sơ hoặc dữ liệu ứng viên được đổi trực tiếp để kiểm tra một biên toán học. Khi chuyển cách làm đó vào dự án, thay đổi yêu cầu hoặc cấu hình triển khai phải được cấp revision mới và thu thập bằng chứng phù hợp, không chỉ sửa con số trong bộ chấm.

Đặt bộ chấm ở đúng vai trò: một cách buộc lập luận được công khai và kiểm tra được về mặt số học. Nó hỗ trợ quyết định kỹ thuật, không thay quyết định có trách nhiệm.

## 9. Từ bảng điểm sang kế hoạch kiểm chứng nguyên mẫu

Khi đã có hai ứng viên đáng xem xét, đừng thử mọi tính năng có thể tưởng tượng. Hãy chọn lát cắt gameplay nhỏ nhất đi qua các rủi ro quan trọng.

### 9.1. Một lát cắt đủ có ý nghĩa

Với khu vườn, lát cắt là:

1. Vào một phiên, nhận danh sách ô đất ban đầu.
2. Gửi một lệnh tưới từ giao diện.
3. Bên có thẩm quyền chấp nhận hoặc từ chối theo cùng luật.
4. Những người quan sát nhận cùng trạng thái có phiên bản.
5. Thoát phiên, hiển thị kết quả và thực hiện chính sách tham gia lại/bắt đầu lại đã cam kết.

Đầu ra để so sánh là bản build, sơ đồ luồng dữ liệu, bản ghi quan sát và danh sách giới hạn còn lại. Một clip hai nhân vật di chuyển chưa chứng minh rằng lát cắt có đủ trạng thái ban đầu, thẩm quyền hoặc đường khôi phục.

Đây là **kế hoạch kiểm chứng cho dự án sau này**, không phải các thao tác mạng đã thực hiện trong bài. Bài học không cung cấp tài khoản, địa chỉ server hay lệnh tạo lưu lượng.

### 9.2. Đặt thời lượng và điều kiện dừng

Ví dụ kế hoạch tối đa 5 ngày công:

| Phần việc | Dự toán giả định | Sản phẩm cần lưu |
|---|---:|---|
| Chốt yêu cầu và đọc tài liệu đúng bản | 0,5 ngày | Hồ sơ yêu cầu và danh sách điều chưa biết |
| Ánh xạ gameplay vào một adapter tối thiểu | 1 ngày | Ranh giới mã và vòng đời dữ liệu |
| Chuẩn bị bản build mục tiêu hợp lệ | 1 ngày | Ma trận build và danh tính phiên bản |
| Đánh giá các đường chơi đã cam kết | 1 ngày | Kết quả, giới hạn và bước tái hiện nội bộ |
| Quan sát, hướng dẫn bàn giao và quyết định | 0,5 ngày | Bản ghi quyết định và checklist |
| Dự phòng rủi ro đã nhận diện | 1 ngày | Khoảng thời gian có chủ đích |
| **Tổng** | **5 ngày** | Không phải cam kết của nhà cung cấp |

Nếu một cổng nền tảng đã FAIL rõ ràng vào nửa ngày đầu, dừng thử phương án đó theo hồ sơ hiện tại để bảo vệ ngân sách. Đây là dừng một nhánh đánh giá không đạt yêu cầu, không phải từ bỏ mục tiêu nguyên mẫu. Cập nhật quyết định rồi chuyển sang phương án hợp lệ hoặc đề nghị đổi phạm vi.

Nếu chưa biết vấn đề nằm ở công nghệ hay hiểu biết của nhóm, ghi UNKNOWN và thiết kế một câu hỏi thử nghiệm cụ thể. Đừng tiêu hết dự phòng chỉ để làm đẹp một lựa chọn đã yêu thích từ đầu.

### 9.3. Ma trận bằng chứng cần lưu

| Bằng chứng | Điều cần ghi rõ | Không được kết luận quá mức |
|---|---|---|
| Tài liệu chính thức | URL, ngày đọc, phiên bản trang và mục liên quan | “Tài liệu có tính năng” = “dự án đã tích hợp xong” |
| Bản build | Engine, package, backend, mục tiêu và mã bản build | “Editor chạy” = “mọi export chạy” |
| Luật thẩm quyền | Lệnh đề nghị, kiểm tra hợp lệ, nơi sinh trạng thái cuối | “Có owner” = “mọi luật đã được bảo vệ” |
| Đường phiên chơi | Trạng thái trước/sau rời phiên, vào lại và bắt đầu lại | “Kết nối lại” = “khôi phục trọn vẹn mọi tiến trình” |
| Số liệu tài nguyên | Đơn vị, điểm đo, cấu hình và độ bất định | “Ước lượng thấp” = “hạ tầng đủ cho mọi quy mô” |
| Điều kiện sử dụng | Đúng bản mã/dịch vụ, người kiểm tra, điều chưa rõ | “Có LICENSE” = “đã duyệt toàn bộ phân phối” |

## 10. Giữ ranh giới để thay lựa chọn không làm vỡ luật chơi

Nguyên mẫu nên tránh cả hai cực: gọi API mạng trực tiếp khắp gameplay, hoặc xây một framework trừu tượng khổng lồ trước khi có buổi chơi thử đầu tiên.

Một ranh giới nhỏ có thể gồm:

| Phần | Trách nhiệm |
|---|---|
| Luật thuần | Nhận state và một lệnh hợp lệ để tạo kết quả gameplay; không gọi API thư viện |
| Adapter phiên | Chuyển sự kiện thư viện thành vòng đời vào/ra phiên của trò chơi |
| Adapter lệnh | Ánh xạ dữ liệu vận chuyển thành cấu trúc lệnh đã định nghĩa |
| Adapter trạng thái | Chuyển trạng thái có thẩm quyền sang biểu diễn client cần quan sát |
| Giao diện | Hiển thị đang vào phiên, đang chơi, mất kết nối và lựa chọn tiếp theo |

Đây là bản phân chia trách nhiệm, không phải lời hứa thay thư viện chỉ bằng sửa một dòng. Đổi framework có thể vẫn phải thay schema, ownership, cách spawn/despawn và vòng đời scene.

### 10.1. Định nghĩa hợp đồng ở mức gameplay

Với lệnh tưới, hợp đồng nên nói:

- Lệnh đề nghị nhắm tới một ô trong phiên hiện tại.
- Bên có thẩm quyền kiểm tra luật và trả về kết quả hoặc trạng thái cập nhật.
- Giao diện không coi hiệu ứng dự đoán là bằng chứng hành động đã được chấp nhận.
- Trạng thái ban đầu đủ để người mới hiểu khu vườn hiện tại.
- Khi rời phiên, dữ liệu và đăng ký callback được kết thúc đúng vòng đời.

Nếu mọi callback chỉ truyền đối tượng nội bộ của thư viện vào luật chơi, chi phí thoát có thể cao hơn bảng điểm đang ghi. Nếu adapter cố che giấu mọi khác biệt giữa snapshot, event và schema, nó có thể tạo một giao diện đẹp nhưng không đúng ngữ nghĩa.

### 10.2. Xem xét tổng chi phí, không chỉ chi phí package

Một bảng tính tổng chi phí cho nguyên mẫu có thể có những cột:

```text
ngày công tích hợp + ngày công học/bàn giao
+ công việc vận hành đã biết
+ dịch vụ dự kiến theo đúng đơn vị tính
+ chi phí đổi phương án nếu giả thuyết thất bại
```

Không cộng ngày công và tiền trực tiếp như cùng đơn vị; bảng trên là các nhóm chi phí phải quy đổi hoặc trình bày riêng. Nếu so sánh bằng tiền, cần tỷ giá, đơn giá công và mốc thời gian cụ thể do dự án xác nhận.

Bài này không đưa giá vì giá, điều kiện miễn phí và gói hỗ trợ có thể thay đổi. Một lựa chọn có server tự quản vẫn có thời gian vận hành; một lựa chọn dịch vụ quản lý vẫn có chi phí tích hợp và điều kiện dữ liệu cần xem xét.

### 10.3. Kế hoạch thoát vừa đủ

Trước khi chấp nhận lựa chọn, ghi được câu trả lời cho bốn câu hỏi:

1. Luật gameplay nào giữ nguyên nếu đổi thư viện?
2. Định dạng trạng thái và dữ liệu nào phải chuyển?
3. API/vòng đời nào đang ràng buộc phần giao diện và scene?
4. Mốc nào khiến nhóm ngừng đầu tư và chuyển hướng?

Không cần hoàn thiện hai adapter để “chứng minh không khóa chặt” nếu nguyên mẫu chỉ có năm ngày. Một phép đọc kiến trúc với danh sách phụ thuộc cụ thể có thể đủ cho giai đoạn này; hãy ghi rõ đó chưa phải cuộc chuyển đổi đã kiểm thử.

## 11. Lưu quyết định và điều kiện xem xét lại

Một ADR (bản ghi quyết định kiến trúc) ngắn giúp lần thảo luận sau dựa trên dữ kiện, không dựa trên trí nhớ chọn lọc. Mẫu dưới là kết quả cho **fixture trong bài**, chưa phải đề xuất mua hoặc triển khai sản phẩm thật.

```text
Mã: ADR-GARDEN-NET-01
Trạng thái: Đề xuất tạm thời
Yêu cầu: garden-web-4p / requirements-r1
Mục tiêu: Chơi thử phối hợp chăm vườn, 4 client, Windows + Web

Kết quả mô hình:
- native-web: ELIGIBLE, 83 điểm
- room-ts: ELIGIBLE, 77 điểm
- transport-only: HOLD vì recovery chưa xác nhận
- native-only: REJECT vì nền tảng
- Ngân sách giả định: 345600 / 144000 bit/giây, phía server

Quyết định mô phỏng:
- Ưu tiên native-web để lập kế hoạch đánh giá tiếp.
- Không coi SYNTHETIC/... là báo cáo tích hợp thật.
- Chưa chọn một thương hiệu/thư viện cụ thể để triển khai.

Phải xem lại khi:
- Đổi engine, package, transport hoặc mục tiêu nền tảng.
- Tăng số người hoặc thêm yêu cầu vào lại/chuyển chủ phòng.
- Thay mô hình thẩm quyền hoặc dạng trạng thái quan trọng.
- Dữ liệu đo thật vượt ngân sách đã cam kết.
- Điều kiện sử dụng/hỗ trợ cần thiết thay đổi.
- Bằng chứng quá hạn theo chính sách dự án.
```

Bản ghi quyết định thật nên bổ sung người phụ trách, danh tính bản build và tài liệu chính xác. Phân biệt “đã chọn để thử” với “đã đạt cho phát hành”. Một kết quả nguyên mẫu tốt có thể là phát hiện sớm một phương án không phù hợp, miễn là nó trả lời được câu hỏi quan trọng và được ghi lại.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chọn theo số sao hoặc độ nổi tiếng | Thiếu dữ kiện về nền tảng và nhóm hiện tại | Dùng chúng để tìm ứng viên, không dùng làm bằng chứng PASS |
| So sánh transport với cả framework như hai thứ cùng lớp | Không thấy phần gameplay/đồng bộ phải tự viết | Lập bảng trách nhiệm mà mỗi lựa chọn bao gồm và bỏ ngỏ |
| Kết luận UDP quyết định thẩm quyền | Nhầm đường chuyển dữ liệu với nơi chấp nhận luật | Vẽ luồng lệnh và trạng thái, nêu bên quyết định |
| Dùng editor thay bằng chứng build | Bỏ sót ràng buộc của mục tiêu xuất bản | Ghi ma trận phiên bản và bản build đích |
| Thấy WebSocket rồi cho rằng liên thông | Hai bên có thể khác giao thức ứng dụng | Kiểm tra cặp client/server và định dạng dữ liệu cụ thể |
| Coi dữ liệu chưa biết là 0 điểm | Trộn thiếu bằng chứng với đánh giá chất lượng thấp | Dùng UNKNOWN và HOLD, ghi câu hỏi còn thiếu |
| Để 100 điểm vượt qua FAIL | Chọn phương án vi phạm yêu cầu bắt buộc | Áp dụng cổng trước khi chọn theo điểm |
| Dùng snapshot như nhật ký sự kiện | Bỏ qua chuyển tiếp thoáng qua nhưng quan trọng | Tách trạng thái hiện tại và thông báo sự kiện cần quan sát |
| Dùng bằng chứng sau khi đổi phiên bản | Kết luận không còn đúng phạm vi | Cấp revision mới và đánh giá lại phần bị ảnh hưởng |
| Gọi hệ số dự phòng là số đo | Độ chắc chắn giả về ngân sách | Ghi “ước lượng”, nguồn giả định và kế hoạch thay bằng dữ liệu |
| Không tính công việc phiên chơi | Có demo nhưng không có đường ra/vào rõ ràng | Thêm lifecycle và phục hồi đúng cam kết vào lát cắt |
| Đồng nhất mã nguồn mở với dịch vụ miễn phí và có hỗ trợ | Bỏ sót nghĩa vụ và chi phí | Tách giấy phép, hỗ trợ và điều kiện dịch vụ |
| Xây lớp trừu tượng quá lớn | Hết thời gian trước khi kiểm chứng gameplay | Giữ ranh giới nhỏ theo lệnh/state/vòng đời |
| Ép có người thắng khi điểm sát nhau | Che giấu độ bất định bằng một con số | Chọn câu hỏi thử nghiệm phân biệt và giữ trạng thái chưa chọn |

## Bài thực hành

Làm bài trước khi mở đáp án. Các bài đều dùng dữ liệu giả hoặc lập luận thiết kế; không cần mở tài khoản, kết nối dịch vụ hay tạo lưu lượng mạng. Khi đề yêu cầu đổi dữ kiện, chỉ đổi bản sao trong bộ nhớ và không làm mất fixture gốc.

### Bài 1. Kiểm tra điểm số và hòa điểm

Dùng trọng số 30/25/20/15/10. Giữ mọi cổng, ngân sách và điểm của `native-web` như cũ; chỉ đổi điểm `integration` của `room-ts` từ 3 lên 4.

1. Tính lại điểm `room-ts` bằng tay.
2. Nêu hành động và giá trị `winner` mong đợi của `decide`.
3. Viết một câu hỏi thử nghiệm giúp phân biệt hai phương án mà không đổi trọng số sau khi xem kết quả.

<details>
<summary>Đáp án và lập luận bài 1</summary>

Điểm tăng 30×(4−3)/5 = 6; `room-ts` từ 77 lên 83, bằng `native-web`. Khoảng cách 0 nhỏ hơn `minGap = 5` nên hành động là `TARGETED_SPIKE` và `winner = null`.

Một câu hỏi có thể dùng: “Trong lát cắt vào phòng rồi nhận trạng thái ban đầu, phương án nào yêu cầu ít mã lifecycle bổ sung hơn trên cả hai bản build mục tiêu, với cùng tiêu chí ghi nhận?” Kết quả phải phục vụ lại một tiêu chí đã thống nhất, không phải đổi thang để hợp thức hóa lựa chọn ưa thích.

</details>

### Bài 2. Băng thông và biên ngân sách

Dùng đúng mô hình S=300, I=40, H=60, Fs=20, Fi=30, M=1,5.

1. Tính egress/ingress ở server khi N=8.
2. Nếu N=4 và giới hạn egress đúng 345.600 bit/giây, riêng điều kiện egress có PASS không?
3. Với giới hạn 345.599 bit/giây thì sao?
4. Có thể kết luận một thư viện thật chỉ dùng 345.600 bit/giây từ các số này không?

<details>
<summary>Đáp án và lập luận bài 2</summary>

N=8 cho egress 691.200 và ingress 288.000 bit/giây, đều vượt giới hạn gốc 400.000/160.000. Với N=4, bằng giới hạn 345.600 thì không vượt, còn giới hạn 345.599 khiến ước lượng vượt 1 bit/giây.

Không được dùng chúng làm số đo thư viện. Payload, bao gói, tần suất và hệ số đều là giả định. Chúng cũng chưa tính đầy đủ các đường dữ liệu và chi phí khác.

Trong dự án thật, đổi số người tối đa phải cập nhật revision yêu cầu và bằng chứng. Việc thay trực tiếp một ngưỡng trong assertion chỉ là kiểm tra toán học của phép so sánh.

</details>

### Bài 3. Bằng chứng đúng nhưng không còn đúng phạm vi

Một cổng có PASS tại `asOf - 14×DAY`. Xét riêng từng thay đổi độc lập:

1. Dời `checkedAt` lùi thêm một mili giây.
2. Đặt `checkedAt = asOf + 1`.
3. Giữ thời điểm hợp lệ nhưng đổi `candidate.revision`.
4. Báo cáo cũ có FAIL, sau đó đã quá hạn.

Nêu trạng thái bằng chứng và giải thích vì sao không tự chuyển sang PASS.

<details>
<summary>Đáp án và lập luận bài 3</summary>

Đúng 14×24 giờ còn trong ngưỡng bao hàm. Lùi thêm một mili giây vượt ngưỡng nên UNKNOWN. Thời điểm tương lai cho tuổi âm cũng UNKNOWN; cần sửa nguồn thời gian hoặc báo cáo, không bỏ qua âm bằng cách lấy trị tuyệt đối.

Đổi revision ứng viên làm bằng chứng không khớp cấu hình, nên UNKNOWN. Với fixture có năm cổng cùng revision cũ, cả năm bị ảnh hưởng.

FAIL đã quá hạn cũng chuyển thành chưa đủ cơ sở theo quy tắc ví dụ, không phải đã hết lỗi. Nó giữ phương án ở HOLD nếu không có điều kiện loại khác. Nhóm cần xem lại nguyên nhân và có bằng chứng mới; lịch sử thất bại không được xóa khỏi lập luận.

</details>

### Bài 4. Điểm hoàn hảo có cứu được thiếu bằng chứng không?

Tạo một bản sao của `native-web`, đặt mọi điểm thành 5. Xét hai ca riêng:

- Ca A: một cổng hợp lệ là FAIL, một cổng khác là UNKNOWN.
- Ca B: không có FAIL, một cổng UNKNOWN, ngày công là 5,01 trong giới hạn 5.

Nêu trạng thái, người thắng nếu chỉ có ứng viên đó và điều cần làm tiếp theo.

<details>
<summary>Đáp án và lập luận bài 4</summary>

Cả hai ca đều REJECT. Ca A có FAIL hợp lệ; ca B vượt ngân sách ngày công. FAIL/điều kiện vượt ngân sách ưu tiên hơn UNKNOWN và điểm 100.

Nếu chỉ có ứng viên đó, `decide` trả `NO_SELECTION` và `winner = null`. Cần xử lý yêu cầu không đáp ứng hoặc đổi phạm vi có chủ đích rồi xác minh lại, không chỉ tăng trọng số một cột khác. Nếu không có FAIL hay vượt ngân sách mà chỉ UNKNOWN thì là HOLD, vẫn chưa được chọn.

</details>

### Bài 5. Phân biệt transport và tính tương thích

Một thành viên nói: “Client có WebSocket và server cũng có WebSocket nên chắc kết nối được; không cần biết package của hai bên.”

1. Chỉ ra phần nào của kết luận bị thiếu.
2. Dùng ví dụ UTP trong bài để giải thích mà không khẳng định mọi framework đều có cùng giới hạn.
3. Liệt kê ba bằng chứng cần có để đóng cổng `platform` và `version` cho dự án.

<details>
<summary>Đáp án và lập luận bài 5</summary>

WebSocket không tự thống nhất định dạng và giao thức ứng dụng. Với ví dụ UTP ở mục 5.2, phải kiểm tra đúng cặp đầu cuối, không chỉ nhìn tên transport. Không mở rộng giới hạn của tổ hợp đó thành quy tắc cho mọi thư viện khác.

Ba nhóm bằng chứng phù hợp: bản engine/package/transport của hai phía; đặc tả hoặc cam kết tương thích giao thức ứng dụng; kết quả trên bản build và trình duyệt mục tiêu với trạng thái ban đầu, cập nhật, kết thúc phiên theo yêu cầu. Nếu yêu cầu còn có backend/cấu hình bảo mật thì chúng cũng phải nằm trong phạm vi ghi nhận.

Bài này chỉ kiểm tra lập luận và đối chiếu tài liệu, không thực hiện kết nối.

</details>

### Bài 6. Đổi phạm vi có trách nhiệm

Sau thảo luận, nhóm muốn bỏ Web, chỉ giữ Windows, nhưng tăng tối đa từ 4 lên 8 client.

1. Có thể dùng nguyên các cổng PASS từ hồ sơ cũ không?
2. `native-only` có tự được chọn vì không còn yêu cầu Web không?
3. Bước đánh giá nào cần làm trước khi chấm lại?
4. Vì sao “bỏ một nền tảng nên chắc đơn giản hơn” chưa đủ?

<details>
<summary>Đáp án và lập luận bài 6</summary>

Phải tạo revision yêu cầu mới. Các bằng chứng gắn với revision cũ không tự động có hiệu lực; có thể tận dụng báo cáo gốc làm tài liệu tham khảo, nhưng cần người chịu trách nhiệm xác nhận phạm vi còn áp dụng.

`native-only` không tự được chọn. Cổng nền tảng cần được đánh giá theo phạm vi mới, các cổng còn lại vẫn phải đạt. Ở N=8, mô hình hiện tại vượt cả hai ngân sách nên phải xem lại thiết kế/giới hạn trước khi chọn bằng điểm.

Bỏ Web có thể giảm một rủi ro tương thích, nhưng tăng số người làm thay đổi tài nguyên và trải nghiệm. Cần xét từng thay đổi, không gộp thành cảm giác “dễ hơn”. Khi chưa có bằng chứng mới, kết luận hợp lệ là chưa đủ cơ sở.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn nhưng nêu điều kiện, không chỉ ghi “có” hoặc “không”.

1. Vì sao transport không quyết định bên có thẩm quyền?
2. PASS khác UNKNOWN ở điều gì quan trọng nhất?
3. Tại sao một demo trong editor không đủ đóng cổng nền tảng?
4. Tại sao trạng thái hiện tại không thay thế mọi thông báo sự kiện?
5. Một phương án 100 điểm nhưng HOLD có được vượt một phương án 77 điểm ELIGIBLE không?
6. Egress 345.600 bit/giây trong ví dụ là phía nào và là số đo hay ước lượng?
7. Vì sao revision mới khiến bằng chứng cũ phải được xét lại?
8. Ba điều nào phải tách khi nói “miễn phí và có hỗ trợ”?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Transport chuyển dữ liệu; thiết kế luật xác định bên nào chấp nhận lệnh và tạo kết quả cuối. Có thể dùng cùng một transport cho các mô hình thẩm quyền khác nhau.
2. PASS có căn cứ hợp lệ đúng phạm vi; UNKNOWN chưa đủ căn cứ, dù có thể phương án thực tế sẽ đáp ứng.
3. Mục tiêu xuất bản có giới hạn API, backend, môi trường và cấu hình riêng. Cần bằng chứng ở bản build đích đã ghi.
4. Trạng thái trả lời “hiện là gì”; một thay đổi xảy ra rồi biến mất giữa hai lần đồng bộ có thể không hiện như một chuỗi sự kiện. Phải thiết kế ngữ nghĩa cần quan sát.
5. Không. Chỉ ELIGIBLE được xét chọn. Nếu ứng viên 77 là ứng viên đủ điều kiện duy nhất trong fixture thì nó có thể được đề xuất tạm thời; HOLD vẫn chờ.
6. Tổng server gửi tới bốn client trong mô hình giả định, không phải throughput đo của thư viện.
7. Kết quả được xác nhận cho một cấu hình/yêu cầu cụ thể. Đổi phạm vi làm mất căn cứ áp dụng tự động; kiểm tra lại có thể tái dùng một phần bằng chứng nếu được xác nhận.
8. Giấy phép mã nguồn, cam kết hỗ trợ và điều kiện/chi phí dịch vụ là ba nhóm riêng. Không suy từ một nhóm sang hai nhóm còn lại.

</details>

## Checklist nghiệm thu

- [ ] Mục tiêu trải nghiệm của buổi chơi thử được viết thành một câu hỏi.
- [ ] Đã ghi engine, package, transport, nền tảng và bản build cần kiểm chứng.
- [ ] Đã xác định bên có thẩm quyền và phân biệt lệnh với trạng thái.
- [ ] Có tiêu chí cho trạng thái ban đầu, rời phiên và tham gia lại/bắt đầu lại đúng cam kết.
- [ ] Mỗi cổng bắt buộc có PASS/FAIL/UNKNOWN, phạm vi, thời điểm và bằng chứng.
- [ ] Đã kiểm tra thông tin tương thích bằng tài liệu chính thức đúng phiên bản.
- [ ] Không dùng số sao, lời quảng bá hay một clip demo thay bằng chứng.
- [ ] Băng thông ghi rõ byte/bit, phía đo, số người nhận và phần còn bỏ ngỏ.
- [ ] Ngân sách có cả ngày công và phần công việc nhóm phải tự làm.
- [ ] Giấy phép, hỗ trợ và dịch vụ được xem xét riêng, không có kết luận pháp lý tự suy.
- [ ] Trọng số tổng 100, điểm có lý do và không che lấp điều kiện bắt buộc.
- [ ] Đã định nghĩa làm gì khi không có ứng viên đủ điều kiện hoặc điểm sát nhau.
- [ ] Bản ghi quyết định phân biệt đề xuất thử nghiệm với chấp nhận triển khai.
- [ ] Có người phụ trách và điều kiện xem xét lại khi yêu cầu/cấu hình thay đổi.

**Kết luận:** chọn thư viện mạng là chọn một cấu hình phục vụ giả thuyết gameplay, không chọn người thắng tuyệt đối. Hãy loại các phương án không đáp ứng ràng buộc, làm rõ điều chưa biết, chấm phần có thể đánh đổi và lưu điều kiện thay đổi quyết định. Một nguyên mẫu tốt tạo ra hiểu biết có thể dùng để đi tiếp, kể cả khi kết luận là chưa nên cam kết với một công nghệ.

## Tài liệu tham khảo

Các nguồn sau được dùng để đối chiếu tính năng/phạm vi tại ngày 17/12/2026. Trước khi đưa một tổ hợp vào dự án, hãy mở đúng nhánh phiên bản tương ứng và lưu mốc bản/commit cần thiết; liên kết có thể thay đổi sau thời điểm này.

1. [Godot 4.5: High-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html): phân biệt lớp API và giới hạn nền tảng; không suy từ native sang Web.
2. [Unity Netcode for GameObjects 2.7](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/index.html): phạm vi package và điều kiện tương thích được công bố cho nhánh đó.
3. [Unity Transport 2.6: Using WebSockets](https://docs.unity3d.com/Packages/com.unity.transport@2.6/manual/websockets.html): kiểm tra đúng cặp đầu cuối và giới hạn dùng với Web.
4. [Mirror: Transports](https://mirror-networking.gitbook.io/docs/manual/transports): chọn transport như một phần của cấu hình, không coi tên framework là giao thức.
5. [Colyseus: State synchronization](https://docs.colyseus.io/state): mô hình trạng thái server/client và tính tương thích schema; tài liệu đã đọc hiển thị v0.18.
6. [Colyseus: LICENSE trong kho chính thức](https://github.com/colyseus/colyseus/blob/master/LICENSE): ví dụ điểm bắt đầu kiểm tra giấy phép, không thay việc đối chiếu bản được phân phối.
