# Xây dựng tài liệu thiết kế ngắn gọn và danh sách tính năng

> **Trọng tâm bài học:** xây dựng một GDD ngắn nối được mục tiêu trải nghiệm, luật chơi, danh sách tính năng và bằng chứng nghiệm thu. **Nguyên tắc cốt lõi:** viết đủ rõ để nhiều người thực hiện cùng một quyết định; chỉ cam kết phạm vi đã chọn cho bản dựng hiện tại, còn ý tưởng mới phải có trạng thái riêng.

## Mục tiêu học tập

- Chuyển một ý tưởng game thành bản thiết kế ngắn gồm mục tiêu trải nghiệm, vòng lặp chơi, luật và phạm vi.
- Phân biệt tính năng mà người chơi sử dụng, công việc triển khai và tiêu chí nghiệm thu.
- Viết một danh sách tính năng có mã định danh, mức ưu tiên, phụ thuộc và bằng chứng hoàn thành.
- Phát hiện mâu thuẫn giữa tài liệu, nguyên mẫu và danh sách công việc trước khi mở rộng sản xuất.
- Cập nhật thiết kế theo kết quả chơi thử mà vẫn giữ được dấu vết quyết định.

## 1. Tài liệu cần giúp nhóm trả lời điều gì?

Một ý tưởng như “game giao thư dễ thương, chơi nhanh, phù hợp người mới” tạo được hình dung ban đầu nhưng chưa đủ để triển khai. Người lập trình chưa biết di chuyển liên tục hay theo ô; người vẽ chưa biết nhìn từ trên xuống hay nhìn ngang; người kiểm thử chưa có điều kiện thắng. Nếu mỗi người tự điền phần thiếu theo suy nghĩ riêng, nhóm có thể hoàn thành nhiều công việc mà vẫn không tạo ra cùng một trò chơi.

**Tài liệu thiết kế trò chơi**, thường gọi là *Game Design Document* hoặc **GDD**, ghi lại các quyết định liên quan đến trải nghiệm và cách trò chơi vận hành. Với nguyên mẫu nhỏ, một trang tổng quan và một vài bảng ngắn thường dễ sử dụng hơn một tài liệu dài chưa được kiểm chứng. Số trang không phải tiêu chí chất lượng. Một luật quan trọng có thể cần cả bảng tình huống để diễn đạt rõ; phần lịch sử thế giới chưa tác động đến nguyên mẫu có thể chỉ cần một câu hoặc được loại khỏi phạm vi.

Một bản thiết kế hữu ích phải giúp trả lời:

1. Người chơi là ai và bản dựng phục vụ hoàn cảnh chơi nào?
2. Họ làm gì lặp lại, lựa chọn điều gì và nhận phản hồi ra sao?
3. Điều gì tạo thành một lượt chơi hoàn chỉnh, kể cả khi thất bại?
4. Bản dựng này cần chứng minh điều gì, và cố ý chưa làm những gì?
5. Nhóm dựa vào quan sát nào để giữ, sửa hoặc bỏ một quyết định?

Tài liệu không thay cho việc chơi thử. Nó tạo ra một thiết kế có thể hiện thực hóa và một giả thuyết có thể kiểm tra. Khi chơi thử cho kết quả khác dự kiến, cần xem lại cả cách triển khai lẫn giả định thiết kế, thay vì chỉ sửa lời mô tả để coi như đã đạt.

### Phân biệt các loại tài liệu gần nhau

| Thành phần | Câu hỏi chính | Ví dụ trong dự án giao thư |
| --- | --- | --- |
| Ý tưởng ngắn | Trò chơi này có điểm gì đáng thử? | Lập đường đi ngắn để nhặt hai lá thư và giao đến hộp thư |
| GDD | Luật, trải nghiệm, phạm vi và phản hồi cụ thể là gì? | Đi một ô hợp lệ tiêu một bước; đủ thư về hộp thư thì thắng |
| Danh sách tính năng | Những khả năng nào phải có trong bản dựng? | Di chuyển theo ô; nhặt thư; giao thư; chơi lại |
| Danh sách công việc | Cần làm các việc cụ thể nào để tạo ra tính năng? | Viết hàm nhận hướng; tạo biểu tượng thư; thêm kiểm tra biên |
| Thiết kế kỹ thuật | Chia trạng thái, thành phần và giao tiếp ra sao? | Mô hình trạng thái phiên; sự kiện thư được nhặt; giao diện đọc trạng thái |
| Kế hoạch kiểm thử | Dùng dữ kiện nào để xác nhận hành vi và phát hiện lỗi? | Giao đủ thư đúng bước cuối; thử bước ra ngoài lưới; thử nhặt lại thư |

Những phần này có thể nằm trong cùng một tệp ở dự án nhỏ. Dù lưu ở đâu, cần giữ ranh giới ý nghĩa: “người chơi có thể chơi lại một ván mới” là tính năng; “thêm nút và nối sự kiện” là một phần công việc; “khởi tạo lại vị trí, thư và ngân sách bước đúng giá trị đầu” là một tiêu chí kiểm tra.

## 2. Khung GDD ngắn: từ trải nghiệm đến luật có thể kiểm chứng

Một khung khởi đầu phù hợp cho nguyên mẫu có thể gồm các mục sau. Đây là cách tổ chức gợi ý, không phải một chuẩn bắt buộc cho mọi studio hoặc mọi thể loại.

### 2.1. Danh tính bản thiết kế

Ghi tên làm việc của game, mã hoặc phiên bản tài liệu, bản dựng mục tiêu và người chịu trách nhiệm quyết định. Tên làm việc giúp trao đổi, nhưng không cần đầu tư thương hiệu trước khi có vòng chơi.

Nếu tài liệu ghi “bản đồ 5 × 5” còn nguyên mẫu dùng “6 × 6”, người đọc phải nhận ra đó là thay đổi đã chấp thuận hay lỗi triển khai. Vì vậy nên liên kết bản dựng với phiên bản thiết kế, không chỉ ghi “bản mới nhất”.

