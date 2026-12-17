# Đặt phạm vi bản thử nghiệm và tiêu chí hoàn thành một vòng chơi

> **Trọng tâm:** Trước khi thêm hệ thống vào Unreal Engine, hãy xác định một trải nghiệm nhỏ có thể chơi từ đầu đến cuối, câu hỏi cần kiểm chứng và bằng chứng để quyết định dừng. Một nhân vật đi được trong một màn đẹp chưa chứng minh rằng vòng chơi đã hoàn thành.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một ý tưởng trò chơi rộng thành một giả thuyết kiểm chứng được bằng bản thử nghiệm.
- Viết phạm vi gồm phần bắt buộc, phần có thể hoãn và phần cố ý không làm.
- Mô tả vòng chơi có bắt đầu, tiến triển, thành công, thất bại và chơi lại.
- Ánh xạ phạm vi đó vào một nhóm Blueprint nhỏ trong Unreal Engine.
- Viết tiêu chí nghiệm thu cùng bằng chứng kiểm thử, thay vì đánh giá bằng cảm giác “có vẻ chạy”.

Bài thuộc nền tảng phát triển trò chơi bằng Unreal Engine. Bạn cần biết mở một dự án, đặt Actor vào Level và đọc luồng thực thi Blueprint ở mức cơ bản. Không cần tự xây bộ điều khiển nhân vật hay viết C++ để thực hiện bản thử nghiệm trong bài. Có thể giữ nhân vật và hệ thống di chuyển của Third Person template mà dự án đang dùng.

Tên asset, thời lượng và con số dưới đây là **quyết định thiết kế của tình huống học tập**, không phải giới hạn hay mặc định của Unreal Engine. Giữ nguyên phiên bản UE đã chọn cho dự án; vị trí menu và asset template có thể khác giữa các phiên bản.

## 1. Bản thử nghiệm phải trả lời một câu hỏi

Một ý tưởng như “làm trò chơi khám phá một khu vườn huyền bí” chưa đủ nhỏ để triển khai. Nó có thể kéo theo địa hình lớn, nhiều câu đố, cây kỹ năng, hoạt ảnh riêng, nhạc nền và hệ thống lưu.

Hãy hỏi trước: **Rủi ro nào khiến ý tưởng này có thể không đáng phát triển tiếp?**

Ví dụ, rủi ro hiện tại là người chơi không hiểu mình phải đi đâu sau khi thu thập vật phẩm. Ta cần thử khả năng đọc không gian và phản hồi tiến độ, chưa cần thử hệ thống chế tạo hay chất lượng điện ảnh.

Một giả thuyết phù hợp là:

> Với một bản đồ nhỏ, ba dấu sáng dễ nhận diện và chỉ dẫn ngắn trên HUD, người chơi mới có thể hiểu mục tiêu “thu thập đủ rồi quay về lối ra” mà không cần người hướng dẫn giải thích trong lúc chơi.

Giả thuyết này gợi ra cả thứ cần xây và thứ không cần xây:

| Cần để trả lời câu hỏi | Chưa giúp trả lời câu hỏi |
| --- | --- |
| Một bản đồ có điểm xuất phát và lối ra rõ | Thế giới mở nhiều vùng |
| Ba vật phẩm có phản hồi thu thập | Vật phẩm có độ hiếm và nâng cấp |
| Bộ đếm tiến độ và lời nhắc mục tiêu | Cửa hàng và tiền tệ |
| Điều kiện kết thúc cùng nút chơi lại | Nhiều chương truyện |
| Quan sát một lượt chơi không được chỉ dẫn thêm | Trailer dựng sẵn |

Một thử nghiệm có thể cho kết quả không thuận lợi nhưng vẫn hoàn thành về kỹ thuật. Nếu người chơi liên tục bỏ qua lối ra, dữ liệu đó có giá trị. Không nên kéo dài công việc đến khi mọi người đều thích trò chơi rồi mới tuyên bố thử nghiệm xong.

### 1.1. Phân biệt ba loại sản phẩm

- **Prototype, bản thử nghiệm:** dùng cách rẻ nhất đủ tin cậy để tìm hiểu một rủi ro. Khối hộp và vật liệu đơn giản có thể phù hợp.
- **Vertical slice, lát cắt đại diện:** thể hiện một đoạn nhỏ nhưng tương đối đầy đủ chất lượng và cách kết hợp các hệ thống của sản phẩm dự kiến.
- **Bản phát hành:** cần đáp ứng phạm vi sản phẩm, độ ổn định, nền tảng, hỗ trợ và các điều kiện phân phối đã cam kết.

Bản thử nghiệm trong bài là một prototype chơi được, không phải cam kết đạt chất lượng vertical slice hay sẵn sàng bán. Đặt tên đúng giúp tránh yêu cầu đánh bóng tăng vô hạn.

### 1.2. Vòng chơi khác vòng cập nhật của engine

**Vòng chơi** ở đây là chuỗi trải nghiệm của người chơi: nhận mục tiêu, hành động, nhận phản hồi, đạt kết quả, thử lại.

Nó không phải vòng cập nhật mỗi khung hình của engine. Event Tick có thể hỗ trợ cập nhật thời gian, nhưng có Tick không đồng nghĩa đã có vòng chơi. Ngược lại, phần lớn hành vi của một vòng chơi nhỏ có thể được kích hoạt bằng sự kiện overlap, nhấn nút và chuyển trạng thái.

## 2. Sản phẩm mẫu: bản thử nghiệm “Vườn sáng”

Ta chọn một trò chơi một người, góc nhìn thứ ba, chạy trên Windows với bàn phím và chuột. Nhân vật đi trong một khu vườn blockout khép kín, thu thập ba dấu sáng rồi trở lại vùng lối ra trước khi hết thời gian.

### 2.1. Phiếu phạm vi một trang

```text
Tên bản thử nghiệm: VuonSang_P0
Câu hỏi: Người mới có hiểu chuỗi thu thập -> quay về lối ra không?
Nền tảng kiểm tra: Windows, bàn phím và chuột
Cách dựng: Blueprint; dùng lại di chuyển/camera của Third Person template
Bản đồ: L_GardenPrototype, một khu vực khép kín
Số dấu sáng: đúng 3, có ID lần lượt 1, 2, 3
Giới hạn một lượt: 90 giây thời gian trong game
Bắt đầu: sau khi nhân vật và HUD sẵn sàng
Thành công: vào vùng lối ra với đủ 3 ID khác nhau và chưa hết giờ
Thất bại: thời gian trong game chạm hoặc vượt mốc kết thúc
Chơi lại: nút Chơi lại tải lại đúng L_GardenPrototype
Ngoài phạm vi: online, lưu tiến độ, chiến đấu, chế tạo, bản đồ thứ hai
Bằng chứng bàn giao: build thử nội bộ + phiếu test + ghi nhận quan sát
```

Các dấu sáng là vật thể thu thập lành tính. Không có chiến đấu, đối thủ, sát thương hay cơ chế trang bị.

“Bản đồ nhỏ” được làm rõ bằng một khu vực thử khoảng 60 × 40 mét, có tường bao và sàn kín. Đây là kích thước khởi điểm để bố trí đường đi, không phải thông số đã được chứng minh tối ưu. Nếu đo đạc thấy đường quá dài, có thể sửa layout trước khi khóa phạm vi. Không đổi liên tục cả layout lẫn tốc độ chạy trong cùng một lượt quan sát rồi cố so sánh kết quả.

### 2.2. Hành động và phản hồi tối thiểu

1. Nhân vật di chuyển và xoay camera bằng các điều khiển của template đã chọn.
2. HUD hiện “Thu thập 3 dấu sáng rồi đến lối ra”, tiến độ 0/3 và thời gian còn lại.
3. Đi vào một dấu sáng hợp lệ làm nó biến mất và tiến độ tăng đúng một.
4. Đủ 3/3 đổi chỉ dẫn thành “Đến lối ra”.
5. Đi vào lối ra khi còn thiếu dấu chỉ hiện thông báo còn thiếu; không kết thúc lượt.
6. Đi vào lối ra với đủ dấu và còn giờ chuyển sang thắng.
7. Hết giờ trước khi thắng chuyển sang thua.
8. Màn kết quả hiện đúng nguyên nhân cùng nút Chơi lại.

