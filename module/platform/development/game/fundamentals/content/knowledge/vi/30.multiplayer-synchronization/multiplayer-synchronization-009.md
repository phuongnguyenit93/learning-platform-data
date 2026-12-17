# Xử lý thông điệp đến muộn, trùng lặp và sai thứ tự

> **Trọng tâm bài học:** Xử lý thứ tự nhận khác thứ tự chốt bằng cách phân biệt sự kiện phụ thuộc lịch sử với ảnh đầy đủ của trạng thái, đồng thời nhận diện bản trùng mà không áp dụng hiệu ứng hai lần. **Nguyên tắc cốt lõi:** Chỉ công bố một tiền tố sự kiện liên tục đã được thử hợp lệ, hoặc cài nguyên tử một ảnh đầy đủ đúng phiên; nếu thiếu nền hay vượt giới hạn chờ, giữ trạng thái đã commit và chuyển sang cần nền thay vì đoán lịch sử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt một sự kiện đã chốt với một ảnh đầy đủ của trạng thái và một mẫu phục vụ hiển thị.
- Định nghĩa khóa định danh đủ phạm vi, con trỏ commit liên tục và cửa sổ chờ có giới hạn.
- Xử lý thông điệp cũ, bản sao trùng và bản sao mâu thuẫn mà không cộng hiệu ứng hai lần.
- Giữ trạng thái nguyên tử khi một đợt áp dụng gồm nhiều sự kiện có lỗi miền dữ liệu.
- Chuyển sang chờ ảnh nền khi thiếu thông tin, thay vì tự đoán phần lịch sử bị khuyết.
- Viết và kiểm tra một bộ nhận JavaScript thuần bằng các lịch giao giả lập trong bộ nhớ.

## 1. Bối cảnh và phạm vi

Hai người cùng trang trí một nhà kính ảo. Máy có thẩm quyền chốt ba thay đổi cho một chậu cây: dịch sang phải 4 cm, đặt tại mốc 30 cm, rồi dịch sang trái 2 cm. Một bản sao nhận thông điệp theo thứ tự thứ ba, thứ nhất, thứ hai. Nếu cứ nhận gì làm nấy, chậu dừng ở 30 cm thay vì 28 cm. Nếu chỉ giữ thông điệp có số lớn nhất, bản sao cũng không biết phải thực hiện phép dịch trên nền nào.

Bài này thuộc chương **Đồng bộ nhiều người**, trong nền tảng thiết kế và lập trình trò chơi. Mục đích không phải khiến mọi thông điệp xuất hiện ngay lập tức. Mục đích là bảo vệ ý nghĩa của trạng thái khi quá trình giao thông điệp không trùng với thứ tự thay đổi đã được chốt.

**Điều kiện đầu vào:** biết object, mảng, `Map`, hàm thuần, vòng lặp cập nhật và mô hình một nguồn có thẩm quyền. Không cần engine để chạy ví dụ. Tất cả đối tượng trong bài là vật trang trí vô hại; không có va chạm, chiến đấu hay hệ thống tài sản thật.

**Giới hạn thực nghiệm:** mã chỉ nhận các bản ghi dữ liệu tổng hợp trong cùng một tiến trình. Không mở kết nối, không đọc lưu lượng, không thử trên dịch vụ đang hoạt động và không cài giao thức vận chuyển. Việc xác thực nguồn gửi, phân quyền, mã hóa, giới hạn kích thước trước giải mã, lưu bền và khôi phục sau hỏng máy nằm ngoài chương trình này. Các ranh giới đó vẫn phải có trong sản phẩm, không được suy ra là đã có chỉ vì ví dụ kiểm tra `epoch`.

## 2. Ba sự khác nhau cần gọi đúng tên

### 2.1. Thứ tự tạo không phải thứ tự nhận

Gọi `r` là số phiên bản sự kiện do nguồn có thẩm quyền cấp trong một luồng. Nguồn chốt `r = 1, 2, 3`; bộ nhận có thể nhìn thấy `3, 1, 2, 2`. Trong ví dụ này:

- `3` đến trước phần lịch sử mà nó phụ thuộc.
- `1` đến muộn so với một lần giao khác, nhưng lại là sự kiện tiếp theo cần commit.
- Lần giao `2` thứ hai không biểu thị một thay đổi mới.
- Thời điểm bộ nhận nhìn thấy `3` không biến `3` thành nguyên nhân của `1`.

Một thông điệp đến muộn chỉ có nghĩa khi nói rõ muộn so với cái gì: đồng hồ hiển thị, hạn chờ cục bộ, con trỏ commit, hay một phiên bản trạng thái. Trong bài, quyết định có áp dụng sự kiện dựa trên **phiên và phiên bản logic**, không dựa trên giờ hệ thống.

### 2.2. Trùng khóa chưa chắc trùng nội dung

Hai bản ghi cùng `(epoch, revision)` và cùng nội dung chuẩn hóa là một lần giao lặp có thể nhận diện. Cùng khóa nhưng khác nội dung là **mâu thuẫn dữ liệu**. Không được chọn bản đến đầu hoặc bản đến cuối một cách im lặng rồi tiếp tục như chưa có gì xảy ra.

Cũng đừng gọi mọi phiên bản nhỏ hơn con trỏ là bản sao trùng đã được đối chiếu. Bộ nhận chỉ giữ một đoạn biên nhận hữu hạn. Với sự kiện cũ ngoài đoạn đó, ta biết nó **không được áp dụng lại**; ta không còn chứng cứ tại chỗ để kết luận nội dung của nó giống lịch sử.

### 2.3. Sai thứ tự không tự động đồng nghĩa với mất thông điệp

Nếu đang chờ `8` và nhận `9`, ta quan sát được một khoảng khuyết. Ta chưa biết `8` đang đến chậm, chưa được giao hay sẽ không được giao trong phạm vi phiên hiện tại. Hết một khoảng chờ cũng không chứng minh được lý do mất. Nó chỉ cho phép chính sách cục bộ chuyển từ chờ sang yêu cầu ảnh nền.

Điều cần thiết là quyết định có giới hạn: chờ bao nhiêu phiên bản, giữ tối đa bao nhiêu bản ghi, đợi đến mốc nào của đồng hồ đơn điệu cục bộ, và khi vượt giới hạn thì giao diện báo gì.

## 3. Chọn quy tắc theo ý nghĩa dữ liệu

| Loại dữ liệu | Ví dụ nhà kính | Có thể bỏ phiên bản giữa không? | Quy tắc phù hợp |
| --- | --- | --- | --- |
| Sự kiện đã chốt | Dịch chậu thêm 4 cm | Không, nếu phép dịch phụ thuộc trạng thái trước | Commit liên tục, có hàng đợi chờ hữu hạn |
| Ảnh đầy đủ | Toàn bộ vị trí chậu và số ô trang trí tại phiên bản 20 | Có, trong đúng phạm vi ảnh bao phủ | Cài trạng thái cùng con trỏ, không diễn lại mọi sự kiện trước đó |
| Delta trạng thái | Chênh lệch vị trí so với nền phiên bản 18 | Không, nếu chưa có đúng nền | Kiểm tra nền cụ thể hoặc chờ ảnh đầy đủ |
| Mẫu hiển thị đầy đủ | Vị trí tuyệt đối mới nhất của một vật đã tồn tại | Có thể, nếu kênh hiển thị cho phép | Giữ mới nhất trong đúng phiên và vòng đời vật |
| Tín hiệu trình bày | Chớp sáng khi hoàn tất một trang trí | Có thể bỏ nếu quá cũ theo thiết kế | Chỉ phát khi sự kiện tương ứng thực sự commit, không phát từ ảnh nền |

**Ảnh đầy đủ** ở đây phải bao phủ toàn bộ trạng thái được mô hình hóa, không phải chỉ một trường có vẻ quan trọng. Nếu chỉ gửi `x` nhưng bỏ `tiles`, đó không phải ảnh đầy đủ của mô hình trong bài. Nếu ảnh chỉ bao phủ một khu vực, nó cần con trỏ và hợp đồng riêng cho khu vực đó, không được thay toàn cục.

Một lỗi phổ biến là dùng cùng hàm `acceptIfNewer()` cho cả ba loại đầu. Nó có thể đúng với một ảnh tuyệt đối mới hơn nhưng sai với một phép cộng cần phiên bản trước. Thiết kế tốt bắt đầu bằng phân loại này, trước khi chọn cấu trúc dữ liệu.

Tài liệu Godot 4.5 mô tả chế độ `unreliable_ordered` bỏ qua các gói cũ đến sau gói mới hơn. Điều đó giúp hiểu vì sao “có thứ tự” không đồng nghĩa “đã giữ đủ mọi sự kiện”. Cần chọn theo ý nghĩa dữ liệu của mình, không chỉ theo tên chế độ. [Godot: high-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html).

## 4. Hợp đồng của một luồng sự kiện

### 4.1. Một nguồn cấp thứ tự cho một phạm vi

Mỗi luồng trong ví dụ có một `epoch` và một dãy `rev`:

- `epoch` là mã phiên logic do lớp điều khiển đáng tin cậy chọn khi gắn bộ nhận vào một phiên mới.
- `rev` là số nguyên từ 1 đến 1.000.000 cho sự kiện, tăng liên tục từng đơn vị trong phiên.
- Ảnh nền dùng `rev` từ 0 đến 1.000.000, nghĩa là trạng thái đã bao gồm toàn bộ sự kiện đến hết số đó.
- `last` tại bộ nhận là **phiên bản đã commit liên tục**, không phải số lớn nhất từng nhìn thấy.
- Hai sự kiện khác nhau trong cùng phiên không được dùng chung `rev`.

`epoch` là mã để so bằng, không phải số để chọn mã lớn nhất. Nhận một mã chưa biết không đủ điều kiện đổi phiên. Chỉ thao tác gắn phiên tin cậy, nằm ngoài đường nhận dữ liệu thông thường, mới làm được việc đó.