### 2.2. Mục tiêu trải nghiệm và đối tượng

Thay “game vui và dễ chơi” bằng một hành vi hoặc một trải nghiệm có thể quan sát:

- **Mục tiêu:** người chơi nhìn toàn bộ lưới rồi cân nhắc đường đi trước khi sử dụng ngân sách bước.
- **Đối tượng thử ban đầu:** người dùng bàn phím, đọc được chỉ dẫn tiếng Việt, chưa được giải thích cách giải câu đố.
- **Hoàn cảnh thử:** một người chơi trên máy tính, phiên chơi ngắn, không cần tài khoản hoặc mạng.

Mục tiêu trải nghiệm là ý định thiết kế, chưa phải kết quả nghiên cứu. “Người chơi sẽ lập kế hoạch” cần được kiểm tra; không thể chứng minh chỉ bằng việc chương trình có bộ đếm bước.

### 2.3. Vòng lặp chơi

Viết một chuỗi động từ rõ ràng:

**Quan sát vị trí → chọn hướng → di chuyển hợp lệ → nhận thư hoặc phản hồi → đánh giá số bước còn lại → chọn tiếp hoặc kết thúc.**

Một sơ đồ giúp thấy tài liệu và danh sách tính năng phải nối nhau như thế nào:

```mermaid
flowchart TD
    A["Mục tiêu trải nghiệm"] --> B["Hành động và vòng lặp chơi"]
    B --> C["Luật và trạng thái cần có"]
    C --> D["Danh sách tính năng của bản dựng"]
    D --> E["Tiêu chí nghiệm thu và phụ thuộc"]
    E --> F["Nguyên mẫu có thể chơi"]
    F --> G["Quan sát chơi thử"]
    G --> H["Quyết định giữ, sửa hoặc cắt"]
    H --> A
    H --> C
    H --> D
```

Sơ đồ không ngụ ý phải hoàn tất toàn bộ tài liệu trước khi làm nguyên mẫu. Có thể viết một lát cắt nhỏ, triển khai, quan sát rồi cập nhật. Điều cần tránh là viết một tính năng ở nhiều nơi với các luật khác nhau mà không có nguồn quyết định thống nhất.

### 2.4. Luật, trạng thái và điều kiện kết thúc

Tối thiểu cần ghi:

- Dữ liệu bắt đầu của một ván.
- Những hành động được chấp nhận và điều kiện chấp nhận.
- Thay đổi trạng thái sau mỗi hành động.
- Các hành động không hợp lệ bị xử lý thế nào.
- Điều kiện thắng, thua, hủy hoặc chơi lại.
- Thứ tự ưu tiên khi hai điều kiện xảy ra ở cùng một bước.

Ví dụ “hết bước thì thua” còn thiếu một tình huống: nếu người chơi giao đủ thư đúng bước cuối, thắng hay thua? Viết rõ thứ tự kiểm tra rẻ hơn sửa nhiều thành phần sau khi mỗi người đã hiểu một cách.

### 2.5. Phạm vi và phần không làm

Phân biệt ba nhóm:

| Nhóm | Cách sử dụng |
| --- | --- |
| Trong bản dựng hiện tại | Có tính năng và tiêu chí hoàn thành cụ thể |
| Ý tưởng có thể xem xét sau | Được lưu để không quên, nhưng không nằm trong cam kết hiện tại |
| Không thuộc định hướng đã chọn | Loại khỏi phương án thiết kế, trừ khi có quyết định thay đổi rõ ràng |

“Không có chơi mạng trong nguyên mẫu” giúp tránh phát sinh hệ thống phòng, đồng bộ, tài khoản và xử lý kết nối. “Sẽ thêm sau” dễ bị hiểu là đã hứa; nếu chưa có quyết định, nên ghi “chưa đánh giá, ngoài phạm vi bản dựng này”.

### 2.6. Hình ảnh, âm thanh và yêu cầu trình bày

Chỉ cần chi tiết đủ cho quyết định hiện tại. Nếu nguyên mẫu kiểm tra đường đi, hình khối tạm có thể đáp ứng nhu cầu. Tuy nhiên vẫn cần phân biệt người chơi, thư, hộp thư và trạng thái kết thúc.

Ghi thông tin phải truyền đạt trước khi chọn hiệu ứng:

- Thư chưa nhặt có ký hiệu khác thư đã nhặt.
- Số thư đã nhặt và bước còn lại được thể hiện bằng chữ hoặc số, không chỉ bằng màu.
- Khi một bước bị từ chối, phản hồi phải cho biết không có bước nào bị trừ.
- Âm thanh thu thư là lớp bổ sung; tắt âm vẫn hiểu được kết quả.

Không cần quyết định toàn bộ shader, phong cách âm nhạc hay hệ thống animation nếu chúng chưa phục vụ câu hỏi của nguyên mẫu.

## 3. Từ GDD sang danh sách tính năng

Danh sách tính năng phải thể hiện những khả năng mà bản dựng cung cấp, không chỉ liệt kê các danh từ như “nhân vật, UI, âm thanh, bản đồ”. Một người đọc cần biết khả năng nào đã hoạt động và có thể kiểm tra nó như thế nào.

### 3.1. Viết một hàng tính năng đủ rõ

Một cấu trúc thực dụng:

| Trường | Ý nghĩa |
| --- | --- |
| Mã | Định danh ổn định để trao đổi và liên kết kiểm tra |
| Tên theo hành vi | Người chơi hoặc hệ thống thực hiện được điều gì |
| Lý do | Tính năng phục vụ mục tiêu hoặc luật nào |
| Phạm vi | Bao gồm gì và không bao gồm gì trong bản dựng này |
| Ưu tiên | Cần cho bản dựng hiện tại hay có thể loại bỏ |
| Phụ thuộc | Tính năng hoặc dữ liệu nào phải có trước |
| Tiêu chí nghiệm thu | Các điều kiện quan sát được để chấp nhận |
| Trạng thái và bằng chứng | Đang ở đâu, kiểm tra trên bản dựng nào, kết quả gì |