Thu thập tự động bằng overlap giúp loại bớt một biến số về thao tác tương tác. Nếu cần kiểm chứng nhắm chọn hoặc nhấn phím tương tác, đó là thử nghiệm khác; không thêm nó chỉ vì “game thường có phím E”.

### 2.3. Chọn phần bắt buộc và phần hoãn

| Nhóm | Hạng mục | Quyết định |
| --- | --- | --- |
| Bắt buộc | Di chuyển, camera, sàn và tường có collision | Cần để chơi bình thường |
| Bắt buộc | Ba dấu sáng với ID khác nhau | Cần để xác định tiến độ |
| Bắt buộc | Lối ra và trạng thái khóa theo tiến độ | Cần để kiểm chứng mục tiêu |
| Bắt buộc | Giới hạn 90 giây, thắng, thua, chơi lại | Cần để khép kín lượt |
| Bắt buộc | HUD và thông báo bằng chữ | Cần để hiểu phản hồi |
| Bắt buộc | Build thử chạy ngoài Editor | Cần để kiểm tra sản phẩm bàn giao |
| Có thể hoãn | Đổi màu vòng lối ra khi đủ dấu | Hữu ích nhưng chữ trên HUD đã đủ |
| Có thể hoãn | Một âm thanh nhẹ khi thu thập | Thêm nếu không làm trễ phần bắt buộc |
| Không làm | Niagara phức tạp, cây kỹ năng, kho đồ | Không phục vụ câu hỏi hiện tại |
| Không làm | Online, lưu game, nhiều bản đồ | Làm tăng đáng kể phạm vi kỹ thuật |

“Có thể hoãn” không được ngầm trở thành điều kiện để hoàn thành. Cũng không được cắt HUD hoặc nút chơi lại rồi bù bằng một hiệu ứng đẹp hơn.

### 2.4. Vì sao khóa phạm vi theo cách này?

Bộ thiết kế hoàn chỉnh của P0 gồm phiếu phạm vi trên, bảng luật và bất biến ở mục 3, 12 AC ở mục 4, recipe đầu-cuối ở mục 6 và ma trận 16 ca ở mục 8. Người triển khai dùng cùng một hợp đồng cho bản dựng và nghiệm thu; không coi các dòng mã giả là một dự án Unreal đã chạy.

| Quyết định | Lý do chọn cho câu hỏi P0 | Đánh đổi phải chấp nhận |
| --- | --- | --- |
| Một map, một người, ba dấu và một lối ra | Giữ quan sát tập trung vào chuỗi thu thập rồi quay về, thay vì học nhiều hệ thống | Chưa kiểm chứng được nhiều màn, chơi hợp tác hay giữ chân lâu dài |
| Tập ID do GameMode sở hữu, HUD chỉ đọc | Phân biệt vật phẩm hợp lệ với số lần overlap, giữ một nguồn tiến độ | Phải kiểm tra map có đủ ba ID; chặn ID lặp không tạo ra ID còn thiếu |
| Một Deadline theo thời gian trong game cho mọi hành động | Phân xử nhất quán giữa callback đồng hồ và overlap, kể cả đúng hạn | Pause hoặc time dilation sẽ ảnh hưởng thời lượng; muốn giờ thực phải đổi nguồn đồng hồ và test |
| Tải lại Level khi chơi lại | Tận dụng vòng đời map để khởi tạo lại Actor và luật, giảm số trạng thái cần reset tay | Không giữ tiến độ qua lượt; phải test lại input, HUD và map trong build đóng gói |

Nhánh biên không được cắt để giữ phạm vi nhỏ: đủ dấu nhưng vào lối ra đúng hạn vẫn Lost; map trùng ID là lỗi cấu hình dù bộ đếm đã chống lặp. Những trường hợp này bảo vệ đúng câu hỏi thử nghiệm, không phải tính năng mở rộng.

## 3. Khóa luật trước khi nối Blueprint

Mỗi chỗ mơ hồ trong luật sẽ trở thành một quyết định kỹ thuật phát sinh. Viết câu trả lời ngắn trước khi triển khai.

### 3.1. Các trạng thái của một lượt

Dùng enum do dự án tự tạo, đặt tên `E_PrototypeRound`:

| Trạng thái | Ý nghĩa | Có nhận thu thập hoặc yêu cầu thắng không? |
| --- | --- | --- |
| Preparing | Đang tạo HUD và chuẩn bị lượt | Không |
| Playing | Người chơi đang thực hiện mục tiêu | Có, sau kiểm tra hạn giờ |
| Won | Đã kết thúc thành công | Không |
| Lost | Đã kết thúc vì hết giờ | Không |

Chơi lại tải lại Level thay vì sửa tại chỗ toàn bộ Actor. Lượt mới đi qua Preparing rồi Playing. Có thể dùng cờ `bTravelRequested` trên giao diện để ngăn nhấn nút tải map nhiều lần; không cần thêm một hệ thống trạng thái phức tạp cho việc này.

Enum trên là quy ước của bài, **không phải** các match state có sẵn của `AGameMode`. Bản thử nghiệm có thể dùng Blueprint kế thừa `GameModeBase` rồi quản lý enum riêng. Tài liệu Epic phân biệt vai trò luật chơi của GameMode và dữ liệu trạng thái chia sẻ của GameState. Với bài một người này, giữ luật ở một GameMode nhỏ là lựa chọn có chủ đích; không suy ra rằng cách truy cập trực tiếp ấy dùng nguyên xi cho multiplayer. [Game Mode and Game State](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine).

```mermaid
flowchart TD
    A["Mở L_GardenPrototype"] --> B["Preparing: tạo nhân vật và HUD"]
    B --> C["Playing: 0/3, mốc kết thúc = thời điểm bắt đầu + 90"]
    C --> D{"Nhận sự kiện chơi"}
    D --> E{"Đã chạm hạn giờ?"}
    E -- Có --> L["Lost: khóa thay đổi tiến độ"]
    E -- Không --> F{"Thu thập hay vào lối ra?"}
    F -- Thu thập --> G["Nhận ID mới hợp lệ, cập nhật HUD"]
    G --> D
    F -- Lối ra --> H{"Đủ 3 ID?"}
    H -- Không --> I["Báo còn thiếu"]
    I --> D
    H -- Có --> W["Won: khóa thay đổi tiến độ"]
    W --> R["Hiện kết quả và nút Chơi lại"]
    L --> R
    R --> A
```

Sơ đồ biểu diễn luật, không phải một vòng lặp Blueprint chạy liên tục không nhường khung hình. Đồng hồ được kiểm tra định kỳ; sự kiện thu thập hoặc vào lối ra cũng kiểm tra hạn giờ trước khi thay đổi dữ liệu.

### 3.2. Bảng luật cần chốt

| Tình huống | Luật của bản thử nghiệm |
| --- | --- |
| Thu thập đủ dấu nhưng chưa tới lối ra | Lượt vẫn tiếp tục, đồng hồ vẫn chạy |
| Chạm cùng một dấu nhiều lần | Tối đa một lần được tính |
| Hai Actor dùng trùng một ID | Không được tính thành hai dấu khác nhau; cấu hình map phải sửa |
| Vào lối ra khi mới có 2/3 | Không thắng; hiện “Còn thiếu 1 dấu sáng” |
| Có đủ dấu sau khi từng vào lối ra sớm | Cần quay lại và đi vào vùng lối ra lần nữa |
| Vào lối ra đúng mốc hết giờ | Thua, vì chỉ thắng khi thời điểm kiểm tra nhỏ hơn mốc kết thúc |
| Có sự kiện sau khi Won hoặc Lost | Bỏ qua; không đổi kết quả hoặc tăng tiến độ |
| Nhấn Chơi lại | Tải map mới, tiến độ 0/3, dấu xuất hiện lại, thời gian đủ 90 giây |
| Muốn tạm dừng hoặc làm chậm thời gian | Ngoài phạm vi P0; không thêm các thao tác này |
| Vô tình mở một map khác trong Editor | Không dùng lượt đó làm bằng chứng nghiệm thu P0 |