Trong bài có đúng một luồng chứa cả vị trí và ô trang trí, vì hai trường dùng chung ảnh nền. Nếu tách thành nhiều luồng, các con trỏ phải có tên phạm vi rõ ràng. Không so `rev = 20` của chậu với `rev = 19` của đèn để suy ra quan hệ nhân quả.

Unity Netcode for GameObjects 2.6 nêu rằng bảo đảm thứ tự của reliable RPC có phạm vi theo từng `NetworkObject`, không phải mọi object gộp chung. Đây là lý do thực tế để ghi rõ phạm vi thay vì giả định engine cho một thứ tự toàn cục. [Unity: reliability](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects@2.6/manual/advanced-topics/message-system/reliability.html).

### 4.2. Định dạng tối thiểu

Sự kiện trong chương trình có năm trường:

```text
{
  kind: "event",
  epoch: "greenhouse_A",
  rev: 3,
  op: "shift",
  value: -2
}
```

Năm khóa cấp ngoài là `kind`, `epoch`, `rev`, `op`, `value`. `value` có đơn vị theo `op`; không có timestamp hay trường ẩn nào tham gia thứ tự.

| `op` | Ý nghĩa | Miền của `value` | Đơn vị |
| --- | --- | --- | --- |
| `shift` | Dịch vị trí tương đối | Số nguyên khác 0, từ −20 đến 20 | cm |
| `place` | Đặt vị trí tuyệt đối | Số nguyên từ 0 đến 100 | cm |
| `decorate` | Thêm ô trang trí vô hại | Số nguyên từ 1 đến 5 | ô |

Trạng thái là `{ x, tiles }`, với `0 <= x <= 100` cm và `0 <= tiles <= 1.000.000` ô. Vị trí chỉ có một chiều để tập trung vào đồng bộ, không phải để mô phỏng chuyển động vật lý. Một phép `shift` hợp lệ về cấu trúc vẫn có thể không hợp lệ khi áp dụng vào nền cụ thể, chẳng hạn đang ở 95 cm rồi dịch thêm 10 cm.

Ảnh đầy đủ có bốn khóa cấp ngoài và hai khóa trong `state`:

```text
{
  kind: "snapshot",
  epoch: "greenhouse_A",
  rev: 20,
  state: { x: 28, tiles: 7 }
}
```

Thông điệp là bản ghi dữ liệu thường, không có hàm, getter hay đối tượng hành vi. Bộ nhận sao chép các trường được chấp nhận, không giữ tham chiếu vào object do bên gọi cung cấp. Bộ phân tích dữ liệu và giới hạn bộ nhớ trước khi tạo object thuộc lớp khác.

### 4.3. Định danh vòng đời của vật

Chương trình giữ nguyên một vật trong một phiên, nên `epoch + rev` đủ cho luồng nhỏ này. Trong trò chơi có tái sử dụng mã vật, khóa thường còn cần `entityId` và `generation`, ví dụ `(epoch, planter_7, generation_3)`.

Không chấp nhận cập nhật vị trí để tự tạo lại vật đã bị xóa. Việc tạo/xóa phải có ngữ nghĩa và thẩm quyền riêng. Một vị trí cũ của vòng đời trước không được làm chậu cây cũ xuất hiện trên chậu mới có cùng `entityId`. Nếu chưa có vòng đời phù hợp, giữ trong một giới hạn rất nhỏ hoặc bỏ và chờ nền theo chính sách đã định; không giữ vô hạn “phòng khi cần”.

Đây là yêu cầu khi mở rộng mô hình, không phải tuyên bố mã ở phần 9 đã cài hệ quản lý nhiều entity.

## 5. Bộ nhận phải duy trì những bất biến nào?

### 5.1. Bất biến commit liên tục

Sau khi cài nền ở phiên bản `b`, nếu `last = c`, trạng thái phải tương đương một trong hai cách:

1. Ảnh đầy đủ được chấp nhận gần nhất ở `b`, sau đó áp dụng đúng dãy `b + 1, ..., c` một lần theo thứ tự.
2. Một ảnh đầy đủ mới hơn đã thay thế cả trạng thái và con trỏ cùng lúc.

Nhận `c + 3` không cho phép nâng `last` lên `c + 3`. Chỉ có thông điệp mang toàn bộ nền hợp lệ mới được nhảy qua phần lịch sử.

### 5.2. Bất biến chờ hữu hạn

Gọi `G` là số sự kiện có thể khuyết trước một bản ghi mới và `C` là số bản ghi chờ tối đa. Với phiên bản đến là `r`:

```text
gap = r - last - 1
chỉ chờ nếu gap <= G
số phần tử pending không vượt C
```

Các giá trị mặc định của mã là `G = 8`, `C = 4`; đây là tham số giảng dạy, không phải khuyến nghị chung cho Internet. Nếu đang ở `last = 10`, `r = 19` có `gap = 8` và còn trong chân trời số học; `r = 20` có `gap = 9` và vượt giới hạn. Còn đủ `gap` chưa có nghĩa còn đủ chỗ trong `pending`.

Sự kiện đúng tiếp theo, `r = last + 1`, không nên bị loại chỉ vì hàng đợi đang đầy. Nó có thể mở khóa cả chuỗi đang chờ. Mã sẽ thử áp dụng nó cùng đoạn liên tục được mở khóa mà không cần thêm một chỗ chờ lâu dài.

### 5.3. Bất biến không gây tác dụng phụ trước commit

Không cộng ô trang trí, không đổi vị trí, không phát tín hiệu trình bày khi một sự kiện mới chỉ được xếp hàng. Tín hiệu trình bày được trả về từ các sự kiện **vừa commit**. Ảnh nền không phát lại tín hiệu cho toàn bộ lịch sử của nó.

Ví dụ ảnh `rev = 100` có `tiles = 80` không có nghĩa “phát âm thanh trang trí 80 lần”. Nó có nghĩa bản sao bắt đầu tiếp tục từ trạng thái đó. Âm thanh và hoạt ảnh là cách trình bày, không phải kho lưu trữ ngầm của sự thật trò chơi.

### 5.4. Bất biến nguyên tử của một lần nhận

Một lần nhận có thể mở khóa nhiều sự kiện. Bộ nhận dựng bản sao thử của trạng thái, con trỏ, hàng đợi và biên nhận. Chỉ khi cả đoạn áp dụng được thì mới công bố kết quả.

Nếu một sự kiện trong đoạn vi phạm miền dữ liệu, trạng thái đã công bố và `last` giữ nguyên như trước lần nhận. Hàng đợi bị xóa và chế độ chuyển sang `NEED_BASELINE`. Đây là chính sách bảo thủ để không công bố một nửa đợt xử lý rồi lẫn nó với phần lịch sử đáng ngờ.

Chính sách nguyên tử ở đây có phạm vi **một callback nhận trong một tiến trình**, không phải giao dịch phân tán hay bảo đảm ghi bền sau mất điện.

## 6. Bảng quyết định trước khi viết mã

| Điều kiện sau kiểm tra định dạng | Kết quả | Có thay trạng thái trò chơi? |
| --- | --- | --- |
| `epoch` không trùng phiên đang gắn | `WRONG_EPOCH` | Không |
| Đang cần nền, nhận thêm event | `PAUSED` | Không |
| Event `rev <= last`, còn biên nhận và giống nội dung | `DUPLICATE` | Không |
| Event `rev <= last`, còn biên nhận nhưng khác nội dung | `CONFLICT_COMMITTED` rồi chờ nền | Không |
| Event `rev <= last`, không còn biên nhận | `STALE_UNCHECKED` | Không |
| Event đã có trong pending và giống nội dung | `DUPLICATE_PENDING` | Không |
| Event cùng khóa pending nhưng khác nội dung | `CONFLICT_PENDING` rồi chờ nền | Không |
| Event vượt chân trời khoảng khuyết | `GAP_LIMIT` rồi chờ nền | Không |
| Event cần chờ nhưng hàng đợi hết chỗ | `BUFFER_LIMIT` rồi chờ nền | Không |
| Event mở khóa đoạn liên tục hợp lệ | `COMMITTED` | Có, cả đoạn được chốt |
| Event còn thiếu tiền nhiệm, trong giới hạn | `BUFFERED` | Không |
| Event hợp cấu trúc nhưng reducer không áp dụng được | `RULE_MISMATCH` rồi chờ nền | Không, kể cả phần thử trước lỗi |
| Snapshot cũ hơn `last` | `STALE_SNAPSHOT` | Không |
| Snapshot bằng `last`, cùng trạng thái, đang bình thường | `SNAPSHOT_DUPLICATE` | Không, cũng không xóa pending |
| Snapshot bằng `last` nhưng khác trạng thái | `SNAPSHOT_CONFLICT` rồi chờ nền | Không |
| Snapshot mới hơn, hoặc bằng và đủ điều kiện phục hồi | `SNAPSHOT_INSTALLED` | Cài toàn bộ trạng thái và con trỏ |

Các mã kết quả là quan sát để lớp điều khiển quyết định bước tiếp. Không mã nào tự gửi thông điệp hay tạo kết nối. `BAD_MESSAGE` là lỗi cấu trúc hoặc miền số trước bảng trên; nó không được làm thay đổi bất kỳ trường nội bộ nào của bộ nhận.

```mermaid
flowchart TD
    A["Bản ghi dữ liệu tổng hợp"] --> B{"Đúng cấu trúc và phiên?"}
    B -->|"Không"| C["Không thay trạng thái"]
    B -->|"Có"| D{"Ảnh đầy đủ?"}
    D -->|"Có"| E["Kiểm tra con trỏ và trạng thái ảnh"]
    E --> F["Cài nền nguyên tử hoặc bỏ ảnh cũ"]
    D -->|"Không"| G{"Event tiếp theo đã đủ?"}
    G -->|"Chưa"| H["Chờ hữu hạn hoặc cần nền"]
    G -->|"Đủ"| I["Thử reducer trên bản sao"]
    I --> J{"Cả đoạn hợp lệ?"}
    J -->|"Có"| K["Commit và trả tín hiệu mới"]
    J -->|"Không"| L["Giữ trạng thái cũ, cần nền"]
```

