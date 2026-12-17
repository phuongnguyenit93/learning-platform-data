# Phân biệt dữ liệu tạm thời, cấu hình và dữ liệu lưu bền

> **Trọng tâm bài học:** Phân biệt dữ liệu tạm thời, tùy chọn và tiến trình theo vòng đời, owner và chính sách đặt lại để chọn đúng phần cần giữ khi mở lại game. **Nguyên tắc cốt lõi:** Phân loại dữ liệu bằng hợp đồng vòng đời và quyền sở hữu, không bằng tên biến, phần mở rộng tệp hay chỗ nó đang nằm; một bản tiến trình đang ở RAM chưa phải bằng chứng rằng tiến trình đó đã được ghi bền.

## Mục tiêu học tập

1. Phân biệt trạng thái chạy tạm thời, tùy chọn người chơi và tiến trình cần tồn tại qua lần mở game.
2. Gắn từng nhóm với phạm vi màn, lượt chơi, hồ sơ và thiết bị thay vì dùng một “global state” chung.
3. Thiết kế bản dữ liệu thuần chỉ chứa các trường được phép lưu; loại bỏ handle, callback, cache và đầu vào đang giữ.
4. Tách chuyển thành JSON, gửi yêu cầu ghi, nhận xác nhận và kiểm tra độ bền thực tế.
5. Nạp thiếu tệp khác với nạp tệp lỗi; không tự động ghi đè một bản chưa đọc được bằng mặc định.
6. Kiểm tra khởi động lại lượt chơi, đặt lại tùy chọn, chơi mới, đổi hồ sơ và lỗi xác nhận mà không làm lẫn các vòng đời.

Một nguyên mẫu Vườn Nhỏ có thể chạy tốt trong mười phút nhưng vẫn khiến người chơi mất niềm tin khi mở lại: nhạc trở về mức cũ, nút tưới vẫn bị xem là đang giữ, điểm của hồ sơ trước xuất hiện trong hồ sơ sau. Ba lỗi này không giải quyết bằng cách gọi “Save” thường xuyên hơn. Chúng xuất phát từ việc chưa xác định dữ liệu thuộc ai, có ý nghĩa trong bao lâu và điều gì thực sự được xác nhận là đã lưu.

Bài dùng robot chăm cây, hạt giống, điểm vườn và tùy chọn hiển thị. Mọi hồ sơ, thiết bị, kho dữ liệu và lỗi ghi trong chương trình đều là dữ liệu giả trong một tiến trình Node.js. Không truy cập tài khoản, thư mục người dùng, đĩa lưu trò chơi, trình duyệt hoặc dịch vụ đám mây thật.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết object, array, function, exception và cách chạy JavaScript cơ bản. Không cần biết cơ sở dữ liệu hoặc một engine cụ thể. Những khái niệm như revision, namespace và snapshot sẽ được giải thích bằng tình huống.

## 2. Ba nhóm dữ liệu không phải ba loại bộ nhớ

### 2.1. Dữ liệu tạm thời: hết ngữ cảnh thì mất ý nghĩa

Dữ liệu tạm thời hỗ trợ thực thi hiện tại:

- Nút tưới có đang được giữ không.
- Đối tượng UI nào đang có focus.
- Một tween đang ở đâu.
- Handle đối tượng engine, nguồn âm thanh, subscription và callback.
- Cache đường đi hoặc danh sách đối tượng nhìn thấy trong khung hiện tại.
- Điểm chưa chốt của lượt chơi đang chạy.

Khi sang màn hoặc bắt đầu lượt mới, giữ lại một số giá trị này có thể gây lỗi hơn là mất chúng. Handle số 77 của lần chạy trước không phải cam kết rằng đối tượng số 77 ở lần chạy sau vẫn là cùng cây.

“Tạm thời” không đồng nghĩa với “không quan trọng”. Nút hủy, trạng thái giao diện đang chờ và transaction chưa xong rất quan trọng trong lúc chạy. Chúng cần vòng đời, hủy và dọn dẹp rõ ràng; không vì vậy mà được chép vào tiến trình.

### 2.2. Cấu hình người dùng: lựa chọn cách trải nghiệm

Các lựa chọn như ngôn ngữ, âm lượng, cỡ chữ và sơ đồ điều khiển thường cần giữ qua lần mở game. Tuy nhiên, chúng không nên mất đi khi chọn “Chơi mới”.

Cần tách ba nghĩa thường cùng bị gọi là config:

| Dạng | Ví dụ | Chủ sở hữu | Quy tắc điển hình |
|---|---|---|---|
| Định nghĩa nội dung | Giá hạt giống, thứ tự màn | Bản phát hành game | Đóng gói với nội dung, không phải lựa chọn người chơi |
| Mặc định | Nhạc 60%, cỡ chữ 100% | Chính sách sản phẩm | Dùng khi chưa có lựa chọn hợp lệ |
| Tùy chọn người dùng | Nhạc 25%, cỡ chữ 150% | Hồ sơ hoặc thiết bị theo hợp đồng | Có thể thay đổi, áp dụng, lưu và đặt lại độc lập |

Một slider hiện 25% chưa cho biết lựa chọn 25% đã được lưu. Giao diện có thể đang cho xem trước. Cần phân biệt bản nháp, giá trị đang áp dụng và bản đã được backend xác nhận.

### 2.3. Tiến trình lưu bền: sự thật được chọn để giữ lại

Ví dụ trong bài:

- Điểm cao nhất đã chốt.
- Những màn đã hoàn tất.
- Số hạt giống đang có trong kho tiến trình.

Đây là dữ liệu có **chính sách lưu bền**, nhưng trong lúc đang thay đổi, nó vẫn là object trong RAM. Từ “lưu bền” mô tả yêu cầu và ý nghĩa của dữ liệu; trạng thái “đã lưu” cần một xác nhận riêng.

Một cấu hình cũng có thể được ghi bền. Vì thế, hai trục đúng hơn là:

- **Ý nghĩa:** runtime, preference, progression, content.
- **Yêu cầu tồn tại:** hết khung, hết màn, hết lượt, qua lần mở app, qua đổi thiết bị.

Không nên suy luận “config thì không cần ghi” hoặc “mọi thứ được ghi đều là save game”.

### 2.4. Một trường có thể đổi nhóm khi sản phẩm đổi hợp đồng

Vị trí robot hiện tại có thể:

- Là runtime nếu chỉ trở về đầu màn khi mở lại.
- Là dữ liệu checkpoint nếu game hứa tiếp tục từ checkpoint.
- Là một phần snapshot giữa lượt nếu game thực sự hỗ trợ tiếp tục chính xác tại chỗ.

Không có đáp án chung cho tên “position”. Đáp án nằm ở lời hứa của sản phẩm và khả năng khôi phục thế giới đi kèm. Lưu tọa độ nhưng không lưu cửa, vật phẩm hoặc nền đỡ cần thiết có thể đưa robot vào một trạng thái không hợp lệ.

Trong bài này, **không lưu vị trí**. Game khởi tạo lượt mới từ định nghĩa màn; chỉ tiến trình và tùy chọn được đưa vào tài liệu lưu.

## 3. Phạm vi: workspace, lượt chơi, hồ sơ và thiết bị

### 3.1. Workspace trong mã không phải thư mục dự án

Hàm `newWorkspace()` ở ví dụ tạo một working set trong RAM gồm:

- Chủ sở hữu hiện tại.
- Tùy chọn và tiến trình đang dùng.
- Metadata điều phối lưu.
- Runtime của lượt đang chạy.

Nó không đọc hay tạo thư mục workspace trên máy. Thư mục dự án của nhà phát triển chứa mã, asset và cấu hình nội dung; nó không nên trở thành nơi mặc định lưu tiến trình thật của người chơi.