Luật vào lại lối ra được chọn để giữ triển khai bằng sự kiện đơn giản. Đặt ba dấu cách xa vùng lối ra, không để dấu cuối có thể nhặt khi đang đứng trong vùng này. Một thiết kế sản phẩm sau có thể tự thắng khi đứng sẵn trong lối ra và vừa đủ điều kiện, nhưng khi đó phải sửa luật và test tương ứng.

### 3.3. Các bất biến cần giữ

Bất biến là điều luôn phải đúng trong mọi diễn biến hợp lệ:

- `CollectedIDs` chỉ chứa các ID thuộc tập `{1, 2, 3}`.
- Tiến độ hiển thị lấy từ số phần tử của tập này, không từ một bộ đếm độc lập ở từng widget.
- Trong Playing, số dấu đã nhận chỉ tăng, không giảm.
- Khi đã Won hoặc Lost, dữ liệu quyết định kết quả không thay đổi nữa.
- Một lần tải map chỉ tạo một lượt đang hoạt động và một HUD chính.
- Kết quả thắng chỉ xuất hiện sau khi vào lối ra đủ điều kiện, không tự xuất hiện ở lần thu thập thứ ba.

Đây là những điểm giúp phát hiện lỗi thiết kế sớm. Ví dụ, “HUD hiện 4/3” không phải lỗi mỹ thuật; đó là bằng chứng dữ liệu tiến độ chưa có chủ sở hữu rõ ràng hoặc chưa chặn đếm lặp.

## 4. Tiêu chí hoàn thành phải quan sát được

Một hạng mục như “làm hệ thống thu thập” chỉ mô tả công việc. Tiêu chí nghiệm thu phải mô tả điều người kiểm tra thấy sau một thao tác cụ thể.

So sánh:

- Mơ hồ: “Thu thập hoạt động tốt.”
- Rõ: “Trong Playing, đi qua dấu ID 1 làm nó biến mất và HUD đổi từ 0/3 thành 1/3. Đi lại qua vị trí cũ không tăng thêm.”

### 4.1. Bộ tiêu chí cho Vườn sáng

| ID | Điều kiện nghiệm thu | Bằng chứng cần lưu |
| --- | --- | --- |
| AC-01 | Mở build thử vào đúng L_GardenPrototype, có nhân vật điều khiển được | Tên build và ảnh khởi đầu |
| AC-02 | Khi bắt đầu, HUD có mục tiêu, 0/3 và thời gian bắt đầu từ 90 | Ảnh đầu lượt hoặc video ngắn |
| AC-03 | Mỗi dấu ID 1, 2, 3 chỉ được tính một lần | Phiếu test từng ID và test lặp |
| AC-04 | Vào lối ra thiếu dấu không thắng, số còn thiếu được thông báo đúng | Phiếu test ở 0/3 và 2/3 |
| AC-05 | Đủ 3/3 chỉ đổi chỉ dẫn; chưa tự kết thúc lượt | Ảnh trước khi vào lối ra |
| AC-06 | Vào lối ra đủ dấu trước hạn giờ cho kết quả thắng duy nhất | Video hoặc mô tả bước tái hiện |
| AC-07 | Không hoàn thành trước hạn giờ cho kết quả thua duy nhất | Phiếu test chờ hết giờ |
| AC-08 | Sau kết thúc, chạm dấu hoặc lối ra không đổi tiến độ/kết quả | Phiếu test sự kiện sau kết thúc |
| AC-09 | Chơi lại sau cả thắng lẫn thua tạo lượt mới sạch | Hai chuỗi test riêng |
| AC-10 | Chơi ba lượt liên tiếp không nhân đôi HUD hoặc giữ dấu đã thu thập | Ghi nhận chuỗi ba lượt |
| AC-11 | Bản đóng gói có cùng luật thu thập, thắng, thua, chơi lại như bản kiểm tra trong Editor | Phiếu test trên build thực tế |
| AC-12 | Có bản ghi quan sát về việc hiểu mục tiêu, kể cả khi giả thuyết không được ủng hộ | Phiếu quan sát, không bịa kết quả |

AC-12 đòi hỏi có dữ liệu, không buộc người chơi phải đánh giá tích cực. Không dùng ba người tham gia để kết luận thống kê cho toàn bộ thị trường.

### 4.2. Định nghĩa “xong” của một bản thử nghiệm

Trong tình huống này, bản thử nghiệm xong khi:

1. Phạm vi P0 và các luật đã được ghi rõ.
2. Các tiêu chí kỹ thuật bắt buộc đều có kết quả PASS trên build chỉ định.
3. Không còn lỗi ngăn bắt đầu, hoàn thành, hiểu kết quả hoặc chơi lại.
4. Có lượt quan sát đủ để trả lời sơ bộ câu hỏi ban đầu.
5. Có quyết định tiếp theo: giữ giả thuyết để thử sâu hơn, sửa chỉ dẫn/layout, hoặc dừng hướng này.

Không đồng nhất “xong bản thử nghiệm” với “hoàn thành toàn bộ trò chơi”. Cũng không coi video đi đúng đường duy nhất là đủ nếu chưa thử nhánh hết giờ và chơi lại.

### 4.3. Tiêu chí chức năng và chất lượng thử nghiệm

Một game có thể đúng luật nhưng vẫn khó kiểm chứng:

- Chữ nhỏ khiến người chơi không thấy mục tiêu.
- Chỉ đổi màu lối ra khiến người chơi không phân biệt được trạng thái.
- Nhân vật kẹt ở một góc nên không tiếp cận đủ vật phẩm.
- Bản build giật mạnh nên quan sát bị chi phối bởi lỗi chạy.
- Người hướng dẫn liên tục chỉ chỗ cần đi, làm mất giá trị dữ liệu.

Do đó, chất lượng tối thiểu phải phục vụ việc đọc mục tiêu và thao tác. Chưa cần vật liệu đẹp, nhưng cần chữ dễ đọc, đường đi thông và phản hồi rõ. Không tự đặt tuyên bố “60 FPS trên mọi máy”. Nếu cần ngưỡng hiệu năng, phải ghi máy kiểm tra, độ phân giải, cấu hình hình ảnh, cách đo và giới hạn đã thống nhất.

## 5. Ánh xạ phạm vi vào Unreal Engine

### 5.1. Nhóm asset tối thiểu

| Asset đề xuất | Vai trò trong P0 | Không nên nhận thêm |
| --- | --- | --- |
| `L_GardenPrototype` | Sàn, tường, PlayerStart, ba dấu, một lối ra | Logic tiến độ rải trong Level Blueprint |
| `BP_GardenCharacter` | Di chuyển và camera, giữ từ template hoặc bản sao phù hợp | Quyết định thắng/thua |
| `BP_GardenGameMode` | Luật lượt, ID đã nhận, hạn giờ, kết quả | Trang trí Level và hiệu ứng điện ảnh |
| `BP_GardenPlayerController` | Tạo HUD, kết nối UI, đổi chế độ input | Một bản tiến độ riêng |
| `BP_LightToken` | Mesh, vùng overlap, ID, yêu cầu thu thập | Tự cộng điểm không qua luật |
| `BP_GardenExit` | Vùng overlap, gửi yêu cầu vào lối ra | Tự quyết định thắng chỉ từ màu vật liệu |
| `WBP_GardenHUD` | Mục tiêu, số dấu, thời gian, kết quả, nút chơi lại | Quyết định ID nào hợp lệ |
| `E_PrototypeRound` | Preparing, Playing, Won, Lost | Match state mặc định của engine |

Tên và cách chia này là phương án mẫu, không phải cấu trúc bắt buộc cho mọi game. Với prototype rất ngắn, có thể gộp giao diện và điều phối khác đi; vẫn phải chỉ rõ ai sở hữu luật và tránh hai nguồn dữ liệu trái nhau.