Không nhất thiết đưa tất cả vào một bảng quá rộng. Có thể giữ bảng chính ngắn, còn tiêu chí chi tiết được đặt dưới đúng mã tính năng.

### 3.2. Một tính năng không đồng nghĩa một công việc

Tính năng `F02: Di chuyển theo ô` có thể cần các công việc:

- Chuyển phím mũi tên thành một trong bốn hướng.
- Kiểm tra tọa độ đích nằm trong lưới.
- Cập nhật vị trí và trừ bước chỉ khi lệnh hợp lệ.
- Cập nhật biểu diễn nhân vật.
- Viết hoặc chạy các ca kiểm tra vị trí biên.

“Đã viết xong hàm di chuyển” chưa chứng minh người chơi di chuyển được theo luật. Tính năng chỉ đạt khi các công việc cần thiết đã tích hợp và tiêu chí được kiểm tra. Ngược lại, không nên tạo một tính năng khổng lồ “gameplay hoàn chỉnh” vì khó biết thiếu phần nào.

Một cách chia phù hợp là mỗi tính năng biểu diễn một kết quả có thể quan sát; các nhiệm vụ bên trong mô tả cách nhóm thực hiện kết quả đó. Kích thước thực tế còn phụ thuộc đội ngũ và rủi ro, không có số giờ chung cho mọi tính năng.

### 3.3. Viết tiêu chí nghiệm thu từ tình huống cụ thể

Cấu trúc **Given–When–Then** có thể đọc là **Cho trước–Khi–Thì**:

> **Cho trước** nhân vật tại `(0,0)`, ván đang chơi và còn 12 bước; **khi** nhận một lệnh đi trái; **thì** vị trí vẫn là `(0,0)`, còn 12 bước, ván vẫn đang chơi và có phản hồi bước không hợp lệ.

Dữ kiện đầu làm phép kiểm tra lặp lại được. Tác động lên vị trí, ngân sách và trạng thái được ghi riêng để tránh kiểm tra mỗi hình ảnh. Cũng cần chỉ ra thứ không được thay đổi.

Tiêu chí tốt thường bao gồm:

- Một đường đi bình thường.
- Một hoặc nhiều biên quan trọng của chính luật đó.
- Những dữ liệu cần giữ nguyên khi lệnh bị từ chối.
- Phản hồi mà người chơi phải nhận được.

Không ghi “không còn lỗi” hoặc “chạy mượt” làm tiêu chí duy nhất. Muốn kiểm tra hiệu năng phải có thiết bị, cảnh thử, phép đo và ngưỡng cụ thể. Chưa xác định được các dữ kiện đó thì ghi là quyết định còn mở, không đánh dấu đã đạt.

### 3.4. Ưu tiên và phụ thuộc là hai thông tin khác nhau

Một tính năng quan trọng có thể phải chờ nền tảng trạng thái. Một tính năng dễ làm không nhất thiết nên làm trước.

Có thể dùng các nhãn ngắn:

- **Bắt buộc cho bản dựng:** thiếu thì không kiểm tra được câu hỏi đã chọn hoặc không hoàn tất vòng chơi.
- **Có thể bỏ khỏi bản dựng:** làm trải nghiệm tốt hơn nhưng thiếu vẫn kiểm tra được mục tiêu.
- **Ngoài phạm vi:** không triển khai trong lần này.

Nếu mọi dòng đều được gắn “bắt buộc”, hãy thử hỏi: *bỏ dòng này thì người thử có còn thực hiện được vòng chơi và cho nhóm biết điều cần học không?* Âm nhạc nền có thể bỏ ở nguyên mẫu đường đi; thông báo hết bước thường không thể bỏ vì người thử sẽ không biết ván đã kết thúc.

Phụ thuộc phải đủ cụ thể để hỗ trợ thứ tự làm việc. `F03` nhặt thư cần `F01` tạo trạng thái và `F02` phát sinh bước di chuyển đã được chấp nhận. Điều đó không yêu cầu chờ mỹ thuật cuối cùng mới viết luật thu thư.

## 4. Sản phẩm mẫu: hồ sơ nguyên mẫu “Bưu tá đảo nhỏ”

Phần này là **ví dụ thiết kế tự xây dựng cho bài học**, không phải sản phẩm đã triển khai hoặc kết quả chơi thử thực tế. Sản phẩm mẫu của bài là một hồ sơ thiết kế và danh sách tính năng có thể bàn giao; chưa yêu cầu chọn engine hay viết game.

### 4.1. GDD ngắn đã điền

| Mục | Quyết định cho bản dựng `P01` |
| --- | --- |
| Tên làm việc | Bưu tá đảo nhỏ |
| Phiên bản thiết kế | `GDD-0.1`, trạng thái đề xuất để triển khai nguyên mẫu |
| Thể loại và góc nhìn | Giải đố đường đi theo ô, góc nhìn từ trên xuống, một người chơi |
| Thiết bị và điều khiển | Máy tính có bàn phím; bốn phím mũi tên; một lần nhấn mới tương ứng một lệnh; không tự lặp khi giữ phím |
| Mục tiêu trải nghiệm | Người chơi quan sát vị trí hai thư và hộp thư, rồi cân nhắc đường đi trong ngân sách bước |
| Câu hỏi cần học | Chỉ dẫn và phản hồi hiện tại có giúp người mới hiểu mình cần lấy đủ hai thư rồi mang đến hộp thư không? |
| Vòng chơi | Quan sát → chọn hướng → di chuyển → cập nhật thư/bước → đánh giá → tiếp tục hoặc kết thúc |
| Dữ liệu màn | Lưới `5 × 5`, tọa độ nguyên `x,y` từ `0` đến `4`; X tăng sang phải, Y tăng xuống dưới; không có tường trong bản dựng này |
| Ban đầu | Nhân vật `(0,0)`; thư A `(2,0)`, thư B `(4,2)`; hộp thư `(0,4)`; ngân sách 12 bước; chưa nhặt thư; trạng thái `playing` |
| Thành công | Đứng tại hộp thư sau khi đã nhặt cả A và B, trong tối đa 12 bước hợp lệ |
| Thất bại | Sau một bước hợp lệ, còn 0 bước nhưng chưa đạt điều kiện thành công |
| Chơi lại | Nút “Chơi lại” sau thắng hoặc thua tạo ván mới với đúng dữ liệu ban đầu |
| Phản hồi bắt buộc | Vị trí; thư chưa nhặt; `Thư: n/2`; `Bước còn: n`; kết quả thắng/thua; phản hồi cho lệnh bị từ chối |
| Tài nguyên | Hình khối tạm kèm ký hiệu người chơi, A, B và hộp thư; không cần tài nguyên cuối cùng hoặc nhạc nền |
| Không làm | Không có chuyển động chéo, chơi mạng, tài khoản, lưu tiến trình, bản đồ ngẫu nhiên, nhiều màn hoặc hệ thống mua bán |

