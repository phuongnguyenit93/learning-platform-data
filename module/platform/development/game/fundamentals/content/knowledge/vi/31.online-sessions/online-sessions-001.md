# Tạo, tìm và tham gia phòng chơi

> **Trọng tâm bài học:** thiết kế trọn luồng tạo, tìm và tham gia phòng sao cho người chơi chỉ trở thành thành viên sau một kết quả tiếp nhận được xác nhận. **Nguyên tắc cốt lõi:** danh sách chỉ là ảnh chụp phục vụ lựa chọn, không phải quyền vào hay thao tác giữ chỗ; bộ quản lý phải xét lại điều kiện và cập nhật thành viên như một quyết định thống nhất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tạo, công bố, tìm, xin tham gia và tiếp nhận phòng; chỉ ra bước nào thực sự thay đổi thành viên.
2. Thiết kế bản ghi và thẻ công khai tối thiểu, tách khả năng được tìm thấy khỏi điều kiện được tham gia.
3. Tính sức chứa gồm cả chủ phòng và giải thích kết quả phòng đầy dù thẻ cũ vẫn ghi còn chỗ.
4. Đặt kiểm tra điều kiện và cập nhật thành viên trong cùng thao tác thẩm quyền; kiểm chứng tham gia lặp không chiếm thêm chỗ.
5. Thiết kế trạng thái giao diện phân biệt đang chờ, thành công, rỗng và lỗi; bỏ qua phản hồi tìm kiếm không còn hiện hành.
6. Chạy hai chương trình JavaScript tự chứa, đối chiếu đầu ra và kiểm chứng bất biến mà không suy diễn thành kết quả thử mạng thật.

## 1. Bối cảnh và giới hạn bài học

> **Chương:** Phiên chơi mạng  
> **Phạm vi:** kiến thức nền tảng phát triển trò chơi, từ thiết kế luật và nguyên mẫu đến thử nghiệm chơi nhiều người.  
> **Tình huống xuyên suốt:** người chơi lập một phòng chăm sóc vườn chung, tìm phòng phù hợp rồi được bộ quản lý phòng tiếp nhận. Mọi tên người, phòng, vùng và bản dựng trong ví dụ đều là dữ liệu giả lập trong bộ nhớ.

Bạn nên biết hàm, đối tượng, mảng, `Map`, `Set`, phép kiểm tra điều kiện và khái niệm trạng thái. Hiểu cơ bản một thao tác bất đồng bộ có thể trả kết quả muộn sẽ giúp bạn đọc phần giao diện; mã mô hình phòng vẫn chạy đồng bộ.

**Bài này không tạo một dịch vụ mạng.** Không có đăng nhập thật, tài khoản thật, mã truy cập thật, lưu lượng mạng, dò phòng, tìm mã phòng hay thao tác với hệ thống của bên khác. Mô hình không triển khai xác thực, cơ sở dữ liệu, truyền dữ liệu gameplay, phân bổ máy chủ, relay, đồng bộ vật lý hay di chuyển quyền chủ phòng. Không dùng nó làm lớp bảo vệ cho sản phẩm thật.

Mục tiêu là làm đúng các hợp đồng ở cửa vào trải nghiệm nhiều người. Khi cửa vào sai, một nguyên mẫu có điều khiển, đồ họa và âm thanh tốt vẫn có thể khiến người chơi không gặp được nhau hoặc thấy mình bị đưa vào sai phòng.

## 2. Phòng chơi là một thỏa thuận, không chỉ là một màn hình

### 2.1. Năm động từ cần tách riêng

| Hành động | Câu hỏi nó trả lời | Kết quả điển hình |
|---|---|---|
| Tạo phòng | Ai mở một nhóm chơi với cấu hình nào? | Một phòng được bộ quản lý lưu, người tạo trở thành thành viên |
| Công bố | Phòng có xuất hiện trong danh sách chung không? | Chính sách hiển thị của phòng |
| Tìm phòng | Hiện có những phòng nào phù hợp bộ lọc? | Một ảnh chụp danh sách và các thẻ phòng |
| Xin tham gia | Người chơi muốn vào phòng đã chọn nào? | Một yêu cầu có thể được chấp nhận hoặc từ chối |
| Tiếp nhận | Theo dữ liệu hiện tại, người chơi có được thêm vào không? | Thành viên được ghi nhận chính thức hoặc mã lỗi rõ nghĩa |

Ví dụ: An mở “Vườn chiều”, tối đa bốn người tính cả An. Bình tìm chế độ thư giãn và nhìn thấy thẻ “1/4”. Chưa có thay đổi thành viên nào chỉ vì Bình nhìn thấy thẻ đó. Khi Bình bấm “Tham gia”, bộ quản lý mới kiểm tra lại phòng, bản dựng, quyền vào và chỗ trống, rồi mới thêm Bình.

Nếu giao diện tự chuyển sang “Trong phòng” ngay sau cú bấm, nó đã biến **ý định** thành **sự thật** quá sớm. Trạng thái phù hợp lúc đó là “Đang tham gia”. Chỉ kết quả tiếp nhận thành công mới cho phép hiển thị Bình là thành viên.

### 2.2. Lobby, session và kết nối gameplay

Trong bài, “phòng” là bản ghi tập hợp người và cấu hình trước hoặc quanh một phiên chơi. Tên gọi cụ thể thay đổi giữa các nền tảng. Không nên tự suy ra mọi API có chữ *session* đều có cùng vòng đời hoặc cùng dữ liệu.