Đặt `BP_GardenGameMode` làm GameMode của map hoặc mặc định dự án, rồi kiểm tra thiết lập hiệu lực. Một map có override riêng có thể khiến bạn sửa đúng Blueprint nhưng chạy nhầm GameMode. Tài liệu Epic mô tả cả cấu hình mặc định và override theo map. [Setting Up a Game Mode](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine).

### 5.2. Dữ liệu thuộc về một chủ sở hữu

Trong `BP_GardenGameMode`, tạo các biến mẫu:

| Biến | Kiểu khái niệm | Giá trị hoặc ý nghĩa |
| --- | --- | --- |
| `RoundState` | E_PrototypeRound | Preparing ban đầu |
| `AllowedIDs` | Set of Integer | 1, 2, 3 |
| `CollectedIDs` | Set of Integer | Rỗng ở lượt mới |
| `RoundDuration` | Real | 90.0 giây |
| `Deadline` | Real | Mốc thời gian kết thúc |
| `RoundClockHandle` | Timer Handle | Handle của cập nhật đồng hồ |
| `RoundUI` | Tham chiếu WBP_GardenHUD | Giao diện được PlayerController cung cấp |

Số cần thu thập lấy từ kích thước `AllowedIDs`. Nếu sau này đổi số lượng, cấu hình map và bộ test vẫn phải đổi cùng; chỉ sửa chữ “3” trên HUD không phải thay đổi phạm vi hoàn chỉnh.

Trong `BP_LightToken`, dùng `TokenID` dạng Integer và `bConsumed` dạng Boolean. Bật khả năng cấu hình ID cho từng instance trong map, rồi kiểm tra đủ ba ID khác nhau. Static Mesh dùng để nhìn; Sphere Collision dùng để nhận overlap với nhân vật. Lọc `Other Actor` đúng nhân vật của P0, không coi camera hoặc một Actor bất kỳ là người thu thập.

### 5.3. Đồng hồ là dữ liệu luật, không phải số trên màn hình

Không giảm biến “giây còn lại” bằng 1 mỗi khi widget nhận một callback rồi dùng số đó quyết định thắng. Lịch gọi callback có thể không trùng chính xác với thời điểm hành động.

Trong P0, chọn một mốc:

```text
StartTime = Get Game Time in Seconds
Deadline = StartTime + RoundDuration
Remaining = Max(0, Deadline - Now)
```

`Get Game Time in Seconds` dừng khi game bị pause và chịu ảnh hưởng của time dilation. Vì thế ví dụ này nói rõ “90 giây thời gian trong game”, không gọi đó là đồng hồ thời gian thực độc lập. P0 không có chức năng pause hoặc slow motion cho người chơi. Nếu muốn giới hạn theo đồng hồ thực, phải chọn nguồn thời gian và sửa cả luật kiểm thử. [UKismetSystemLibrary](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary?application_version=5.5).

Có thể dùng `Set Timer by Event` với chu kỳ 0.1 giây, Looping bật, để gọi cập nhật HUD và kiểm tra hết giờ. Lưu Return Value vào `RoundClockHandle`. Không dùng 0.1 giây như một cam kết timer chính xác tuyệt đối; hành động thu thập và vào lối ra vẫn phải tự kiểm tra `Now >= Deadline`. Khi kết thúc, dọn timer theo handle. [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine), [Clear and Invalidate Timer by Handle](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle).

HUD có thể làm tròn lên số giây để hiển thị, nhưng luật dùng giá trị Real chưa làm tròn. Hiển thị “1” không cho phép người chơi thắng nếu tại thời điểm xử lý, mốc hạn đã bị chạm.

## 6. Recipe triển khai một vòng chơi kín

Phần dưới là **mã giả sát với luồng Blueprint**, không phải C++, không phải node có sẵn để dán chạy. Các tên như `BeginRound`, `TryCollect` và `ShowResult` là hàm hoặc custom event bạn tự tạo. Cần tạo biến, pin trả về và tham chiếu tương ứng trong dự án.

### 6.1. Dựng đường chơi trước

1. Tạo và lưu `L_GardenPrototype`.
2. Đặt sàn, tường bao và PlayerStart; đảm bảo nhân vật không rơi ra ngoài hoặc kẹt tại điểm sinh.
3. Đặt ba dấu ở ba vị trí dễ tiếp cận với ID 1, 2, 3; tránh nằm ngay trên điểm sinh.
4. Đặt vùng lối ra nhìn thấy từ khu vực bắt đầu, nhưng không chồng lên dấu.
5. Thêm chữ nhận diện lối ra và một chỉ dẫn ngắn trên HUD.
6. Kiểm tra đường đi từ điểm sinh tới cả ba dấu rồi về lối ra bằng chính nhân vật.

Chưa cần làm hoạt ảnh cửa. Lối ra ở P0 là một vùng nhận điều kiện, không phải cánh cửa vật lý cần đồng bộ collision và Timeline.

### 6.2. Chuẩn bị HUD rồi mới bắt đầu đồng hồ

Trong PlayerController, khi bắt đầu lượt mới:

- Lấy GameMode hiện tại và kiểm tra cast sang `BP_GardenGameMode`.
- Tạo đúng một `WBP_GardenHUD`, thêm vào viewport và truyền tham chiếu cho GameMode.
- Đặt chế độ input chơi và ẩn con trỏ cho phần điều khiển nhân vật.
- Gọi `BeginRound` sau khi HUD cùng nhân vật cần thiết đã hợp lệ.

Không dựa vào giả định “BeginPlay của mọi Actor luôn theo thứ tự tôi nhìn thấy trong Outliner”. Nếu một tham chiếu bắt buộc chưa hợp lệ, ghi nhận lỗi chuẩn bị và không cho lượt chạy với đồng hồ ẩn.

```text
BeginRound(UI):
    if RoundState != Preparing: return
    if UI is not valid: báo lỗi chuẩn bị; return
    if RoundDuration <= 0: báo lỗi cấu hình; return

    RoundUI = UI
    CollectedIDs = empty set
    Deadline = GetGameTimeInSeconds() + RoundDuration
    RoundState = Playing

    RoundUI.ShowObjective("Thu thập 3 dấu sáng rồi đến lối ra")
    RoundUI.ShowProgress(0, size(AllowedIDs))
    RoundUI.ShowRemaining(RoundDuration)
    bắt đầu timer cập nhật, lưu RoundClockHandle
```

Các hàm `ShowObjective`, `ShowProgress` và `ShowRemaining` chỉ cập nhật thành phần UI. Chúng không tự tìm toàn bộ dấu trong map hoặc tự quyết định kết quả.

### 6.3. Kiểm tra thời gian dùng chung

Tạo hàm `CheckExpired(Now)` trả Boolean. Hàm này có thể kết thúc lượt, vì vậy không đánh dấu như một hàm pure chỉ đọc dữ liệu.

```text
CheckExpired(Now) -> Expired:
    if RoundState != Playing:
        return true
    if Now >= Deadline:
        FinishRound(Lost)
        return true
    return false

OnRoundClock:
    if RoundState != Playing: return
    Now = GetGameTimeInSeconds()
    if CheckExpired(Now): return
    RoundUI.ShowRemaining(Max(0, Deadline - Now))
```

Ở đây giá trị true cũng được dùng để báo “không còn được xử lý hành động”. Có thể đặt tên rõ hơn là `IsActionBlockedByRoundOrTime` nếu nhóm thấy `CheckExpired` dễ gây hiểu nhầm. Điều quan trọng là thống nhất một hợp đồng, không tạo ba cách so sánh thời gian ở ba Actor.

### 6.4. Thu thập có kiểm soát và không đếm lặp

Tạo `TryCollect(TokenID)` trả Boolean `Accepted` trên GameMode:

```text
TryCollect(TokenID) -> Accepted:
    if RoundState != Playing: return false
    Now = GetGameTimeInSeconds()
    if CheckExpired(Now): return false
    if TokenID not in AllowedIDs: return false
    if TokenID in CollectedIDs: return false

    add TokenID to CollectedIDs
    RoundUI.ShowProgress(size(CollectedIDs), size(AllowedIDs))

    if size(CollectedIDs) == size(AllowedIDs):
        RoundUI.ShowObjective("Đủ dấu sáng. Hãy đến lối ra.")
    return true
```

Trong `BP_LightToken`:

```text
OnComponentBeginOverlap(OtherActor):
    if bConsumed: return
    if OtherActor không phải nhân vật P0: return
    lấy và kiểm tra BP_GardenGameMode
    Accepted = GameMode.TryCollect(TokenID)

    if Accepted:
        bConsumed = true
        tắt collision của vùng thu thập
        ẩn mesh hoặc Destroy Actor
```

Đặt `bConsumed` trước khi chạy hiệu ứng bổ sung để các sự kiện phát sinh không kích hoạt lần nhận thứ hai. Tập ID ở GameMode còn bảo vệ khỏi cấu hình hai Actor trùng ID. Tuy vậy, việc chặn đếm lặp **không tự sửa map**: nếu thiếu ID 3, người chơi vẫn không thể thắng. Cần kiểm tra cấu hình map như một bước riêng.

Không thêm kiểm tra “còn vật phẩm nào trong Level” để suy ra chiến thắng. Thắng cần vào lối ra, còn vật phẩm biến mất có thể do một lỗi khác.

### 6.5. Kết thúc chỉ qua một cổng

Trong vùng lối ra, lọc nhân vật rồi gọi `TryExit`. Đừng đặt logic thắng trực tiếp trên widget hoặc vật liệu lối ra.

```text
TryExit:
    if RoundState != Playing: return
    Now = GetGameTimeInSeconds()
    if CheckExpired(Now): return

    Missing = size(AllowedIDs) - size(CollectedIDs)
    if Missing > 0:
        RoundUI.ShowHint("Còn thiếu " + Missing + " dấu sáng")
        return

    FinishRound(Won)

FinishRound(Result):
    if RoundState != Playing: return
    if Result không phải Won và không phải Lost: return

    RoundState = Result
    ClearAndInvalidateTimerByHandle(RoundClockHandle)
    chụp tiến độ và thời gian còn lại để hiển thị kết quả
    nếu Result == Lost: thời gian hiển thị = 0
    khóa điều khiển di chuyển và nhìn của nhân vật P0
    RoundUI.ShowResult(Result)
    PlayerController đổi sang input giao diện và hiện con trỏ
    đặt focus vào nút Chơi lại
```

Dòng đổi trạng thái đứng trước phần hiển thị, nên sự kiện đến sau không ghi lại kết quả. Với hệ thống nhỏ này, không cần pause toàn bộ world để hiện kết quả; trạng thái chặn thay đổi luật và UI giữ quyền tương tác. Nếu chọn pause ở thiết kế khác, phải xử lý riêng input/UI hoạt động khi pause.

Kiểm tra hạn giờ trước kiểm tra đủ dấu tạo ưu tiên rõ: nếu `Now >= Deadline`, kết quả là Lost. Tránh dùng thứ tự callback timer và overlap làm luật thắng thua ngầm.

### 6.6. Chơi lại phải là đường chơi chính thức

Nút Chơi lại thực hiện:

1. Nếu `bTravelRequested` đã true, bỏ qua lần bấm.
2. Đặt cờ này true và vô hiệu hóa nút.
3. Gỡ HUD cũ khỏi viewport.
4. Dùng `Open Level (by Object Reference)` trỏ tới asset `L_GardenPrototype`.
5. Lượt mới tạo HUD mới, khôi phục input chơi và đi lại qua Preparing.

Node mở Level nhận tham chiếu Level; đây không phải lệnh chỉ dành cho Editor. Cấu hình tham chiếu tới map thật và kiểm tra map được đưa vào bản đóng gói. [Open Level (by Object Reference)](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Game/OpenLevel_byObjectReference).

Chọn tải lại Level vì trạng thái của P0 không cần tồn tại qua các lượt. Không đưa `CollectedIDs` vào GameInstance hoặc SaveGame rồi quên xóa khi chơi lại. Reset tại chỗ chỉ hợp lý nếu bạn sẵn sàng liệt kê và khôi phục đủ vị trí nhân vật, dấu, UI, timer, collision và các cờ.

### 6.7. Dấu vết mẫu của một lượt và nhánh biên

Bảng sau là **kết quả suy luận từ hợp đồng**, không phải nhật ký Unreal đã chạy. Dùng nó làm đối chiếu khi triển khai và lưu bằng chứng thực tế riêng. Chọn StartTime = 30.0 nên Deadline = 120.0, đơn vị giây thời gian trong game.

| Sự kiện được xử lý | Trạng thái sau xử lý | Tập ID / đầu ra bắt buộc |
| --- | --- | --- |
| BeginRound sau khi HUD hợp lệ | Playing | Rỗng; 0/3 và 90 giây |
| Nhận ID 1 tại 50.0 | Playing | {1}; 1/3 |
| Nhận lại ID 1 tại 55.0 | Playing | Vẫn {1}; không tăng và không nhận lần hai |
| Nhận ID 2 tại 65.0 rồi ID 3 tại 100.0 | Playing | {1, 2, 3}; đổi chỉ dẫn đến lối ra, chưa thắng |
| TryExit tại 119.9 | Won | Giữ 3/3; hiện một kết quả thắng và Chơi lại |
| Callback đồng hồ hoặc thu thập đến sau Won | Won | Không đổi kết quả hay tập ID |
| Nhấn Chơi lại, tải map, chuẩn bị HUD mới | Playing sau Preparing | Rỗng; đủ ba dấu; Deadline mới bằng thời điểm bắt đầu lượt mới cộng 90 |

**Nhánh thay thế độc lập:** giữ diễn biến đến 3/3, nhưng xử lý TryExit tại 120.0 thay vì 119.9. Kết quả phải là Lost, không Won; sự kiện đến sau không sửa được kết quả đó. Không cộng dồn hai nhánh hoặc dùng lại Deadline = 120.0 cho map mới. Một dòng khớp bảng chỉ trở thành PASS khi có quan sát trên đúng bản dựng.

## 7. Chia công việc theo rủi ro, không theo độ đẹp

Một thứ tự thực hiện hợp lý là tạo một đường chơi hoàn chỉnh thô trước, sau đó mới thêm phản hồi cần thiết.

| Mốc | Đầu ra kiểm tra được | Tại sao làm lúc này? |
| --- | --- | --- |
| M0 | Phiếu phạm vi và bảng luật | Tránh viết các hệ thống không cần |
| M1 | Nhân vật đi từ điểm sinh đến lối ra trên blockout | Phát hiện vấn đề đường đi/collision |
| M2 | Một dấu thử, bộ đếm, thắng, thua, chơi lại | Khép kín luồng trước khi nhân bản nội dung |
| M3 | Đủ ba dấu và luật thời gian thống nhất | Kiểm tra giả thuyết thật của P0 |
| M4 | Build thử chạy được ngoài Editor | Phát hiện rủi ro bàn giao sớm |
| M5 | Test nhánh biên và quan sát người chơi | Tạo bằng chứng cho quyết định |
| M6 | Đóng gói hồ sơ, ghi điều còn tồn tại | Cho người khác tái kiểm tra được |

Tại M2 có thể dùng một cấu hình kiểm tra tạm với một ID để xác nhận đường thắng. Trước khi nghiệm thu P0 phải trả cấu hình chính thức về ba ID và chạy lại đầy đủ. Đừng để cấu hình tạm trở thành bản giao cuối.

### 7.1. Timebox mẫu tám giờ

Đây là dự toán học tập, không phải cam kết mọi máy hoặc mọi người đều làm xong trong tám giờ:

| Việc | Dự toán |
| --- | --- |
| Phiếu phạm vi và luật | 0.5 giờ |
| Blockout, di chuyển, collision | 1 giờ |
| Thu thập, thời gian, kết quả, chơi lại | 2 giờ |
| HUD và chỉ dẫn | 1 giờ |
| Test chức năng và sửa lỗi chặn | 1 giờ |
| Đóng gói, chạy thử | 1 giờ |
| Dự phòng và ghi nhận quan sát | 1.5 giờ |
| Tổng | 8 giờ |