## 7. Phục hồi bằng ảnh đầy đủ không phải bỏ qua lỗi

### 7.1. Điều kiện cài một ảnh nền

Ảnh phải đến từ cùng nguồn có thẩm quyền mà lớp bên ngoài đã xác lập, cùng `epoch`, có trạng thái đầy đủ đúng schema và có `rev >= last`. Bằng `last` mà khác trạng thái là một bất nhất cần điều tra; mã không lặng lẽ thay bên nào bằng bên nào.

Ảnh mới hơn thay đồng thời `state` và `last`, xóa pending cùng các biên nhận chi tiết không còn cần thiết, rồi cho phép luồng tiếp tục. Mã không cố ghép các mảnh cũ vào ảnh mới trong cùng một thao tác. Chính sách này đơn giản để kiểm chứng, đổi lại phía điều phối phải tiếp tục giao từ sau con trỏ ảnh nếu đã có thông điệp mới hơn bị xóa khỏi pending.

**Hợp đồng tiếp tục:** sau `SNAPSHOT_INSTALLED` ở `r`, nguồn tổng hợp phải giao lại phần đuôi từ `r + 1` hoặc cấp ảnh mới hơn đủ tươi. Nếu không, bản sao có thể đúng tại `r` nhưng đứng sau nguồn. An toàn trạng thái không tự tạo ra khả năng bắt kịp.

Ảnh bằng con trỏ và giống trạng thái khi bộ nhận đang bình thường chỉ là bản sao ảnh. Nó **không xóa pending**. Khi đang `NEED_BASELINE`, ảnh bằng và giống có thể xóa trạng thái chờ lỗi, nhưng lớp điều phối vẫn phải tiếp tục từ `last + 1`. Nếu ảnh bằng mà khác trạng thái, cần ảnh mới hơn hoặc gắn một phiên mới bằng thao tác tin cậy; chỉ lặp lại ảnh mâu thuẫn không chữa được vấn đề.

### 7.2. Vì sao không tự nhảy qua số thiếu?

Ở `last = 10`, nhận phép `shift` số 12. Không biết số 11 là `place(5)` hay `place(90)` thì không thể biết kết quả của số 12. Gắn cờ “đã xử lý 12” để giao diện bớt chờ chỉ làm mất khả năng phân biệt lịch sử đúng với lịch sử tưởng tượng.

Nếu thiết kế thực sự cho phép bỏ lịch sử, hãy dùng dữ liệu mang đầy đủ trạng thái cần thiết và gọi đúng nó là ảnh hoặc mẫu tuyệt đối. Đừng đổi ngữ nghĩa của một delta tùy theo tình trạng hàng đợi.

### 7.3. Đồng hồ chờ chỉ điều khiển việc chờ

Có thể bổ sung một watchdog bằng đồng hồ đơn điệu cục bộ:

1. Lúc xuất hiện khoảng khuyết đầu tiên, ghi `gapStartedAt`.
2. Bản sao của cùng một sự kiện không đẩy lùi mốc này.
3. Nếu lỗ hổng đầu đã đóng nhưng còn lỗ khác, xác định chính sách bắt đầu mốc mới hay giữ giới hạn chung.
4. Khi quá hạn, chuyển sang cần nền và thông báo lớp điều phối.
5. Không dùng thời gian máy gửi để nâng `last`, và không gọi hết hạn là bằng chứng mất vĩnh viễn.

Mã dưới không có timer. Các kiểm thử dùng số thứ tự bước giao, nên có thể tái hiện mà không phụ thuộc lịch thực thi của hệ điều hành. Việc đặt số mili giây cho sản phẩm cần dữ liệu riêng của trò chơi và trải nghiệm người chơi.

## 8. Truy vết bằng tay trước khi chạy

Bắt đầu phiên `greenhouse_A`, nền `rev = 0`, `x = 10 cm`, `tiles = 2`.

| Event | Nội dung | Trạng thái đúng sau event đó |
| --- | --- | --- |
| 1 | `shift(+4)` | `x = 14`, `tiles = 2` |
| 2 | `place(30)` | `x = 30`, `tiles = 2` |
| 3 | `shift(-2)` | `x = 28`, `tiles = 2` |
| 4 | `decorate(3)` | `x = 28`, `tiles = 5` |
| 5 | `place(16)` | `x = 16`, `tiles = 5` |
| 6 | `shift(+2)` | `x = 18`, `tiles = 5` |

Cho lịch giao `[3, 1, 2, 2, 6, 5, 4]`. Với hàng đợi đủ chỗ:

| Bước | Nhận | `last` sau nhận | Pending sau nhận | Sự kiện vừa commit |
| --- | --- | --- | --- | --- |
| 1 | 3 | 0 | 3 | Không |
| 2 | 1 | 1 | 3 | 1 |
| 3 | 2 | 3 | Rỗng | 2, 3 |
| 4 | 2 trùng | 3 | Rỗng | Không |
| 5 | 6 | 3 | 6 | Không |
| 6 | 5 | 3 | 5, 6 | Không |
| 7 | 4 | 6 | Rỗng | 4, 5, 6 |

Số lớn nhất từng nhận ở bước 1 là 3 nhưng `last` vẫn bằng 0. Hai đại lượng này không thay thế nhau được. Nếu ghi log cả hai, hãy đặt tên khác nhau.

## 9. Sản phẩm mẫu: bộ nhận JavaScript hoàn chỉnh

**Bài toán đầu-cuối:** giữ một bản sao chậu cây đúng trạng thái khi sáu sự kiện nhà kính được giao sai thứ tự hoặc lặp lại. Đầu vào là nền phiên `greenhouse_A` ở `rev = 0`, trạng thái `{x: 10, tiles: 2}`, sáu sự kiện và lịch giao của phần 8; mã còn tạo các hoán vị hữu hạn từ chính dữ liệu đó, không tạo kết nối nào.

**Sản phẩm bàn giao:** một tệp CommonJS tự chạy chứa schema, reducer, bộ nhận, dữ liệu mẫu và assertion. Đầu ra có thể quan sát là mã kết quả từng lần nhận, trạng thái đọc qua `view()`, tín hiệu vừa commit và bốn dòng tổng kết kiểm thử dưới đây. Không cần engine, tài khoản hay máy chủ để tái hiện.

### 9.1. Cách chạy và điều kiện

Chép nguyên khối JavaScript duy nhất dưới đây vào một tệp, chẳng hạn `ordered-garden.cjs`, rồi chạy `node ordered-garden.cjs`. Không cần gói ngoài. Bài dùng `node:assert/strict`, hỗ trợ trong các bản Node.js hiện đại; lần chạy kiểm chứng của bài dùng Node.js 24.24.0.

Các lệnh `eq` đếm assertion thực hiện, không phải số dòng hay số trường hợp độc lập. Hàm tạo hoán vị tạo đúng `6! = 720` thứ tự giao cho sáu sự kiện khác nhau. Dữ liệu được giao lặp tại chỗ để kiểm tra cả bản trùng còn chờ lẫn bản trùng đã commit.

Việc kiểm tra số nguyên an toàn theo đặc tả ECMAScript ngăn các giá trị `Number` không còn biểu diễn riêng từng số nguyên đi vào con trỏ. Chương trình còn chủ động dùng trần 1.000.000, không đợi sát giới hạn biểu diễn mới xử lý. [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger).