Phần điều khiển trên là quyết định của ví dụ. Không được để hành vi lặp phím tùy vào thiết lập hệ điều hành rồi coi đó là luật ngầm. Nếu sau này muốn giữ phím để tự đi nhiều bước, phải thay thiết kế đầu vào và kiểm tra lại tiêu hao bước.

### 4.2. Bộ luật có mã để tránh diễn giải lại

**R01 — Kiểm tra điều kiện nhận lệnh.** Chỉ nhận lệnh di chuyển khi `phase = playing`. Sau thắng hoặc thua, phím di chuyển không thay đổi vị trí, thư, ngân sách hoặc kết quả.

**R02 — Kiểm tra đích.** Lệnh chỉ đi một ô theo bốn hướng. Nếu ô đích nằm ngoài `[0,4] × [0,4]`, từ chối, không trừ bước. Không có di chuyển chéo hoặc đi nhiều ô trong một lệnh.

**R03 — Áp dụng bước.** Với lệnh hợp lệ, chuyển nhân vật đến ô đích và trừ đúng một bước. Không trừ thêm bước do hoạt ảnh hoặc do cập nhật giao diện.

**R04 — Thu thư.** Nếu ô mới có thư chưa thu, đánh dấu lá thư đó đã thu. Một thư chỉ được tính một lần; đi lại qua ô thư đã thu không tăng số lượng.

**R05 — Kết thúc.** Sau cập nhật vị trí, ngân sách và thư: kiểm tra **thắng trước**, sau đó mới kiểm tra hết bước để xác định thua. Đạt hộp thư với đủ hai thư đúng bước thứ 12 là thắng. Đến hộp thư thiếu thư khi vẫn còn bước thì tiếp tục chơi, không kết thúc sớm.

**R06 — Khởi tạo lại.** Khi chọn chơi lại từ trạng thái kết thúc, khôi phục toàn bộ dữ liệu ban đầu. Vị trí mới nhưng giữ thư đã nhặt từ ván cũ là sai luật.

Các mã `R01–R06` tồn tại để danh sách tính năng và kiểm thử dẫn chiếu đến cùng một nội dung. Không cần sao chép toàn văn sáu luật vào mọi công việc.

### 4.3. Danh sách tính năng của `P01`

Tất cả dòng dưới đây có trạng thái ban đầu **Chưa triển khai**. Các con số và kết quả mong đợi là đặc tả, không phải báo cáo đã kiểm thử.

| Mã | Tính năng và phạm vi | Ưu tiên | Phụ thuộc | Tiêu chí trọng tâm |
| --- | --- | --- | --- | --- |
| F01 | Khởi tạo và hiển thị một ván cố định | Bắt buộc | Không | Đúng lưới, tọa độ, hai thư, hộp thư và 12 bước như GDD |
| F02 | Nhận từng lệnh đi một ô theo bốn hướng | Bắt buộc | F01 | Đúng R01–R03; biên lưới không trừ bước; giữ phím không tự phát sinh thêm lệnh |
| F03 | Thu từng lá thư khi vào ô tương ứng | Bắt buộc | F01, F02 | Đúng R04; hai lá có danh tính riêng; không thu hai lần |
| F04 | Xác định thắng hoặc thua nhất quán | Bắt buộc | F02, F03 | Đúng R05; thắng ở bước cuối; sau kết thúc không sửa dữ liệu ván |
| F05 | Thể hiện mục tiêu, thư, bước và kết quả bằng chữ/ký hiệu | Bắt buộc | F01–F04 | Nội dung phản ánh cùng trạng thái luật; tắt âm và bỏ màu vẫn phân biệt được thông tin chính |
| F06 | Chơi lại sau kết thúc | Bắt buộc | F01, F04, F05 | Đúng R06; không giữ thư, bước hoặc kết quả cũ |
| F07 | Âm báo nhặt thư và kết thúc | Có thể bỏ | F03, F04 | Không thay đổi luật; không phát lặp cho thư đã thu; không là nguồn duy nhất của thông tin |

`F05` là một tính năng vì thông tin phản hồi là đầu ra mà người chơi sử dụng. Tuy nhiên không nên để nó thành “làm đẹp UI”: các số và thông báo cần đúng trước khi thêm hiệu ứng.

`F01–F06` tạo được lát cắt đầu-cuối: bắt đầu, chơi, biết kết quả, chơi lại. Chưa cần `F07` để kiểm tra người thử có hiểu mục tiêu và ngân sách không. Nếu muốn thử phản hồi âm thanh, có thể lập một câu hỏi mới và đưa nó vào phạm vi bản dựng sau.

### 4.4. Một tính năng được tách thành việc như thế nào?

Với `F03`, danh sách công việc gợi ý:

| Công việc | Đầu ra cần tích hợp | Cách biết đã làm đúng |
| --- | --- | --- |
| Lưu hai mã thư A/B cùng vị trí và trạng thái đã thu | Dữ liệu ván có hai thư phân biệt | Có thể truy vấn từng mã, không chỉ một bộ đếm tổng |
| Xử lý thu thư sau bước hợp lệ | Luật cập nhật trạng thái đúng R04 | Vào `(2,0)` lần đầu thu A; lần sau không thêm thư |
| Phát thông tin thay đổi để trình bày | Giao diện và hiệu ứng nhận biết thư nào vừa thu | Biểu tượng và `Thư: n/2` khớp dữ liệu luật |
| Kiểm tra thư sau chơi lại | Dữ liệu của ván mới độc lập | A và B lại chưa thu sau khi khởi tạo lại |

Công việc cuối liên quan cả `F06`; nhóm có thể dẫn chiếu kiểm tra chung thay vì sao chép cùng một nội dung sang nhiều nơi. Phụ thuộc kỹ thuật cần được trao đổi, nhưng không làm thay đổi điều người chơi nhận được từ tính năng.

### 4.5. Bằng chứng nghiệm thu đầu-cuối

Đường đi mẫu: **phải 4 → xuống 2 → trái 4 → xuống 2**. Từng cụm là số lệnh hợp lệ riêng, không phải một thao tác dịch chuyển nhiều ô.

| Mốc | Tổng bước đã dùng | Vị trí | Thư đã thu | Bước còn | Trạng thái mong đợi |
| --- | ---: | --- | --- | ---: | --- |
| Ban đầu | 0 | `(0,0)` | Không | 12 | `playing` |
| Sau phải 2 | 2 | `(2,0)` | A | 10 | `playing` |
| Sau phải thêm 2 | 4 | `(4,0)` | A | 8 | `playing` |
| Sau xuống 2 | 6 | `(4,2)` | A, B | 6 | `playing` |
| Sau trái 4 | 10 | `(0,2)` | A, B | 2 | `playing` |
| Sau xuống 2 | 12 | `(0,4)` | A, B | 0 | `won` |

Đây là đường đi hợp lệ để kiểm tra thắng, không phải chứng cứ rằng người mới tự tìm được lời giải. Câu hỏi về việc hiểu mục tiêu vẫn cần quan sát người thật.

Ba ca biên cần đi kèm:

1. **Bước ra ngoài:** từ trạng thái đầu, đi trái hoặc đi lên. Không thay đổi dữ liệu; vẫn còn 12 bước.
2. **Hết bước khi thiếu mục tiêu:** từ đầu, lặp phải rồi trái sáu lần. Tổng 12 bước hợp lệ, kết thúc ở `(0,0)`, chưa thu thư, `phase = lost`. Không được hiểu sáu cặp là sáu bước.
3. **Đi sau kết thúc và chơi lại:** sau ca thắng, gửi thêm hướng bất kỳ; dữ liệu phải giữ nguyên. Chọn “Chơi lại”; vị trí `(0,0)`, còn 12 bước, A/B chưa thu, `phase = playing`.

Ghi kết quả thực tế vào bằng chứng của đúng bản dựng khi đã triển khai. Nếu chưa chạy, giữ nhãn “Chưa kiểm tra”; không biến cột “mong đợi” thành “đã đạt”.

### 4.6. Vì sao chọn thiết kế này?

- **Một lưới cố định làm dữ liệu kiểm tra lặp lại được.** Nhóm chưa cần tách vấn đề sinh màn ngẫu nhiên khỏi vấn đề người chơi hiểu mục tiêu.
- **Ngân sách bước thay cho đếm ngược thời gian giúp tập trung vào lập đường đi.** Thời gian thực sẽ đưa thêm áp lực thao tác và thay đổi câu hỏi của nguyên mẫu.
- **Nhặt thư tự động giảm số quyết định đầu vào ban đầu.** Nếu cần thêm phím tương tác, phải giải thích trải nghiệm mới mà phím đó tạo ra, không chỉ thêm vì game khác có.
- **Thắng được xét trước hết bước để không phạt lời giải vừa đủ.** Quy tắc này được nối từ GDD đến `F04` và bảng nghiệm thu, nên ít cơ hội bị diễn giải khác nhau.
- **Một lần nhấn mới tương ứng một lệnh tạo phép thử ổn định.** Đây là lựa chọn của nguyên mẫu, chưa chứng minh nó là điều khiển tốt nhất cho sản phẩm cuối.

## 5. Duy trì tài liệu khi thiết kế thay đổi

Một GDD còn sống không có nghĩa mọi người sửa tùy ý hoặc giữ mọi ý tưởng trong phần phạm vi chính. Cần phân biệt **đề xuất**, **quyết định đã chấp thuận**, **hành vi đã triển khai** và **kết quả đã kiểm tra**.

Giả sử trong buổi chơi thử của ví dụ, nhóm muốn tăng ngân sách từ 12 lên 14 bước. Đây là một thay đổi luật, không phải chỉnh giao diện đơn lẻ. Cần rà ít nhất:

1. Dữ liệu đầu của ván và bản GDD.
2. Tiêu chí `F01`, `F04` cùng các ca hết bước.
3. Nội dung hướng dẫn, bộ đếm và trạng thái chơi lại.
4. Mục tiêu thử: tăng bước nhằm giảm độ khó, hay để kiểm tra người chơi có hiểu luật?
5. Bản dựng và dữ kiện chơi thử nào dùng 12, bản nào dùng 14.

Nếu chỉ đổi bộ đếm hiển thị thành 14 nhưng luật vẫn trừ từ 12, tài liệu mới không giải quyết được mâu thuẫn. Nếu kết luận “người chơi hiểu hơn” sau khi vừa thêm chỉ dẫn vừa đổi số bước, nhóm cũng chưa tách được tác động của hai thay đổi.

Một nhật ký quyết định ngắn có thể dùng:

| Mã | Đề xuất | Lý do và bằng chứng | Trạng thái | Nơi cần cập nhật |
| --- | --- | --- | --- | --- |
| D01 | Thử ngân sách 14 thay 12 | Giả thuyết: cho người mới thêm cơ hội sửa đường; chưa có kết quả so sánh | Chưa chấp thuận | GDD, luật, tiêu chí F01/F04/F06, dữ kiện thử |