Nếu hết dự phòng mà chưa chạy được build, không thêm Niagara để “tranh thủ làm phần dễ”. Dừng thêm tính năng, giải quyết đường chơi hoặc ghi rõ chưa hoàn thành tiêu chí bàn giao.

### 7.2. Quy tắc nhận yêu cầu mới

Khi có ý tưởng mới, ghi lại câu trả lời cho bốn câu hỏi:

1. Nó kiểm chứng rủi ro nào của P0?
2. Nếu không làm, tiêu chí nghiệm thu nào không thể đánh giá?
3. Nó kéo theo dữ liệu, UI, asset và test mới nào?
4. Đổi lại sẽ bỏ hoặc hoãn hạng mục nào?

Ví dụ “thêm lưu tiến độ” kéo theo dữ liệu tồn tại qua lượt, cách tải, reset và tương thích. P0 đã định nghĩa mỗi lượt độc lập, nên yêu cầu đó bị hoãn chứ không được thêm ngầm.

Ngược lại, phát hiện người chơi không đọc được thông báo còn thiếu là lý do sửa HUD hiện tại, không nhất thiết là mở rộng phạm vi. Phân biệt sửa lỗi đáp ứng tiêu chí với bổ sung khả năng sản phẩm.

## 8. Kiểm thử cả vòng, không chỉ từng Blueprint

### 8.1. Ma trận test thủ công

Mỗi ca dưới đây phải ghi môi trường, phiên bản build, thao tác thực tế và kết quả quan sát. Bảng là kế hoạch test, **không phải kết quả đã chạy**.

| Ca | Chuẩn bị và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Mở build mới, không bấm gì trong vài giây | Đúng map, nhân vật, HUD, thời gian giảm |
| T02 | Chạm ID 1 rồi đi qua vị trí đó lần nữa | 1/3, không lên 2/3 |
| T03 | Thu ID 2 rồi ID 1 rồi ID 3 | Đúng 3/3, không phụ thuộc thứ tự |
| T04 | Vào lối ra ở 0/3 | Không thắng, báo thiếu 3 |
| T05 | Vào lối ra ở 2/3, rời đi, thu dấu cuối rồi quay lại | Chỉ thắng ở lần quay lại hợp lệ |
| T06 | Thu đủ dấu nhưng đứng ngoài lối ra | Tiếp tục Playing cho tới hết giờ |
| T07 | Không thu dấu, chờ hết 90 giây trong game | Lost một lần, thời gian không âm |
| T08 | Thắng rồi bấm Chơi lại | 0/3, ba dấu trở lại, nhân vật điều khiển được |
| T09 | Thua rồi bấm Chơi lại | Cùng trạng thái khởi đầu sạch như T08 |
| T10 | Bấm nhanh nút Chơi lại nhiều lần | Chỉ một yêu cầu tải map có hiệu lực |
| T11 | Chơi liên tiếp ba lượt, gồm cả thắng và thua | Không nhân đôi HUD, không giữ tiến độ cũ |
| T12 | Thu ID không thuộc tập cho phép trong cấu hình test riêng | Không tăng tiến độ; sửa cấu hình trước bàn giao |
| T13 | Đặt hai dấu trùng ID trong cấu hình test riêng | Không đếm hai lần; phát hiện không thể đủ bộ ID |
| T14 | Gọi thử yêu cầu lối ra tại Now bằng Deadline | Lost, không Won |
| T15 | Gọi thử thu thập sau khi kết thúc | Không đổi tập ID hoặc kết quả |
| T16 | Chạy lại T03, T07, T08, T09 trong bản đóng gói | Luật và đường chơi lại vẫn đúng |

T12–T15 là ca kỹ thuật. Không yêu cầu người chơi quan sát phải kích hoạt chúng bằng thao tác gần như bất khả thi. Với T14, có thể tạo một hàm kiểm tra hoặc điểm dừng Blueprint trong bản phát triển để cấp giá trị thời gian xác định, thay vì cố điều khiển tay đúng một khung hình. Không đưa công cụ kiểm tra tạm vào giao diện P0 và không tuyên bố đã có bộ test tự động nếu chưa xây nó.

Sau các ca thay đổi cấu hình, khôi phục bản đồ và các giá trị chính thức trước lượt quan sát. Một ca phát hiện ID trùng là PASS của khả năng chặn đếm lặp, nhưng vẫn là FAIL của cấu hình sản phẩm nếu map bàn giao còn sai.

### 8.2. PIE, Standalone và build đóng gói

PIE thuận tiện để kiểm tra điều khiển, event và biến trong lúc phát triển. SIE phục vụ mô phỏng và quan sát, không thay thế lượt chơi có người điều khiển. Luôn kiểm tra từ PlayerStart chính thức, không chỉ dùng Play From Here ở gần lối ra. [In-Editor Testing](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine).

Chạy được trong Editor chưa chứng minh bản bàn giao chạy đúng. Đối với P0:

- Lưu map và các Blueprint đã sửa, xử lý lỗi compile đang chặn.
- Đặt Game Default Map thành `L_GardenPrototype`, đừng chỉ đặt Editor Startup Map.
- Chọn cấu hình phát triển phù hợp cho build thử nội bộ, không tự gọi đó là bản phát hành thương mại.
- Đóng gói cho Windows theo phiên bản UE và thành phần nền tảng đã cài.
- Khởi chạy từ thư mục đầu ra, thử đầu lượt, thắng, thua và chơi lại.
- Khi bàn giao, giữ nguyên bộ thư mục đóng gói cần thiết; không chỉ gửi riêng một file thực thi.

Epic mô tả packaging là quá trình chuẩn bị ứng dụng chạy ngoài Editor; Game Default Map quyết định map được tải khi bản đóng gói khởi động. Vì vậy mở đúng map trong Editor không đủ thay cho kiểm tra cấu hình khởi động. [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project).

Nếu một nền tảng chưa sẵn toolchain hoặc cấu hình cần thiết, ghi đó là blocker có thể tái hiện. Không xóa yêu cầu build ngoài Editor sau khi gặp lỗi chỉ để biến tiến độ thành hoàn thành.

### 8.3. Phiếu bằng chứng mẫu

```text
Prototype: VuonSang_P0
Build: [điền mã build hoặc mốc phiên bản]
UE: [điền phiên bản thực tế]
Máy / độ phân giải / cấu hình hình ảnh: [điền thực tế]
Ngày kiểm tra: [điền thực tế]
Ca: T08
Chuẩn bị: đạt Won trước hạn giờ
Thao tác: bấm Chơi lại một lần
Mong đợi: map mới, 0/3, 90 giây, ba dấu có mặt, input chơi
Quan sát: [chưa chạy]
Kết quả: NOT RUN
Bằng chứng / lỗi liên quan: [điền sau khi chạy]
```

Dùng NOT RUN hoặc BLOCKED khi chưa chạy được. Không dùng PASS dựa trên việc nhìn thấy node Blueprint có vẻ hợp lý.

## 9. Quan sát để quyết định có làm tiếp hay không

Một buổi quan sát ngắn cho P0 có thể gồm ba người chưa xem bạn dựng map. Đây là mẫu nhỏ để tìm vấn đề, không phải nghiên cứu định lượng chứng minh tỷ lệ thành công.

### 9.1. Cách giữ quan sát có ích

- Dùng cùng một build và cùng lời giới thiệu.
- Chỉ nói rằng họ có thể chơi theo chỉ dẫn trong game; không chỉ vị trí ba dấu.
- Nếu cần giải thích điều khiển cơ bản, dùng cùng một câu cho mọi người và ghi lại.
- Cho tối đa hai lượt của cùng P0; ghi riêng lượt đầu và lượt chơi lại.
- Không sửa map giữa hai người rồi cộng dữ liệu như cùng một phiên bản.
- Sau lượt, hỏi họ nghĩ mục tiêu là gì và điều gì khiến họ biết đã hoàn thành.