```javascript
"use strict";
const assert = require("node:assert/strict");

const MAX_REV = 1_000_000;
const MAX_TILES = 1_000_000;
const EPOCH = "greenhouse_A";
const INITIAL = { x: 10, tiles: 2 };

function record(v) {
  if (v === null || typeof v !== "object" || Array.isArray(v)) return false;
  const p = Object.getPrototypeOf(v);
  return p === Object.prototype || p === null;
}
function keys(v, expected) {
  if (!record(v)) return false;
  const actual = Object.keys(v).sort();
  const wanted = [...expected].sort();
  if (actual.length !== wanted.length) return false;
  return actual.every((key, i) => key === wanted[i] &&
    Object.prototype.hasOwnProperty.call(
      Object.getOwnPropertyDescriptor(v, key), "value"));
}
function integer(v, lo, hi) {
  return Number.isSafeInteger(v) && v >= lo && v <= hi;
}
function validEpoch(v) {
  return typeof v === "string" && /^[A-Za-z0-9_-]{1,32}$/.test(v);
}
function copyState(v) {
  if (!keys(v, ["x", "tiles"])) return null;
  if (!integer(v.x, 0, 100) || !integer(v.tiles, 0, MAX_TILES)) return null;
  return { x: v.x + 0, tiles: v.tiles + 0 };
}
function sameState(a, b) {
  return a.x === b.x && a.tiles === b.tiles;
}
function normalize(raw) {
  if (!record(raw)) return null;
  // Inputs are ordinary data records, not proxies or objects with behavior.
  const kindDescriptor = Object.getOwnPropertyDescriptor(raw, "kind");
  if (!kindDescriptor || !Object.hasOwn(kindDescriptor, "value")) return null;
  if (raw.kind === "event") {
    if (!keys(raw, ["kind", "epoch", "rev", "op", "value"])) return null;
    if (!validEpoch(raw.epoch) || !integer(raw.rev, 1, MAX_REV)) return null;
    const v = raw.value;
    const valid = (raw.op === "shift" && integer(v, -20, 20) && v !== 0) ||
      (raw.op === "place" && integer(v, 0, 100)) ||
      (raw.op === "decorate" && integer(v, 1, 5));
    if (!valid) return null;
    return { kind: "event", epoch: raw.epoch, rev: raw.rev,
      op: raw.op, value: v + 0 };
  }
  if (raw.kind === "snapshot") {
    if (!keys(raw, ["kind", "epoch", "rev", "state"])) return null;
    if (!validEpoch(raw.epoch) || !integer(raw.rev, 0, MAX_REV)) return null;
    const state = copyState(raw.state);
    if (!state) return null;
    return { kind: "snapshot", epoch: raw.epoch, rev: raw.rev, state };
  }
  return null;
}
function signature(event) {
  // Epoch and revision are already the lookup scope; exact payload comparison.
  return `${event.op}:${event.value}`;
}
function reduce(state, event) {
  const next = { ...state };
  if (event.op === "place") next.x = event.value;
  if (event.op === "shift") next.x += event.value;
  if (event.op === "decorate") next.tiles += event.value;
  return copyState(next); // null means the trial is invalid; no clamping.
}
function answer(code, committed = []) {
  return { code, committed };
}

class OrderedGarden {
  constructor(epoch, baseline, { maxGap = 8, capacity = 4, history = 8 } = {}) {
    if (!integer(maxGap, 0, 64) || !integer(capacity, 0, 64) ||
        !integer(history, 0, 64)) throw new Error("Invalid local limits");
    this.maxGap = maxGap;
    this.capacity = capacity;
    this.history = history;
    this.epoch = null;
    this.bind(epoch, baseline);
  }
  bind(epoch, baseline) {
    // Trusted control-plane operation. Never called automatically by receive().
    if (!validEpoch(epoch) || epoch === this.epoch ||
        !keys(baseline, ["rev", "state"]) ||
        !integer(baseline.rev, 0, MAX_REV)) throw new Error("Invalid binding");
    const state = copyState(baseline.state);
    if (!state) throw new Error("Invalid baseline state");
    this.epoch = epoch;
    this.last = baseline.rev;
    this.state = state;
    this.pending = new Map();
    this.receipts = new Map();
    this.mode = "READY";
    this.reason = null;
    return answer("BOUND");
  }
  view() {
    return { epoch: this.epoch, last: this.last, state: { ...this.state },
      pending: [...this.pending.keys()].sort((a, b) => a - b),
      receiptCount: this.receipts.size, mode: this.mode, reason: this.reason };
  }
  need(reason) {
    this.pending.clear();
    this.mode = "NEED_BASELINE";
    this.reason = reason;
    return answer(reason);
  }
  receive(raw) {
    const m = normalize(raw);
    if (!m) return answer("BAD_MESSAGE");
    if (m.epoch !== this.epoch) return answer("WRONG_EPOCH");
    if (m.kind === "snapshot") return this.install(m);
    if (this.mode !== "READY") return answer("PAUSED");

    if (m.rev <= this.last) {
      if (!this.receipts.has(m.rev)) return answer("STALE_UNCHECKED");
      return this.receipts.get(m.rev) === signature(m)
        ? answer("DUPLICATE") : this.need("CONFLICT_COMMITTED");
    }
    if (this.pending.has(m.rev)) {
      return signature(this.pending.get(m.rev)) === signature(m)
        ? answer("DUPLICATE_PENDING") : this.need("CONFLICT_PENDING");
    }
    const gap = m.rev - this.last - 1;
    if (gap > this.maxGap) return this.need("GAP_LIMIT");
    if (m.rev !== this.last + 1 && this.pending.size >= this.capacity) {
      return this.need("BUFFER_LIMIT");
    }

    // Trial copies: no published game state is changed during this loop.
    const work = new Map(this.pending);
    const receipts = new Map(this.receipts);
    work.set(m.rev, m);
    let state = { ...this.state };
    let last = this.last;
    const committed = [];
    while (work.has(last + 1)) {
      const event = work.get(last + 1);
      const next = reduce(state, event);
      if (!next) return this.need("RULE_MISMATCH");
      state = next;
      last = event.rev;
      work.delete(last);
      receipts.set(last, signature(event));
      while (receipts.size > this.history) {
        receipts.delete(receipts.keys().next().value);
      }
      // An ephemeral presentation cue, not a second source of state.
      committed.push({ epoch: this.epoch, rev: last, op: event.op });
    }
    this.state = state;
    this.last = last;
    this.pending = work;
    this.receipts = receipts;
    return answer(committed.length ? "COMMITTED" : "BUFFERED", committed);
  }
  install(m) {
    if (m.rev < this.last) return answer("STALE_SNAPSHOT");
    if (m.rev === this.last && !sameState(m.state, this.state)) {
      return this.need("SNAPSHOT_CONFLICT");
    }
    if (m.rev === this.last && this.mode === "READY") {
      return answer("SNAPSHOT_DUPLICATE");
    }
    this.state = { ...m.state };
    this.last = m.rev;
    this.pending.clear();
    this.receipts.clear();
    this.mode = "READY";
    this.reason = null;
    return answer("SNAPSHOT_INSTALLED");
  }
}

function event(rev, op, value, epoch = EPOCH) {
  return { kind: "event", epoch, rev, op, value };
}
function snapshot(rev, state, epoch = EPOCH) {
  return { kind: "snapshot", epoch, rev, state: { ...state } };
}
function garden(options = {}) {
  return new OrderedGarden(EPOCH, { rev: 0, state: INITIAL }, options);
}
const events = [event(1, "shift", 4), event(2, "place", 30),
  event(3, "shift", -2), event(4, "decorate", 3),
  event(5, "place", 16), event(6, "shift", 2)];
// Manual reference prefixes: deliberately not computed by reduce().
const prefix = [{ x: 10, tiles: 2 }, { x: 14, tiles: 2 },
  { x: 30, tiles: 2 }, { x: 28, tiles: 2 },
  { x: 28, tiles: 5 }, { x: 16, tiles: 5 }, { x: 18, tiles: 5 }];
let assertions = 0;
function eq(actual, expected) {
  assertions++;
  assert.deepStrictEqual(actual, expected);
}
function permutations(items) {
  if (!items.length) return [[]];
  const out = [];
  items.forEach((item, i) => {
    const rest = items.slice(0, i).concat(items.slice(i + 1));
    for (const tail of permutations(rest)) out.push([item, ...tail]);
  });
  return out;
}
function checkView(g, beforeLast) {
  const v = g.view();
  eq(v.last >= beforeLast, true);
  eq(v.state, prefix[v.last]);
  eq(v.pending.length <= g.capacity, true);
  eq(v.receiptCount <= g.history, true);
  eq(v.mode, "READY");
}
const orders = permutations(events);
eq(orders.length, 720);

// A: Every permutation, each delivery followed by its exact duplicate.
for (const order of orders) {
  const g = garden({ capacity: 6 });
  const cues = [];
  for (const e of order) {
    for (let copy = 0; copy < 2; copy++) {
      const before = g.view().last;
      const result = g.receive({ ...e });
      cues.push(...result.committed.map(c => c.rev));
      checkView(g, before);
    }
  }
  eq(g.view().last, 6);
  eq(g.view().state, prefix[6]);
  eq(g.view().pending, []);
  eq(cues, [1, 2, 3, 4, 5, 6]);
}

// B: Insert a full snapshot after each possible delivery cut.
// After snapshot, the synthetic producer resumes the suffix 5,6 explicitly.
let snapshotSchedules = 0;
for (const order of orders) {
  for (let cut = 0; cut <= 6; cut++) {
    snapshotSchedules++;
    const g = garden({ capacity: 6 });
    const cueIds = [];
    const deliver = m => {
      const before = g.view().last;
      const result = g.receive(m);
      cueIds.push(...result.committed.map(c => c.rev));
      checkView(g, before);
      return result;
    };
    for (const e of order.slice(0, cut)) deliver({ ...e });
    const result = deliver(snapshot(4, prefix[4]));
    eq(result.committed, []);
    for (const e of order.slice(cut)) deliver({ ...e });
    deliver({ ...events[4] });
    deliver({ ...events[5] });
    eq(g.view().state, prefix[6]);
    eq(g.view().last, 6);
    eq(g.view().pending, []);
    eq(new Set(cueIds).size, cueIds.length);
  }
}
eq(snapshotSchedules, 5040);

// C: Focused boundary and failure cases.
{
  const g = garden();
  const codes = [3, 1, 2, 2, 6, 5, 4].map(r => g.receive(events[r - 1]).code);
  eq(codes, ["BUFFERED", "COMMITTED", "COMMITTED", "DUPLICATE",
    "BUFFERED", "BUFFERED", "COMMITTED"]);
  eq(g.view().state, prefix[6]);
  eq(g.receive(snapshot(2, prefix[2])).code, "STALE_SNAPSHOT");
  eq(g.view().state, prefix[6]);
}
{
  const g = garden({ capacity: 2 });
  eq(g.receive(events[1]).code, "BUFFERED");
  eq(g.receive(events[2]).code, "BUFFERED");
  const r = g.receive(events[0]); // next event must be accepted at full capacity.
  eq(r.committed.map(c => c.rev), [1, 2, 3]);
  eq(g.view().state, prefix[3]);
}
{
  const g = garden({ capacity: 2 });
  g.receive(events[1]);
  g.receive(events[2]);
  eq(g.receive(events[3]).code, "BUFFER_LIMIT");
  eq(g.view().last, 0);
  eq(g.view().state, INITIAL);
  eq(g.view().pending, []);
  eq(g.receive(events[0]).code, "PAUSED");
  eq(g.receive(snapshot(4, prefix[4])).code, "SNAPSHOT_INSTALLED");
  eq(g.receive(events[4]).code, "COMMITTED");
  eq(g.receive(events[5]).code, "COMMITTED");
  eq(g.view().state, prefix[6]);
}
{
  const g = garden();
  eq(g.receive(event(9, "place", 20)).code, "BUFFERED"); // gap = 8.
  eq(g.receive(event(10, "place", 20)).code, "GAP_LIMIT"); // gap = 9.
  eq(g.view().pending, []);
  eq(g.view().state, INITIAL);
  eq(g.receive(snapshot(0, INITIAL)).code, "SNAPSHOT_INSTALLED");
  eq(g.view().mode, "READY");
}
{
  const g = garden();
  eq(g.receive(events[1]).code, "BUFFERED");
  eq(g.receive({ ...events[1] }).code, "DUPLICATE_PENDING");
  eq(g.receive(event(2, "place", 31)).code, "CONFLICT_PENDING");
  eq(g.view().state, INITIAL);
  eq(g.view().last, 0);
}
{
  const g = garden();
  g.receive(events[0]);
  eq(g.receive(event(1, "shift", 5)).code, "CONFLICT_COMMITTED");
  eq(g.view().state, prefix[1]);
  eq(g.view().last, 1);
  eq(g.receive(snapshot(1, prefix[1])).code, "SNAPSHOT_INSTALLED");
  eq(g.receive(events[0]).code, "STALE_UNCHECKED");
}
{
  const g = garden({ history: 2 });
  for (let r = 1; r <= 5; r++) g.receive(event(r, "place", r));
  eq(g.view().receiptCount, 2);
  eq(g.receive(event(1, "place", 99)).code, "STALE_UNCHECKED");
  eq(g.receive(event(5, "place", 5)).code, "DUPLICATE");
  eq(g.view().state, { x: 5, tiles: 2 });
}
{
  const g = garden();
  g.receive(event(2, "shift", 20));
  const r = g.receive(event(1, "place", 90));
  eq(r.code, "RULE_MISMATCH"); // 90 + 20 is invalid: entire trial aborts.
  eq(r.committed, []);
  eq(g.view().last, 0);
  eq(g.view().state, INITIAL);
  eq(g.view().receiptCount, 0);
  eq(g.view().mode, "NEED_BASELINE");
}
{
  const g = garden();
  g.receive(events[1]);
  eq(g.receive(snapshot(0, INITIAL)).code, "SNAPSHOT_DUPLICATE");
  eq(g.view().pending, [2]); // duplicate baseline must not discard pending.
  eq(g.receive(snapshot(0, { x: 99, tiles: 2 })).code, "SNAPSHOT_CONFLICT");
  eq(g.view().state, INITIAL);
  eq(g.receive(snapshot(1, prefix[1])).code, "SNAPSHOT_INSTALLED");
  eq(g.view().pending, []);
}
{
  const g = garden();
  const baseline = g.view();
  const bad = [null, [], {}, { ...events[0], rev: 0 },
    { ...events[0], rev: MAX_REV + 1 }, { ...events[0], rev: 1.5 },
    { ...events[0], rev: NaN }, { ...events[0], value: Infinity },
    { ...events[0], value: 0 }, { ...events[0], extra: 1 },
    { ...events[0], op: "unknown" },
    { kind: "event", epoch: EPOCH, rev: 1, op: "place" },
    snapshot(0, { x: 101, tiles: 2 }),
    snapshot(0, { x: 10, tiles: -1 }),
    { ...snapshot(0, INITIAL), state: { ...INITIAL, extra: 1 } }];
  for (const m of bad) {
    eq(g.receive(m).code, "BAD_MESSAGE");
    eq(g.view(), baseline);
  }
  eq(g.receive(event(1, "place", 20, "greenhouse_B")).code, "WRONG_EPOCH");
  eq(g.view(), baseline);
  g.bind("greenhouse_B", { rev: 0, state: { x: 3, tiles: 0 } });
  eq(g.receive(events[0]).code, "WRONG_EPOCH");
  eq(g.view().state, { x: 3, tiles: 0 });
  eq(g.receive(event(1, "shift", 2, "greenhouse_B")).code, "COMMITTED");
  eq(g.view().state, { x: 5, tiles: 0 });
}
{
  const g = garden({ capacity: 0, history: 0, maxGap: 0 });
  eq(g.receive(events[0]).code, "COMMITTED");
  eq(g.receive(events[0]).code, "STALE_UNCHECKED");
  eq(g.view().receiptCount, 0);
  eq(g.receive(events[2]).code, "GAP_LIMIT");
}
{
  const g = garden();
  const queued = { ...events[1] };
  g.receive(queued);
  queued.value = 99;
  g.receive(events[0]);
  eq(g.view().state, prefix[2]); // normalized input has no caller alias.
  const m = snapshot(4, prefix[4]);
  g.receive(m);
  m.state.x = 99;
  const view = g.view();
  view.state.x = 77;
  view.pending.push(50);
  eq(g.view().state, prefix[4]);
  eq(g.view().pending, []);
}
{
  const g = new OrderedGarden(EPOCH, { rev: MAX_REV - 1, state: INITIAL });
  eq(g.receive(event(MAX_REV, "place", 20)).code, "COMMITTED");
  eq(g.receive(event(MAX_REV + 1, "place", 30)).code, "BAD_MESSAGE");
  eq(g.view().last, MAX_REV);
  g.bind("greenhouse_C", { rev: 0, state: { x: 20, tiles: 2 } });
  eq(g.view().last, 0);
  eq(g.receive(event(MAX_REV, "place", 20)).code, "WRONG_EPOCH");
}
console.log(`PASS permutations=${orders.length}`);
console.log(`PASS snapshotSchedules=${snapshotSchedules}`);
console.log(`PASS assertions=${assertions}`);
console.log("FINAL x=18cm tiles=5 rev=6");
```