Bảng này không thông báo rằng thay đổi đã được thực hiện. Một dòng đề xuất phải giữ trạng thái rõ ràng cho đến khi nhóm quyết định. Khi đã chấp thuận, gắn phiên bản hoặc bản dựng mục tiêu, cập nhật các chỗ liên quan và giữ liên kết tới lý do.

### Một nguồn chuẩn, nhiều góc nhìn

Không cần gom tất cả thành một tài liệu khổng lồ. Có thể giữ luật tại GDD, tính năng trong bảng theo dõi, công việc trong công cụ quản lý dự án và bằng chứng ở báo cáo kiểm thử. Dùng mã ổn định để nối chúng:

`Mục tiêu trải nghiệm → R05 → F04 → ca giao thư ở bước cuối → bản dựng P01 và kết quả thực tế`.

Tránh duy trì hai bản sao đầy đủ của cùng một luật nếu không có cơ chế cập nhật. Một ảnh chụp tài liệu cũng dễ lỗi thời; nếu gửi ảnh để trao đổi, ghi phiên bản hoặc dẫn về nguồn đang dùng.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Viết “vui, mượt, đẹp” thay cho hành vi và phép thử | Người triển khai và người duyệt không có cùng điều kiện đạt | Ghi hành động, dữ kiện đầu, đầu ra, quan sát cần thu |
| Dành nhiều trang cho thế giới truyện nhưng chưa có vòng chơi | Khó dựng nguyên mẫu để kiểm tra giá trị cốt lõi | Đặt vòng chơi, luật, đầu vào và điều kiện kết thúc lên trước |
| Trộn tính năng với nhiệm vụ | Có nhiều việc đã đóng nhưng không rõ người chơi làm được gì | Tách hàng tính năng có nghiệm thu khỏi công việc triển khai |
| Đánh dấu xong khi mã đã viết | Bỏ sót tài nguyên, giao diện, tích hợp và tình huống biên | Xác nhận trên bản dựng theo tiêu chí của tính năng |
| Mọi ý tưởng đều là ưu tiên cao | Phạm vi tăng mà câu hỏi của nguyên mẫu không rõ hơn | Dùng phần ngoài phạm vi và cắt theo mục tiêu thử |
| Đổi luật trong mã mà không cập nhật thiết kế | Kiểm thử theo dữ kiện cũ, nhóm tranh luận về hai phiên bản khác nhau | Gắn thay đổi với mã quyết định, bản dựng và tiêu chí bị ảnh hưởng |

## Bài thực hành

### Bài 1. Biến mô tả mơ hồ thành bản thiết kế ngắn

Ý tưởng đầu vào: “Một game trồng cây thư giãn, chơi bằng chuột, có nhiều cây và phần thưởng hấp dẫn”. Bạn chỉ có thể tạo **một nguyên mẫu trên máy tính**, không có tài khoản hay mạng. Hãy viết bản thiết kế tối đa 300 từ gồm mục tiêu trải nghiệm, vòng chơi, dữ liệu bắt đầu, hai hành động, điều kiện kết thúc hoặc dừng phiên và ba mục ngoài phạm vi. Phải nêu một câu hỏi có thể quan sát khi thử; không được dùng “người chơi thích hay không” làm câu hỏi duy nhất.

### Bài 2. Phân loại và viết lại danh sách

Cho sáu dòng: “UI”, “viết hàm Move”, “người chơi xem được số bước còn lại”, “lưu tiến trình nhiều thiết bị”, “thêm biểu tượng phong bì”, “mỗi lá thư chỉ được nhặt một lần”. Phân loại dòng nào là danh mục quá rộng, công việc, tính năng hoặc luật/tiêu chí. Sau đó viết một hàng tính năng có mã, phạm vi, ưu tiên và hai tiêu chí cho việc thể hiện bước còn lại trong `P01`.

### Bài 3. Đánh giá thay đổi ngân sách bước

Nhóm đề xuất tăng từ 12 lên 14 bước, nhưng chưa chấp thuận. Người lập trình đã gửi bản dựng hiển thị 14, chưa cung cấp bằng chứng luật và chơi lại được cập nhật. Viết một ghi nhận trạng thái không khẳng định tính năng đã đạt; liệt kê bốn phép kiểm tra cần chạy và một điều không thể kết luận từ việc chỉ nhìn bộ đếm.

### Bài 4. Bàn giao một lát cắt nguyên mẫu mới

Nguyên mẫu **“Hai đèn”** chạy cục bộ trên máy tính: có nút A và B, hai đèn ban đầu tắt, ngân sách **4 lần nhấn hợp lệ**. Nhấn một nút đảo trạng thái đúng đèn tương ứng và tiêu một lượt. Khi cả hai đèn bật thì thắng; nếu hết lượt mà chưa đạt mục tiêu thì thua. Kết quả đã chốt không nhận thêm lệnh. Người chơi có thể chơi lại sau kết thúc. Thông tin chính phải đọc được khi tắt âm và không phân biệt màu. Nhóm có ý tưởng thêm âm báo nhưng chưa cần để thử luật.

Nộp một hồ sơ bàn giao gồm: GDD không quá 250 từ; ít nhất bốn hàng tính năng có mã, ưu tiên, phụ thuộc và tiêu chí; hai ca Cho trước–Khi–Thì cho thắng đúng lượt cuối và lệnh đến sau kết thúc; ba mục ngoài phạm vi. Chỉ ghi **kết quả mong đợi**, không đánh dấu đã triển khai hoặc đã kiểm thử. Không cần viết mã game.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một phương án hợp lệ: ban đầu có hai chậu trống, hai hạt và hai lượt tưới; nhấp chọn chậu để gieo hoặc tưới tùy trạng thái; gieo dùng một hạt, tưới dùng một lượt và làm cây chuyển từ mới gieo sang đã lớn. Quan sát cách người mới phân biệt gieo với tưới bằng chỉ dẫn và phản hồi. Phiên nguyên mẫu kết thúc khi cả hai cây đã lớn, có nút chơi lại. Ngoài phạm vi: nhiều loài, cửa hàng, thời gian chờ thực. Quy tắc biên: nhấp chậu đã lớn không đổi trạng thái; chỉ tưới chậu đã gieo; khi thiếu tài nguyên hoặc phiên đã kết thúc, từ chối thao tác và không tiêu thêm tài nguyên. Chơi lại khôi phục hai chậu, hai hạt và hai lượt tưới. Đây chỉ là một thiết kế có thể kiểm tra, không phải khẳng định nó đã tạo cảm giác thư giãn.