Một phiên gồm hai lượt tối đa 90 giây không có nghĩa “ba phút đều là thời gian thực trong vòng”. Còn thời gian tải map, đọc kết quả và trao đổi; ghi rõ bạn đang đo phần nào.

### 9.2. Những điều nên ghi nhận

| Quan sát | Giúp trả lời điều gì? |
| --- | --- |
| Người chơi diễn đạt đúng mục tiêu sau khi đọc HUD | Chỉ dẫn ban đầu có rõ không? |
| Thời điểm thu dấu đầu | Người chơi có nhận diện được đối tượng không? |
| Có đi vào lối ra khi còn thiếu dấu không | Vai trò lối ra và điều kiện mở có rõ không? |
| Sau 3/3 có biết quay về không | Phản hồi đổi mục tiêu có hiệu quả không? |
| Có hiểu vì sao thua không | Điều kiện thất bại có minh bạch không? |
| Có tự dùng Chơi lại được không | Đường nối giữa hai lượt có khép kín không? |

Không cần thu thông tin cá nhân để trả lời các câu hỏi này. Có thể ghi P1, P2, P3 thay tên; nếu ghi hình hoặc âm thanh, cần có sự đồng ý và chỉ giữ phần cần thiết cho mục tiêu kiểm thử.

### 9.3. Tách lỗi kỹ thuật khỏi kết quả thiết kế

- Người chơi không thấy vật phẩm vì vật phẩm chưa được đặt trong map: lỗi cấu hình.
- Người chơi thấy nhưng tưởng vật phẩm chỉ là trang trí: vấn đề nhận diện.
- Thu đủ dấu nhưng không có phản hồi do widget sai tham chiếu: lỗi triển khai.
- HUD đã đổi đúng nhưng câu chữ làm người chơi hiểu sai: vấn đề giao tiếp thiết kế.
- Mọi người đều thắng rất nhanh: có thể bố trí quá đơn giản, nhưng chưa đủ để kết luận họ muốn chơi lâu dài.

Mẫu bản ghi quyết định ở thời điểm **chưa chạy**; khi có buổi quan sát, thay các trạng thái này bằng dữ kiện thực và mã build tương ứng:

```text
Câu hỏi ban đầu: Người mới có hiểu thu đủ ba dấu rồi quay về lối ra không?
Build đã quan sát: chưa có; NOT RUN
Số lượt và điều kiện: 0; kế hoạch là cùng build, cùng lời dẫn, tối đa hai lượt/người
Điều quan sát trực tiếp: chưa có dữ liệu
Điều chưa biết: khả năng hiểu mục tiêu và tự dùng Chơi lại
Quyết định hiện tại: chưa kết luận giữ, sửa hay dừng giả thuyết
Bước tiếp theo: hoàn tất test kỹ thuật rồi quan sát theo mục 9.1
Không đưa vào lần tiếp theo: lưu tiến độ, online, bản đồ thứ hai
```

Phần “điều chưa biết” ngăn suy diễn từ một prototype thành kết luận về giữ chân người chơi, doanh thu hoặc chất lượng toàn bộ game.

## 10. Lỗi thường gặp và cách sửa

| Vấn đề | Hệ quả | Cách sửa phù hợp với P0 |
| --- | --- | --- |
| Dùng “làm một game nhỏ” làm phạm vi | Không có điểm dừng cụ thể | Viết câu hỏi, luật lượt và bộ AC |
| Thêm asset đẹp trước khi có kết thúc | Có cảnh demo nhưng chưa có game chơi trọn vòng | Làm đường thắng, thua, chơi lại bằng blockout |
| Widget và nhân vật đều giữ số dấu | Giao diện lệch luật | Một tập ID ở GameMode, UI chỉ nhận dữ liệu |
| Tăng số đếm mỗi overlap | Có thể lên 4/3 hoặc nhận cùng dấu nhiều lần | Chặn tại Actor và xác thực ID tại chủ luật |
| Đếm mất một giây bằng callback mà không kiểm tra mốc | Có thể nhận hành động muộn | So sánh cùng Deadline ở mọi yêu cầu |
| Thu dấu thứ ba tự gọi thắng | Bỏ qua nửa “quay lại lối ra” của giả thuyết | Tách tiến độ đủ và điều kiện kết thúc |
| Reset chỉ bộ đếm | Dấu mất, UI cũ hoặc timer cũ còn tồn tại | Tải lại map cho P0; kiểm tra cả lượt mới |
| Test từ gần lối ra | Không thử được khởi đầu hoặc tuyến đường | Test từ PlayerStart chính thức |
| Dùng Print String làm toàn bộ phản hồi | Bản bàn giao khó đọc và phụ thuộc debug | HUD thật cho thông tin bắt buộc |
| Chỉ có video lượt thắng | Không biết hết giờ và chơi lại có hoạt động không | Chạy ma trận cả nhánh thành công và thất bại |
| Sửa mục tiêu sau khi quan sát không thuận lợi | Mất câu hỏi ban đầu | Ghi kết quả rồi tạo phiên bản thử nghiệm mới |
| Xem prototype chạy đúng là đủ để phát hành | Bỏ sót rất nhiều trách nhiệm sản phẩm | Chỉ tuyên bố hoàn thành đúng phạm vi P0 |

Một nguyên tắc hữu ích: **cắt số lượng nội dung trước khi cắt các cạnh của vòng chơi**. Một bản đồ với ba dấu và chơi lại đầy đủ thường hữu ích hơn ba bản đồ chỉ có di chuyển.

## 11. Bài thực hành

Làm bài trước khi mở phần gợi ý. Các bài độc lập, không buộc phải triển khai thêm toàn bộ vào Vườn sáng.

### Bài 1. Thu nhỏ một ý tưởng

Ý tưởng ban đầu: “Game làm vườn có giao nhiệm vụ, mở khu vực, trồng cây, trao đổi vật phẩm và hợp tác online.”

Bạn muốn kiểm chứng riêng việc người chơi có hiểu một chuỗi “nhận yêu cầu, thu ba hạt giống, trở lại điểm giao” hay không.

Hãy viết một phiếu phạm vi gồm: câu hỏi, nền tảng, hành động, bắt đầu, thành công, thất bại hoặc điều kiện kết thúc, chơi lại, ba phần không làm và bằng chứng cần thu.

### Bài 2. Viết lại tiêu chí mơ hồ

Chuyển mỗi câu sau thành một tiêu chí có thể quan sát:

1. Giao diện phải dễ hiểu.
2. Vật phẩm nhặt được tốt.
3. Chơi lại không lỗi.
4. Bản thử nghiệm hoàn thành.

Không dùng “mượt”, “đẹp” hoặc “ổn” nếu chưa xác định bằng chứng.

### Bài 3. Theo dõi trạng thái

Dùng đúng luật Vườn sáng. Ở Playing, `CollectedIDs = {1, 2}` và `Deadline = 120.0`.

- Tại `Now = 119.8`, nhận ID 3.
- Tại `Now = 120.0`, nhận yêu cầu vào lối ra.
- Sau đó có thêm yêu cầu thu ID 1.
- Người chơi nhấn Chơi lại.

Hãy ghi trạng thái và tiến độ sau từng bước. Chỉ ra khác biệt nếu lần vào lối ra diễn ra tại `119.9`.

### Bài 4. Tìm trạng thái bị bỏ sót khi reset

Một nhóm chọn reset tại chỗ. Họ chỉ đặt bộ đếm về 0 và đồng hồ về 90; dấu đã bị Destroy Actor, nhân vật bị Disable Movement, HUD kết quả còn trên màn hình.

Liệt kê tối thiểu năm thứ cần khôi phục hoặc dọn. Đề xuất lựa chọn ít rủi ro hơn cho P0 và hai ca test để xác nhận.

### Bài 5. Đánh giá yêu cầu mới

Trước buổi quan sát, có ba đề nghị:

- A: thêm hệ thống lưu tiến độ qua các lần mở game.
- B: sửa chữ mục tiêu vì 3/3 chưa chỉ người chơi quay về đâu.
- C: thêm mười biến thể hiệu ứng thu thập.

Hãy chọn việc nên ưu tiên, hoãn hoặc từ chối trong P0. Giải thích dựa trên câu hỏi kiểm chứng và AC, không dựa trên sở thích cá nhân.

## 12. Câu hỏi tự kiểm tra

1. Vì sao “nhân vật chạy được trong map” chưa chứng minh đã có vòng chơi?
2. Vì sao một prototype có người chơi không hiểu mục tiêu vẫn có thể là thử nghiệm đã hoàn thành?
3. Điều kiện “đủ ba dấu” khác điều kiện thắng của Vườn sáng ở đâu?
4. Vì sao tiến độ nên dựa trên tập ID thay vì tăng một số ở mỗi overlap?
5. Vì sao kiểm tra hạn giờ trong yêu cầu vào lối ra dù đã có timer?
6. PIE chạy đúng còn thiếu bằng chứng gì cho bản bàn giao?
7. Khi nào thay đổi HUD là sửa lỗi, khi nào nó mở rộng phạm vi?
8. Có thể suy ra tỷ lệ thành công của mọi người chơi từ ba người tham gia không?

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>

### Gợi ý Bài 1

Có thể chọn một map một người, bàn phím/chuột, một bảng yêu cầu, ba hạt giống khác ID và một điểm giao. Thành công là quay lại giao đủ, chưa phải có ruộng cây trưởng thành. Không làm trồng theo mùa, trao đổi và online.

Phải chọn rõ điều kiện kết thúc lượt, chẳng hạn giới hạn thời gian hoặc nút hủy nhiệm vụ. Không nhất thiết mọi prototype đều phải có thua theo thời gian; điều bắt buộc là biết khi nào trải nghiệm kết thúc và cách bắt đầu lại. Bằng chứng gồm lượt chơi đầy đủ và ghi nhận người chơi có hiểu các bước hay không.

### Gợi ý Bài 2

1. Khi vào Playing, HUD hiện một câu mục tiêu; sau 3/3 đổi sang chỉ dẫn tới điểm giao/lối ra có tên rõ. Quan sát người chơi để đánh giá hiểu câu đó.
2. Chạm ID mới một lần làm đối tượng biến mất và tiến độ tăng một; cùng ID không tăng lần hai.
3. Sau Won hoặc Lost, bấm Chơi lại trả về map đầu với tiến độ rỗng, đối tượng đầy đủ, HUD mới và nhân vật điều khiển được.
4. Một build xác định có đủ PASS cho các tiêu chí bắt buộc cùng bản ghi quan sát và quyết định tiếp theo.

Không đánh đồng “HUD có đúng câu” với “người chơi chắc chắn hiểu”. Cần cả bằng chứng chức năng và quan sát thiết kế.

### Gợi ý Bài 3

Tại 119.8, nhận ID 3 thành công: Playing, 3/3, chưa thắng. Tại 120.0, `Now >= Deadline` nên Lost, vẫn 3/3. Yêu cầu ID 1 sau đó không có tác dụng. Chơi lại tải map, Preparing rồi Playing, 0/3, mốc hạn mới bằng thời điểm bắt đầu lượt mới cộng 90.

Nếu vào lối ra lúc 119.9, kết quả là Won. Sự kiện sau đó cũng không được đổi thành Lost vì trạng thái không còn Playing.

### Gợi ý Bài 4

Cần phục hồi các dấu và ID, collision/visibility của dấu, vị trí/điều khiển nhân vật, trạng thái Playing, tập ID, mốc thời gian, timer, giao diện mục tiêu, kết quả và chế độ input/con trỏ. Nếu có nhiều callback hoặc tham chiếu cũ, cũng phải dọn chúng.

Với P0 một map và không lưu tiến độ, tải lại map giảm số loại trạng thái phải tự khôi phục. Vẫn phải test chơi lại sau thắng và sau thua; sau đó test một chuỗi ba lượt để phát hiện tích lũy HUD hoặc trạng thái.

### Gợi ý Bài 5

B nên ưu tiên vì giúp đáp ứng phản hồi mục tiêu và kiểm chứng chuỗi quay về lối ra. A hoãn vì thay đổi mô hình mỗi lượt độc lập và thêm nhiều ca dữ liệu. C hoãn hoặc bỏ vì phản hồi hiện tại đã đủ để đánh giá, trong khi mười hiệu ứng không trả lời câu hỏi chính.

</details>

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–8</summary>

1. Chưa có đủ mục tiêu, tiến triển, kết quả và đường chơi lại; di chuyển chỉ là một khả năng đầu vào.
2. Thử nghiệm nhằm học về rủi ro. Kết quả không ủng hộ giả thuyết vẫn có ích nếu phạm vi chạy đúng và dữ liệu được ghi trung thực.
3. Đủ ba dấu chỉ mở điều kiện; người chơi còn phải vào lối ra trước hạn giờ.
4. Tập ID thể hiện các đối tượng hợp lệ đã nhận và chống nhận lặp; một số tăng tự do có thể đếm nhiều overlap hoặc Actor trùng ID.
5. Callback định kỳ không phải luật phân xử thời gian tuyệt đối. Yêu cầu tại hoặc sau hạn phải bị chặn ngay khi xử lý.
6. Cần kiểm tra build đóng gói khởi động đúng map, có asset cần thiết và chạy đủ thắng/thua/chơi lại ngoài Editor.
7. Sửa thông tin cần để đáp ứng AC hiện tại là sửa lỗi; thêm menu, hệ thống tùy biến hoặc mục tiêu mới ngoài hợp đồng là mở rộng phạm vi.
8. Không. Ba người giúp tìm vấn đề và hình thành giả thuyết tiếp theo, không đại diện đủ cho một tỷ lệ thị trường.

</details>

## 13. Checklist nghiệm thu bản thử nghiệm

- [ ] Có một câu hỏi kiểm chứng cụ thể, không chỉ một danh sách tính năng.
- [ ] Phạm vi ghi rõ nền tảng, input, map, dữ liệu và phần không làm.
- [ ] Bắt đầu, tiến triển, thắng, thua hoặc kết thúc, chơi lại đều được định nghĩa.
- [ ] Luật biên về ID lặp, hạn giờ và sự kiện sau kết thúc không còn mơ hồ.
- [ ] Một nơi sở hữu luật; giao diện hiển thị từ dữ liệu đó.
- [ ] Có thể chơi trọn vòng từ PlayerStart chính thức.
- [ ] Có thể chơi lại sau cả thành công lẫn thất bại mà không sửa bằng Editor.
- [ ] Build bàn giao mở đúng map và đã được chạy ngoài Editor.
- [ ] Mỗi tiêu chí có bằng chứng PASS, FAIL, BLOCKED hoặc NOT RUN đúng thực tế.
- [ ] Quan sát người chơi được ghi riêng với lỗi kỹ thuật và suy luận thiết kế.
- [ ] Có quyết định tiếp theo và ghi rõ điều chưa biết.
- [ ] Không gọi prototype là sản phẩm sẵn phát hành nếu mới hoàn thành P0.

## 14. Tài liệu tham khảo

- [Game Mode and Game State](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine): vai trò luật chơi và trạng thái trong Gameplay Framework.
- [Setting Up a Game Mode](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine): cấu hình GameMode cho dự án hoặc map.
- [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine): timer và handle.
- [In-Editor Testing](https://dev.epicgames.com/documentation/en-us/unreal-engine/ineditor-testing-play-and-simulate-in-unreal-engine): phân biệt các chế độ kiểm tra trong Editor.
- [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project): quy trình tạo và chạy bản đóng gói.

Bộ tài liệu này hỗ trợ thao tác engine. Phiếu phạm vi, luật Vườn sáng, các AC và kế hoạch quan sát trong bài là thiết kế minh họa để bạn áp dụng tư duy thử nghiệm, không phải một quy trình chứng nhận do Epic ban hành.