Tài liệu Steam mô tả một luồng tìm lobby, tham gia lobby và sau đó kết nối đến nơi chạy trò chơi. Đây là ví dụ hữu ích để thấy việc vào nhóm và việc chơi qua mạng không nhất thiết là một bước duy nhất. [Steamworks: Steam Matchmaking & Lobbies](https://partner.steamgames.com/doc/features/multiplayer/matchmaking)

Unity cũng phân biệt chức năng gom nhóm/cấu hình của Lobby với chức năng chuyển tiếp thông điệp của Relay. Các lớp tiện ích có thể ghép nhiều bước, nhưng khi thiết kế lỗi và thử nghiệm vẫn cần biết phần nào đã thành công. [Unity: Relay vs Lobby](https://docs.unity.com/en-us/mps-sdk/advanced-config/relay-vs-lobby)

Trong nguyên mẫu vườn, kết quả `join` chỉ khẳng định có tư cách thành viên trong mô hình. Nó **không** khẳng định đã tải cảnh vườn, đã tạo kết nối, đã nhận trạng thái cây, đã phát nhạc hay đã sẵn sàng bắt đầu vòng chơi.

## 3. Thiết kế tình huống “Vườn chung”

### 3.1. Luật sản phẩm của ví dụ

Các lựa chọn sau là **luật của nguyên mẫu**, không phải giới hạn chung của dịch vụ lobby:

- Một phòng chứa từ 2 đến 6 người; người tạo đã chiếm một chỗ.
- Mỗi người giả lập chỉ ở tối đa một phòng tại một thời điểm.
- Phòng có chế độ `chill` hoặc `timed`.
- Nhãn vùng là `lab-a` hoặc `lab-b`. Đây chỉ là nhãn lọc, không phải kết quả đo độ trễ.
- Bản dựng là `garden-1` hoặc `garden-2`; chỉ chuỗi giống hệt nhau mới được coi là tương thích.
- `visibility` có hai giá trị: `public` và `unlisted`.
- `joinPolicy` có hai giá trị: `open` và `inviteOnly`.
- Phòng có giai đoạn `waiting` hoặc `playing`. Người mới chỉ được nhận khi `waiting`.
- Chủ phòng có thể khóa tiếp nhận bằng `locked` mà không làm người đang ở trong phòng biến mất.
- Người thường được rời phòng. Chủ phòng phải đóng phòng; ví dụ không chuyển chủ.
- Đóng phòng xóa bản ghi và giải phóng tư cách thành viên của mọi người trong mô hình.

Danh sách người được mời được chuẩn bị trong dữ liệu tạo phòng. Bài không gửi lời mời cho ai và không xây hệ thống bạn bè. Chọn trước vài danh tính giả để kiểm thử quyền tham gia là đủ.

### 3.2. Hai trục chính sách độc lập

| Khả năng tìm thấy | Chính sách vào | Ý nghĩa trong nguyên mẫu |
|---|---|---|
| `public` | `open` | Có thể xuất hiện trong tìm kiếm; người phù hợp vẫn phải qua kiểm tra hiện tại |
| `public` | `inviteOnly` | Có thể thấy thẻ phòng nhưng việc vào cần thuộc danh sách được mời |
| `unlisted` | `open` | Không có trong tìm kiếm công khai; một đường dẫn hợp lệ do luồng sản phẩm cung cấp vẫn có thể dẫn tới yêu cầu tham gia |
| `unlisted` | `inviteOnly` | Không có trong tìm kiếm công khai và vẫn cần điều kiện lời mời |

`unlisted` ở đây nghĩa là **không niêm yết**, không đồng nghĩa một sản phẩm thực đã có đầy đủ tính riêng tư. Ví dụ không quảng bá ID, không triển khai đường dẫn thật và không tìm ID bằng cách thử nhiều giá trị. Các bài kiểm thử chỉ dùng ID được trả trực tiếp từ thao tác tạo phòng trong cùng kịch bản.

Một sai lầm thiết kế phổ biến là viết: “Không thấy trên danh sách, vậy chắc chắn không ai khác vào được”. Danh sách chỉ là một kênh khám phá. Điều kiện tiếp nhận phải được kiểm tra riêng tại nơi quản lý thành viên.

Một sai lầm ngược lại là viết: “Thấy phòng công khai, vậy chắc chắn có quyền vào”. Ngay trong bảng trên đã có phòng công khai nhưng cần lời mời. Ngoài quyền vào, còn có bản dựng, khóa tiếp nhận, giai đoạn và sức chứa.

API thực tế có thể ghép các khái niệm này thành những kiểu chính sách khác. Ví dụ Unity Lobby mô tả phòng riêng không có trong truy vấn công khai và có đường tham gia bằng mã; không được đồng nhất nguyên xi với `unlisted` của bài. Khi tích hợp phải đọc hợp đồng của SDK cụ thể. [Unity: Lobby API, phần mô hình phòng và thao tác tham gia](https://docs.unity.com/en-us/oas-lobby/1.0.0)

### 3.3. Dữ liệu phòng tối thiểu

| Trường | Kiểu/đơn vị | Ai quyết định trong mô hình? | Có trên thẻ công khai? |
|---|---|---|---|
| `id` | Chuỗi định danh | Bộ quản lý cấp | Có |
| `name` | 1–30 điểm mã Unicode sau chuẩn hóa và cắt khoảng trắng hai đầu | Người tạo đề nghị, bộ quản lý kiểm tra | Có |
| `capacity` | Số người, số nguyên 2–6 | Bộ quản lý chấp nhận cấu hình tạo | Có |
| `members` | Tập ID giả lập | Bộ quản lý thành viên | Không đưa nguyên tập lên thẻ |
| `ownerId` | ID người tạo | Bộ quản lý | Không cần trên thẻ của bài |
| `visibility` | `public`/`unlisted` | Chủ phòng đổi theo luật | Chỉ phòng công khai được liệt kê |
| `joinPolicy` | `open`/`inviteOnly` | Chủ phòng đổi theo luật | Có nhãn giải thích |
| `invitees` | Tập ID được phép theo lời mời | Dữ liệu thẩm quyền của bài | Không |
| `mode`, `region`, `build` | Các nhãn đã định nghĩa | Cấu hình được xác nhận | Có |
| `stage`, `locked` | Giai đoạn và cờ khóa | Chủ phòng đổi qua bộ quản lý | Có |
| `revision` | Số nguyên tăng sau thay đổi | Bộ quản lý | Có, để minh họa độ mới |

Số chỗ trống được **suy ra**:

`freeSlots = capacity − members.size`

Không lưu thêm một bộ đếm chỗ trống có thể bị quên cập nhật. Với sức chứa 4 và ba thành viên, kết quả là 1 chỗ, không phải ba chỗ cho khách. Người tạo không đứng ngoài sức chứa.

Giới hạn tên ở ví dụ tính theo **điểm mã**, bằng `[...name].length`, không phải byte UTF-8, cũng không bảo đảm đúng số cụm ký tự người dùng cảm nhận đối với mọi emoji. Tên được chuẩn hóa NFC để giảm khác biệt biểu diễn Unicode; yêu cầu giao diện thật về độ dài thị giác và nội dung cần một thiết kế riêng. Ví dụ từ chối ký tự điều khiển và không dùng tên phòng làm định danh.

### 3.4. Ba bất biến không được phá

Với mỗi phòng còn tồn tại:

1. `1 <= members.size <= capacity` và chủ phòng thuộc `members`.
2. Một ID người chỉ xuất hiện trong tối đa một phòng.
3. Chỉ mục “người → phòng” và tập thành viên của phòng phải chỉ về nhau.

Bất biến thứ ba giúp phát hiện lỗi chỉ sửa một nửa dữ liệu. Nếu thêm Bình vào tập thành viên nhưng không cập nhật chỉ mục, lần tạo phòng tiếp theo có thể tưởng Bình chưa ở đâu. Nếu chỉ xóa chỉ mục khi rời mà không xóa tập, phòng có thể giữ một chỗ ảo.

## 4. Luồng tạo phòng: xác nhận cấu hình trước khi công bố

### 4.1. Hợp đồng tạo phòng

Đầu vào gồm tên, sức chứa, chế độ, vùng, bản dựng và hai chính sách. Ngữ cảnh người tạo do tầng gọi đáng tin cậy của mô hình cung cấp, không nằm trong phần cấu hình tùy ý của một thẻ giao diện.

Luồng thành công:

1. Xác định ngữ cảnh người giả lập hợp lệ.
2. Kiểm tra toàn bộ cấu hình, không thay đổi dữ liệu giữa chừng.
3. Kiểm tra người tạo chưa là thành viên phòng khác.
4. Cấp ID, tạo tập thành viên chứa người tạo, đặt `revision = 1`.
5. Ghi phòng và chỉ mục thành viên trong một thao tác đồng bộ.
6. Trả bản nhìn dành cho thành viên.
7. Giao diện hiển thị “Đã tạo phòng” và số người `1/capacity`.

Tên bị bỏ trống phải được báo ngay cạnh trường nhập; sức chứa không hợp lệ không nên trở thành thông báo “lỗi mạng”. Phân loại lỗi đúng giúp người chơi sửa được mà không đoán.

### 4.2. Nút tạo phòng và việc bấm nhiều lần

Vô hiệu hóa nút trong lúc đang tạo làm giao diện rõ hơn và giảm thao tác trùng. Nó không phải bảo đảm dữ liệu. Bộ quản lý vẫn phải từ chối tạo một phòng thứ hai cho người đã ở trong phòng khác theo luật của ví dụ.

Trong mã đồng bộ của bài, lần tạo đầu trả ngay kết quả; lần tạo sau trả `ROOM_CONFLICT`. Trong hệ thống bất đồng bộ, mất phản hồi có thể khiến ứng dụng không biết lần tạo trước đã thành công chưa. Không tự kết luận thất bại chỉ vì bộ đếm chờ giao diện hết thời gian. Một thiết kế thật cần cơ chế tra cứu trạng thái thao tác hoặc khóa chống tạo trùng theo hợp đồng dịch vụ. Bài không mô phỏng thành công việc đó bằng một cờ giao diện.

### 4.3. Công bố không phải đợi đồ họa hoàn thiện

Có thể thử luồng phòng bằng tên và ô chữ trước khi có cảnh vườn. Điều cần kiểm tra sớm là:

- Người tạo hiểu “4 người” có gồm mình không?
- Hai tùy chọn “Công khai” và “Cần lời mời” có gây mâu thuẫn nhận thức không?
- Khi tạo thất bại, các lựa chọn đã nhập có còn không?
- Có thể thoát khỏi biểu mẫu mà không tạo một phòng ngầm ngoài ý muốn không?

Không cần hiệu ứng chuyển cảnh để trả lời những câu này. Thiết kế trạng thái đúng trước, rồi mới nối âm thanh và chuyển cảnh vào các sự kiện đã được xác nhận.

## 5. Luồng tìm phòng: danh sách là ảnh chụp có bộ lọc

### 5.1. Một truy vấn có thể có kết quả rỗng mà vẫn thành công

Trong nguyên mẫu, bộ lọc bắt buộc có bản dựng; chế độ và vùng là tùy chọn. Kết quả mặc định chỉ gồm phòng công khai, cùng bản dựng, còn chỗ, đang chờ và không khóa. Phòng `inviteOnly` vẫn có thể xuất hiện với nhãn cần lời mời; điều đó không xác nhận người đang xem đã được mời.

Tùy chọn học tập `includeUnavailable: true` cho phép nhìn thêm phòng công khai đã đầy, đang chơi hoặc khóa để thử các nhãn giao diện. Nó không làm phòng không niêm yết xuất hiện.

Phân biệt ít nhất ba kết quả:

- **Thành công, có phòng:** hiển thị danh sách đúng bộ lọc đã áp dụng.
- **Thành công, không có phòng:** “Chưa có phòng phù hợp. Thử bỏ lọc vùng hoặc tự tạo phòng.”
- **Không lấy được danh sách:** “Chưa cập nhật được danh sách. Thử lại.” Không tuyên bố mọi phòng đều đã biến mất.

Unity Lobby cung cấp truy vấn phòng công khai với các điều kiện lọc và sắp xếp. Đó là cơ sở để xem bộ lọc là phần của hợp đồng truy vấn, không chỉ là thao tác ẩn bớt ô trên giao diện. Bài dùng một tập dữ liệu nhỏ, không triển khai phân trang hay sao chép giới hạn truy vấn của dịch vụ. [Unity: Lobby API, Query public lobbies](https://docs.unity.com/en-us/oas-lobby/1.0.0)

### 5.2. Thẻ phòng nên nói điều gì?

Một thẻ mẫu:

```text
Vườn chiều                         2/4 người
Thư giãn · lab-a · garden-1
Công khai · Mở tham gia
[Các số liệu được ghi nhận khi làm mới danh sách]
                         [Tham gia]
```

Với `inviteOnly`, dòng cuối đổi thành “Cần lời mời”. Không đổi thành “Không tồn tại” và cũng không hiển thị nút chắc chắn thành công. Sản phẩm có thể cung cấp luồng nhận lời mời đã được phê duyệt; bài chỉ minh họa nhãn và kiểm tra danh sách cho phép có sẵn.

Thẻ công khai không cần danh sách người được mời, cấu trúc nội bộ của `Set`, hay mọi trường thành viên. Trả đúng thông tin cần chọn phòng giúp thiết kế ít phụ thuộc dữ liệu hơn và giảm nội dung không cần công bố.

Nhãn vùng không được tự biến thành nhãn “độ trễ thấp”. Muốn nói về độ trễ cần phép đo và đơn vị phù hợp. Tương tự, một phòng xuất hiện sớm trong danh sách chưa chắc phù hợp hơn về kỹ năng, sở thích hoặc tốc độ mạng. Mô hình chỉ sắp theo ID để kiểm thử có thứ tự ổn định.

### 5.3. Kết quả cũ là trạng thái bình thường

Giả sử phòng có sức chứa 3:

| Thứ tự mô hình | Sự kiện | Thành viên chính thức | Thẻ Bình đang giữ |
|---|---|---:|---|
| 1 | An tạo phòng | 1/3 | Chưa có |
| 2 | Bình lấy danh sách | 1/3 | Ghi 1/3, revision 1 |
| 3 | Chi được tiếp nhận | 2/3 | Vẫn ghi 1/3 |
| 4 | Duy được tiếp nhận | 3/3 | Vẫn ghi 1/3 |
| 5 | Bình xin tham gia | 3/3 | Bộ quản lý trả `FULL` |

Không có nghịch lý: thẻ mô tả điều đã quan sát, còn phép tham gia xét trạng thái lúc xử lý. Làm mới thường xuyên hơn có thể giảm xác suất gặp thẻ cũ, không thể biến kết quả tìm kiếm thành giữ chỗ.

`revision` giúp giải thích “thẻ đang dựa trên bản ghi trước”, không tự dành chỗ cho người xem. Trong bài, `join` không bắt buộc revision phải bằng revision của thẻ: nếu phòng thay đổi nhưng vẫn đủ điều kiện thì người chơi vẫn được nhận. Muốn giữ chỗ phải thiết kế thao tác đặt chỗ riêng, thời hạn, giải phóng và quy tắc sức chứa riêng; không được âm thầm coi tìm kiếm là đặt chỗ.

### 5.4. Kết quả đến sai thứ tự

Người chơi tìm vùng `lab-a`, rồi đổi sang `lab-b`. Nếu kết quả đầu về muộn hơn kết quả sau, giao diện không được đổi ngược danh sách sang `lab-a` trong khi bộ lọc vẫn ghi `lab-b`.

Một số thứ tự cục bộ tăng dần, gọi là `epoch`, giải quyết phần **hiển thị**: chỉ áp dụng phản hồi thuộc lần tìm hiện hành. Khi rời màn hình cũng tăng epoch để bỏ qua phản hồi cũ. Đây không phải hủy một thao tác đã thực hiện ở bộ quản lý. Phần 9 có mã độc lập để thử quy tắc này.

## 6. Luồng tham gia: một quyết định có thẩm quyền

### 6.1. Đầu vào tối thiểu và thứ tự xét

Yêu cầu của bài mang ID phòng đã được chọn từ một luồng hợp lệ và nhãn bản dựng hiện tại. Không mang số chỗ trống “mà giao diện cho là đúng”, không tự gửi `isOwner: true`, không tự quyết định mình có lời mời.

Bộ quản lý kiểm tra theo thứ tự đã công bố:

1. Ngữ cảnh người và cấu trúc đầu vào hợp lệ.
2. Phòng vẫn tồn tại.
3. Bản dựng trùng khớp.
4. Nếu đã là thành viên phòng đó, trả thành công với `alreadyMember: true` mà không thêm chỗ.
5. Nếu đang ở phòng khác, trả `ROOM_CONFLICT`.
6. Phòng đang chờ và không khóa tiếp nhận.
7. Nếu cần lời mời, ID có trong tập được phép do mô hình quản lý.
8. Còn ít nhất một chỗ.
9. Thêm thành viên, cập nhật chỉ mục, tăng revision, rồi mới trả thành công.

Thứ tự lỗi là một phần hợp đồng. Một phòng vừa khóa vừa đầy trả `LOCKED` trong mô hình này, vì kiểm tra khóa đứng trước sức chứa. Sản phẩm khác có thể gom lỗi nhằm tránh tiết lộ chi tiết hoặc ưu tiên lời giải thích khác. Điều cần giữ là tính nhất quán và không thay đổi dữ liệu khi từ chối.

### 6.2. Kiểm tra và thêm người phải đi cùng nhau

Mã minh họa chạy trong một tiến trình, không có `await` giữa kiểm tra và cập nhật. Mỗi lần gọi hoàn tất trước lần gọi tiếp theo, nên ta có thể kiểm tra các thứ tự tiếp nhận một cách tất định.

Điều này **không chứng minh** việc đặt hai câu lệnh JavaScript ở hai máy chủ khác nhau là an toàn. Nếu nhiều tiến trình cùng ghi một phòng, thao tác kiểm tra sức chứa và ghi thành viên cần một cơ chế nguyên tử phù hợp của nơi lưu trữ có thẩm quyền. Không thể chỉ dựa vào biến cục bộ của từng tiến trình hoặc khóa nút trên một máy người chơi.

Một hình dung sai:

```text
Máy người chơi A nhìn còn 1 chỗ → tự tăng số người
Máy người chơi B nhìn còn 1 chỗ → tự tăng số người
Mỗi máy đều tưởng mình được vào
```

Hợp đồng đúng:

```text
A và B đều có thể gửi ý định
Bộ quản lý xử lý một lần tiếp nhận thành công vào chỗ cuối
Lần xử lý còn lại đọc dữ liệu đã cập nhật và bị từ chối
```

Không cần tuyên bố ai “nhanh hơn” theo thời điểm bấm của người dùng. Ví dụ chỉ xác định theo thứ tự xử lý của bộ quản lý, vốn là điều bài kiểm thử kiểm soát.

### 6.3. Tham gia lặp không được tiêu tốn thêm chỗ

Bình đã vào phòng nhưng giao diện nhận cùng kết quả hai lần hoặc gọi lại cùng ý định. Nếu dùng mảng và luôn `push`, Bình có thể chiếm hai chỗ. Mô hình dùng `Set` và kiểm tra tư cách thành viên trước khi tiếp nhận người mới.

Lặp `join` khi đã ở đúng phòng trả lại bản nhìn hiện tại. Nó không phải một lần tiếp nhận mới và không tăng revision. Nếu chủ đã chuyển phòng sang đang chơi sau khi Bình được nhận, lần hỏi lại vẫn có thể xác nhận Bình đang là thành viên. Đó là lý do nhánh “đã ở đúng phòng” đứng trước nhánh từ chối người mới.

Một người đang ở phòng A xin vào B không được tự động mất A. Ví dụ trả `ROOM_CONFLICT`; giao diện có thể hỏi họ có muốn rời A rồi thực hiện thao tác khác không. Không tự rời phòng đang chơi chỉ vì người đó lỡ bấm một thẻ trong trình duyệt.

### 6.4. Không đánh đồng tiếp nhận và bắt đầu chơi

```mermaid
sequenceDiagram
    participant U as Người chơi
    participant UI as Giao diện
    participant D as Bộ quản lý phòng
    U->>UI: Chọn thẻ phòng
    UI->>D: Xin tham gia theo ID đã chọn
    Note over UI: Đang tham gia, chưa là thành viên
    D->>D: Xét bản ghi hiện tại và điều kiện vào
    alt Đủ điều kiện
        D->>D: Ghi thành viên và cập nhật chỉ mục
        D-->>UI: Thành công và bản nhìn thành viên
        UI-->>U: Trong phòng, chờ bước chuẩn bị
    else Không đủ điều kiện
        D-->>UI: Mã kết quả có nghĩa
        UI-->>U: Giữ ngữ cảnh và gợi ý bước tiếp theo
    end
```

Sơ đồ chỉ là hợp đồng logic. Không có độ trễ, đường truyền hoặc dịch vụ thật nào được đo trong hình. Có thể dùng nó như bảng kiểm khi nối một adapter dịch vụ sau này.

## 7. Sản phẩm mẫu: bộ quản lý phòng trong bộ nhớ

### 7.1. Đầu vào, sản phẩm bàn giao và cách chạy

**Bối cảnh:** nhóm đang thử cửa vào một trò chơi chăm vườn chung trước khi nối engine hoặc dịch vụ. **Đầu vào cụ thể:** tám ngữ cảnh giả lập An, Bình, Chi, Duy, Em, Giang, Hà, Linh; cấu hình mặc định “Vườn chiều”, sức chứa 3, chế độ `chill`, vùng `lab-a`, bản dựng `garden-1`, công khai và mở tham gia. Các ca lời mời, không niêm yết và bản dựng thứ hai là dữ kiện thử bổ sung độc lập trong cùng chương trình, không phải tài khoản hoặc địa chỉ dịch vụ.

**Sản phẩm đầu ra hoàn chỉnh:** file `garden-rooms.cjs` gồm bộ quản lý có các thao tác tạo, tìm, tiếp nhận, cấu hình, rời, đóng và bộ tự kiểm tra. Luồng chính tạo phòng có chủ, lấy thẻ, tiếp nhận Bình và Chi, từ chối Duy khi đầy, xác nhận lại Bình mà không cộng trùng, rồi giải phóng và dọn phòng qua các ca thử. Đầu ra quan sát là kết quả miền có cấu trúc và dòng PASS cuối chương trình; không có màn hình được render hay kết nối gameplay được thiết lập.

**Phân tích lựa chọn thiết kế:**

1. Hai chỉ mục `rooms` và `membership` phục vụ hai câu hỏi khác nhau: phòng có ai và người đang ở đâu. Kiểm tra bất biến nối hai phía sau mỗi thay đổi giúp phát hiện chỗ ảo hoặc tư cách treo, thay vì chỉ nhìn một bộ đếm đúng tình cờ.
2. `card` và `memberView` xuất bản nhìn mới, giữ cấu trúc quản lý trong closure. Vì thẻ chỉ chứa các giá trị nguyên thủy, sửa tên trên thẻ không sửa phòng; danh sách lời mời không phải dữ liệu cần cho người duyệt chọn phòng.
3. `join` dùng dữ liệu hiện tại và không có `await` giữa kiểm tra–ghi trong tiến trình đơn. Cách này cho phép thử sức chứa tất định; nó không thay thế cơ chế nguyên tử của kho dữ liệu khi triển khai nhiều tiến trình.
4. Nhánh đã là thành viên đứng trước việc chặn người mới, nên xác nhận lại không chiếm thêm chỗ hoặc tăng revision. Tuy nhiên kiểm tra bản dựng vẫn diễn ra trước nhánh này theo đúng hợp đồng của bài.

**Ngoại lệ có kết quả kiểm được:** thẻ từng ghi hai chỗ trống vẫn giữ nguyên sau khi Bình và Chi được nhận; Duy nhận `FULL`, không có tư cách thành viên và revision không đổi. Với phòng công khai cần lời mời, Linh có thể thấy thẻ nhưng nhận `INVITE_REQUIRED`; đổi sang không niêm yết chỉ ảnh hưởng tìm kiếm công khai, không tự xóa những người đã ở trong phòng.

Lưu **toàn bộ khối JavaScript sau** thành `garden-rooms.cjs` trên máy học tập có Node.js, rồi chạy `node garden-rooms.cjs`. Không cài gói ngoài. Mã chỉ dùng bộ nhớ và module kiểm tra của Node.js, không đọc tài khoản, không mở socket, không gọi HTTP, không gửi lời mời.

Các đối tượng `people` là ngữ cảnh giả lập đã được cấp sẵn trong cùng chương trình. Việc nhận đúng đối tượng là cách làm ranh giới mô hình rõ ràng, **không phải cơ chế xác thực có thể triển khai qua mạng**. ID phòng tuần tự chỉ để kết quả thử dễ đọc, không phải mã mời hay bí mật. Không dùng cách tạo ID của bài cho một cam kết bảo mật.

```javascript
// RUNNABLE: garden-rooms.cjs
'use strict';
const assert = require('node:assert/strict');

const people = Object.freeze(
  ['an', 'binh', 'chi', 'duy', 'em', 'giang', 'ha', 'linh']
    .map(id => Object.freeze({ id }))
);
const [an, binh, chi, duy, em, giang, ha, linh] = people;

function makeGardenAuthority(contexts) {
  const known = new Set(contexts);
  const knownIds = new Set(contexts.map(p => p.id));
  if (knownIds.size !== contexts.length) {
    throw new Error('Fixture IDs must be unique');
  }
  const rooms = new Map();
  const membership = new Map();
  let nextId = 1;
  const modes = new Set(['chill', 'timed']);
  const regions = new Set(['lab-a', 'lab-b']);
  const builds = new Set(['garden-1', 'garden-2']);
  const visibilities = new Set(['public', 'unlisted']);
  const policies = new Set(['open', 'inviteOnly']);
  const stages = new Set(['waiting', 'playing']);
  const fail = code => ({ ok: false, code });
  const who = actor => known.has(actor) ? actor.id : null;
  const object = value => value !== null &&
    typeof value === 'object' && !Array.isArray(value);

  function card(room) {
    return {
      id: room.id,
      name: room.name,
      capacity: room.capacity,
      memberCount: room.members.size,
      freeSlots: room.capacity - room.members.size,
      visibility: room.visibility,
      joinPolicy: room.joinPolicy,
      mode: room.mode,
      region: room.region,
      build: room.build,
      stage: room.stage,
      locked: room.locked,
      revision: room.revision
    };
  }

  function memberView(room) {
    return {
      ...card(room),
      ownerId: room.ownerId,
      memberIds: [...room.members].sort()
    };
  }

  function checkInvariants() {
    let memberTotal = 0;
    for (const room of rooms.values()) {
      if (!room.members.has(room.ownerId) || room.members.size < 1 ||
          room.members.size > room.capacity) {
        throw new Error('Invalid room membership');
      }
      for (const id of room.members) {
        if (!knownIds.has(id) || membership.get(id) !== room.id) {
          throw new Error('Member index mismatch');
        }
        memberTotal++;
      }
    }
    if (memberTotal !== membership.size) {
      throw new Error('Orphaned member index');
    }
    for (const [id, roomId] of membership) {
      if (!rooms.get(roomId)?.members.has(id)) {
        throw new Error('Missing room membership');
      }
    }
    return true;
  }

  function create(actor, input) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    if (!object(input) || typeof input.name !== 'string') {
      return fail('BAD_CONFIG');
    }
    const name = input.name.normalize('NFC').trim();
    const invitees = input.invitees ?? [];
    if ([...name].length < 1 || [...name].length > 30 ||
        /[\u0000-\u001f\u007f-\u009f]/u.test(name) ||
        !Number.isInteger(input.capacity) ||
        input.capacity < 2 || input.capacity > 6 ||
        !modes.has(input.mode) || !regions.has(input.region) ||
        !builds.has(input.build) ||
        !visibilities.has(input.visibility) ||
        !policies.has(input.joinPolicy) ||
        !Array.isArray(invitees) ||
        invitees.some(id => !knownIds.has(id))) {
      return fail('BAD_CONFIG');
    }
    if (membership.has(actorId)) return fail('ROOM_CONFLICT');
    const id = `garden-${String(nextId++).padStart(3, '0')}`;
    const room = {
      id, name, capacity: input.capacity,
      mode: input.mode, region: input.region, build: input.build,
      visibility: input.visibility, joinPolicy: input.joinPolicy,
      ownerId: actorId, members: new Set([actorId]),
      invitees: new Set(invitees),
      stage: 'waiting', locked: false, revision: 1
    };
    rooms.set(id, room);
    membership.set(actorId, id);
    checkInvariants();
    return { ok: true, room: memberView(room) };
  }

  function list(query) {
    if (!object(query) || !builds.has(query.build) ||
        (query.mode !== undefined && !modes.has(query.mode)) ||
        (query.region !== undefined && !regions.has(query.region)) ||
        (query.includeUnavailable !== undefined &&
          typeof query.includeUnavailable !== 'boolean')) {
      return fail('BAD_FILTER');
    }
    const matches = [...rooms.values()].filter(room => {
      const available = room.stage === 'waiting' && !room.locked &&
        room.members.size < room.capacity;
      return room.visibility === 'public' && room.build === query.build &&
        (query.mode === undefined || room.mode === query.mode) &&
        (query.region === undefined || room.region === query.region) &&
        (query.includeUnavailable === true || available);
    });
    matches.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    return { ok: true, rooms: matches.map(card) };
  }

  function join(actor, input) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    if (!object(input) || typeof input.roomId !== 'string' ||
        !builds.has(input.build)) return fail('BAD_REQUEST');
    const room = rooms.get(input.roomId);
    if (!room) return fail('ROOM_UNAVAILABLE');
    if (room.build !== input.build) return fail('BUILD_MISMATCH');
    const current = membership.get(actorId);
    if (current === room.id) {
      return { ok: true, alreadyMember: true, room: memberView(room) };
    }
    if (current !== undefined) return fail('ROOM_CONFLICT');
    if (room.stage !== 'waiting') return fail('STARTED');
    if (room.locked) return fail('LOCKED');
    if (room.joinPolicy === 'inviteOnly' && !room.invitees.has(actorId)) {
      return fail('INVITE_REQUIRED');
    }
    if (room.members.size >= room.capacity) return fail('FULL');
    // No await between current-state checks and these two mutations.
    room.members.add(actorId);
    membership.set(actorId, room.id);
    room.revision++;
    checkInvariants();
    return { ok: true, alreadyMember: false, room: memberView(room) };
  }

  function configure(actor, roomId, patch) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    const room = rooms.get(roomId);
    if (!room) return fail('ROOM_UNAVAILABLE');
    if (room.ownerId !== actorId) return fail('NOT_OWNER');
    const allowed = new Set(['visibility', 'joinPolicy', 'stage', 'locked']);
    if (!object(patch) || Object.keys(patch).length === 0 ||
        Object.keys(patch).some(key => !allowed.has(key)) ||
        (patch.visibility !== undefined && !visibilities.has(patch.visibility)) ||
        (patch.joinPolicy !== undefined && !policies.has(patch.joinPolicy)) ||
        (patch.stage !== undefined && !stages.has(patch.stage)) ||
        (patch.locked !== undefined && typeof patch.locked !== 'boolean') ||
        Object.values(patch).some(value => value === undefined)) {
      return fail('BAD_CONFIG');
    }
    const changed = Object.entries(patch).some(([key, value]) => room[key] !== value);
    if (changed) {
      Object.assign(room, patch);
      room.revision++;
    }
    checkInvariants();
    return { ok: true, room: memberView(room) };
  }

  function myRoom(actor) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    const room = rooms.get(membership.get(actorId));
    return { ok: true, room: room ? memberView(room) : null };
  }

  function leave(actor) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    const room = rooms.get(membership.get(actorId));
    if (!room) return { ok: true, left: false };
    if (room.ownerId === actorId) return fail('OWNER_MUST_CLOSE');
    room.members.delete(actorId);
    membership.delete(actorId);
    room.revision++;
    checkInvariants();
    return { ok: true, left: true };
  }

  function close(actor, roomId) {
    const actorId = who(actor);
    if (!actorId) return fail('BAD_CONTEXT');
    const room = rooms.get(roomId);
    if (!room) return fail('ROOM_UNAVAILABLE');
    if (room.ownerId !== actorId) return fail('NOT_OWNER');
    for (const id of room.members) membership.delete(id);
    rooms.delete(room.id);
    checkInvariants();
    return { ok: true };
  }

  return Object.freeze({ create, list, join, configure, myRoom,
    leave, close, checkInvariants });
}

function options(patch = {}) {
  return {
    name: 'Vườn chiều', capacity: 3, mode: 'chill', region: 'lab-a',
    build: 'garden-1', visibility: 'public', joinPolicy: 'open',
    invitees: [], ...patch
  };
}

let checks = 0;
function eq(actual, expected) {
  checks++;
  assert.deepStrictEqual(actual, expected);
}
function yes(value) { eq(value, true); }
function expectCode(result, code) { eq(result, { ok: false, code }); }
function request(roomId, build = 'garden-1') { return { roomId, build }; }

const directory = makeGardenAuthority(people);
const created = directory.create(an, options({ name: '  Vườn chiều  ' }));
yes(created.ok);
const mainId = created.room.id;
eq(created.room.name, 'Vườn chiều');
eq(created.room.memberCount, 1);
eq(created.room.freeSlots, 2);
eq(created.room.memberIds, ['an']);
expectCode(directory.create(an, options()), 'ROOM_CONFLICT');
expectCode(directory.create(binh, options({ name: '   ' })), 'BAD_CONFIG');
expectCode(directory.create(binh, options({ capacity: 2.5 })), 'BAD_CONFIG');
expectCode(directory.create(binh, options({ name: 'Vườn\nnhỏ' })), 'BAD_CONFIG');
expectCode(directory.create(binh, options({ invitees: ['unknown-fixture'] })),
  'BAD_CONFIG');
expectCode(directory.create({ id: 'an' }, options()), 'BAD_CONTEXT');

const firstList = directory.list({ build: 'garden-1' });
yes(firstList.ok);
eq(firstList.rooms.length, 1);
const staleCard = firstList.rooms[0];
eq(staleCard.freeSlots, 2);
eq('memberIds' in staleCard, false);
eq('invitees' in staleCard, false);
// Modifying a returned object must not modify the directory.
created.room.memberIds.push('fake-local-row');
eq(directory.myRoom(an).room.memberIds, ['an']);
staleCard.name = 'Chỉ sửa bản sao giao diện';
eq(directory.list({ build: 'garden-1' }).rooms[0].name, 'Vườn chiều');

const joinedBinh = directory.join(binh, request(mainId));
yes(joinedBinh.ok);
eq(joinedBinh.alreadyMember, false);
eq(joinedBinh.room.memberCount, 2);
const joinedChi = directory.join(chi, request(mainId));
yes(joinedChi.ok);
eq(joinedChi.room.memberCount, 3);
eq(staleCard.freeSlots, 2); // A snapshot, not a live seat reservation.
expectCode(directory.join(duy, request(mainId)), 'FULL');
eq(directory.myRoom(duy).room, null);
eq(directory.list({ build: 'garden-1' }).rooms.length, 0);
eq(directory.list({ build: 'garden-1', includeUnavailable: true })
  .rooms[0].freeSlots, 0);
const beforeRetry = directory.myRoom(binh).room.revision;
eq(directory.join(binh, request(mainId)).alreadyMember, true);
eq(directory.myRoom(binh).room.revision, beforeRetry);
eq(directory.myRoom(an).room.memberCount, 3);

yes(directory.leave(binh).left);
eq(directory.leave(binh).left, false);
yes(directory.join(duy, request(mainId)).ok);
expectCode(directory.leave(an), 'OWNER_MUST_CLOSE');
expectCode(directory.configure(chi, mainId, { locked: true }), 'NOT_OWNER');
const revisionBeforeBadPatch = directory.myRoom(an).room.revision;
expectCode(directory.configure(an, mainId, { capacity: 20 }), 'BAD_CONFIG');
eq(directory.myRoom(an).room.revision, revisionBeforeBadPatch);
yes(directory.configure(an, mainId, { visibility: 'unlisted' }).ok);
eq(directory.list({ build: 'garden-1', includeUnavailable: true }).rooms.length, 0);
eq(directory.myRoom(chi).room.id, mainId);

const second = directory.create(em, options({ name: 'Vườn không niêm yết',
  visibility: 'unlisted' }));
yes(second.ok);
const secondId = second.room.id;
expectCode(directory.join(duy, request(secondId)), 'ROOM_CONFLICT');
yes(directory.join(binh, request(secondId)).ok);
const invited = directory.create(giang, options({ name: 'Vườn lời mời',
  joinPolicy: 'inviteOnly', invitees: ['ha'] }));
yes(invited.ok);
const invitedId = invited.room.id;
const visibleInvited = directory.list({ build: 'garden-1' }).rooms;
eq(visibleInvited.map(row => row.id), [invitedId]);
eq(visibleInvited[0].joinPolicy, 'inviteOnly');
expectCode(directory.join(linh, request(invitedId)), 'INVITE_REQUIRED');
yes(directory.join(ha, request(invitedId)).ok);
yes(directory.configure(giang, invitedId, { locked: true }).ok);
expectCode(directory.join(linh, request(invitedId)), 'LOCKED');
eq(directory.join(ha, request(invitedId)).alreadyMember, true);
yes(directory.configure(giang, invitedId, { locked: false,
  stage: 'playing' }).ok);
expectCode(directory.join(linh, request(invitedId)), 'STARTED');
eq(directory.join(ha, request(invitedId)).alreadyMember, true);
expectCode(directory.join(linh, request(invitedId, 'garden-2')), 'BUILD_MISMATCH');
expectCode(directory.close(ha, invitedId), 'NOT_OWNER');
yes(directory.close(giang, invitedId).ok);
eq(directory.myRoom(ha).room, null);
eq(directory.myRoom(giang).room, null);
expectCode(directory.join(linh, request(invitedId)), 'ROOM_UNAVAILABLE');

const buildTwo = directory.create(linh, options({ build: 'garden-2',
  region: 'lab-b', mode: 'timed' }));
yes(buildTwo.ok);
eq(directory.list({ build: 'garden-1', includeUnavailable: true }).rooms.length, 0);
eq(directory.list({ build: 'garden-2', region: 'lab-b', mode: 'timed' })
  .rooms.map(row => row.id), [buildTwo.room.id]);
eq(directory.list({ build: 'garden-2', region: 'lab-a' }).rooms, []);
expectCode(directory.list({ build: 'unsupported-build' }), 'BAD_FILTER');
expectCode(directory.list({ build: 'garden-1', includeUnavailable: 'yes' }),
  'BAD_FILTER');
yes(directory.checkInvariants());
yes(directory.close(an, mainId).ok);
eq(directory.myRoom(chi).room, null);
eq(directory.myRoom(duy).room, null);
yes(directory.close(em, secondId).ok);
eq(directory.myRoom(binh).room, null);
yes(directory.close(linh, buildTwo.room.id).ok);
eq(directory.list({ build: 'garden-1', includeUnavailable: true }).rooms, []);

// Deterministic repeated admissions at each allowed capacity.
// Calls are sequential; this is NOT a multi-process concurrency test.
for (let round = 0; round < 60; round++) {
  const lab = makeGardenAuthority(people);
  const capacity = 2 + (round % 5);
  const open = lab.create(an, options({ capacity }));
  yes(open.ok);
  const id = open.room.id;
  for (let i = 1; i < people.length; i++) {
    const result = lab.join(people[i], request(id));
    if (i < capacity) yes(result.ok);
    else expectCode(result, 'FULL');
    const view = lab.myRoom(an).room;
    eq(view.memberCount, Math.min(i + 1, capacity));
    eq(view.freeSlots, capacity - view.memberCount);
    yes(lab.checkInvariants());
  }
  for (let i = 0; i < capacity; i++) {
    const retry = lab.join(people[i], request(id));
    yes(retry.ok);
    eq(retry.alreadyMember, true);
    eq(retry.room.memberCount, capacity);
  }
  eq(lab.list({ build: 'garden-1' }).rooms, []);
  yes(lab.close(an, id).ok);
  for (const person of people) eq(lab.myRoom(person).room, null);
  yes(lab.checkInvariants());
}
console.log(`PASS garden authority: ${checks} assertions`);
```

Với nguyên khối hiện tại, dòng kết quả cuối là `PASS garden authority: 3195 assertions`. Một assertion không đạt sẽ làm chương trình dừng với lỗi thay vì in dòng PASS. Số lượng assertion không phải số người dùng đồng thời hay một chỉ số hiệu năng.

### 7.2. Đọc mã theo ranh giới trách nhiệm

`makeGardenAuthority` giữ hai `Map` trong closure. Giao diện chỉ nhận kết quả qua hàm, không được giữ tham chiếu tới `members` hoặc `invitees`. `card` chỉ xuất các giá trị nguyên thủy; `memberView` tạo một mảng ID mới. Khi bài kiểm thử sửa bản sao trả về, dữ liệu bên trong không đổi.

`create` kiểm tra tất cả dữ liệu trước khi ghi. Một tên trống hoặc sức chứa phân số không được để lại phòng dở dang. Tập `invitees` cũng được sao chép khi tạo nên việc sửa mảng đầu vào về sau không phải cách thay đổi quyền vào.

`list` không thêm người vào đâu cả. Phòng cần lời mời vẫn được thấy nếu công khai và phù hợp các điều kiện khả dụng mặc định. Do đó mã không dùng `list().rooms.includes(...)` làm bằng chứng người xin tham gia đã có quyền.

`join` không tin số chỗ trống trên thẻ. Nó dùng `room.members.size` trong bộ quản lý ngay trước lúc thêm thành viên. Kết quả `FULL` không sửa chỉ mục người chơi. Các lần thử tiếp theo bắt đầu từ một trạng thái không bị dính nửa thao tác trước.

`configure` minh họa việc khóa tiếp nhận, thay khả năng niêm yết và giai đoạn. Nó không đổi sức chứa giữa chừng. Bài cho chủ đưa giai đoạn về `waiting` để thử mô hình; đây không phải quy trình kết thúc hoặc khởi động lại một ván gameplay thật.

`leave` và `close` xuất hiện vì luồng tạo/tham gia cần một cách giải phóng thành viên để thử lại đúng luật. Chúng không xử lý mất kết nối, chuyển chủ, hết hạn phòng, người xem hoặc nhiều chỗ được đặt cùng lúc cho một nhóm. Đừng suy từ vài dòng xóa `Map` rằng các chủ đề đó đã được giải quyết.

### 7.3. Các phép thử chứng minh điều gì?

| Nhóm thử | Tình huống | Điều được xác nhận |
|---|---|---|
| Tạo | Tên có khoảng trắng, tên trống, sức chứa phân số | Chuẩn hóa theo hợp đồng; từ chối cấu hình sai |
| Thành viên ban đầu | Người tạo mở phòng | Người tạo đã chiếm một chỗ |
| Ảnh chụp | Giữ thẻ cũ rồi nhận thêm hai người | Thẻ cũ không cập nhật ngầm và không dành chỗ |
| Sức chứa | Người tiếp theo xin vào phòng đầy | Trả `FULL`, không thêm chỉ mục thành viên |
| Lặp | Người đã ở phòng gọi `join` lại | Không thêm người, không tăng revision |
| Chính sách | Phòng công khai cần lời mời | Thấy được không đồng nghĩa vào được |
| Không niêm yết | Chủ đổi hiển thị hoặc tạo phòng không niêm yết | Không có trên kết quả công khai; thành viên hiện tại còn nguyên |
| Vòng đời | Chủ khóa hoặc chuyển sang đang chơi | Người mới bị từ chối; người đã vào được xác nhận lại |
| Bản dựng | Phòng và người xin vào khác build | Trả lỗi tương thích trước khi nhận người |
| Xung đột | Người đang ở A xin vào B | Không tự rời A |
| Quyền chủ | Thành viên thường cấu hình/đóng | Không được thay trạng thái phòng |
| Dọn dẹp | Chủ đóng phòng | Không còn chỉ mục thành viên treo |
| Lặp tất định | 60 vòng, sức chứa lần lượt 2–6 | Bất biến giữ qua nhiều chuỗi thao tác tuần tự |

Các thử nghiệm đó không đo độ trễ, thông lượng, khả năng chịu lỗi máy chủ, dịch vụ nhiều vùng hay bảo mật triển khai. “Nhiều lời gọi” trong vòng `for` không đồng nghĩa “nhiều tiến trình ghi đồng thời”. Nếu chuyển mô hình sang một adapter thật, cần thêm bộ thử phù hợp ranh giới mới thay vì mang nguyên kết luận này sang.

## 8. Thiết kế phản hồi lỗi có ích

### 8.1. Không gom mọi thất bại thành “không kết nối được”

| Mã của mô hình | Thông điệp nên hướng tới | Hành động phù hợp |
|---|---|---|
| `BAD_CONFIG` | Cấu hình phòng chưa hợp lệ | Đánh dấu trường sai, giữ những trường còn lại |
| `BAD_FILTER` | Bộ lọc chưa hợp lệ | Sửa bộ lọc, không xóa phòng người chơi đang ở |
| `BAD_REQUEST` | Chưa thể xử lý lựa chọn này | Hủy lựa chọn lỗi, cho làm mới |
| `ROOM_UNAVAILABLE` | Phòng không còn khả dụng | Quay về danh sách và giữ bộ lọc |
| `BUILD_MISMATCH` | Phòng dùng bản dựng khác | Giải thích cần bản dựng tương thích, không thử vào liên tục |
| `FULL` | Phòng vừa đủ người | Làm mới hoặc chọn phòng khác |
| `INVITE_REQUIRED` | Phòng này cần lời mời | Cho quay lại hoặc dùng luồng lời mời hợp lệ của sản phẩm |
| `LOCKED` | Chủ phòng đang khóa tiếp nhận | Chọn phòng khác hoặc làm mới khi người dùng muốn |
| `STARTED` | Phòng đã bắt đầu và không nhận thêm người | Chọn phòng đang chờ |
| `ROOM_CONFLICT` | Bạn đang ở một phòng khác | Cho xem phòng hiện tại; chỉ rời nếu người dùng chọn rõ |
| `NOT_OWNER` | Chỉ chủ phòng được thực hiện thao tác này | Giữ trạng thái, không giả vờ đã thay đổi |
| `OWNER_MUST_CLOSE` | Bạn là chủ; ví dụ yêu cầu đóng phòng | Giải thích việc đóng sẽ kết thúc phòng cho mọi thành viên |
| `BAD_CONTEXT` | Ngữ cảnh giả lập chưa hợp lệ | Lỗi thiết lập chương trình học, không yêu cầu người thật đăng nhập |

Đây là cách diễn đạt sản phẩm, không bắt buộc hiển thị nguyên mã nội bộ cho người chơi. Trong chương trình thật, lớp adapter cần ánh xạ mã dịch vụ về các kết quả miền trò chơi đã định nghĩa. Không viết một chuỗi thông báo chung rồi bắt giao diện suy đoán bằng cách tìm từ khóa trong câu tiếng Anh của SDK.

Tài liệu API Lobby của Unity nêu các trường hợp tham gia có thể thất bại khi phòng đầy hoặc phòng bị xóa trong quá trình xử lý. Điều đó củng cố yêu cầu xử lý thất bại sau khi tìm thấy, chứ không biến một thẻ tìm kiếm thành lời hứa tiếp nhận. Mô hình và mã lỗi trong bài là thiết kế riêng, không phải bản sao tên lỗi Unity. [Unity: Lobby API, các thao tác Join](https://docs.unity.com/en-us/oas-lobby/1.0.0)

### 8.2. Một trạng thái lỗi tốt giữ lại ngữ cảnh

Bình chọn “Vườn chiều” và nhận `FULL`. Giao diện nên giữ nhãn phòng đủ lâu để Bình hiểu phòng nào vừa đầy, không nhảy sang một phòng khác rồi gán lỗi lên thẻ mới.

Một phản hồi rõ:

> “Vườn chiều vừa đủ người. Bạn chưa được thêm vào phòng. Làm mới danh sách hoặc chọn phòng khác.”

Một phản hồi mơ hồ:

> “Có lỗi. Thử lại.”

Một phản hồi sai:

> “Đã vào phòng, đang chờ tải.”

Với lỗi bản dựng, lặp lại yêu cầu không tự thay đổi tương thích. Với lỗi đầy, có thể thử lại sau một thay đổi thật, nhưng giao diện không nên tự quay vòng gửi yêu cầu liên tục. Với phòng cần lời mời, hướng người dùng tới một luồng được hỗ trợ, không gợi ý thử các mã hoặc ID khác.

### 8.3. Âm thanh và chuyển cảnh phải theo kết quả

Tiếng bấm nút có thể phát ngay để phản hồi thao tác. Âm thanh “đã tham gia” nên chờ kết quả thành công. Tương tự, không phát nhạc trong phòng hay khóa màn hình danh sách chỉ vì một thẻ vừa được chọn.

Nếu một bước tải cảnh sau khi vào phòng thất bại, hãy nói đúng bước đó. Không làm mất thông tin rằng người chơi vẫn còn tư cách thành viên hoặc cần một thao tác rời rõ ràng. Mô hình bài chưa triển khai bước tải này, nhưng ranh giới cần có ngay trên sơ đồ thiết kế.

## 9. Mã độc lập: ngăn kết quả tìm cũ ghi đè màn hình mới

### 9.1. Máy trạng thái tối thiểu cho màn hình duyệt phòng

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Bắt đầu tìm
    Loading --> Ready: Kết quả hiện hành có phòng
    Loading --> Empty: Kết quả hiện hành rỗng
    Loading --> Error: Lần tìm hiện hành thất bại
    Ready --> Loading: Đổi bộ lọc hoặc làm mới
    Empty --> Loading: Tìm lại
    Error --> Loading: Thử lại
    Ready --> Idle: Rời màn hình
    Loading --> Idle: Rời màn hình và tăng epoch
```

Một kết quả của epoch cũ không có mũi tên thay đổi trạng thái. Tại `Loading`, có thể giữ danh sách lần trước như nội dung tham khảo, nhưng phải tắt thao tác tham gia từ danh sách cũ và đánh dấu chưa cập nhật. Tại `Error`, kết quả cũ cũng không được giả dạng kết quả mới thành công.

### 9.2. Bộ giảm trạng thái và thử nghiệm

Lưu nguyên khối tiếp theo thành `garden-browser.cjs`, chạy `node garden-browser.cjs`. Khối này độc lập với khối quản lý phòng. Các “phản hồi” là mảng tạo sẵn được chuyển vào hàm, không có tìm kiếm hay kết nối thật.

```javascript
// RUNNABLE: garden-browser.cjs
'use strict';
const assert = require('node:assert/strict');

function emptyBrowser() {
  return { epoch: 0, status: 'idle', rows: [],
    selectedId: null, error: null };
}
function startSearch(state) {
  return { ...state, epoch: state.epoch + 1, status: 'loading',
    selectedId: null, error: null };
}
function finishSearch(state, epoch, rows) {
  if (epoch !== state.epoch || state.status !== 'loading') return state;
  return { ...state, status: rows.length ? 'ready' : 'empty',
    rows: rows.map(row => ({ ...row })), selectedId: null, error: null };
}
function failSearch(state, epoch, error) {
  if (epoch !== state.epoch || state.status !== 'loading') return state;
  return { ...state, status: 'error', selectedId: null, error };
}
function selectRoom(state, id) {
  if (state.status !== 'ready' || !state.rows.some(row => row.id === id)) {
    return state;
  }
  return { ...state, selectedId: id };
}
function canSubmitOpenJoin(state) {
  if (state.status !== 'ready') return false;
  const row = state.rows.find(item => item.id === state.selectedId);
  return !!row && row.stage === 'waiting' && !row.locked &&
    row.freeSlots > 0 && row.joinPolicy === 'open';
}
function leaveBrowser(state) {
  return { ...emptyBrowser(), epoch: state.epoch + 1 };
}

let checks = 0;
function eq(a, b) { checks++; assert.deepStrictEqual(a, b); }
const a = { id: 'fixture-a', stage: 'waiting', locked: false,
  freeSlots: 1, joinPolicy: 'open' };
const b = { ...a, id: 'fixture-b' };
let state = emptyBrowser();
eq(canSubmitOpenJoin(state), false);
state = startSearch(state);
const firstEpoch = state.epoch;
state = startSearch(state);
const secondEpoch = state.epoch;
eq(secondEpoch > firstEpoch, true);
eq(finishSearch(state, firstEpoch, [a]), state);
state = finishSearch(state, secondEpoch, [b]);
eq(state.status, 'ready');
eq(state.rows.map(row => row.id), ['fixture-b']);
eq(canSubmitOpenJoin(state), false);
state = selectRoom(state, b.id);
eq(canSubmitOpenJoin(state), true);
const oldReady = state;
eq(selectRoom(state, 'not-a-selected-fixture'), state);
state = startSearch(state);
eq(state.rows.length, 1); // Old rows may be displayed as stale.
eq(state.selectedId, null);
eq(canSubmitOpenJoin(state), false);
const thirdEpoch = state.epoch;
state = failSearch(state, thirdEpoch, 'SAMPLE_UNAVAILABLE');
eq(state.status, 'error');
eq(state.rows.length, 1);
eq(canSubmitOpenJoin(state), false);
eq(finishSearch(state, thirdEpoch, [a]), state);
state = startSearch(state);
state = finishSearch(state, state.epoch, []);
eq(state.status, 'empty');
eq(state.error, null);
state = startSearch(state);
const pendingEpoch = state.epoch;
state = leaveBrowser(state);
eq(state.status, 'idle');
eq(state.rows, []);
eq(finishSearch(state, pendingEpoch, [a]), state);
eq(failSearch(state, pendingEpoch, 'LATE_ERROR'), state);
eq(canSubmitOpenJoin(oldReady), true);

for (const patch of [
  { freeSlots: 0 }, { locked: true }, { stage: 'playing' },
  { joinPolicy: 'inviteOnly' }
]) {
  let restricted = startSearch(emptyBrowser());
  restricted = finishSearch(restricted, restricted.epoch, [{ ...a, ...patch }]);
  restricted = selectRoom(restricted, a.id);
  eq(canSubmitOpenJoin(restricted), false);
}
const rows = [{ ...a }];
let copied = startSearch(emptyBrowser());
copied = finishSearch(copied, copied.epoch, rows);
rows[0].freeSlots = 0;
eq(copied.rows[0].freeSlots, 1);
console.log(`PASS garden browser: ${checks} assertions`);
```

Với nguyên khối này, dòng kết quả cuối là `PASS garden browser: 27 assertions`. Các phản hồi đảo thứ tự được cấp bằng dữ liệu thử tất định, không phải lấy từ một dịch vụ đang chạy.

`canSubmitOpenJoin` chỉ trả lời nút tham gia **mở** có nên bật theo ảnh chụp đang hiển thị không. Kể cả khi trả `true`, `join` vẫn có thể trả `FULL`, `LOCKED` hoặc kết quả khác vì dữ liệu đã đổi. Với người được mời, sản phẩm cần một nhánh đã nhận lời mời hợp lệ; không sửa hàm này thành “cứ thấy phòng thì vào”.

Bộ giảm trạng thái không chứa trường “đã là thành viên” vì nó chỉ quản lý màn hình tìm. Trạng thái chờ tham gia là một thao tác miền riêng. Nếu người dùng bấm quay lại trong lúc yêu cầu tham gia thật đang chờ, việc không vẽ kết quả lên màn hình cũ chưa nói gì về việc bộ quản lý đã nhận người đó hay chưa. Cần nhận kết quả và đối chiếu tư cách thành viên theo hợp đồng adapter; không đánh dấu “đã hủy ở máy chủ” bằng việc tăng epoch.

Việc sao chép nông các thẻ ở đây đủ vì mọi trường của thẻ dùng trong ví dụ là giá trị nguyên thủy. Nếu bổ sung cấu trúc lồng như danh sách nhãn, phải xem lại cách tạo bản nhìn. Không áp dụng kết luận sao chép nông đủ cho mọi dữ liệu phòng.

## 10. Một kịch bản tích hợp trên giấy

Dùng các bước dưới đây để nối mô hình dữ liệu và giao diện mà không cần giả vờ có mạng thật.

### 10.1. Dữ kiện độc lập

- An tạo phòng “Vườn sau nhà”, sức chứa 3, `public`, `open`, `chill`, `lab-a`, `garden-1`.
- Bình và Chi dùng `garden-1`.
- Duy cũng dùng `garden-1` nhưng chưa tham gia phòng nào.
- Cả Bình và Chi đã xem thẻ ở revision 1, ghi `1/3`.
- Thứ tự tiếp nhận do bộ quản lý thực hiện là Bình, Chi, rồi Duy.

### 10.2. Kết quả kỳ vọng

| Bước | Quyết định | Số người | Revision |
|---|---|---:|---:|
| Tạo | An là thành viên đầu tiên | 1 | 1 |
| Bình tham gia | Thành công | 2 | 2 |
| Chi tham gia | Thành công | 3 | 3 |
| Duy tham gia | `FULL` | 3 | 3 |
| Bình gọi tham gia lại | Thành công, `alreadyMember: true` | 3 | 3 |
| Chi rời | Thành công | 2 | 4 |
| Duy tham gia theo cùng ID hợp lệ | Thành công | 3 | 5 |

Lưu ý lần thử của Duy bị từ chối không tăng revision, vì không có thay đổi phòng. Lần Bình xác nhận lại tư cách thành viên cũng không tăng revision. Revision không phải bộ đếm mọi yêu cầu nhận được.

### 10.3. Những câu giao diện tương ứng

- Sau khi An tạo: “Đã tạo Vườn sau nhà. 1/3 người.”
- Trong khi Bình chờ: “Đang tham gia Vườn sau nhà…”
- Khi Bình được nhận: “Đã vào phòng. Chờ chuẩn bị.”
- Khi Duy bị từ chối: “Vườn sau nhà vừa đủ người. Bạn chưa được thêm vào.”
- Khi Chi rời: “Đã rời phòng.” Không đóng phòng của An.

Trong một sản phẩm thật, bạn có thể dùng chữ ngắn hơn. Nhưng câu chữ phải bảo toàn ai đã làm gì và điều gì đã được xác nhận. Không dùng thông báo thành công của lần thử trước để che một lần thử khác vừa thất bại.

## Lỗi thường gặp và cách sửa

### “Đã kiểm tra trên giao diện rồi”

**Biểu hiện / cách làm sai:** Giao diện vừa hiển thị còn chỗ nhưng người tiếp theo vẫn bị từ chối; mã sai vẫn chuyển họ sang màn hình trong phòng.

**Sai ở đâu:** dữ liệu giao diện có thể cũ, có thể bị lỗi và chỉ là một góc nhìn. Nó không quản lý toàn bộ yêu cầu từ người khác.

**Sửa:** giữ kiểm tra giao diện để giúp người dùng, nhưng kiểm tra lại mọi điều kiện tiếp nhận tại bộ quản lý thẩm quyền. Kiểm thử bằng cách lấy danh sách, thay trạng thái phòng, rồi mới xin tham gia.

### Dùng tên phòng làm khóa

**Biểu hiện / cách làm sai:** Người chơi chọn “Vườn nhỏ” nhưng vào nhầm một phòng khác trùng tên, hoặc lựa chọn cũ hỏng sau khi tên thay đổi.

**Sai ở đâu:** hai người có thể cùng đặt “Vườn nhỏ”; tên có thể được chuẩn hóa hoặc thay đổi; bản địa hóa có thể ảnh hưởng cách hiển thị.

**Sửa:** chọn theo ID bất biến trong phạm vi vòng đời phòng. Tên phục vụ người đọc. Trong dữ liệu thử, giữ riêng biến `roomId` từ kết quả `create`, không tìm bằng cách đoán tên.

### Dùng `maxGuests` nhưng giao diện ghi “số người”

**Biểu hiện / cách làm sai:** Thẻ ghi 4 người nhưng phòng nhận tổng cộng 5 người; số chỗ trống ngay sau tạo lớn hơn giới hạn thực tế một chỗ.

**Sai ở đâu:** người tạo không được đếm nhất quán. Phòng ghi 4 người lại nhận người tạo và bốn khách thành 5.

**Sửa:** định nghĩa đơn vị trước: `capacity` là **tổng thành viên**, bao gồm chủ. Viết một phép thử ngay sau tạo: `memberCount === 1` và `freeSlots === capacity - 1`.

### Tự xóa phòng khỏi bộ nhớ giao diện khi một người rời

**Biểu hiện / cách làm sai:** Một thành viên rời khiến giao diện báo cả phòng đã đóng, trong khi chủ và những người khác vẫn còn ở đó.

**Sai ở đâu:** rời với tư cách thành viên thường và đóng với tư cách chủ là hai tác động khác nhau.

**Sửa:** đặt hai thao tác miền rõ tên và hai phản hồi khác nhau. Trong bài, chủ rời nhận `OWNER_MUST_CLOSE` để buộc xử lý tác động lên cả nhóm.

### Bắt buộc revision phải khớp dù không cần

**Biểu hiện / cách làm sai:** Người xin vào bị từ chối liên tục vì thẻ cũ dù phòng hiện tại vẫn mở và có chỗ, tạo thêm bước làm mới không cần thiết.

**Sai ở đâu:** một thay đổi vô hại hoặc người khác rời có thể làm revision tăng trong khi phòng lại có nhiều chỗ hơn. Từ chối máy móc gây nhiều lần thử không cần thiết.

**Sửa:** quyết định rõ revision đang bảo vệ hợp đồng nào. Ở thao tác tham gia của bài, điều kiện hiện tại mới quan trọng. Ở một thao tác chỉnh sửa có tiền điều kiện riêng, revision có thể mang vai trò khác; không trộn hai mục đích.

### Lỗi tìm kiếm làm mất phòng đang tham gia

**Biểu hiện / cách làm sai:** Chỉ một lần làm mới danh sách thất bại đã khiến màn hình tuyên bố người chơi không còn ở phòng hoặc cho tạo phòng trùng.

**Sai ở đâu:** truy vấn danh sách và tư cách thành viên bị dùng chung một biến `currentRoom`. Khi query lỗi, mã đặt biến về `null` rồi tưởng người chơi đã rời.

**Sửa:** lưu trạng thái màn hình duyệt riêng với kết quả tư cách thành viên. Một lỗi đọc danh sách không phải thao tác rời phòng.

### Gọi “không niêm yết” là “đã bảo mật”

**Biểu hiện / cách làm sai:** Thẻ gắn nhãn riêng tư nhưng thiết kế chỉ ẩn phòng khỏi danh sách, khiến nhóm cam kết kiểm soát quyền vào khi chưa có điều kiện tương ứng.

**Sai ở đâu:** khả năng khám phá và điều kiện tiếp nhận là hai câu hỏi khác nhau; một nhãn giao diện không thay thế kiểm tra quyền.

**Sửa:** đặt tên chính xác, ghi chính sách riêng, và chỉ nhận những người đáp ứng điều kiện thực tế. Không đưa dữ liệu dành cho thành viên hay danh sách được mời vào thẻ công khai. Không kiểm thử bằng cách thử ID trên dịch vụ thật.

### Vòng lặp test được gọi là thử tải mạng

**Biểu hiện / cách làm sai:** Báo cáo gọi vòng lặp đồng bộ là thử tải online và kết luận hệ thống thật đã chịu được nhiều người, dù không có đường truyền hay dịch vụ nào được thử.

**Sai ở đâu:** mô hình một tiến trình không có đường truyền, kho dữ liệu chia sẻ hay cạnh tranh giữa máy chủ.

**Sửa:** ghi đúng phạm vi: kiểm thử bất biến và các thứ tự thao tác đồng bộ trong bộ nhớ. Khi có tích hợp thật, bổ sung kiểm thử được cho phép trong môi trường thử riêng, theo giới hạn của dịch vụ và dữ liệu giả. Bài này không cung cấp công cụ tạo lưu lượng.

## Bài thực hành

Các bài sau dùng dữ kiện riêng, không cộng dồn thành một hệ thống hoặc một phiên chạy. Có thể giải trên giấy hoặc bằng chương trình thuần bộ nhớ. Không cần tài khoản hay dịch vụ thật.

### Bài 1. Đọc chính sách trước khi bấm

Bốn phòng cùng bản dựng, đang chờ, không khóa và còn chỗ:

| Phòng | `visibility` | `joinPolicy` | Người X được mời? |
|---|---|---|---|
| A | `public` | `open` | Không |
| B | `public` | `inviteOnly` | Không |
| C | `unlisted` | `open` | Không |
| D | `unlisted` | `inviteOnly` | Có |

**Yêu cầu:** xác định phòng nào có thể nằm trong tìm kiếm công khai mặc định; với các ID đã được luồng hợp lệ cung cấp sẵn, X có thể được nhận vào phòng nào; giải thích vì sao hai tập kết quả khác nhau. Không dùng cách thử các ID để tìm phòng.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

Tìm kiếm công khai có A và B. Nếu xét riêng từng yêu cầu, X chưa ở phòng khác, có ID do luồng hợp lệ cấp và mọi điều kiện còn lại đúng thì A, C, D có thể tiếp nhận X. B từ chối vì thiếu lời mời. C không được tìm thấy qua danh sách công khai nhưng luật của đề là không niêm yết, không phải cấm tham gia. D thêm điều kiện lời mời và X đáp ứng. Đây là các ca độc lập; nếu đã vào A thì luật một phòng mỗi người sẽ làm yêu cầu tiếp theo gặp xung đột.

</details>

### Bài 2. Thẻ cũ và chỗ cuối

Phòng có sức chứa 4, đã có chủ và một thành viên. A và B cùng giữ thẻ ghi `2/4`, revision 2. Trước khi họ xin vào, C được nhận. Sau đó bộ quản lý xử lý A rồi B.

**Yêu cầu:** lập bảng số thành viên, revision và kết quả sau C, A, B. Giả sử mọi điều kiện ngoài sức chứa đều đúng. Nêu một thông báo phù hợp cho B và một khẳng định không được đưa ra về thời điểm bấm nút.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

C thành công: 3/4, revision 3. A thành công: 4/4, revision 4. B nhận `FULL`: vẫn 4/4, revision 4. Có thể nói “Phòng vừa đủ người; bạn chưa được thêm vào. Hãy làm mới hoặc chọn phòng khác.” Không kết luận B bấm muộn hơn A chỉ từ thứ tự xử lý; đề chỉ cung cấp thứ tự bộ quản lý, không cung cấp thứ tự thao tác ngoài giao diện. Thẻ 2/4 không giữ hai chỗ cho hai người xem.

</details>

### Bài 3. Tách dữ liệu công khai

Một bản ghi nội bộ có `id`, `name`, `capacity`, `members`, `ownerId`, `invitees`, `joinPolicy`, `region`, `mode`, `build`, `locked`, `stage`, `revision`.

**Yêu cầu:** thiết kế một thẻ công khai tối đa 12 trường để người chơi chọn phòng; chỉ rõ hai giá trị được suy ra; chỉ rõ dữ liệu nào không cần công bố trong bài; nêu vì sao trả nguyên `members` kiểu `Set` là ý tưởng không tốt ngay cả trong mô hình bộ nhớ.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Một đáp án dùng đúng 12 trường: `id`, `name`, `capacity`, `memberCount`, `freeSlots`, `region`, `mode`, `build`, `locked`, `stage`, `revision`, `joinPolicy`. Hai giá trị suy ra là `memberCount = members.size` và `freeSlots = capacity - members.size`. Vì đây là thẻ trong danh sách công khai, không cần lặp thêm trường hiển thị công khai trên từng thẻ của bài tập.

Không cần đưa `invitees`, toàn bộ ID thành viên hay quyền chủ lên thẻ trong thiết kế của bài. Trả tham chiếu tới `Set` nội bộ làm bên nhận có thể sửa dữ liệu mà không qua thao tác quản lý, phá cả số chỗ và chỉ mục. Trả bản nhìn cần thiết, không trả cấu trúc quản lý có thể biến đổi.

</details>

### Bài 4. Phản hồi tìm kiếm đảo thứ tự

Màn hình bắt đầu tìm Q1 cho `lab-a`, nhận epoch 7. Người chơi đổi sang `lab-b`, bắt đầu Q2 với epoch 8. Q2 thành công với hai phòng. Sau đó Q1 thành công với năm phòng. Cuối cùng người chơi rời màn hình trước một thông báo lỗi muộn của Q2.

**Yêu cầu:** sau mỗi bước, nêu epoch hiện hành, danh sách nào được hiển thị và liệu có nên áp dụng lỗi muộn không. Thiết kế thêm một phép thử cho nhánh kết quả rỗng, phân biệt nó với lỗi.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

Khi Q1 bắt đầu: epoch 7, trạng thái loading. Khi Q2 bắt đầu: epoch 8, vẫn loading; không cho thao tác dựa trên kết quả cũ. Q2 thành công: ready, epoch 8, hai phòng vùng B. Q1 đến: bị bỏ qua, không đổi epoch hay hai phòng. Rời màn hình tăng epoch thành 9, về idle, bỏ danh sách. Lỗi muộn Q2 không được áp dụng vì epoch 8 khác 9.

Phép thử rỗng: bắt đầu một lần tìm mới, trả `[]` cho đúng epoch; mong đợi `status === 'empty'`, `rows.length === 0`, `error === null`. Lỗi lấy dữ liệu phải là `error`, không được biến thành “không có phòng”. Trong bộ giảm trạng thái của bài, phản hồi thứ hai cho một lần đã hoàn tất cũng không ghi đè, do trạng thái không còn loading.

</details>

### Bài 5. Cùng người, hai yêu cầu

Trong một ca độc lập, Bình đã ở phòng A. A chuyển sang đang chơi rồi khóa tiếp nhận. Bình gọi lại `join(A)` với bản dựng đúng. Tiếp theo Bình chọn phòng B đang mở, nhưng chưa rời A.

**Yêu cầu:** kết quả mỗi lời gọi theo hợp đồng của bài là gì; số người A có đổi không; vì sao kiểm tra “đã ở cùng phòng” đứng trước “đang chơi”; giao diện nên làm gì thay vì tự động rời A?

<details>
<summary>Đáp án gợi ý Bài 5</summary>

Gọi lại A thành công với `alreadyMember: true`; số người và revision không tăng do lời gọi lặp. Nhánh này xác nhận tư cách đã có, không tiếp nhận người mới nên không bị khóa/chơi chặn. Xin vào B trả `ROOM_CONFLICT`; A không đổi. Giao diện nên cho Bình xem phòng hiện tại hoặc chọn rõ một thao tác rời, kèm tác động thích hợp. Không tự rời một phòng đang chơi chỉ vì chọn nhầm thẻ. Nếu Bình là chủ thì theo luật ví dụ phải xử lý thao tác đóng, không giả vờ là rời bình thường.

</details>

### Bài 6. Viết tiêu chí chấp nhận không vượt bằng chứng

Nhóm làm nguyên mẫu có hai khối mã trong bài. Một thành viên báo: “Đã kiểm tra 60 vòng nên hệ thống online chịu tải, mã phòng riêng an toàn và kết nối gameplay thành công.”

**Yêu cầu:** viết lại báo cáo thành 4–6 câu chính xác; liệt kê ít nhất bốn tiêu chí chấp nhận cho phạm vi hiện có và ba điều còn ngoài phạm vi. Không đề xuất tạo lưu lượng lên dịch vụ thật để chứng minh.

<details>
<summary>Đáp án gợi ý Bài 6</summary>

Một báo cáo phù hợp: “Đã chạy mô hình phòng trong bộ nhớ qua các chuỗi gọi đồng bộ. Các phép thử kiểm tra sức chứa tính cả chủ, từ chối người mới khi đầy và không cộng trùng thành viên khi tham gia lại. Đã kiểm tra không niêm yết tách khỏi điều kiện lời mời. Bộ giảm trạng thái bỏ qua kết quả tìm của epoch cũ và phân biệt rỗng với lỗi. Chưa thử dịch vụ online, lưu trữ nhiều tiến trình hay kết nối gameplay.”

Tiêu chí chấp nhận có thể gồm: tạo hợp lệ cho kết quả 1/capacity; cấu hình sai không tạo thành viên; người đến sau chỗ cuối nhận FULL và vẫn chưa ở phòng; join lặp không tăng người/revision; đóng phòng không để chỉ mục treo; Q1 muộn không thay kết quả Q2. Ngoài phạm vi: xác thực thật, mã mời an toàn, chịu tải phân tán, kết nối gameplay, đo độ trễ, hành vi SDK trong engine. Không có mã phòng riêng thật nào được tạo trong bài để chứng minh an toàn.

</details>

## Câu hỏi tự kiểm tra

Trả lời trước khi mở phần đối chiếu:

1. Một phòng xuất hiện trên danh sách công khai có luôn tiếp nhận người đang xem không?
2. Với `capacity = 5`, ngay sau khi chủ tạo phòng có bao nhiêu chỗ trống?
3. Vì sao `join` không tin `freeSlots` của thẻ được gửi kèm từ giao diện?
4. Phòng đã khóa có phải xóa các thành viên đang ở không?
5. Lần tham gia lặp thành công có nhất thiết tăng revision không?
6. Kết quả tìm kiếm rỗng khác lỗi truy vấn ở điểm nào với người chơi?
7. Tăng epoch khi rời màn hình có hủy một yêu cầu tham gia đã được bộ quản lý thực hiện không?
8. Vòng `for` thử nhiều sức chứa có chứng minh an toàn khi nhiều máy chủ cùng ghi không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Còn chính sách lời mời, bản dựng, vòng đời, khóa, sức chứa và quy tắc một phòng mỗi người. Danh sách là ảnh chụp.
2. Bốn chỗ. Chủ là thành viên đầu tiên, không phải một người ngoài sức chứa.
3. Giá trị có thể cũ và không phải nguồn quyết định thành viên. Bộ quản lý tính lại từ tập hiện tại.
4. Không theo luật của bài. Khóa ngăn người mới; không tự thu hồi tư cách đã có.
5. Không. Trong bài, lần lặp xác nhận tư cách hiện có, không đổi dữ liệu nên revision giữ nguyên.
6. Rỗng là một lần đọc thành công không tìm thấy phòng phù hợp; lỗi nghĩa là chưa biết danh sách mới. Hành động tiếp theo và câu chữ phải khác.
7. Không. Nó chỉ giúp bỏ qua phản hồi hiển thị cũ. Cần đối chiếu kết quả thật của thao tác miền theo hợp đồng hệ thống.
8. Không. Chỉ chứng minh các điều kiện và bất biến trong những chuỗi đồng bộ một tiến trình đã thử.

</details>

## Checklist nghiệm thu

### Hợp đồng dữ liệu

- [ ] Đã định nghĩa sức chứa là tổng người, tính cả chủ.
- [ ] Tên để hiển thị; chọn phòng bằng định danh từ luồng được hỗ trợ.
- [ ] Tách chính sách niêm yết khỏi điều kiện tiếp nhận.
- [ ] Bản nhìn công khai không chứa danh sách được mời hoặc cấu trúc thành viên có thể sửa trực tiếp.
- [ ] Nhãn bản dựng, chế độ và vùng có nghĩa rõ ràng; không gọi nhãn vùng là số đo độ trễ.

### Tạo và tiếp nhận

- [ ] Cấu hình sai không để lại một nửa phòng hoặc một nửa chỉ mục.
- [ ] Mọi yêu cầu tham gia đều được kiểm tra bằng dữ liệu hiện tại ở bộ quản lý.
- [ ] Kiểm tra sức chứa và thêm người thuộc cùng một thao tác trong mô hình thẩm quyền.
- [ ] Tham gia lặp không chiếm thêm chỗ.
- [ ] Xin vào phòng khác không tự động làm mất phòng hiện tại.
- [ ] Quyền chủ, rời phòng và đóng phòng được phân biệt.

### Giao diện và kiểm thử

- [ ] Có các trạng thái loading, ready, empty và error riêng.
- [ ] Không hiển thị “đã vào” trước kết quả tiếp nhận.
- [ ] Kết quả tìm muộn không ghi đè bộ lọc hoặc màn hình mới.
- [ ] Phòng vừa đầy, vừa khóa hoặc vừa bị đóng đều có cách quay lại hữu ích.
- [ ] Có phép thử lấy thẻ rồi thay trạng thái trước khi xin vào.
- [ ] Có phép thử sau khi đóng để phát hiện chỉ mục treo.
- [ ] Báo cáo chỉ nói điều đã thử, không nhận đã đo mạng hoặc kiểm thử engine khi chưa làm.

## Ghi nhớ cốt lõi

**Tạo phòng** làm phát sinh một nhóm và thành viên đầu tiên. **Tìm phòng** trả về một ảnh chụp có điều kiện, không cấp quyền và không giữ chỗ. **Tham gia phòng** là một quyết định mới dựa trên bản ghi hiện tại, chỉ có hiệu lực sau khi bộ quản lý xác nhận và cập nhật thành viên.

Một luồng tốt không hứa rằng mọi cú bấm đều thành công. Nó giữ luật sức chứa và quyền vào nhất quán, không làm mất phòng đang ở ngoài ý muốn, và giải thích rõ chuyện gì đã xảy ra để người chơi chọn bước tiếp theo.

## Tài liệu tham khảo

Các trang chính thức dưới đây đã được đối chiếu cho phạm vi khái niệm của bài; ví dụ không ràng buộc một phiên bản SDK hoặc triển khai các lời gọi dịch vụ. Những nguồn dưới đây dùng để đối chiếu khái niệm và hợp đồng của từng hệ sinh thái, không yêu cầu người học gọi API hay tạo tài khoản. Các chính sách cụ thể không được coi là giống nhau chỉ vì cùng dùng từ “lobby” hoặc “session”.

1. [Steamworks: Steam Matchmaking & Lobbies](https://partner.steamgames.com/doc/features/multiplayer/matchmaking). Đọc luồng tìm, vào lobby và chuyển tới nơi chạy trò chơi để phân biệt gom nhóm với kết nối gameplay.
2. [Steamworks: ISteamMatchmaking](https://partner.steamgames.com/doc/api/ISteamMatchmaking). Đối chiếu các thao tác truy vấn, tham gia, giới hạn thành viên và khả năng cho phép tham gia. Một kết quả truy vấn không thay thế kết quả của thao tác tham gia.
3. [Unity: Lobby API](https://docs.unity.com/en-us/oas-lobby/1.0.0). Đối chiếu truy vấn công khai, bộ lọc, tạo phòng và các kết quả thất bại khi tham gia. Không sao chép các mã lỗi tự đặt trong bài thành mã Unity.
4. [Unity: Relay vs Lobby](https://docs.unity.com/en-us/mps-sdk/advanced-config/relay-vs-lobby). Làm rõ trách nhiệm gom nhóm/cấu hình so với vận chuyển thông điệp; ví dụ bộ nhớ chưa thực hiện phần vận chuyển.
5. [Unity: Multiplayer glossary](https://docs.unity.com/en-us/mps-sdk/glossary). Tra cứu cách SDK đó dùng các khái niệm lobby, session, dữ liệu thành viên và định danh. Thuật ngữ của một SDK không phải định nghĩa bắt buộc cho mọi engine.
6. [Node.js: Assert](https://nodejs.org/api/assert.html). Tham khảo chế độ assertion nghiêm ngặt mà hai chương trình dùng để kiểm tra kết quả và bất biến; bộ kiểm tra không tự chứng minh các thuộc tính ngoài mô hình.