**Bài 2.** “UI” là danh mục quá rộng; “viết hàm Move” và “thêm biểu tượng phong bì” là công việc; xem số bước là tính năng; lưu nhiều thiết bị có thể là một nhóm tính năng lớn nhưng đang ngoài phạm vi `P01`; mỗi thư một lần là luật hoặc tiêu chí của F03. Một hàng phù hợp: `F05a`, hiển thị bước còn lại bằng số khi đang chơi và khi kết thúc, bắt buộc, phụ thuộc trạng thái ván và F02/F04. Tiêu chí: bắt đầu hiện 12; từ (0,0) đi phải tới (1,0) thì hiện 11, sau đó đi lên bị từ chối vì ngoài lưới thì vẫn hiện 11. Hiển thị đúng cần khớp dữ liệu luật, không chỉ đổi chữ theo một bộ đếm độc lập.

**Bài 3.** Ghi “đề xuất chưa được chấp thuận; đã quan sát giao diện 14, chưa xác nhận cập nhật luật và khởi tạo lại; chưa nghiệm thu”. Bốn kiểm tra: trạng thái ban đầu thật sự là 14; mỗi bước hợp lệ trừ đúng một; khi hết 14 bước chưa thắng thì thua và không nhận lệnh tiếp; chơi lại tạo lại 14 bước và hai thư chưa thu. Cũng cần ca thắng ở bước cuối theo dữ kiện kiểm tra phù hợp. Chỉ nhìn bộ đếm không cho biết luật bên dưới hoặc trải nghiệm người chơi đã thay đổi đúng ý định.

**Bài 4.** Một GDD ngắn hợp lệ:

> Bản thiết kế đề xuất H01 phục vụ một người dùng chuột trên máy tính, kiểm tra khả năng dự đoán kết quả đảo đèn trong ngân sách hữu hạn. Vòng chơi: đọc trạng thái A/B và lượt → nhấn một nút → đảo đèn tương ứng → giảm lượt → phản hồi → tiếp tục hoặc kết thúc. Đầu ván A/B tắt, còn 4 lượt, đang chơi. Chỉ nhận A/B khi đang chơi; đầu vào khác bị bỏ qua và không trừ lượt. Sau lệnh hợp lệ, xét cả hai bật để thắng trước khi xét hết lượt để thua. Hiển thị chữ A/B, Bật/Tắt, lượt và kết quả; màu hoặc âm thanh chỉ bổ trợ. Sau kết thúc, khóa lệnh đảo đèn; Chơi lại khôi phục cả hai tắt và 4 lượt. Câu hỏi thử: người mới có giải thích được tác động của một lần nhấn vào đèn đang bật không? Không làm: tài khoản/mạng, màn ngẫu nhiên, giới hạn theo đồng hồ.

| Mã | Phạm vi, ưu tiên | Phụ thuộc | Tiêu chí mong đợi |
| --- | --- | --- | --- |
| H01 | Khởi tạo và trình bày trạng thái; bắt buộc | Không | Đầu ván hiển thị A/B Tắt, còn 4, đang chơi; đọc được không cần màu hoặc âm |
| H02 | Nhấn để đảo đúng đèn và trừ lượt; bắt buộc | H01 | Một lần nhấn A khi đang chơi chỉ đảo A và giảm đúng một lượt; lệnh ngoài A/B không đổi dữ liệu |
| H03 | Chốt thắng/thua và khóa lệnh; bắt buộc | H02 | Cả hai bật thì thắng kể cả còn 0; hết lượt mà chưa đủ thì thua; lệnh sau kết thúc không đổi kết quả |
| H04 | Chơi lại sau kết thúc; bắt buộc | H01, H03 | Sau ván kết thúc, chọn Chơi lại tạo A/B Tắt, 4 lượt, đang chơi, không mang dữ liệu ván trước |
| H05 | Âm báo đổi đèn; có thể bỏ | H02 | Nếu bổ sung, âm chỉ phản ánh thao tác đã chấp nhận, tắt âm vẫn biết mọi trạng thái |

**Ca 1, thắng đúng lượt cuối:** Cho trước đã nhấn A, A, A từ đầu, nên A Bật, B Tắt, còn 1 và đang chơi; khi nhấn B; thì cả hai Bật, còn 0, kết quả thắng. Chuỗi này chưa thắng sớm: sau các lệnh trước, hai đèn lần lượt là Bật/Tắt, Tắt/Tắt, Bật/Tắt.

**Ca 2, lệnh sau kết thúc:** Cho trước trạng thái thắng của ca 1; khi nhấn A; thì A/B vẫn Bật, còn 0 và vẫn thắng. Phản hồi không được báo đã đảo đèn. Các điều kiện này là đặc tả chưa chạy; bản dựng và kết quả thực tế chỉ được điền khi đã triển khai và kiểm tra.