Kết quả của lần chạy kiểm chứng, không đổi bất kỳ dữ liệu hay tham số nào trong khối mã:

```text
PASS permutations=720
PASS snapshotSchedules=5040
PASS assertions=298179
FINAL x=18cm tiles=5 rev=6
```

### 9.2. Đọc thuật toán, không chỉ đọc kết quả PASS

`normalize()` kiểm tra kiểu bản ghi, tên trường, miền số và sao chép dữ liệu. Nó không ép chuỗi `"3"` thành số 3. Nếu `rev` là số thập phân, `NaN`, quá trần hoặc không có trường bắt buộc, thông điệp bị loại trước khi chạm trạng thái. Các bản ghi có thuộc tính getter trong những trường được kiểm tra cũng không được coi là bản ghi dữ liệu.

`pending` ánh xạ từ **phiên bản** sang sự kiện. Không lặp trực tiếp qua `Map` rồi coi thứ tự lặp là thứ tự thời gian của nguồn. `Map` duy trì thứ tự chèn; thuật toán cần tra đúng `last + 1` trong vòng lặp. Một cấu trúc dữ liệu đúng không cứu được một khóa hoặc quy tắc duyệt sai. [ECMAScript: Map objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects).

`receipts` chỉ lưu chữ ký nội dung rất nhỏ của các sự kiện vừa commit. Thứ tự chèn của nó là thứ tự commit, nên xóa khóa đầu tiên phù hợp với chính sách giữ gần nhất trong mô hình này. Chữ ký ở đây là biểu diễn chính xác của enum và một số nguyên đã chuẩn hóa, **không phải** một hàm băm xác thực, không phải bằng chứng về danh tính nguồn.

`reduce()` không giữ tham chiếu vào trạng thái cũ. Khi phép dịch ra ngoài miền, nó trả `null`; bộ nhận không tự clamp về biên vì clamp sẽ thay luật. Nếu nguồn và bản sao dùng luật khác nhau, đó là vấn đề cần sửa chứ không chỉ là trục trặc thứ tự.

`committed` được trả về theo từng lần nhận và không nằm trong một danh sách nội bộ tăng vô hạn. Lớp gọi có thể ánh xạ nó sang giao diện. Nếu lớp gọi tự giữ log không giới hạn hoặc phát lại kết quả cũ, giới hạn của bộ nhận không còn bảo vệ phần đó.

Các thuộc tính của class được để dễ đọc, không tạo một biên cách ly ngôn ngữ. Quy ước của chương trình là bên gọi chỉ dùng `receive()`, `view()` và `bind()` đúng hợp đồng, không tự sửa `state`, `last` hoặc các `Map`. Khi đóng gói thư viện, có thể dùng trường riêng và API hẹp; thay đổi đó không làm thay đổi lập luận về thứ tự.

### 9.3. Những phép thử đang chứng minh điều gì?

Nhóm A xét toàn bộ 720 hoán vị của **sáu sự kiện cụ thể**, mỗi lần giao có bản sao giống hệt ngay sau nó. Nó kiểm tra trạng thái sau mỗi callback theo bảng tiền tố tính tay, `last` không giảm, bộ nhớ chờ và biên nhận không vượt giới hạn, chuỗi tín hiệu commit không bị trùng. Điều này mạnh hơn chỉ so một trạng thái cuối, vì hai lỗi có thể vô tình bù nhau ở cuối.

Nhóm B xét 720 thứ tự nhân 7 vị trí chèn ảnh nền: **5.040 lịch**. Ảnh ở phiên bản 4 có thể mới hơn, bằng hoặc cũ hơn con trỏ tại thời điểm nhận. Sau phần giao còn lại, nguồn tổng hợp cố ý giao tiếp phần đuôi 5 và 6 để đáp ứng hợp đồng tiếp tục sau ảnh. Không được bỏ hai lần giao này rồi vẫn đòi mọi lịch hội tụ: ảnh có thể đã xóa những sự kiện tương lai đang chờ.

Nhóm C kiểm tra các biên không được bao phủ bằng hoán vị thông thường: hàng đợi đầy nhưng sự kiện tiếp theo đến, chân trời khoảng khuyết, xung đột nội dung, biên nhận đã hết hạn, reducer thất bại nguyên tử, ảnh bằng nhưng khác trạng thái, dữ liệu sai kiểu, đổi phiên tin cậy, không chia sẻ tham chiếu và trần phiên bản.