Trong Godot, tài liệu đường dẫn phân biệt tài nguyên dự án `res://` với dữ liệu người dùng `user://`. Đường dẫn phù hợp là một phần tích hợp nền tảng, không phải bằng chứng rằng mọi lần ghi đều thành công. [Godot: File paths in projects](https://docs.godotengine.org/en/stable/tutorials/io/data_paths.html)

### 3.2. Ma trận phạm vi của Vườn Nhỏ

| Dữ liệu | Đổi màn/lượt | Đổi hồ sơ | Cùng hồ sơ, thiết bị khác | Có trong tài liệu mẫu |
|---|---|---|---|---|
| Nút đang giữ, focus, tween | Xóa/khởi tạo lại | Xóa | Không mang theo | Không |
| Cache đường đi | Xây lại theo màn | Xóa | Xây lại | Không |
| Điểm chưa chốt `frameScore` | Trở về 0 | Trở về 0 | Không mang theo | Không |
| Ngôn ngữ, âm lượng, cỡ chữ | Giữ | Nạp tùy chọn của hồ sơ mới trên máy này | Dùng tùy chọn riêng của máy đó | Tài liệu preferences |
| Điểm cao, màn hoàn tất, hạt đã chốt | Giữ | Nạp namespace khác | Cùng khóa tiến trình trong mô hình kho chung | Tài liệu progress |
| Phiên bản schema | Theo tài liệu | Theo tài liệu | Phải tương thích | Có |
| ID callback, trạng thái ghi pending | Không khôi phục từ save | Không nhận sang chủ mới | Không mang theo | Không |

Bài cố ý chọn tùy chọn theo **hồ sơ + thiết bị**, tiến trình theo **hồ sơ + slot**. Một game khác có thể đồng bộ ngôn ngữ theo tài khoản nhưng giữ độ phân giải theo thiết bị. Khi đó nên chia tài liệu cấu hình tương ứng, không âm thầm đổi quy tắc của một trường.

“Cùng khóa tiến trình” chỉ nói về phân vùng logic. Chương trình dùng chung một Map trong RAM nên hai working set cùng thấy Map ấy. Nó **không có chức năng đồng bộ giữa hai thiết bị vật lý**.

### 3.3. ID hồ sơ không phải bằng chứng đăng nhập

Các ID `player-a`, `desk-a`, `main` chỉ là nhãn giả. Kiểm tra owner trong JSON ngăn việc vô tình gắn nhầm tài liệu trong mô hình; nó không xác thực tài khoản và không bảo vệ trước người có quyền sửa kho thật.

Nếu có dịch vụ tài khoản thật, lớp nền tảng xác định danh tính và quyền truy cập. Không tin trường `owner.profile` do một tài liệu tự khai để cấp quyền.

Cũng không lưu email, token đăng nhập hay thông tin thanh toán vào ví dụ này. Để kiểm tra tách hồ sơ, các nhãn giả đã đủ.

## 4. Từ kho biến sang hợp đồng từng trường

Trước khi viết serializer, làm một bảng đủ để người khác trả lời được “mất trường này thì sao?”:

| Trường | Ý nghĩa và đơn vị | Nguồn có thẩm quyền | Giữ qua lần mở game? | Xử lý khi khôi phục |
|---|---|---|---|---|
| `musicPct` | Phần trăm 0–100 | Tùy chọn đã áp dụng | Có, theo hồ sơ + máy | Kiểm tra số nguyên và miền |
| `textScalePct` | Phần trăm 100–200 | Tùy chọn đã áp dụng | Có | Nạp trước khi tạo UI nếu adapter hỗ trợ |
| `locale` | Mã `vi` hoặc `en` | Tùy chọn người dùng | Có | Tra catalog; không phải tên tệp tự do |
| `bestScore` | Điểm nguyên 0–1.000.000 | Kết quả gameplay đã chốt | Có | Kiểm tra hữu hạn và miền |
| `completedLevels` | Tập ID màn hợp lệ | Giao dịch hoàn tất màn | Có | Không trùng, không có ID chưa hỗ trợ |
| `seedCount` | Hạt nguyên 0–999 | Kho tiến trình đã chốt | Có | Không tự clamp một bản lỗi |
| `frameScore` | Điểm lượt chưa chốt | Simulation hiện tại | Không trong bài | Bắt đầu lại bằng 0 |
| `engineHandle` | Tham chiếu backend | Engine hiện tại | Không | Tạo lại qua adapter |
| `derivedCache` | Kết quả tính có thể tái tạo | Tính từ dữ liệu hiện tại | Không | Tính lại khi cần |
| `held` | Đầu vào đang giữ | Input hiện tại | Không | Bắt đầu trung tính |

Các giới hạn số là quy ước của ví dụ, không phải giới hạn JSON hoặc chuẩn chung của game.

Ba lựa chọn thiết kế quan trọng:

1. **Allowlist thay vì blacklist:** tự tạo object chứa đúng sáu trường của hai tài liệu. Nếu ngày mai thêm callback vào runtime, nó không vô tình lọt vào save.
2. **Dữ liệu thuần thay vì object engine:** lưu ID ổn định và giá trị; engine resolve ID thành tài nguyên ở bước nạp đã kiểm tra.
3. **Không tự sửa tiến trình hỏng:** `seedCount = -1` không được biến thành 0 rồi tự ghi đè. Có thể đó là lỗi bản cũ hoặc một tài liệu khác schema. Chính sách khôi phục cần biết nguyên nhân.

Trong một dự án lớn, có thể chọn repair có ghi nhận hoặc migration. Nhưng đó phải là quy tắc cụ thể, kiểm thử được; không phải “giá trị nào không hiểu thì bỏ”.

## 5. Serializer, schema và chính sách loại bỏ

### 5.1. JSON chỉ là cách biểu diễn

`JSON.stringify()` không tự biết trường nào quan trọng. Một số giá trị JavaScript không giữ nguyên nghĩa qua JSON: object có vòng tham chiếu có thể lỗi; `undefined`, function và những loại khác không có cùng hành vi như dữ liệu thuần; số không hữu hạn không nên được dùng làm số gameplay hợp lệ. Vì vậy chương trình kiểm tra trước và dựng DTO, không stringify toàn bộ working set. [MDN: JSON.stringify](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify)

**DTO** ở đây chỉ là “bản dữ liệu để truyền/lưu”, không phải class framework. Một tài liệu progress có dạng:

```json
{
  "schema": 1,
  "kind": "progress",
  "owner": {
    "profile": "player-a",
    "slot": "main"
  },
  "data": {
    "bestScore": 13,
    "completedLevels": ["garden-a"],
    "seedCount": 5
  }
}
```

Tài liệu preference có cùng envelope nhưng `kind`, owner và các trường data khác. Không ghép progress với preferences chỉ vì cả hai đều chuyển được thành JSON.

### 5.2. Parse thành công chưa phải dữ liệu dùng được

Chuỗi `"null"` là JSON hợp lệ nhưng không phải tài liệu game. Chuỗi chứa schema tương lai cũng có thể parse bình thường mà bản game hiện tại không hiểu. `JSON.parse()` tạo giá trị JavaScript; bước kiểm tra hợp đồng vẫn thuộc về ứng dụng. [MDN: JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse)

Quy trình bài dùng:

1. Không có tài liệu: `MISSING`.
2. Sai kiểu hoặc quá giới hạn văn bản: từ chối trước parse.
3. Sai cú pháp: `BAD_JSON`.
4. Sai tập field envelope: `INVALID_SCHEMA`.
5. Phiên bản không được hỗ trợ: `UNSUPPORTED_VERSION`.
6. Sai loại hoặc owner: `WRONG_KIND`, `WRONG_OWNER`.
7. Trường data vi phạm miền/ID: `INVALID_DATA`.
8. Hợp lệ: trả bản dữ liệu mới, không alias array của working set cũ.

Giới hạn 4.096 trong code tính bằng **UTF-16 code unit của string JavaScript**, không phải số byte UTF-8. Đây là giới hạn đầu vào của mô hình tài liệu nhỏ, không phải bộ đọc streaming. Backend thật cần giới hạn byte trước khi đọc/giải nén đầy đủ, cùng giới hạn chiều sâu và kích thước phù hợp định dạng.

### 5.3. Loại bỏ có chủ ý khác với nuốt lỗi

Không lưu runtime là chính sách đúng. Nhưng nếu `data` của tài liệu progress có một trường lạ, ví dụ bản mới thêm kiểu nhiệm vụ khác, bài **từ chối** chứ không âm thầm strip và ghi lại. Nếu strip một dữ liệu chưa hiểu rồi save, có thể làm mất phần tiến trình mà bản game mới cần.

Trong khi đó, tại đầu **ghi**, encoder chỉ lấy đúng data đã xác minh. Runtime có Map, chu trình và handle nhưng không được duyệt tới.

Hai hướng này không mâu thuẫn:

- Chụp từ trạng thái ứng dụng: chọn rõ phần được xuất.
- Đọc một tài liệu đã có: kiểm tra đúng schema được hỗ trợ; không giả vờ hiểu phần lạ.

## 6. Nạp ban đầu và cách ứng xử với dữ liệu chưa đọc được

Một trình tự khởi động thích hợp cho Vườn Nhỏ:

1. Tạo mặc định an toàn trong RAM để có thể hiện màn tải/lỗi.
2. Xác định hồ sơ và thiết bị từ lớp điều phối tin cậy.
3. Nạp preferences và progress bằng namespace riêng.
4. Kiểm tra hai tài liệu độc lập.
5. Chỉ thay data tương ứng sau khi validation thành công.
6. Tạo lượt chơi/runtime mới từ định nghĩa màn và progress đã chấp nhận.
7. Đánh dấu các phần đang dùng mặc định tạm thời; không tự autosave đè tài liệu bị lỗi.

Ví dụ code chỉ cho `loadDocument()` dùng một lần ở trạng thái chưa chỉnh sửa của từng tài liệu. Gọi lại sau khi đã edit không được coi là “refresh vô hại”: nó có thể xóa edit chưa lưu. Tích hợp thật cần luồng reload/resolve riêng.

```mermaid
flowchart TD
  A["Xác định loại và owner"] --> B["Đọc tài liệu theo namespace"]
  B --> C{"Có dữ liệu?"}
  C -- "Không" --> D["Mặc định RAM; chưa xác nhận đã lưu"]
  C -- "Có" --> E["Parse và kiểm tra schema, owner, data"]
  E --> F{"Hợp lệ?"}
  F -- "Có" --> G["Cài bản data mới; tạo runtime mới"]
  F -- "Không" --> H["Giữ bản gốc; chặn ghi loại này"]
  H --> I["Hiện lựa chọn khôi phục phù hợp"]
  D --> J["Edit hoặc lưu có chủ ý"]
  G --> J
  J --> K["Chụp DTO và revision"]
  K --> L{"Backend xác nhận?"}
  L -- "Có" --> M["Chỉ xác nhận revision đã chụp"]
  L -- "Không rõ" --> N["Dừng retry mù; đối chiếu"]
```

Nếu preferences lỗi nhưng progress tốt, không nên xóa progress theo. Ngược lại, có thể cho điều chỉnh âm lượng trong RAM để đọc thông báo tiến trình lỗi. Lưu tùy chọn ở tài liệu khác không có nghĩa được phép phá tài liệu progress.

**Không có bản lưu** và **không đọc được bản lưu** cần thông báo khác nhau. “Bắt đầu hồ sơ mới” là hành động hợp lý khi chưa có dữ liệu; với một bản lỗi, đó là quyết định có thể làm mất dữ liệu, cần tách khỏi nút thử đọc lại hoặc dùng bản sao.

## 7. Bốn thứ khác nhau: schema, revision, phiên bản kho và epoch

### 7.1. Schema không phải số lần bấm Save

- `schema = 1`: cách hiểu cấu trúc tài liệu.
- `revisions.progress = 3`: lần thay đổi logic trong working set hiện tại.
- `persistence.progress.version = 2`: phiên bản record được kho mô phỏng xác nhận.
- `epoch = 5`: lần gắn working set với chủ sở hữu/ngữ cảnh.
- `operation`: thứ tự yêu cầu của coordinator.
- `runtime.session`: số lượt chơi trong cùng working set.

Không đem một số thay thế tất cả. Nút “Chơi lại màn” có thể tăng session nhưng không đổi owner và không vô hiệu hóa một yêu cầu lưu progress hợp lệ đang đi. Đổi hồ sơ thì callback từ owner cũ không được làm hồ sơ mới thành “đã lưu”.

### 7.2. Ghi thành công một bản cũ không làm bản mới sạch

Giả sử:

- Edit điểm lên 12: revision 2.
- Chụp ticket revision 2.
- Trước khi có ACK, chốt thêm điểm 13: revision 3.
- Backend xác nhận ticket revision 2.

ACK đó có ích: kho có một snapshot hợp lệ. Nhưng runtime vẫn revision 3 nên còn **dirty**, nghĩa là có thay đổi chưa được xác nhận lưu.

Điều kiện nhỏ của bài là:

\[
dirty(kind) = revision(kind) \ne acknowledgedRevision(kind)
\]

Không đặt `dirty = false` một cách vô điều kiện trong callback.

### 7.3. Không rõ kết quả khác với chắc chắn thất bại

Mô hình có hai lỗi:

- `before`: từ chối trước khi đổi Map, xác định là chưa ghi. Có thể chuẩn bị lần thử khác.
- `after`: Map đã đổi nhưng mất ACK. Coordinator chỉ biết `UNKNOWN`, phải đối chiếu.

Trong mô hình đồng bộ một kho, có thể đọc record và so sánh đúng version/text của ticket để xác nhận. Với backend bất đồng bộ thật, việc readback trùng một lần không nhất thiết giải quyết mọi request còn đang bay. Cần hợp đồng timeout, operation ID, idempotency và thứ tự đọc/ghi của backend. Bài không triển khai chúng.

Kho mô phỏng có compare-and-set theo `expectedVersion`: nếu record đã đổi, trả `CONFLICT`. Đây là mô hình chống ghi đè mất update giữa hai working set trong một tiến trình, **không phải** transaction nhiều máy đã được triển khai. Kiểm tra pending bằng cùng object ticket chỉ có nghĩa nội bộ tiến trình này; backend thật cần đối chiếu operation ID theo giao thức, không truyền object identity qua mạng.

Không tự cộng hai `seedCount` khi conflict: hạt có thể vừa thu vừa tiêu. Ngay cả `completedLevels` có vẻ hợp kiểu union, vẫn cần biết phiên bản nội dung và chính sách xóa/reset trước khi merge.

## 8. Ví dụ hoàn chỉnh: ba vòng đời trong một working set

### 8.1. Điều kiện và cách chạy

**Đầu vào của ca:** working set giả `player-a` trên `desk-a`, preferences nhạc 25% và chữ 150%, progress chốt điểm 12/hạt 4 rồi đổi thành điểm 13/hạt 5 sau khi chụp ticket. Runtime có input đang giữ, cache và vòng tham chiếu; kho ban đầu là `MemoryStore` rỗng.

**Sản phẩm nghiệm thu:** nguyên chương trình dưới đây cùng JSON đầu ra ở mục 8.2 và bảng diễn tiến ở mục 9.1. Reader mới từ cùng Map phải nhận điểm 13/hạt 5, giữ nhạc 25%/chữ 150%, không khôi phục input/cache; các ca tài liệu hỏng, ACK cũ, UNKNOWN và CONFLICT phải đi đúng nhánh bảo vệ. Năm lý do thiết kế được phân tích ở mục 9.2; toàn bộ sản phẩm vẫn là mô hình trong bộ nhớ, không phải adapter lưu bền thật.

Dùng Node.js hỗ trợ JavaScript hiện đại, chẳng hạn Node.js 22 trở lên. Chép nguyên khối JavaScript sau vào một tệp thử nghiệm của riêng bạn rồi chạy bằng `node ten-tep.cjs`, hoặc đưa qua stdin. Chương trình chỉ dùng thư viện chuẩn có sẵn, không cài gói, không kết nối mạng và không ghi tệp.

Chương trình có một working set cố ý chứa vòng tham chiếu. Nếu serializer progress vẫn hoạt động, đó là vì nó dựng DTO riêng, không phải vì JSON có thể lưu được object engine tùy ý.

```javascript
"use strict";

let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error("CHECK: " + label);
}
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
function raises(fn, label) {
  let hit = false;
  try { fn(); } catch { hit = true; }
  check(hit, label);
}
function must(ok, label) { if (!ok) throw new Error(label); }
function next(n) {
  must(Number.isSafeInteger(n) && n >= 0 &&
       n < Number.MAX_SAFE_INTEGER, "counter exhausted");
  return n + 1;
}
function exact(o, names) {
  return o !== null && typeof o === "object" &&
    !Array.isArray(o) && Object.getPrototypeOf(o) === Object.prototype &&
    same(Object.keys(o).sort(), [...names].sort());
}
function integer(n, lo, hi) {
  return Number.isSafeInteger(n) && n >= lo && n <= hi;
}
function ident(s) {
  return typeof s === "string" && /^[a-z][a-z0-9-]{0,31}$/.test(s);
}
const LEVELS = ["garden-a", "garden-b", "garden-c"];
const KINDS = ["preferences", "progress"];
const MAX_TEXT_UNITS = 4096; // UTF-16 code units, not UTF-8 bytes.
function scope(profile, device) {
  must(ident(profile) && ident(device), "bad scope");
  return Object.freeze({ profile, device, slot: "main" });
}
function keyFor(kind, owner) {
  must(KINDS.includes(kind), "bad kind");
  // Arrays preserve boundaries even when the identifier format later changes.
  return kind === "preferences"
    ? JSON.stringify(["garden-demo-v1", kind, owner.profile, owner.device])
    : JSON.stringify(["garden-demo-v1", kind, owner.profile, owner.slot]);
}
function defaults(kind) {
  return kind === "preferences"
    ? { musicPct: 60, textScalePct: 100, locale: "vi" }
    : { bestScore: 0, completedLevels: [], seedCount: 0 };
}
function validateData(kind, d) {
  if (kind === "preferences") {
    must(exact(d, ["musicPct", "textScalePct", "locale"]), "preference fields");
    must(integer(d.musicPct, 0, 100), "musicPct");
    must(integer(d.textScalePct, 100, 200), "textScalePct");
    must(["vi", "en"].includes(d.locale), "locale");
    return { musicPct: d.musicPct, textScalePct: d.textScalePct, locale: d.locale };
  }
  must(kind === "progress", "bad kind");
  must(exact(d, ["bestScore", "completedLevels", "seedCount"]), "progress fields");
  must(integer(d.bestScore, 0, 1000000), "bestScore");
  must(integer(d.seedCount, 0, 999), "seedCount");
  must(Array.isArray(d.completedLevels) &&
       d.completedLevels.length <= LEVELS.length, "level list");
  const levels = [...d.completedLevels];
  must(levels.every(x => LEVELS.includes(x)) &&
       new Set(levels).size === levels.length, "level IDs");
  return {
    bestScore: d.bestScore,
    completedLevels: levels.sort(),
    seedCount: d.seedCount
  };
}
function envelope(kind, owner, data) {
  const normalized = validateData(kind, data);
  return {
    schema: 1,
    kind,
    owner: kind === "preferences"
      ? { profile: owner.profile, device: owner.device }
      : { profile: owner.profile, slot: owner.slot },
    data: normalized
  };
}
function encode(kind, owner, data) {
  const text = JSON.stringify(envelope(kind, owner, data));
  must(text.length <= MAX_TEXT_UNITS, "document too large");
  return text;
}
function decode(text, kind, owner) {
  if (text === null) return { status: "MISSING" };
  if (typeof text !== "string" || text.length > MAX_TEXT_UNITS) {
    return { status: "TOO_LARGE_OR_NOT_TEXT" };
  }
  let e;
  try { e = JSON.parse(text); }
  catch { return { status: "BAD_JSON" }; }
  if (!exact(e, ["schema", "kind", "owner", "data"])) {
    return { status: "INVALID_SCHEMA" };
  }
  if (e.schema !== 1) return { status: "UNSUPPORTED_VERSION" };
  if (e.kind !== kind) return { status: "WRONG_KIND" };
  const expected = envelope(kind, owner, defaults(kind)).owner;
  if (!exact(e.owner, Object.keys(expected)) ||
      Object.keys(expected).some(k => e.owner[k] !== expected[k])) {
    return { status: "WRONG_OWNER" };
  }
  try { return { status: "OK", data: validateData(kind, e.data) }; }
  catch { return { status: "INVALID_DATA" }; }
}
function runtime(session) {
  const r = {
    session, frameScore: 0, held: false, focus: null,
    tween: null, derivedCache: new Map(), engineHandle: { id: 77 }
  };
  r.self = r; // Deliberately cyclic; this must never enter a DTO.
  return r;
}
function newWorkspace(profile, device, epoch = 1) {
  must(integer(epoch, 1, Number.MAX_SAFE_INTEGER), "bad epoch");
  return {
    owner: scope(profile, device),
    epoch,
    docs: {
      preferences: defaults("preferences"),
      progress: defaults("progress")
    },
    revisions: { preferences: 1, progress: 1 },
    persistence: Object.fromEntries(KINDS.map(kind => [kind, {
      version: 0, ackRevision: 0, pending: null,
      blocked: null, uncertain: null, loaded: false
    }])),
    sequence: 0,
    runtime: runtime(1)
  };
}
function dirty(w, kind) {
  return w.revisions[kind] !== w.persistence[kind].ackRevision;
}
function replaceData(w, kind, data) {
  const d = validateData(kind, data); // Validate before touching live state.
  const revision = next(w.revisions[kind]);
  w.docs[kind] = d;
  w.revisions[kind] = revision;
}
function restartSession(w) {
  w.runtime = runtime(next(w.runtime.session));
  // Same profile binding: an already-started save can still be acknowledged.
}
function resetKind(w, kind, confirmed) {
  must(confirmed === true, "confirmation required");
  must(KINDS.includes(kind), "bad kind");
  const p = w.persistence[kind];
  must(!p.pending && !p.blocked, "resolve pending/blocked document first");
  replaceData(w, kind, defaults(kind));
  restartSession(w);
  // Reset is an in-memory edit until a subsequent save is acknowledged.
}
class MemoryStore {
  constructor() { this.records = new Map(); }
  read(key) {
    return this.records.get(key) || { version: 0, text: null };
  }
  write(ticket, fault = "none") {
    must(["none", "before", "after"].includes(fault), "bad fault");
    const old = this.read(ticket.key);
    if (old.version !== ticket.expectedVersion) {
      return { status: "CONFLICT" };
    }
    if (fault === "before") return { status: "FAILED" };
    const version = next(old.version);
    this.records.set(ticket.key, Object.freeze({ version, text: ticket.text }));
    if (fault === "after") return { status: "UNKNOWN" };
    return { status: "OK", version };
  }
  // Test fixture only, not an API for normal saves.
  seedForTest(key, text) {
    const old = this.read(key);
    this.records.set(key, Object.freeze({ version: next(old.version), text }));
  }
}
function loadDocument(w, store, kind) {
  must(KINDS.includes(kind), "bad kind");
  const p = w.persistence[kind];
  must(!p.pending && !p.loaded && w.revisions[kind] === 1 &&
       p.ackRevision === 0, "initial load only");
  const record = store.read(keyFor(kind, w.owner));
  const decoded = decode(record.text, kind, w.owner);
  p.loaded = true;
  if (decoded.status === "OK") {
    w.docs[kind] = decoded.data;
    w.revisions[kind] = 1;
    p.version = record.version;
    p.ackRevision = 1;
    p.blocked = null;
    p.uncertain = null;
  } else if (decoded.status !== "MISSING") {
    p.blocked = decoded.status;
  }
  // Intended for initial load. On error it preserves the current RAM document.
  return decoded.status;
}
function prepare(w, kind) {
  must(KINDS.includes(kind), "bad kind");
  const p = w.persistence[kind];
  must(!p.pending && !p.blocked, "document unavailable for save");
  const operation = next(w.sequence);
  const ticket = Object.freeze({
    kind,
    key: keyFor(kind, w.owner),
    epoch: w.epoch,
    operation,
    revision: w.revisions[kind],
    expectedVersion: p.version,
    text: encode(kind, w.owner, w.docs[kind])
  });
  w.sequence = operation;
  p.pending = ticket;
  return ticket;
}
function accept(w, ticket, reply) {
  const p = w.persistence[ticket.kind];
  if (ticket.epoch !== w.epoch ||
      ticket.key !== keyFor(ticket.kind, w.owner) ||
      p.pending !== ticket) return "STALE";
  p.pending = null;
  if (reply.status === "OK" &&
      reply.version === ticket.expectedVersion + 1) {
    p.version = reply.version;
    p.ackRevision = ticket.revision;
    return dirty(w, ticket.kind) ? "ACK_OLDER_REVISION" : "ACK_CURRENT";
  }
  if (reply.status === "FAILED") return "RETRY_ALLOWED";
  p.blocked = reply.status === "OK" ? "BAD_ACK" : reply.status;
  if (reply.status === "UNKNOWN") p.uncertain = ticket;
  return "BLOCKED";
}
function saveNow(w, store, kind, fault = "none") {
  const ticket = prepare(w, kind);
  return accept(w, ticket, store.write(ticket, fault));
}
function reconcileUnknown(w, store, kind) {
  const p = w.persistence[kind], t = p.uncertain;
  must(!p.pending && p.blocked === "UNKNOWN" && t, "not uncertain");
  const record = store.read(t.key);
  // Exact readback is possible here because the test store is synchronous.
  if (record.version !== t.expectedVersion + 1 || record.text !== t.text) {
    return "NEEDS_DECISION";
  }
  p.version = record.version;
  p.ackRevision = t.revision;
  p.blocked = null;
  p.uncertain = null;
  return dirty(w, kind) ? "FOUND_OLDER_REVISION" : "FOUND_CURRENT";
}

// -------- Independent behavior checks and a reproducible case --------
const store = new MemoryStore();
const a = newWorkspace("player-a", "desk-a");
check(loadDocument(a, store, "preferences") === "MISSING", "missing prefs");
check(loadDocument(a, store, "progress") === "MISSING", "missing progress");
check(dirty(a, "progress"), "new defaults are not an acknowledged save");
replaceData(a, "preferences", { musicPct: 25, textScalePct: 150, locale: "vi" });
replaceData(a, "progress", {
  bestScore: 12, completedLevels: ["garden-a"], seedCount: 4
});
a.runtime.frameScore = 9;
a.runtime.held = true;
a.runtime.derivedCache.set("route", [1, 2, 3]);
const beforeRestart = encode("progress", a.owner, a.docs.progress);
restartSession(a);
check(a.runtime.frameScore === 0 && !a.runtime.held &&
      a.runtime.derivedCache.size === 0, "drop transient state");
check(beforeRestart === encode("progress", a.owner, a.docs.progress),
      "session restart retains logical progress");
check(a.docs.preferences.textScalePct === 150, "session retains preferences");

check(saveNow(a, store, "preferences") === "ACK_CURRENT", "save preferences");
const oldTicket = prepare(a, "progress");
replaceData(a, "progress", {
  bestScore: 13, completedLevels: ["garden-a"], seedCount: 5
});
check(accept(a, oldTicket, store.write(oldTicket)) === "ACK_OLDER_REVISION",
      "old snapshot cannot mark newer data clean");
check(dirty(a, "progress"), "newer revision still dirty");
check(saveNow(a, store, "progress") === "ACK_CURRENT", "save newer revision");
const saved = store.read(keyFor("progress", a.owner));
check(!saved.text.includes("frameScore") && !saved.text.includes("engineHandle") &&
      !saved.text.includes("derivedCache"), "DTO allowlist excludes runtime");
raises(() => JSON.stringify(a), "whole workspace is deliberately cyclic");

const reopened = newWorkspace("player-a", "desk-a", 2);
check(loadDocument(reopened, store, "preferences") === "OK", "reopen prefs");
check(loadDocument(reopened, store, "progress") === "OK", "reopen progress");
check(reopened.docs.progress.bestScore === 13 &&
      reopened.docs.progress.seedCount === 5, "reopen confirmed progress");
check(reopened.docs.preferences.musicPct === 25, "reopen confirmed prefs");

const otherDevice = newWorkspace("player-a", "tablet-a", 3);
check(loadDocument(otherDevice, store, "preferences") === "MISSING",
      "device-specific preference namespace");
check(loadDocument(otherDevice, store, "progress") === "OK",
      "same simulated profile progress key");
check(otherDevice.docs.preferences.textScalePct === 100, "local default");
const otherPlayer = newWorkspace("player-b", "desk-a", 4);
check(loadDocument(otherPlayer, store, "progress") === "MISSING",
      "different profile must not inherit progress");

const prefsText = encode("preferences", a.owner, a.docs.preferences);
check(decode(prefsText, "progress", a.owner).status === "WRONG_KIND", "kind");
const progressText = encode("progress", a.owner, a.docs.progress);
check(decode(progressText, "progress", otherPlayer.owner).status === "WRONG_OWNER",
      "owner guard");
check(decode("{", "progress", a.owner).status === "BAD_JSON", "bad syntax");
check(decode("null", "progress", a.owner).status === "INVALID_SCHEMA", "null");
check(decode(" ".repeat(4097), "progress", a.owner).status ===
      "TOO_LARGE_OR_NOT_TEXT", "input limit");
const future = JSON.parse(progressText); future.schema = 2;
check(decode(JSON.stringify(future), "progress", a.owner).status ===
      "UNSUPPORTED_VERSION", "future schema");
const extra = JSON.parse(progressText); extra.runtime = { held: true };
check(decode(JSON.stringify(extra), "progress", a.owner).status ===
      "INVALID_SCHEMA", "extra top-level field");
const bad = JSON.parse(progressText); bad.data.seedCount = -1;
check(decode(JSON.stringify(bad), "progress", a.owner).status ===
      "INVALID_DATA", "negative count");
const dup = JSON.parse(progressText);
dup.data.completedLevels = ["garden-a", "garden-a"];
check(decode(JSON.stringify(dup), "progress", a.owner).status ===
      "INVALID_DATA", "duplicate ID");
const wrongLevel = JSON.parse(progressText);
wrongLevel.data.completedLevels = ["unknown"];
check(decode(JSON.stringify(wrongLevel), "progress", a.owner).status ===
      "INVALID_DATA", "removed content ID");
check(decode(progressText.replace('"bestScore":13', '"bestScore":1e999'),
             "progress", a.owner).status === "INVALID_DATA", "infinite number");
const oldData = JSON.stringify(a.docs.progress);
raises(() => replaceData(a, "progress", {
  bestScore: NaN, completedLevels: [], seedCount: 0
}), "reject NaN before encode");
check(JSON.stringify(a.docs.progress) === oldData, "invalid edit atomic");

replaceData(a, "progress", {
  bestScore: 14, completedLevels: ["garden-a"], seedCount: 6
});
check(saveNow(a, store, "progress", "before") === "RETRY_ALLOWED", "before fault");
check(dirty(a, "progress"), "failed write stays dirty");
check(decode(store.read(keyFor("progress", a.owner)).text,
             "progress", a.owner).data.bestScore === 13, "old document intact");
check(saveNow(a, store, "progress", "after") === "BLOCKED", "ambiguous ack");
raises(() => prepare(a, "progress"), "no blind retry after UNKNOWN");
check(reconcileUnknown(a, store, "progress") === "FOUND_CURRENT", "readback");
check(!dirty(a, "progress"), "reconciled revision clean");

const stale = prepare(a, "progress");
const switched = newWorkspace("player-b", "desk-a", 5);
check(accept(switched, stale, store.write(stale)) === "STALE",
      "late save ACK cannot mutate new profile");
check(switched.docs.progress.bestScore === 0, "new profile unchanged");
check(a.persistence.progress.pending === stale, "old workspace not adopted");

const corruptStore = new MemoryStore();
const c = newWorkspace("player-c", "desk-a");
corruptStore.seedForTest(keyFor("progress", c.owner), "{");
const corruptBefore = corruptStore.read(keyFor("progress", c.owner)).text;
check(loadDocument(c, corruptStore, "progress") === "BAD_JSON", "bad load");
raises(() => prepare(c, "progress"), "protect bad existing document");
check(corruptStore.read(keyFor("progress", c.owner)).text === corruptBefore,
      "no automatic overwrite with defaults");
check(saveNow(c, corruptStore, "preferences") === "ACK_CURRENT",
      "separate preferences can still be saved");

const resetStore = new MemoryStore();
const r = newWorkspace("player-r", "desk-a");
replaceData(r, "preferences", { musicPct: 10, textScalePct: 175, locale: "en" });
replaceData(r, "progress", {
  bestScore: 20, completedLevels: ["garden-b", "garden-a"], seedCount: 8
});
saveNow(r, resetStore, "preferences"); saveNow(r, resetStore, "progress");
const keptPrefs = encode("preferences", r.owner, r.docs.preferences);
raises(() => resetKind(r, "progress", false), "no silent reset");
resetKind(r, "progress", true);
check(same(r.docs.progress, defaults("progress")), "new-game defaults");
check(encode("preferences", r.owner, r.docs.preferences) === keptPrefs,
      "new game does not erase accessibility/language choices");
check(dirty(r, "progress"), "reset still unsaved");
check(decode(resetStore.read(keyFor("progress", r.owner)).text,
             "progress", r.owner).data.bestScore === 20, "RAM reset not disk reset");
saveNow(r, resetStore, "progress");
const keptProgress = encode("progress", r.owner, r.docs.progress);
resetKind(r, "preferences", true);
check(encode("progress", r.owner, r.docs.progress) === keptProgress,
      "preference reset does not erase progress");
const pending = prepare(r, "preferences");
raises(() => resetKind(r, "preferences", true), "pending write reset barrier");
accept(r, pending, resetStore.write(pending));

const conflictStore = new MemoryStore();
const x = newWorkspace("player-x", "desk-a");
const y = newWorkspace("player-x", "desk-a", 2);
const tx = prepare(x, "progress"), ty = prepare(y, "progress");
check(accept(x, tx, conflictStore.write(tx)) === "ACK_CURRENT", "first writer");
check(accept(y, ty, conflictStore.write(ty)) === "BLOCKED", "second writer");
check(y.persistence.progress.blocked === "CONFLICT", "explicit conflict");
raises(() => prepare(y, "progress"), "no lost-update overwrite");

for (let n = 0; n < 400; n++) {
  const w = newWorkspace("player-loop", "desk-a", n + 1);
  const data = {
    bestScore: n * 7,
    completedLevels: LEVELS.slice(0, n % 4).reverse(),
    seedCount: n % 1000
  };
  replaceData(w, "progress", data);
  const text = encode("progress", w.owner, w.docs.progress);
  const round = decode(text, "progress", w.owner);
  check(round.status === "OK", "round-trip status " + n);
  check(same(round.data, validateData("progress", data)), "round-trip data " + n);
  w.runtime.frameScore = n + 100;
  w.runtime.focus = "preview";
  check(encode("progress", w.owner, w.docs.progress) === text, "drop policy " + n);
  const isolated = round.data.completedLevels;
  isolated.push("not-persisted");
  check(!w.docs.progress.completedLevels.includes("not-persisted"),
        "no alias " + n);
}
console.log(JSON.stringify({
  checks,
  reopened: {
    bestScore: reopened.docs.progress.bestScore,
    seeds: reopened.docs.progress.seedCount,
    musicPct: reopened.docs.preferences.musicPct,
    textScalePct: reopened.docs.preferences.textScalePct
  },
  devicePreferences: otherDevice.docs.preferences.textScalePct,
  badLoadProtected: c.persistence.progress.blocked,
  conflict: y.persistence.progress.blocked,
  backend: "MEMORY_ONLY"
}, null, 2));

```

### 8.2. Kết quả đối chiếu

Khi chạy nguyên chương trình, kết quả là:

```json
{
  "checks": 1658,
  "reopened": {
    "bestScore": 13,
    "seeds": 5,
    "musicPct": 25,
    "textScalePct": 150
  },
  "devicePreferences": 100,
  "badLoadProtected": "BAD_JSON",
  "conflict": "CONFLICT",
  "backend": "MEMORY_ONLY"
}
```

Số lượng check là số lần gọi hàm `check()` của mô hình, không phải số ca người chơi hoặc số nền tảng đã hỗ trợ. Vòng 400 dữ liệu giúp kiểm tra round-trip, loại runtime và không alias; nó không chứng minh đọc được mọi tài liệu JSON hay mọi trạng thái của sản phẩm.

Những gì chương trình thực sự xác minh:

- Khởi động lượt mới xóa trạng thái đầu vào/cache/điểm tạm, giữ hai tài liệu logic.
- Runtime có chu trình nhưng không lọt vào JSON progress.
- ACK của snapshot cũ không làm revision mới thành clean.
- Mở lại working set cùng owner đọc đúng record đã ghi vào Map.
- Tùy chọn theo máy và tiến trình theo hồ sơ được phân vùng đúng trong mô hình.
- Tài liệu sai loại, owner, số, danh sách ID hoặc schema không được cài vào state.
- Tệp progress lỗi không bị mặc định tự ghi đè; preferences vẫn có thể lưu riêng.
- Reset cần xác nhận và không được vượt qua một write đang pending.
- Ghi mơ hồ bị chặn cho tới khi đối chiếu được; ghi xung đột không overwrite mù.

Những gì **chưa** được xác minh:

- Độ bền khi hệ điều hành hoặc thiết bị mất điện.
- Hành vi tệp bị cắt giữa chừng, hết dung lượng thật, quota trình duyệt hoặc I/O thật.
- Tranh chấp giữa nhiều tiến trình, tab, máy hoặc dịch vụ cloud.
- Giao diện xác nhận, font, focus, âm thanh, input device và người chơi thực.
- Khả năng xác thực/tách quyền truy cập tài khoản.
- Migration dữ liệu cũ, chống chỉnh sửa dữ liệu hoặc đồng bộ tiến trình.
- Việc tạo/hủy Node, scene, audio voice, tween và cache thực trong engine.

Đừng đổi chuỗi cuối thành “DISK_OK” chỉ vì bài có chữ “lưu bền”. Không có adapter đĩa nào trong chương trình.

## 9. Đọc ca thực hành theo từng ranh giới

### 9.1. Từ edit đến bản được mở lại

| Bước | Progress trong RAM | Kho mô phỏng | Điều có thể nói |
|---|---|---|---|
| Tạo workspace | Mặc định; revision 1 | Chưa có record | Chưa có bản xác nhận |
| Chốt kết quả lần đầu | Điểm 12, hạt 4; revision 2 | Chưa đổi | Có thay đổi cần lưu |
| Chụp ticket cũ | Vẫn revision 2 | Chưa đổi | Có snapshot cố định |
| Chốt thêm kết quả | Điểm 13, hạt 5; revision 3 | Chưa đổi | Ticket cũ không tự đổi theo |
| Nhận ACK ticket cũ | Giữ điểm 13, hạt 5 | Điểm 12, hạt 4; version 1 | Revision 2 đã lưu, revision 3 chưa |
| Lưu lần tiếp | Giữ điểm 13, hạt 5 | Điểm 13, hạt 5; version 2 | Revision hiện tại đã được Map xác nhận |
| Tạo workspace mới và nạp | Điểm 13, hạt 5 | Không đổi | Đọc lại thành công từ cùng Map |

Ticket chứa string đã encode nên edit array hoặc thay data sau đó không sửa snapshot đã gửi. Nhưng điều đó chỉ bảo vệ snapshot của yêu cầu; không tự đảm bảo thứ tự ghi nếu cho nhiều write song song.

Code chỉ cho một pending write mỗi loại. Preferences và progress có thể được điều phối riêng, nhưng **không có transaction nguyên tử xuyên cả hai**. Đây là lựa chọn phù hợp với việc chơi mới không cần reset cỡ chữ; nếu một nghiệp vụ thật đòi hỏi hai tài liệu thay đổi cùng lúc, phải có giao thức khác.

### 9.2. Vì sao các quyết định không chỉ là thêm “cờ save”

**Quyết định 1: chia preferences và progress.** Khi JSON progress lỗi, vẫn có thể dùng và lưu tùy chọn. Khi bắt đầu game mới, cỡ chữ và ngôn ngữ không mất. Đổi lại có thể có hai kết quả ghi khác nhau, không nên hiện một dòng “Tất cả đã lưu” nếu một loại thất bại.

**Quyết định 2: giữ runtime ngoài DTO.** Không cần cố serialize chu trình, Map, node và callback. Đổi lại khôi phục phải có một bước dựng runtime mới rõ ràng; không thể chỉ parse rồi gán vào scene.

**Quyết định 3: từ chối tiến trình chưa hiểu.** Bản cũ không tự làm mất dữ liệu schema tương lai. Đổi lại cần UI lỗi/khôi phục hợp lý; không thể cho nút tiếp tục hứa rằng mọi tiến trình đều dùng được.

**Quyết định 4: version ở kho và revision ở RAM là hai số riêng.** ACK vẫn có ích khi edit mới xảy ra. Đổi lại coordinator phải theo dõi dirty theo snapshot, không theo cảm giác “vừa Save xong”.

**Quyết định 5: reset là một edit được lưu sau đó.** Người chơi có cơ hội thấy rõ phạm vi reset, và một ghi pending không thể lặng lẽ phục hồi dữ liệu cũ sau reset. Đổi lại UI cần phân biệt “đã đặt lại trong lượt này” với “đã xác nhận lưu bản đặt lại”.

### 9.3. Những nhánh biên dễ bỏ sót

- **Không có record:** dùng mặc định, không bịa ra một version đã ghi.
- **Record hỏng:** giữ dữ liệu gốc, block đúng loại tài liệu; không xóa loại khác.
- **Schema mới hơn:** không đoán cấu trúc, không autosave bản mặc định cùng khóa.
- **ACK đến sau đổi hồ sơ:** bỏ hiệu lực với working set mới. Request cũ có thể đã ghi đúng namespace cũ; bỏ ACK không hoàn tác I/O.
- **ACK cũ nhưng edit mới:** ghi nhận revision cũ, giữ dirty.
- **Request timeout:** “chưa biết” không phải “không ghi”. Không phát retry như một request mới mà không biết hợp đồng backend.
- **Hai working set cùng sửa:** CAS trả conflict. Bài không tự merge.
- **Bộ đếm cạn miền safe integer:** hàm `next()` từ chối thay vì wrap về số cũ. Sản phẩm dài hạn phải xoay vòng định danh hoặc tái tạo coordinator có chính sách; không bỏ qua lỗi để trùng operation ID.

## 10. Reset, chuyển màn và chuyển chủ sở hữu

### 10.1. Tên nút cần nói được phạm vi ảnh hưởng

| Hành động sản phẩm | Runtime | Preferences | Progress | Yêu cầu lưu |
|---|---|---|---|---|
| Chơi lại màn | Khởi tạo lượt mới | Giữ | Giữ | Không tự sinh một save chỉ vì runtime reset |
| Bắt đầu game mới | Khởi tạo lại | Giữ | Đưa về mặc định của slot đã chọn | Là edit progress, cần xác nhận và ghi |
| Đặt lại tùy chọn | Dừng trạng thái đầu vào/preview không còn đúng | Mặc định của tài liệu cấu hình này | Giữ | Là edit preferences |
| Đổi hồ sơ | Tạo working set/epoch mới | Nạp scope mới | Nạp scope mới | Không trộn ACK của chủ cũ |
| Đổi thiết bị | Runtime mới | Theo chính sách từng máy | Chỉ có nếu lớp đồng bộ/di chuyển thật cung cấp | Không được suy từ Map của ví dụ |
| Xóa toàn bộ dữ liệu hồ sơ | Luồng riêng | Theo nội dung xác nhận | Theo nội dung xác nhận | Không triển khai trong bài |

Nút “Đặt lại” không đủ rõ nếu nó có thể xóa 20 màn tiến trình. Ngược lại, “Chơi mới” không nên đưa chữ về kích thước nhỏ khiến người vừa chọn hỗ trợ đọc không dùng tiếp được.

Mặc định của `textScalePct` trong mô hình là 100 để làm bài toán rõ, không phải tuyên bố rằng mức ấy phù hợp với mọi người chơi hoặc màn hình. Bản thật cần con đường khôi phục/tùy chỉnh còn sử dụng được.

### 10.2. Vì sao không reset lúc write còn pending?

Một lịch lỗi thường gặp:

1. Lưu điểm 30 bắt đầu.
2. Người chơi bấm “Chơi mới”; runtime trở về 0.
3. Save điểm 30 hoàn tất sau đó.
4. Mở lại thấy điểm 30, tưởng reset không hoạt động.

Bài chặn `resetKind()` khi đúng loại tài liệu còn pending hoặc blocked. Một sản phẩm có thể chọn chờ, hủy có xác nhận hoặc xếp reset thành transaction kế tiếp; điều cần tránh là giả định đóng UI đã hủy được write.

Reset trong RAM cũng chưa phải xóa record. Sau `resetKind(r, "progress", true)`, kho vẫn chứa điểm 20 cho đến khi lần save mới được xác nhận. Chương trình kiểm tra chính xác ranh giới ấy.

### 10.3. Tái tạo thay vì kéo runtime qua save

Khi khôi phục progress:

- Lấy ID màn hợp lệ theo bản nội dung.
- Tạo scene và các dịch vụ cần thiết.
- Tạo input ở trạng thái trung tính.
- Tạo focus bằng ID điều hướng ổn định hoặc lựa chọn mặc định.
- Nạp tùy chọn trước khi trình bày nếu có thể.
- Dựng cache từ nội dung/version hiện hành.
- Không phát lại mọi âm thanh hoàn thành chỉ vì progress có danh sách màn đã xong.

Lưu state là giữ sự thật, không phải ghi rồi diễn lại mọi event. Một event “đã nhận 1 hạt” và state `seedCount = 5` không phải hai thứ để cùng cộng vào kho khi load.

## 11. Tích hợp với engine và nền tảng: giữ nguyên hợp đồng, thay adapter

### 11.1. Godot: công cụ không thay việc chọn dữ liệu

Godot có hướng dẫn xác định đối tượng cần giữ và xuất dữ liệu để lưu; `ConfigFile` là một lựa chọn cho cấu hình. `set_value()` đổi object trong bộ nhớ; việc ghi ra tệp là thao tác riêng cần kết quả lỗi/thành công tương ứng. [Godot: Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html), [Godot: ConfigFile](https://docs.godotengine.org/en/stable/classes/class_configfile.html)

Một tích hợp hợp lý có bốn lớp:

1. **Gameplay model:** tiến trình chuẩn của một owner.
2. **Snapshot builder:** chọn trường/ID, không trả reference node.
3. **Codec/validator:** chuyển định dạng, kiểm tra schema và miền dữ liệu.
4. **Storage adapter:** đường dẫn, I/O, backup, thay thế bản, lỗi và xác nhận.

Đường dẫn `user://` là nơi phù hợp theo tài liệu Godot cho dữ liệu người dùng, nhưng vẫn cần xử lý lỗi API và kiểm thử bản export. Không sao chép đường dẫn tuyệt đối của editor sang một thiết bị khác.

Nếu dùng Resource hoặc biến thể dữ liệu riêng engine, phải phân biệt tài nguyên định nghĩa dùng chung với trạng thái instance của người chơi. Một asset “giá hạt” không được biến thành save bằng cách thay thẳng trường trên bản định nghĩa dùng chung.

### 11.2. Web: tên Storage không nói đầy đủ vòng đời sản phẩm

Web Storage lưu giá trị string; `setItem()` có thể ném lỗi quota. Điều này khác với Map không giới hạn thực tế của bài, và adapter cần trả kết quả thay vì coi lời gọi không chờ là “không bao giờ thất bại”. [MDN: Storage.setItem](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem)

Đừng đặt `runtime.session` bằng `sessionStorage` rồi cho rằng hai khái niệm đồng nhất. `sessionStorage` có phạm vi theo origin và tab/page session, có thể sống qua reload; lượt chơi của bạn có thể kết thúc mà tab vẫn mở. [MDN: sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage)

Nếu chọn IndexedDB, transaction có hợp đồng và các gợi ý durability cần đọc đúng cho môi trường đích. “Request thành công”, “transaction hoàn tất” và chính sách đẩy tới phương tiện lưu trữ không phải một tên gọi thay thế lẫn nhau. [MDN: IDBTransaction.durability](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/durability)

Bài không gắn trực tiếp `MemoryStore` vào `localStorage` bằng cách đổi tên hàm. Backend thật cần xử lý parse, quota, chính sách origin, lifecycle, đồng bộ tab nếu có và giao thức version tương ứng.

### 11.3. Hợp đồng adapter cần viết ra trước khi tích hợp

Những câu hỏi tối thiểu:

- ACK bảo đảm điều gì: đã nhận request, đã ghi buffer, đã commit transaction hay đã đối chiếu bền?
- Một request timeout có thể hoàn tất muộn không?
- Có operation ID ổn định để hỏi lại kết quả không?
- Cùng một key có nhiều writer không? CAS của backend là thật hay chỉ kiểm tra ở client?
- Nếu ghi preferences thành công nhưng progress thất bại, UI hiện gì?
- Nếu ứng dụng đóng giữa ghi và đổi tên bản tạm, khôi phục bản nào?
- Nếu nội dung thay ID màn, ai migration và giữ bản gốc ra sao?
- Nếu không đọc được tài liệu, có bắt đầu ở chế độ mặc định tạm mà không ghi đè không?

Kiểm thử readback qua cùng cache client có thể không chứng minh đúng thứ cần chứng minh. Muốn biết mở lại dùng được, phải có bài kiểm thử đóng/mở hoặc khởi tạo reader mới theo hợp đồng của backend, sau đó kiểm thử riêng những tình huống crash mà sản phẩm hứa xử lý.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa có thể kiểm tra |
|---|---|---|
| Mở lại vẫn đang giữ nút tưới | Lưu input trong progress | Loại trường khỏi DTO, tạo input trung tính khi load |
| Điểm có nhưng cỡ chữ bị đặt lại khi chơi mới | Reset một object chứa cả hai nghĩa | Tách tài liệu và kiểm tra reset progress giữ preferences |
| Cỡ chữ hiện đúng nhưng mở lại mất | Chỉ đổi giá trị RAM/preview | Theo dõi revision và ACK cấu hình riêng |
| Hai hồ sơ hiện cùng kho hạt | Khóa chỉ theo tên game | Thêm owner + slot, kiểm tra owner khi decode |
| Đổi máy nhận độ phân giải không dùng được | Đồng bộ mọi config như tiến trình | Tách các lựa chọn theo thiết bị; có fallback áp dụng |
| Bản mới nhất hiện “đã lưu” nhưng kho chứa bản cũ | ACK cũ xóa dirty vô điều kiện | ACK theo revision ticket, so với revision hiện tại |
| Tệp lỗi bị thay bằng tiến trình 0 | Đồng nhất lỗi đọc với không có tệp | Phân loại lỗi, block ghi đúng tài liệu, giữ bản gốc |
| Callback của profile trước đổi UI profile sau | Callback thiếu owner/epoch | Kiểm tra owner, binding epoch và operation hiện hành |
| Chơi mới xong mở lại vẫn điểm cũ | Reset chưa ghi hoặc ghi cũ hoàn tất muộn | Chặn/xếp thứ tự pending, lưu reset có xác nhận |
| Lưu lỗi rồi retry làm nhân đôi phần thưởng | Ghi transaction/effect không có hợp đồng idempotency | Tách state đã chốt khỏi notice; xử lý UNKNOWN rõ ràng |
| JSON parse thành công nhưng game lỗi khi dùng | Chưa kiểm tra schema, kind, owner và data | Decode thành DTO mới sau validation |
| Một hạt lỗi biến thành 0 không báo | Clamp khi load che mất vấn đề | Từ chối tiến trình sai hoặc repair có chính sách và chứng cứ |
| Thay object đọc từ kho khiến runtime đổi theo | Dùng chung array/reference | Copy dữ liệu thuần, kiểm tra không alias |
| Test Map tốt nhưng bản export mất save | Chưa có kiểm thử I/O và lifecycle thật | Viết adapter tests, khởi động reader mới, thử lỗi hỗ trợ |
| Gộp conflict bằng cộng hạt cho kết quả sai | Không biết lần thu/tiêu và reset | Resolve theo nghiệp vụ, không merge số tùy ý |
| Xóa cache khiến tiến trình mất theo | Cache bị coi là nguồn có thẩm quyền | Giữ nguồn chuẩn, cache chỉ được xây lại từ nó |

Sửa dựa trên một hợp đồng cụ thể sẽ tốt hơn một mẹo “gọi Save khi thoát”. Callback thoát không phải nơi duy nhất dữ liệu quan trọng thay đổi, và một số tình huống tắt ứng dụng không cung cấp thời gian để hoàn tất việc ghi.

## 13. Quy trình thực hành từ mô hình tới bản chạy thật

### Bước 1: lập sổ dữ liệu

Chọn ít nhất mười trường trong nguyên mẫu. Với mỗi trường, ghi loại ý nghĩa, owner, phạm vi, reset policy, miền giá trị và cách tái tạo. Không chỉ ghi “save = true”.

### Bước 2: dựng tài liệu thuần

Tạo encoder tường minh và test chu trình runtime. Kiểm tra rằng thêm một cache hoặc subscription vào gameplay không làm JSON tăng ngoài ý muốn.

### Bước 3: kiểm tra nạp theo trạng thái

Chạy thiếu tài liệu, JSON lỗi, schema tương lai, sai owner, ID nội dung không còn hỗ trợ và trường số sai. So sánh record trước/sau để chắc rằng luồng lỗi không tự phá bản gốc.

### Bước 4: kiểm tra thời điểm

Tạo một snapshot, chỉnh sửa thêm rồi mới nhận ACK. Sau đó đổi owner trước khi nhận ACK. Hai trường hợp đều phải có kết quả rõ, không phụ thuộc tốc độ máy.

### Bước 5: kiểm tra các reset riêng

Chơi lại lượt không được xóa tùy chọn. Chơi mới không được xóa cỡ chữ. Đặt lại tùy chọn không được xóa tiến trình. Kiểm tra cả trước và sau ACK lưu.

### Bước 6: thay backend bằng adapter đã định nghĩa

Giữ test model, thêm test adapter thật. Đo hoặc quan sát riêng I/O failure, khởi động lại ứng dụng, nhiều writer và các lỗi nền tảng mà sản phẩm hỗ trợ. Không đổi kết quả model thành “đã đảm bảo lưu bền” khi chưa có bằng chứng.

Một biên bản ngắn nên tách ba dòng:

- **Đã chứng minh trong mô hình:** allowlist, owner, revision, reset và lỗi giả.
- **Đã kiểm tra trong bản build đích:** ghi đúng kết quả thực tế.
- **Chưa kiểm tra/ngoài phạm vi:** nêu rõ crash, cloud conflict hoặc migration nếu chưa làm.

## 14. Bài thực hành

Các bài độc lập. Nếu dùng hàm trong chương trình, mỗi bài tạo `MemoryStore` và working set mới; không nối các bước với ca minh họa đã chạy.

### Bài 1. Phân loại mà không dựa vào tên trường

Game muốn giữ tùy chọn qua lần mở lại, chơi mới giữ tùy chọn, progress theo hồ sơ, config theo hồ sơ + máy. Hãy phân loại và nêu cách tái tạo:

1. ID node UI đang focus.
2. Ngôn ngữ hiển thị.
3. Tập màn đã hoàn tất.
4. Cache mesh vừa dựng.
5. Điểm của lượt chưa hoàn tất.
6. Cỡ chữ đã áp dụng.
7. Đường dẫn workspace của editor.
8. Số hạt trong kho tiến trình đã chốt.

Không cần một trường nào trong bài chứa thông tin định danh thật.

### Bài 2. ACK của snapshot cũ

Tạo working set mới, progress mặc định revision 1, ack 0, version kho 0.

- `replaceData()` thành điểm 9, hạt 2, danh sách màn rỗng.
- `prepare()` một ticket.
- `replaceData()` thành điểm 10, hạt 3, danh sách màn rỗng.
- Ghi và accept ticket đầu thành công.
- Sau đó `saveNow()` progress thành công.

Lập bảng sau mỗi ACK: điểm trong RAM, điểm trong Map, revision, ackRevision, version và dirty. Giải thích vì sao không gán snapshot cũ ngược vào RAM.

### Bài 3. Không có bản lưu khác bản lưu không hợp lệ

Dùng `encode("progress", owner, defaults("progress"))` làm baseline. Xác định status của từng đầu vào độc lập:

- Giá trị JavaScript `null` từ reader.
- String `"null"`.
- String `"{"`.
- Baseline với schema đổi từ 1 thành 2.
- Baseline với owner hồ sơ khác.
- Baseline với `seedCount = -1`.
- Baseline với `completedLevels = ["garden-a", "garden-a"]`.

Cho biết trường hợp nào được dùng mặc định như “chưa có bản lưu”, trường hợp nào phải giữ record và chặn ghi.

### Bài 4. Đặt lại đúng một loại dữ liệu

Tạo working set mới. Đặt preferences thành nhạc 20%, chữ 175%, tiếng Việt; progress thành điểm 30, hạt 6, hoàn tất `garden-a`. Ghi thành công cả hai.

Gọi `resetKind(w, "progress", true)` nhưng chưa lưu tiếp.

- Preferences và progress trong RAM là gì?
- Kho progress vẫn chứa gì?
- Tài liệu nào dirty?
- Nếu chuẩn bị một save progress rồi gọi reset progress lần nữa, điều gì xảy ra?
- Cần bước nào để việc mở lại phản ánh lần chơi mới?

### Bài 5. Mất ACK và edit mới

Tạo working set mới, đặt progress thành điểm 8, hạt 2, chưa hoàn tất màn.

Ghi với fault `"after"`, accept trả blocked. Sau đó edit progress thành điểm 9, hạt 3. Không có writer khác.

- `prepare()` lúc này có được phép không?
- `reconcileUnknown()` trả gì?
- ackRevision và revision là bao nhiêu?
- Đã được phép nói “mọi thay đổi đã lưu” chưa?
- Nếu record được một writer khác thay trước đối chiếu, vì sao không tự ép save hiện tại đè lên?

### Bài 6. Màn lỗi không được làm mất tùy chọn hoặc bản gốc

Trong kho giả, seed một tài liệu progress hợp cú pháp, đúng owner và kind nhưng schema 2. Preferences chưa có record.

Thiết kế năm kiểm tra:

1. Nạp progress trả đúng lỗi.
2. Không đổi byte của tài liệu schema 2.
3. Save progress bị chặn.
4. Preferences có thể dùng mặc định và lưu vào namespace riêng.
5. Thông báo người chơi không nói nhầm “không có tiến trình”.

Sau đó liệt kê ba bài kiểm thử backend thật mà các check trên chưa thay thế được.

<details>
<summary>Đáp án và hướng đối chiếu cho sáu bài tập</summary>

**Bài 1**

| Mục | Phân loại trong hợp đồng bài | Khôi phục/tái tạo |
|---|---|---|
| Focus node hiện tại | Runtime | Chọn focus hợp lệ trong UI mới; không dùng handle cũ |
| Ngôn ngữ | Preferences | Nạp theo hồ sơ + máy, kiểm tra catalog hỗ trợ |
| Màn hoàn tất | Progress | Nạp theo hồ sơ + slot, kiểm tra ID |
| Cache mesh | Runtime/cache | Xây lại từ asset và tham số hiện tại |
| Điểm lượt chưa chốt | Runtime trong bài | Về 0 khi mở lượt mới |
| Cỡ chữ | Preferences | Giữ khi chơi mới, áp dụng theo khả năng UI |
| Workspace editor | Ngữ cảnh phát triển, không thuộc hai tài liệu người chơi | Không lưu vào progress |
| Hạt đã chốt | Progress | Nạp theo hồ sơ + slot, kiểm tra miền và nghiệp vụ |

Không suy từ việc cache có thể được ghi ra đĩa rằng nó trở thành nguồn tiến trình. Nếu sản phẩm có disk cache, xóa cache vẫn phải xây lại được mà không xóa dữ liệu gốc.

**Bài 2**

Sau edit đầu, revision là 2. Ticket chụp revision 2. Edit tiếp tăng thành 3.

| Sau ACK | RAM bestScore | Map bestScore | Revision | ackRevision | Version | Dirty |
|---|---:|---:|---:|---:|---:|---|
| Ticket cũ | 10 | 9 | 3 | 2 | 1 | Có |
| Save tiếp | 10 | 10 | 3 | 3 | 2 | Không |

Gán snapshot cũ lại RAM làm mất edit điểm 10/hạt 3. ACK chỉ cập nhật metadata xác nhận revision đã ghi, không phải lệnh rollback gameplay.

**Bài 3**

Lần lượt: `MISSING`, `INVALID_SCHEMA`, `BAD_JSON`, `UNSUPPORTED_VERSION`, `WRONG_OWNER`, `INVALID_DATA`, `INVALID_DATA`.

Chỉ `MISSING` có nghĩa chưa có record trong hợp đồng reader. Những status còn lại không cấp phép ghi đè bằng mặc định. Có thể hiển thị mặc định tạm thời cho UI, nhưng bản gốc vẫn được bảo vệ.

**Bài 4**

- Preferences vẫn nhạc 20%, chữ 175%, locale `vi`.
- RAM progress trở về điểm 0, hạt 0, danh sách rỗng.
- Map vẫn điểm 30, hạt 6, `garden-a`; reset RAM chưa ghi Map.
- Progress revision tăng từ 2 lên 3, ack còn 2 nên dirty; preferences revision = ack = 2 nên clean.
- Khi progress có pending ticket, reset tiếp bị từ chối. Phải hoàn tất hoặc giải quyết write theo hợp đồng, không chỉ xóa một cờ pending.
- Ghi thành công snapshot reset; mở reader/working set mới, nạp và kiểm tra progress mặc định. Với backend thật, thêm bài đóng/mở theo nền tảng.

**Bài 5**

Edit đầu tạo revision 2. Fault after đổi Map sang version 1 nhưng coordinator chưa xác nhận.

- Prepare bị chặn vì status `UNKNOWN`.
- Edit thứ hai vẫn được phép ở RAM, revision thành 3.
- Đối chiếu đúng ticket revision 2 trả `FOUND_OLDER_REVISION`, version kho 1, ackRevision 2.
- Revision hiện tại 3 vẫn dirty; chưa được báo mọi thay đổi đã lưu.
- Nếu record khác version/text, trả `NEEDS_DECISION`, giữ block. Số hạt có thể vừa bị tiêu hoặc reset ở writer kia; overwrite không phải chính sách resolve.

**Bài 6**

Các assertion chính có thể dùng `UNSUPPORTED_VERSION`, so sánh raw text trước/sau, kiểm tra `prepare()` ném lỗi và kiểm tra key preferences khác key progress. UI nên nói bản tiến trình cần phiên bản tương thích/khôi phục, thay vì nói chưa từng chơi.

Ba test backend thật tiêu biểu:

1. Ghi bản hợp lệ, đóng app/reader, mở lại và so sánh kết quả theo hợp đồng lưu.
2. Gây điều kiện lỗi được môi trường hỗ trợ như quota/hết dung lượng trong môi trường thử an toàn; xác minh bản tốt trước đó không bị mất và UI không nói “đã lưu”.
3. Kiểm tra thứ tự hai writer hoặc request timeout có hoàn tất muộn theo backend đích; xác minh conflict/operation identity, không suy từ thứ tự Map.

Những thử nghiệm đó cũng phải có môi trường thử, dữ liệu giả và cách khôi phục, không dùng bản lưu duy nhất của người chơi để phá thử.

</details>

## 15. Câu hỏi tự kiểm tra

1. Cấu hình người dùng có phải luôn là dữ liệu tạm thời không?
2. Vì sao “object đang có trong RAM” không đủ để phân loại runtime hay progress?
3. Khi một node bị hủy, tại sao lưu instance ID không tự giải quyết việc khôi phục?
4. Schema 2 đọc bằng code chỉ hỗ trợ schema 1 có nên bỏ field lạ rồi save schema 1 không?
5. Điểm khác nhau giữa restart session và switch profile trong ví dụ là gì?
6. Vì sao ACK thành công vẫn có thể để dirty?
7. Sau UNKNOWN, một lần đọc trùng text có luôn chứng minh mọi hệ thống bất đồng bộ đã an toàn không?
8. Kết quả `MEMORY_ONLY` xác minh và không xác minh điều gì?

<details>
<summary>Gợi ý giải thích cho phần tự kiểm tra</summary>

1. Không. Tùy chọn thường cần giữ qua lần mở app; điều phân biệt nó với progression là ý nghĩa và reset policy, không phải khả năng ghi bền.
2. Progress đang edit cũng ở RAM; nhóm dữ liệu do ý nghĩa, owner và lời hứa vòng đời quyết định. Metadata ACK cho biết phần nào đã được backend xác nhận.
3. Instance ID chỉ có nghĩa trong ngữ cảnh backend/lần chạy tương ứng. Cần ID nội dung hoặc ID instance được thiết kế để lưu, cùng quy tắc dựng lại và resolve.
4. Không. Có thể làm mất dữ liệu bản mới. Giữ bản gốc, báo không tương thích hoặc chạy migration được thiết kế và kiểm thử riêng.
5. Restart tạo runtime mới nhưng giữ owner và epoch điều phối; switch profile tạo owner/epoch mới, ACK cũ không được áp dụng vào working set mới.
6. Ticket ghi revision 2 có thể về khi RAM đã revision 3. Ghi bản cũ không có lỗi nhưng chưa bao phủ edit mới.
7. Không. Bài dùng kho đồng bộ, một trạng thái quan sát được. Backend thật có request đang bay, tính nhất quán và retry/operation semantics riêng.
8. Nó kiểm tra phân loại, DTO, validation, owner, snapshot, reset và lỗi giả trong mô hình. Nó không chứng minh độ bền đĩa, cloud sync, quyền tài khoản, engine integration hoặc UI/người chơi.

</details>

## 16. Checklist nghiệm thu

- [ ] Mỗi trường có ý nghĩa, đơn vị, owner, lifetime và reset policy.
- [ ] Tách định nghĩa nội dung, mặc định và tùy chọn người dùng.
- [ ] Tài liệu progress không chứa input đang giữ, callback, node handle hoặc cache có thể tái tạo.
- [ ] Load kiểm tra schema, kind, owner, miền số và ID nội dung.
- [ ] Missing khác corrupt/unsupported; tài liệu chưa hiểu không bị autosave đè.
- [ ] Chỉ đánh dấu revision đã được ticket xác nhận, không xóa dirty toàn cục.
- [ ] Có chính sách cho write chắc chắn thất bại, UNKNOWN và CONFLICT.
- [ ] Restart lượt, chơi mới và đặt lại tùy chọn là ba hành động có phạm vi khác nhau.
- [ ] Đổi hồ sơ cô lập callback và dữ liệu của owner cũ.
- [ ] UI nói đúng “đang lưu”, “chưa lưu thay đổi mới” hoặc “cần khôi phục”.
- [ ] Test model được giữ riêng với test adapter thật và test người chơi.
- [ ] Không tuyên bố cloud sync, crash safety, xác thực hoặc độ bền vật lý khi chưa triển khai/kiểm thử.

## 17. Tài liệu tham khảo

Các nguồn sau đã được mở khi soạn bài. Chúng hỗ trợ ngữ nghĩa API và điểm tích hợp; schema, giới hạn số, kho Map, ca Vườn Nhỏ và các kết quả kiểm thử là mô hình tự xây dựng của bài.

1. [MDN — JSON.stringify()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify): ngữ nghĩa chuyển giá trị thành JSON, các loại không biểu diễn trực tiếp và vòng tham chiếu.
2. [MDN — JSON.parse()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse): parse tạo giá trị JavaScript; ứng dụng vẫn phải kiểm tra hợp đồng dữ liệu.
3. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): xác định phần cần giữ và xuất dữ liệu phục vụ save/load.
4. [Godot — ConfigFile](https://docs.godotengine.org/en/stable/classes/class_configfile.html): cấu hình theo section/key và sự khác biệt giữa sửa object trong RAM với save ra tệp.
5. [Godot — File paths in projects](https://docs.godotengine.org/en/stable/tutorials/io/data_paths.html): tài nguyên dự án và vị trí dữ liệu người dùng; đối chiếu bản engine/platform đang dùng.
6. [MDN — Storage.setItem()](https://developer.mozilla.org/en-US/docs/Web/API/Storage/setItem): giá trị string và nhánh lỗi quota của Web Storage.
7. [MDN — sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage): phạm vi origin/tab và page session, không đồng nghĩa lượt chơi.
8. [MDN — IDBTransaction.durability](https://developer.mozilla.org/en-US/docs/Web/API/IDBTransaction/durability): các gợi ý độ bền của transaction cần hiểu cùng hợp đồng IndexedDB và trình duyệt đích.