Bốn tính năng bắt buộc nối đầu ván–hành động–kết quả–chơi lại thành một lát cắt. Âm báo được tách riêng để có thể cắt mà không mất câu hỏi thử, còn việc dùng chữ bảo vệ yêu cầu đọc trạng thái không phụ thuộc màu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một GDD chỉ dài một trang vẫn có thể chưa đủ để bàn giao, trong khi một tài liệu dài cũng chưa chắc hữu ích?
2. “Người chơi xem được mục tiêu hiện tại” và “viết hàm cập nhật nhãn mục tiêu” khác nhau ở cấp độ nào? Vì sao cần phân biệt chúng?
3. Ưu tiên cao có làm một tính năng hết phụ thuộc vào dữ liệu hoặc tính năng khác không?
4. Khi mọi nhiệm vụ triển khai đã được đóng nhưng chưa thử trên bản dựng tích hợp, có thể đánh dấu tính năng đã nghiệm thu không? Vì sao?
5. Một dòng “ngoài phạm vi bản dựng hiện tại” khác gì với lời hứa “chắc chắn sẽ làm ở bản sau”?
6. Vì sao cột kết quả mong đợi và cột bằng chứng thực tế phải được tách, kể cả khi luật trong GDD rất rõ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Đủ để ra quyết định quan trọng hơn số trang.** Nếu thiếu dữ kiện đầu, luật biên hoặc thứ tự kết thúc, người triển khai vẫn phải đoán. Tài liệu dài có thể chứa nhiều bối cảnh nhưng bỏ trống đúng những quyết định đó; một hồ sơ ngắn rõ luật và phép kiểm tra hữu ích hơn phần mô tả chưa kiểm chứng.
2. **Dòng đầu là kết quả người chơi sử dụng; dòng sau là một việc để tạo ra kết quả ấy.** Hàm có thể đã viết nhưng nhãn chưa nối với trạng thái thật, bị che hoặc không cập nhật sau chơi lại. Vì vậy hàng tính năng cần tiêu chí quan sát được, còn công việc diễn đạt cách thực hiện.
3. **Không.** Ưu tiên nói nên dành nguồn lực cho kết quả nào; phụ thuộc nói cần có điều kiện gì để kết quả hoạt động. Có thể làm bản dữ liệu tối thiểu để kiểm tra sớm tính năng quan trọng, nhưng không được coi phụ thuộc tự biến mất hoặc đánh dấu đã xong khi chưa tích hợp.
4. **Chưa.** Hoàn thành các phần riêng không chứng minh chúng phối hợp đúng. Phải đối chiếu tiêu chí trên đúng bản dựng, bao gồm đường đi bình thường, biên và phản hồi, rồi lưu bằng chứng; nếu chưa chạy thì giữ trạng thái chưa nghiệm thu.
5. **Ngoài phạm vi chỉ xác định phần không làm trong cam kết đang xét.** Nó không phân bổ nguồn lực hay chốt kế hoạch tương lai. Muốn hứa cho bản sau cần quyết định và phạm vi riêng; giữ ý tưởng ở danh sách chờ giúp không biến mong muốn thành cam kết ngầm.
6. **Đặc tả mô tả điều cần xảy ra, bằng chứng cho biết điều đã quan sát.** Luật rõ có thể vẫn bị triển khai sai; ghi hai cột riêng ngăn việc suy từ ý định thành thành tích. Bằng chứng cần gắn bản dựng và điều kiện thử để còn đối chiếu khi thiết kế thay đổi.

</details>

## Checklist nghiệm thu hồ sơ thiết kế

- [ ] Tên, phiên bản thiết kế và bản dựng mục tiêu được ghi rõ, không chỉ dùng nhãn “mới nhất”.
- [ ] Mục tiêu trải nghiệm có câu hỏi thử và đối tượng/bối cảnh chơi để quan sát được.
- [ ] Vòng chơi đi được từ dữ kiện đầu qua hành động tới kết quả và chơi lại hoặc dừng phiên.
- [ ] Luật xác định hành vi cho đầu vào bị từ chối và dữ liệu phải giữ nguyên.
- [ ] Thứ tự thắng/thua tại lượt cuối được chốt nhất quán giữa GDD và tiêu chí.
- [ ] Mỗi hàng tính năng có mã, phạm vi, ưu tiên và kết quả có thể quan sát; không chỉ là tên một công việc.
- [ ] Phụ thuộc giữa các tính năng được ghi riêng với ưu tiên và không tạo vòng chờ chưa giải quyết.
- [ ] Phần không làm hiện tại tách khỏi ý tưởng chờ xem xét, không hứa triển khai tương lai khi chưa quyết định.
- [ ] Phản hồi chính vẫn đọc được khi tắt âm và không phân biệt màu; tài nguyên tạm không che mất thông tin luật.
- [ ] Mọi thay đổi luật được nối tới nơi cần cập nhật, phiên bản và trạng thái chấp thuận.
- [ ] Kết quả mong đợi tách khỏi kết quả thực tế; chỉ có bằng chứng của đúng bản dựng mới dùng để ghi đã nghiệm thu.

## Ghi nhớ

Bắt đầu từ người chơi, vòng chơi và câu hỏi cần kiểm chứng, rồi mới chọn các tính năng phục vụ chúng. Tài liệu ngắn vẫn phải rõ luật, dữ kiện đầu và điều kiện kết thúc. Danh sách tính năng phải nối được với nghiệm thu; danh sách công việc giải thích cách nhóm xây dựng từng khả năng. Khi thiết kế thay đổi, cập nhật cả luật, tiêu chí và bằng chứng theo cùng phiên bản, thay vì chỉ sửa một câu hoặc một nhãn giao diện.

## Tài liệu tham khảo

- [Unity Learn: Planning a game](https://learn.unity.com/pathway/game-development/unit/planning-a-game) — tài liệu chính thức về xác định ý tưởng, lập GDD và tổ chức nền tảng làm việc của dự án.
- [Unity Learn: The real-time production cycle](https://learn.unity.com/course/job-seeker-s-guide-to-learning-unity/tutorial/the-real-time-production-cycle) — đối chiếu vai trò của lập kế hoạch, thiết kế và nguyên mẫu trong các giai đoạn sản xuất.
- [Godot Engine: Your first 2D game](https://docs.godotengine.org/en/stable/getting_started/first_2d_game/) — ví dụ chính thức để học tiếp cách tổ chức một game nhỏ với vòng chơi, điểm, giao diện và kết thúc; không phải mẫu GDD bắt buộc.