`assert.deepStrictEqual()` kiểm tra bình đẳng cấu trúc với quy tắc nghiêm ngặt; khi sai, chương trình dừng bằng lỗi thay vì in PASS. [Node.js: strict assertions](https://nodejs.org/api/assert.html#assertdeepstrictequalactual-expected-message).

Bộ thử không chứng minh tất cả chương trình đồng bộ đều đúng, không đo độ trễ, băng thông hay mức sử dụng bộ nhớ thực tế. Nó không thử trình phân tích dữ liệu nhị phân, nhiều luồng thực thi, engine, reconnect thật, render hoặc độ dễ chịu của hoạt ảnh.

### 9.4. Phân tích thiết kế và nghiệm thu sản phẩm mẫu

Ba quyết định sau là lựa chọn có chủ đích, không phải đặc tính tự có của mọi bộ nhận:

1. **Tra đúng `last + 1` thay vì sắp theo lúc nhận:** lịch `3, 1, 2` chỉ công bố tiền tố đúng, vì phép `place` và `shift` không thể hoán đổi tùy ý. Nhờ vậy `last` vẫn có nghĩa rõ ràng ngay giữa lịch giao, không chỉ ở kết quả cuối.
2. **Dựng bản thử rồi mới công bố cả đoạn:** sự kiện đến có thể mở khóa nhiều tiền nhiệm. Nếu phép dịch trong đoạn vượt miền, hủy toàn bộ lần thử giúp trạng thái, con trỏ và tín hiệu nhất quán; đổi lại có chi phí sao chép hữu hạn như phần 10 phân tích.
3. **Xóa pending khi cài một ảnh mới hơn:** quy tắc này tránh trộn đuôi cũ với nền mới mà chưa chứng minh tương thích. Cái giá phải ghi vào hợp đồng là tiếp tục giao phần đuôi sau ảnh; nó không được che bằng việc chỉ kiểm tra ảnh đã cài thành công.

| Điều kiện nghiệm thu | Dữ kiện kích hoạt | Bằng chứng đạt |
| --- | --- | --- |
| Nhánh bình thường và bản trùng | Nền và lịch `3, 1, 2, 2, 6, 5, 4` của phần 8 | Kết thúc ở `rev = 6`, `x = 18`, `tiles = 5`; bản trùng không có tín hiệu mới |
| Mọi thứ tự trong tập đã chọn | 720 hoán vị, mỗi lần giao kèm một bản trùng giống hệt | Mỗi callback khớp bảng tiền tố tính tay và mỗi revision chỉ có một tín hiệu commit |
| Ảnh xen vào lịch giao | 5.040 lịch, sau ảnh có cấp lại phần đuôi 5 và 6 | Đạt cùng trạng thái cuối, con trỏ không giảm và snapshot không phát tín hiệu lịch sử |
| Ngoại lệ reducer | Đợi `rev 2: shift(+20)`, rồi nhận `rev 1: place(90)` trên nền 10 cm | Trả `RULE_MISMATCH`; giữ nền cũ, `last = 0`, không tín hiệu, chuyển cần nền |

Chỉ chấp nhận sản phẩm khi cả assertion và các bằng chứng này khớp. Dòng `PASS` của chương trình không thay thế kiểm tra transport, render hay trải nghiệm sau tích hợp.

## 10. Mô hình bộ nhớ, chi phí và chờ đợi

### 10.1. Bộ nhớ hữu hạn có giá trị gì?

Với giới hạn `C` bản ghi chờ, `H` biên nhận và trạng thái có kích thước cố định, dữ liệu giữ lâu dài có quy mô `O(C + H)`. Trong một lần nhận, thuật toán sao chép hai `Map` và trạng thái; đoạn commit liên tục dài tối đa số bản ghi chờ trước đó cộng một sự kiện mới. Đổi lại việc sao chép làm rõ tính nguyên tử cho người mới học.

Đây là giới hạn **số bản ghi**, chưa phải ngân sách byte. Bản ghi ngoài đời có thể chứa chuỗi hoặc mảng lớn. Cần giới hạn kích thước tại lớp giải mã, độ dài danh sách, tổng dung lượng và chi phí công việc mỗi tick trước khi nâng quy mô.

Nếu `C = 4`, có thể phải tạm giữ bản sao làm việc chứa 5 phần tử khi sự kiện tiếp theo đến và mở khóa hàng đợi đầy. Sau callback, `pending` vẫn không vượt 4. Không được suy từ “tối đa 4 pending” thành “không lúc nào có hơn 4 object được cấp phát”.

### 10.2. Không đánh đổi im lặng giữa đúng và nhanh

Nếu bộ đệm đầy, có ba ý tưởng thường xuất hiện:

- Xóa bản cũ nhất rồi tiếp tục commit phần còn lại: sai nếu các delta cần nhau.
- Bỏ thông điệp mới nhất và giả vờ không có vấn đề: có thể giữ trạng thái đúng tạm thời nhưng không còn kế hoạch bắt kịp rõ ràng.
- Chuyển sang cần nền, giữ trạng thái đã commit, công bố tình trạng cho lớp điều phối: là lựa chọn của bài.

Trong một trò chơi khác, có thể giữ pending khi yêu cầu nền hoặc áp dụng các đợt nhỏ hơn. Mọi thay đổi phải phát biểu lại bất biến và kiểm thử, nhất là lúc ảnh mới đến chen vào.

### 10.3. Cần tách tính an toàn và khả năng tiến triển

**Tính an toàn:** không áp dụng sai nền, không commit hai lần cùng phiên bản, không để phiên cũ làm đổi phiên mới trong hợp đồng đã nêu.

**Khả năng tiến triển:** khi đầu vào đủ điều kiện tiếp tục, bản sao cuối cùng bắt kịp. Điều này cần giả định bên ngoài: phần thiếu được giao hoặc ảnh đầy đủ mới được cấp, rồi phần đuôi sau ảnh được tiếp tục giao. Bộ nhận không thể tự tạo dữ liệu chưa từng thấy.

Một kiểm thử chỉ giao `3` rồi chờ kết quả phiên bản 3 là đang đòi hỏi tính chất không thể có với mô hình delta này. Kết quả đúng là chờ 1 và 2 trong giới hạn, hoặc cần nền khi hết giới hạn/chờ quá lâu theo chính sách.

## 11. Phiên bản tràn, phiên mới và số thứ tự hữu hạn

Chương trình dùng số nguyên an toàn, không cho `rev` quay từ 1.000.000 về 0 trong cùng phiên. Trước khi hết khoảng số, lớp điều khiển tạo một `epoch` mới chưa từng dùng lại và gắn nền mới. Mã chỉ kiểm tra epoch mới khác epoch hiện hành; việc không tái sử dụng mã cũ qua toàn bộ vòng đời sản phẩm là trách nhiệm của lớp cấp phiên, không phải một `Set` vô hạn trong bộ nhận.

Nếu dùng số thứ tự n bit quay vòng, phép `a > b` thông thường không còn đủ. RFC 1982 mô tả phép so sánh serial hữu hạn, với những cặp cách nhau nửa không gian số không có thứ tự xác định theo quy tắc đó. Không ghép phép so quay vòng nửa chừng vào mã dùng số không quay vòng. [RFC 1982: Serial Number Arithmetic](https://www.rfc-editor.org/info/rfc1982/).

Điều cần đưa vào đặc tả sản phẩm gồm: độ rộng trường, cửa sổ tối đa của thông điệp còn sống, cách đổi phiên và cách xử lý so sánh mơ hồ. Bài này chủ động tránh bài toán quay vòng để phần cốt lõi dễ kiểm tra.

Tương tự, `epoch` không phải dấu thời gian, không tự cung cấp xác thực và không tự quản lý reconnect. Khi khởi động lại tiến trình, mất con trỏ và biên nhận trong RAM, cần một nền đã được xác lập lại. Không được tiếp tục dùng cùng phiên với `last = 0` nếu nguồn đã đi đến 900 và các bản ghi cũ còn trong lịch giao.

## 12. Khi nào có thể dùng “mới nhất thắng”?

Giả sử một mẫu biểu diễn **toàn bộ vị trí hiển thị** của một chậu đã tồn tại, có khóa vòng đời và một `poseRev` riêng. Nếu sản phẩm cho phép bỏ những mẫu trung gian, bộ nhận có thể giữ mẫu có `poseRev` mới hơn trong cùng khóa vòng đời. Mẫu cũ bị bỏ không làm mất một phép cộng bắt buộc.

Nhưng hãy kiểm tra đủ các điều kiện sau:

1. Mẫu mới độc lập về dữ liệu, không cần delta trước đó để giải mã hoặc tính vị trí.
2. Cùng `epoch`, cùng entity và cùng generation đang hoạt động.
3. Con trỏ đó chỉ so trong đúng luồng pose, không so với event trang trí.
4. Việc tạo/xóa vật không bị mẫu vị trí tự quyết định.
5. Trình bày biết xử lý mẫu mới đến khi đang nội suy và không biến nó thành một lần cộng vào trạng thái thẩm quyền.
6. Mẫu bằng phiên bản nhưng khác nội dung có chính sách rõ ràng, không ngầm mặc định bản đến cuối đúng hơn.

Các điều kiện này là hướng dẫn lựa chọn ngữ nghĩa, không phải một bộ nhận pose thứ hai ẩn trong chương trình. Nội suy, dự đoán và hiệu chỉnh chuyển động là lớp kế tiếp; chúng không thay thế kiểm soát thứ tự của những thay đổi đã chốt.

## 13. Lỗi thường gặp và cách sửa

| Dấu hiệu quan sát | Nguyên nhân hay gặp | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Chậu thỉnh thoảng lùi về vị trí cũ | Áp ảnh hoặc mẫu cũ sau mẫu mới | So con trỏ trong cùng phạm vi; thử lịch giao ngược |
| Số ô trang trí tăng hai lần | Tác dụng phụ chạy lúc nhận thay vì lúc commit | Trả danh sách sự kiện vừa commit; giao bản trùng trước và sau commit |
| Mất vĩnh viễn một phép dịch | Nâng `last` bằng số lớn nhất từng thấy | Chỉ nâng qua đoạn liên tục hoặc ảnh đầy đủ |
| Hàng đợi tăng mãi khi một sự kiện không đến | Không có giới hạn gap, số lượng hoặc thời gian chờ | Đặt cả chân trời, dung lượng và chính sách cần nền |
| Đầy hàng đợi rồi không thoát dù số thiếu đến | Chặn mọi lần nhận khi đầy | Cho sự kiện `last + 1` thử mở khóa đoạn đang chờ |
| Sau reconnect, vật nhảy theo trạng thái phiên cũ | Chỉ kiểm tra revision, không kiểm tra phiên | Gắn phiên tin cậy mới và từ chối epoch khác |
| Cùng mã vật nhưng vật mới nhận vị trí của vật cũ | Tái sử dụng `entityId` không có generation | Khóa theo vòng đời, không cho pose tự tạo vật |
| Ảnh mới làm phát hàng loạt hiệu ứng cũ | Diễn lại snapshot như danh sách event | Cài trạng thái, không phát lịch sử trình bày |
| Thỉnh thoảng sai khi cùng khóa có hai nội dung | Cho `Map.set()` ghi đè bản trước | So nội dung đã chuẩn hóa; mâu thuẫn thì cần nền |
| Thử nửa chuỗi xong lỗi, trạng thái nửa mới nửa cũ | Sửa trực tiếp trạng thái công bố khi reducer còn có thể lỗi | Dùng trạng thái thử và commit nguyên tử |
| Một ảnh nền lặp làm mất pending | Luôn xóa hàng đợi khi thấy snapshot | Ảnh bằng và giống lúc READY không được xóa pending |
| Kiểm thử đúng nhưng giao diện vẫn đứng sau ảnh | Quên giao tiếp phần đuôi sau khi ảnh xóa pending | Cho lớp điều phối tiếp tục từ con trỏ ảnh hoặc cấp nền tươi hơn |
| Log ghi hàng nghìn “duplicate” không được đối chiếu | Đồng nhất cũ hơn `last` với trùng nội dung | Tách `DUPLICATE` và `STALE_UNCHECKED` |

Một log hữu ích cho ví dụ có thể chứa: phiên hiện hành, loại thông điệp, revision, `last` trước/sau, mã kết quả, số pending, lý do cần nền. Không cần đưa toàn bộ trạng thái hoặc dữ liệu cá nhân vào mọi dòng log. Tổng hợp tỉ lệ cần nền theo lý do sẽ hữu ích hơn một bộ đếm “mạng lỗi” duy nhất.

## 14. Kế hoạch tích hợp vào vòng lặp trò chơi

Mô hình này có thể được đặt trước tầng gameplay, nhưng không nên gắn mọi hành vi vào một callback giao thông điệp:

1. **Lớp dữ liệu ngoài phạm vi bài** xác lập nguồn có thẩm quyền, giải mã và chuyển thành bản ghi có ngân sách kích thước.
2. **Bộ nhận logic** quyết định chờ, bỏ, commit hoặc cần nền. Nó không gọi render.
3. **Mốc công bố trạng thái** trong vòng lặp cập nhật nhận trạng thái đã commit theo quy ước thread của engine.
4. **Tầng trình bày** đọc trạng thái và các tín hiệu vừa commit; có thể gộp nhiều thay đổi trong một khung hình.
5. **Lớp điều phối** nhìn mã cần nền, thực hiện quy trình phục hồi đã thiết kế và hiển thị tình trạng cho người chơi.

Trong môi trường một luồng của ví dụ, `receive()` chạy xong mới có lần gọi kế tiếp. Nếu chuyển sang nhiều luồng hoặc worker, phải có quyền sở hữu hàng đợi và điểm chuyển giao nguyên tử thực sự. Sao chép `Map` không thay thế khóa, message passing hay quy tắc thread của engine.

Một trạng thái giao diện hợp lý khi cần nền là giữ hình đã commit cuối cùng và hiện dấu đồng bộ phù hợp. Không hiển thị một phép cộng chưa commit như dữ liệu chắc chắn. Nếu có dự đoán cục bộ, cần đánh dấu và điều chỉnh nó ở lớp dự đoán riêng, không ghi đè con trỏ sự kiện có thẩm quyền.

Không khẳng định giao diện cụ thể nào dễ chịu nhất chỉ từ các kiểm thử số học. Cần thử render và trải nghiệm sau khi tích hợp, còn bài này mới kiểm chứng quyết định trạng thái.

## 15. Bài thực hành

Mỗi bài dưới đây có đủ dữ kiện riêng, không cộng dồn trạng thái giữa các bài. Với bài dùng bộ nhận, mọi thông điệp đều đúng schema và cùng epoch `greenhouse_A`; mặc định `maxGap = 8`, `capacity = 4`, `history = 8`, trừ khi đề thay đổi. Mỗi bài bắt đầu bằng một bộ nhận mới READY, pending và receipts rỗng. Hãy tự làm trước khi mở đáp án.

**Cách tự chấm:** bài 1–2 đạt khi mọi dòng truy vết và mã kết quả đúng; bài 3–5 còn phải nêu đúng trạng thái, tín hiệu và bước phục hồi được hỏi; bài 6 đạt khi đủ khóa phạm vi, quyết định bỏ mẫu cũ và quy tắc không tự tạo lại vật. Không chấm đạt nếu chỉ đoán đúng trạng thái cuối nhưng bỏ qua tác dụng phụ hoặc điều kiện tiến triển.

### Bài 1. Đọc lịch giao không bị đánh lừa bởi số lớn nhất

Nền có `last = 0`, `x = 10`, `tiles = 2`, cùng một epoch. Có ba sự kiện: `1: shift(+4)`, `2: place(30)`, `3: shift(-2)`. Giới hạn đủ lớn. Lịch giao là `3, 2, 3, 1, 2`. Ghi `last`, pending, `x` và danh sách vừa commit sau mỗi bước. Phân biệt hai lần nhận event 3 với hai lần nhận event 2.

<details>
<summary>Đáp án bài 1</summary>

| Bước | Nhận | Kết quả | `last` | Pending | `x` | Vừa commit |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | `BUFFERED` | 0 | 3 | 10 | Rỗng |
| 2 | 2 | `BUFFERED` | 0 | 2, 3 | 10 | Rỗng |
| 3 | 3 | `DUPLICATE_PENDING` | 0 | 2, 3 | 10 | Rỗng |
| 4 | 1 | `COMMITTED` | 3 | Rỗng | 28 | 1, 2, 3 |
| 5 | 2 | `DUPLICATE` | 3 | Rỗng | 28 | Rỗng |

Lần nhận 3 thứ hai được so với bản đang chờ. Lần nhận 2 thứ hai được so với biên nhận đã commit, giả sử lịch sử còn giữ. Cả hai không làm đổi vị trí nhưng cơ sở đối chiếu khác nhau. `tiles` luôn bằng 2.

</details>

### Bài 2. Chân trời và dung lượng là hai giới hạn khác nhau

Một bộ nhận có nền `last = 10`, `{x: 10, tiles: 2}`, `maxGap = 3`, `capacity = 2`. Có ba sự kiện `13: place(13)`, `14: place(14)`, `12: place(12)`, được giao đúng thứ tự liệt kê. Tính gap ở mỗi bước, kết quả và lý do event cuối không được commit. Nếu muốn kiểm tra riêng “vượt gap”, cần bắt đầu từ trạng thái nào và giao số nào?

<details>
<summary>Đáp án bài 2</summary>

- Nhận 13: `gap = 13 - 10 - 1 = 2`, chờ được; pending là `{13}`.
- Nhận 14: `gap = 3`, còn chỗ; pending là `{13, 14}`.
- Nhận 12: `gap = 1`, còn trong chân trời nhưng cần chờ vì thiếu 11; hàng đợi đã đủ 2 phần tử. Kết quả là `BUFFER_LIMIT`, xóa pending và chuyển cần nền, giữ `last = 10`, trạng thái `{x: 10, tiles: 2}` và không phát tín hiệu commit.

Event 12 không phải sự kiện tiếp theo 11 nên không mở khóa được hàng đợi. Để kiểm tra riêng vượt gap, dùng một bộ nhận mới READY ở `last = 10`, pending rỗng rồi giao 15: `gap = 4 > 3`, kết quả `GAP_LIMIT`. Không dùng bộ nhận đã cần nền của ca trước rồi mong nhận mã gap, vì nó sẽ trả `PAUSED` cho event.

</details>

### Bài 3. Snapshot có thể xóa dữ liệu đúng đang chờ

Nền `rev = 0`, `x = 10`, `tiles = 2`. Sáu sự kiện đã chốt là `1: shift(+4)`, `2: place(30)`, `3: shift(-2)`, `4: decorate(3)`, `5: place(16)`, `6: shift(+2)`. Đầu tiên giao 5 và 6, sau đó giao ảnh đầy đủ ở 4 có `{x: 28, tiles: 5}`. Không có thông điệp nào khác tự xuất hiện. Với chính sách trong bài, trạng thái cuối hiện tại là gì? Cần giao phần nào để bắt kịp 6? Ảnh nền có phát tín hiệu trang trí của event 4 không?

<details>
<summary>Đáp án bài 3</summary>

Trước ảnh, 5 và 6 đang chờ vì thiếu các tiền nhiệm. Cài ảnh 4 làm `last = 4`, trạng thái `{x: 28, tiles: 5}` và xóa pending. Do đó 5, 6 đã giao trước không tự được áp dụng sau ảnh.

Lớp điều phối phải tiếp tục giao 5 rồi 6, hoặc cung cấp một ảnh đầy đủ mới hơn. Sau hai sự kiện đó, `last = 6`, `x = 18`, `tiles = 5`. Ảnh không phát tín hiệu event 4; chỉ 5 và 6 vừa commit mới có tín hiệu mới. Đây là giới hạn phục hồi được phát biểu, không phải một lỗi mà kiểm thử được phép bỏ qua.

</details>

### Bài 4. Tách mâu thuẫn khỏi thông điệp cũ

Dùng một bộ nhận có nền `last = 0`, `{x: 10, tiles: 2}`, `history = 2`, các giới hạn khác đủ lớn. Giao đúng thứ tự `place(1)` ở rev 1 đến `place(5)` ở rev 5. Sau đó giao `rev 1: place(99)` và `rev 5: place(6)`. Dự đoán mã kết quả, trạng thái và chế độ. Vì sao kết quả hai lần nhận cuối khác nhau dù cùng “cũ hoặc bằng last”?

<details>
<summary>Đáp án bài 4</summary>

Sau 1 đến 5, trạng thái là `{x: 5, tiles: 2}`; Biên nhận chỉ còn 4 và 5. `rev 1: place(99)` trả `STALE_UNCHECKED`: không áp dụng lại, nhưng không có chữ ký cũ để xác minh nội dung.

`rev 5: place(6)` đối chiếu được với chữ ký `place:5`, khác nhau nên trả `CONFLICT_COMMITTED`, chuyển `NEED_BASELINE`; trạng thái vẫn `x = 5`, `last = 5`. Không được ghi log cả hai là “duplicate đã so đúng”. Không được thay vị trí bằng 6 chỉ vì đó là bản đến sau.

</details>

### Bài 5. Thiết kế một lần thử nguyên tử

Nền độc lập là `last = 0`, `x = 10`, `tiles = 2`. Giao `rev 2: shift(+20)` trước, sau đó `rev 1: place(90)`. Các giới hạn đủ lớn. Nếu cập nhật trực tiếp sau mỗi bước reducer, lỗi có thể để lại trạng thái nào? Theo chương trình, sau lần nhận thứ hai, `state`, `last`, receipts, pending và tín hiệu trả về phải là gì?

<details>
<summary>Đáp án bài 5</summary>

Thử trên bản sao: event 1 tạo `x = 90`, event 2 tạo `x = 110`, vượt miền 0–100. Nếu công bố sớm, hệ thống có thể để lại `x = 90` và con trỏ hoặc tín hiệu không tương ứng với quyết định hủy cả đợt.

Chính sách nguyên tử của bài giữ `{x: 10, tiles: 2}`, `last = 0`, receipts rỗng; pending bị xóa; chế độ cần nền với lý do `RULE_MISMATCH`; danh sách `committed` trả về rỗng. Nguồn dữ liệu hoặc luật áp dụng không nhất quán cần được xác minh. Đây không phải lý do để tự clamp 110 về 100 rồi tiếp tục.

</details>

### Bài 6. Đặc tả vòng đời mà không lẫn với pose

Một hệ thống có chậu `planter_7`, generation 2, vừa bị xóa. Mã `planter_7` được dùng lại cho generation 3. Cùng epoch, một mẫu vị trí hoàn chỉnh của generation 2 với poseRev 100 đến sau mẫu generation 3 với poseRev 1. Hãy nêu quyết định đúng và ba trường cần có để xác định phạm vi trước khi so poseRev. Có được dùng mẫu vị trí để tự tạo lại generation 2 không?

<details>
<summary>Đáp án bài 6</summary>

Trước khi so số phiên bản pose, phải khớp `epoch`, `entityId`, `generation` với vòng đời đang hoạt động. Mẫu generation 2 không thuộc vòng đời generation 3, nên không được cập nhật vật mới dù 100 lớn hơn 1. Không so số pose giữa hai generation như cùng một dãy.

Mẫu vị trí không được tự tạo lại vật đã xóa. Việc tạo/xóa phải qua luồng vòng đời có thẩm quyền. Nếu bộ nhận chưa biết generation đang hoạt động, cần chính sách chờ rất nhỏ hoặc chờ nền, không tích lũy mọi mẫu cũ. Chương trình một vật của bài chưa cài phần mở rộng này; bài tập kiểm tra khả năng đặc tả phạm vi.

</details>

## 16. Câu hỏi tự kiểm tra

Hãy trả lời mà không nhìn lại bảng quyết định.

1. Vì sao `last` không được gán bằng số lớn nhất từng thấy?
2. Khác biệt giữa `DUPLICATE` và `STALE_UNCHECKED` là gì?
3. Điều gì khiến ảnh nền được phép nhảy qua các phiên bản thiếu, trong khi `shift` không được?
4. Khi hàng đợi đầy, trường hợp nào vẫn nên được thử xử lý ngay?
5. Tại sao bản snapshot bằng và giống không được luôn luôn xóa pending?
6. Nhận epoch khác có cho phép tự đổi phiên không?
7. Những giả định nào cần để phát biểu khả năng bắt kịp sau khi cài ảnh?
8. PASS của 720 hoán vị có chứng minh độ trễ hoặc độ dễ chịu của hình ảnh trên engine không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Số lớn nhất từng thấy có thể nằm sau một khoảng thiếu. `last` phải biểu thị tiền tố đã commit liên tục hoặc con trỏ của ảnh đầy đủ vừa cài.
2. `DUPLICATE` đã so nội dung với biên nhận còn giữ. `STALE_UNCHECKED` chỉ biết không áp dụng lại phiên bản cũ, không còn bằng chứng nội dung tại chỗ.
3. Ảnh mang toàn bộ trạng thái mô hình cùng con trỏ bao phủ lịch sử. `shift` là thay đổi tương đối, phụ thuộc nền trước nó.
4. Event `last + 1` có thể mở khóa đoạn pending liên tục. Giới hạn chỗ chờ không nên ngăn công việc giải phóng chính hàng đợi đó.
5. Trong trạng thái READY, ảnh lặp bằng con trỏ không mang tiến triển mới. Xóa pending có thể vứt mất phần đuôi đã nhận hợp lệ.
6. Không. Chỉ lớp điều khiển tin cậy gọi bind với nền mới. Đường nhận dữ liệu thông thường trả `WRONG_EPOCH`.
7. Cần có ảnh đầy đủ hợp lệ đủ mới và giao tiếp phần đuôi sau con trỏ ảnh, hoặc cấp tiếp nền mới hơn; không được ngừng cấp dữ liệu rồi đòi bộ nhận tự hội tụ.
8. Không. Nó chỉ kiểm tra bộ nhận số học, dữ liệu và lịch hữu hạn được mô tả; chưa kiểm tra engine, transport, render hay trải nghiệm con người.

</details>

## 17. Checklist nghiệm thu

### Ngữ nghĩa và phạm vi

- [ ] Đã ghi rõ đây là event, full snapshot, delta hay mẫu hiển thị.
- [ ] Đã xác định bên cấp phiên bản và phạm vi một dãy số.
- [ ] Có epoch được gắn qua lớp điều khiển tin cậy; không tự nhận epoch lạ.
- [ ] Nếu tái sử dụng entity ID, có generation và quy tắc tạo/xóa tách biệt.
- [ ] `last` là con trỏ commit, không phải số lớn nhất từng quan sát.

### Tính đúng và giới hạn

- [ ] Thông điệp được chuẩn hóa trước khi đưa vào trạng thái; miền số có trần rõ.
- [ ] Cùng khóa khác nội dung có đường xử lý riêng, không ghi đè im lặng.
- [ ] Có giới hạn gap và dung lượng; đã kiểm tra đúng hai biên bằng và vượt.
- [ ] Sự kiện tiếp theo được thử dù pending đầy.
- [ ] Reducer không tạo tác dụng phụ và không sửa trạng thái cũ.
- [ ] Đợt commit không công bố nửa chừng khi lỗi miền dữ liệu.
- [ ] Trình bày chỉ nhận tín hiệu của sự kiện vừa commit, không của bản trùng hoặc ảnh nền.

### Phục hồi và vận hành

- [ ] Ảnh đầy đủ có cùng phạm vi với con trỏ của nó.
- [ ] Ảnh cũ không làm giảm con trỏ; ảnh bằng nhưng khác trạng thái bị phát hiện.
- [ ] Đã định nghĩa cách cấp lại phần đuôi sau khi xóa pending vì ảnh.
- [ ] Có chính sách chờ hữu hạn dùng đồng hồ đơn điệu nếu cần; bản trùng không kéo dài chờ vô hạn.
- [ ] Có kế hoạch đổi phiên trước khi tràn số và sau khi mất trạng thái RAM.
- [ ] Log phân biệt chờ, cũ, trùng đã đối chiếu, mâu thuẫn và cần nền.
- [ ] Kiểm thử ghi rõ điều đã kiểm chứng và phần chưa thử trên engine thực.

## 18. Tóm tắt

Thông điệp đến muộn, trùng lặp và sai thứ tự không thể được chữa bằng một câu “chỉ nhận số mới hơn”. Quy tắc phải phù hợp với ý nghĩa của dữ liệu. Sự kiện phụ thuộc lịch sử cần commit một tiền tố liên tục; ảnh đầy đủ có thể thay trạng thái cùng con trỏ; mẫu hiển thị độc lập có thể bỏ trung gian trong đúng phạm vi vòng đời.

Một bộ nhận dễ tin cậy có hợp đồng phiên rõ ràng, vùng chờ hữu hạn, đối chiếu trùng chính xác trong lịch sử còn giữ, đường cần nền minh bạch và không phát tác dụng phụ trước commit. Khi thiếu tiền đề để bắt kịp, nó nói rõ đang cần dữ liệu nào thay vì bịa lịch sử.

## 19. Tài liệu tham khảo

Các tài liệu dưới đây được đối chiếu cho khái niệm hoặc API được chỉ rõ; thuật toán nhà kính, giới hạn và lịch thử trong bài là thiết kế giảng dạy riêng, không phải triển khai được các nguồn chứng nhận.

1. [Godot Engine 4.5: High-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html) — đọc phần transfer modes và channels để phân biệt ordered, reliable và các phạm vi giao dữ liệu. Bài không chạy API Godot.
2. [Unity Netcode for GameObjects 2.6: Reliability](https://docs.unity.cn/Packages/com.unity.netcode.gameobjects@2.6/manual/advanced-topics/message-system/reliability.html) — kiểm tra phạm vi bảo đảm thứ tự reliable RPC theo NetworkObject; không suy rộng thành thứ tự toàn cục hay bảo đảm lưu bền.
3. [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger) — đặc tả kiểm tra số nguyên an toàn dùng trong kiểm tra schema; không tự cung cấp đơn vị hoặc giới hạn miền của trò chơi.
4. [ECMAScript: Map objects](https://tc39.es/ecma262/multipage/keyed-collections.html#sec-map-objects) — đối chiếu hành vi các thao tác Map; thứ tự chèn không thay thế số phiên bản trong thuật toán.
5. [Node.js: Assert](https://nodejs.org/api/assert.html) — đối chiếu assertion nghiêm ngặt và so sánh cấu trúc của bộ kiểm thử; không phải công cụ đo hiệu năng mạng.
6. [RFC Editor: RFC 1982, Serial Number Arithmetic](https://www.rfc-editor.org/info/rfc1982/) — tài liệu nền về số thứ tự hữu hạn quay vòng, không phải đặc tả giao thức game trong bài. Mã ở đây dùng con trỏ không quay vòng trong một epoch.
