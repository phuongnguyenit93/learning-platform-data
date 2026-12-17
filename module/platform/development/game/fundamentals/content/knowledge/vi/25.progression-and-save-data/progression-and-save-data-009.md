# Kiểm tra trạng thái sau tải và tính nhất quán của tiến trình

> **Trọng tâm bài học:** Kiểm tra trạng thái sau tải theo bất biến cấu trúc, sở hữu, tiến trình và khả năng tiếp tục, trước khi công bố nó cho gameplay. **Nguyên tắc cốt lõi:** Giữ nguyên dữ liệu chính khi còn mâu thuẫn; chỉ dựng lại cache từ sự thật đã hợp lệ theo một quyền đồng ý hẹp, và không phát lại phần thưởng chỉ vì tải snapshot.

## Mục tiêu học tập

- Phân biệt “giải mã được” với “đủ điều kiện tiếp tục chơi”.
- Viết bất biến cho quan hệ nhân vật, vật phẩm, thế giới, nhiệm vụ và phần thưởng.
- Chỉ rõ nguồn sự thật khi hai trường cùng mô tả một thông tin nhưng không khớp.
- Thiết kế kết quả kiểm tra có đường dẫn lỗi, phạm vi bằng chứng và chính sách xử lý.
- Dựng lại dữ liệu dẫn xuất mà không tự ý xóa hoặc sáng tác tiến trình.
- Kiểm thử việc tải lại, kết quả lỗi thời và giới hạn tìm kiếm mà không phát thưởng lần nữa.

Một tệp lưu có thể đọc được, đúng kiểu dữ liệu và vẫn tạo ra một phiên chơi vô lý. Robot đứng phía sau cửa nhưng chưa từng có chìa; túi đồ hiển thị một bình tưới không còn tồn tại; nhiệm vụ ghi “đã nhận thưởng” trong khi số xu không có giao dịch tương ứng. Những lỗi này thường không xuất hiện ở dòng đọc tệp. Chúng lộ ra sau đó, khi người chơi tương tác hoặc khi một hệ thống khác tin vào dữ liệu vừa tải.

Bài học này xây dựng một lớp kiểm tra **sau giải mã nhưng trước khi cho trạng thái vừa tải trở thành trạng thái chơi chính thức**. Ta dùng một trò chơi nhà kính hư cấu, chạy hoàn toàn trong bộ nhớ, để phân biệt lỗi cấu trúc, mâu thuẫn nghiệp vụ, bộ nhớ đệm cũ và bằng chứng chưa đủ. Phần cuối nối kết quả kiểm tra với cơ chế chấp nhận, yêu cầu đồng ý dựng lại dữ liệu dẫn xuất hoặc từ chối tải mà không làm hỏng phiên đang chạy.

Không cần một dự án engine để chạy ví dụ. Các kiểm thử số học và giao thức ở đây không chứng minh đã khôi phục đúng collider, hoạt ảnh, âm thanh, giao diện, tệp trên đĩa hay trải nghiệm của người chơi thật.

## 1. Bối cảnh, phạm vi và kiến thức chuẩn bị

Bạn nên biết object/array, ID ổn định, bản chụp dữ liệu, giá trị dẫn xuất, điều kiện mở khóa và sự khác nhau giữa bộ nhớ với lưu bền. Mã dùng JavaScript chạy bằng Node.js có `structuredClone`, CommonJS và các tính năng ngôn ngữ hiện đại như trường riêng `#field`. Không cần cài thư viện ngoài. Khóa phiên bản Node của dự án và chạy lại bộ kiểm thử trước khi chuyển mã sang một môi trường khác.

Bài này tập trung vào **nghiệm thu trạng thái sau tải**. Cơ chế ghi tệp an toàn, di chuyển phiên bản và xây dựng lại scene là những lớp liên quan nhưng không được giả lập thành một hệ thống lưu bền hoàn chỉnh trong ví dụ.

## 2. Tải thành công là một chuỗi điều kiện

Hãy tách câu hỏi theo từng lớp, thay vì dùng một biến `loaded = true` cho mọi việc.

| Lớp | Câu hỏi cần trả lời | Một lỗi minh họa | Có đủ để cho chơi chưa? |
| --- | --- | --- | --- |
| Đọc dữ liệu | Có lấy được bản dữ liệu cần đọc không? | Không có tệp, yêu cầu đọc chưa xong | Chưa |
| Giải mã | Cú pháp có chuyển thành dữ liệu được không? | JSON bị cắt | Chưa |
| Cấu trúc | Đủ trường, đúng kiểu và đúng giới hạn không? | `waterUnits` là chuỗi | Chưa |
| Tương thích | Phiên bản và nội dung có được bộ tải hiểu không? | ID của bản nội dung khác | Chưa |
| Ngữ nghĩa | Các sự thật có nhất quán với nhau không? | Vật phẩm có chủ sở hữu không tồn tại | Chưa |
| Khả năng tiếp tục | Từ trạng thái này, mô hình có đường hoàn thành không? | Đứng ở đoạn một chiều mà thiếu chìa | Chưa nếu chưa kiểm tra |
| Dựng runtime | Thực thể, liên kết và adapter có sẵn sàng không? | Prefab đã được đổi tên | Chưa |
| Công bố | Trạng thái mới đã thay trạng thái cũ một cách có kiểm soát chưa? | Một nửa hệ thống đọc dữ liệu cũ | Chưa nếu chưa hoàn tất |
| Xác nhận trải nghiệm | Điều khiển, HUD, camera và nhiệm vụ có hoạt động trong bản chạy không? | Gợi ý vẫn trỏ vào đối tượng cũ | Cần kiểm tra tích hợp |

Godot minh họa việc lựa chọn đối tượng cần lưu, chuyển dữ liệu sang định dạng lưu và khôi phục chúng trong tài liệu [Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html). Ví dụ engine đó là điểm xuất phát về tổ chức dữ liệu, không thay thế bất biến nghiệp vụ riêng của trò chơi.

Ngay cả lớp JSON cũng cần tách giải mã và kiểm tra kiểu. Tài liệu [Godot JSON](https://docs.godotengine.org/en/stable/classes/class_json.html) trình bày việc kiểm tra kết quả parse và kiểu Variant. Trong bài này, `JSON.parse` chỉ mở cánh cửa vào bước kiểm tra; nó không cấp quyền chơi cho dữ liệu.

### Một đối tượng hợp lệ về kiểu vẫn có thể sai

Giả sử `coins = 8` và `claimed = true` đều đúng kiểu. Điều đó chưa trả lời:

- Phần thưởng của nhiệm vụ là 5 hay 8 xu?
- Có bao nhiêu lần nhận thưởng?
- Người chơi đã chi bao nhiêu?
- `coins` là nguồn sự thật hay chỉ là giá trị tính sẵn để hiện HUD?
- Danh sách giao dịch có đầy đủ theo hợp đồng hay đã bị cắt lịch sử?

Một phép kiểm tra `coins >= 0` không giải quyết được các câu hỏi này. Muốn kiểm tra tính nhất quán, trước hết phải viết rõ mô hình dữ liệu mà trò chơi cam kết lưu.

## 3. Viết hợp đồng dữ liệu trước khi viết hàm kiểm tra

### Nguồn sự thật và phép chiếu

Trong trò chơi nhà kính của bài, ta chọn một hợp đồng nhỏ:

- Danh sách hạt đã nhặt, bằng chứng tưới luống, biên nhận nhận thưởng và giao dịch mở khu vực là dữ liệu chính.
- Điểm số, số xu hiện có, trạng thái nhiệm vụ sẵn sàng nhận thưởng và số khu đã mở là **bộ nhớ đệm dẫn xuất**.
- Vị trí robot, vật phẩm đang sở hữu, trạng thái lấy chìa và trạng thái cửa là các sự thật phải khớp với nhau.
- Bài không giữ toàn bộ lịch sử từng khung hình. Không suy ngược ra thời điểm thực hiện một hành động từ một snapshot tổng hợp.
- Chỉ có một nhiệm vụ và một khu vực mua mở khóa trong mô hình. Biên nhận của chúng không được cắt bớt. Nếu thay chính sách lưu lịch sử, phải thay bất biến cùng phiên bản dữ liệu.

Lựa chọn này không bắt buộc cho mọi trò chơi. Một trò chơi lớn có thể lưu số dư hiện tại làm dữ liệu chính, kèm một sổ sự kiện đã nén hoặc mốc tổng hợp. Khi ấy không được dùng công thức của bài trên một đoạn lịch sử không đầy đủ rồi kết luận người chơi sai số dư.

| Nhóm | Ví dụ trong bài | Vai trò | Có thể tự suy lại khi sai không? |
| --- | --- | --- | --- |
| Danh tính và tương thích | `profileId`, `schemaV`, `contentV` | Ràng buộc phạm vi đọc | Không đổi để “làm cho tải được” |
| Dữ liệu tiến trình chính | `collected`, `quest`, `grants`, `spends` | Bằng chứng theo hợp đồng nhỏ | Không tự xóa hoặc thêm |
| Sở hữu và thế giới | `items`, `world`, `player` | Liên kết phải đồng bộ | Không tự đoán bên nào đúng |
| Dữ liệu dẫn xuất | `cache` | Phép chiếu từ dữ liệu chính | Có, nhưng chỉ sau khi dữ liệu chính qua kiểm tra |
| Dữ liệu runtime | callback, node, focus, bộ đếm hiệu ứng | Không nằm trong DTO này | Dựng bởi adapter riêng |

### Trường thiếu phải có ý nghĩa được định nghĩa

Thiếu một cache có thể là bình thường: trong schema này, `cache: null` có nghĩa “chưa lưu phép chiếu”. Thiếu `items` lại là lỗi cấu trúc. Không được biến cả hai trường hợp thành mảng rỗng rồi tiếp tục.

Quy tắc `properties` trong JSON Schema không tự làm trường trở thành bắt buộc; cần thiết kế rõ `required` và chính sách trường ngoài hợp đồng. Xem [JSON Schema: object](https://json-schema.org/understanding-json-schema/reference/object). Ví dụ thực thi ở bài dùng bộ kiểm tra tay với tập khóa chính xác, không tuyên bố là một trình triển khai JSON Schema.

Đối với Unity, `JsonUtility.FromJson` dùng serializer của Unity và có quy tắc hỗ trợ kiểu, khởi tạo và trường vắng mặt được mô tả riêng trong [API FromJson](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/jsonutility/fromjson). Hãy đối chiếu đúng phiên bản. Không dùng một giá trị mặc định sau deserialize làm bằng chứng rằng trường ấy thực sự đã được lưu và được người chơi đạt tới.

## 4. Xây bất biến theo quan hệ, không chỉ theo từng trường

### Bất biến cục bộ

Đây là hàng rào đầu:

- Số nguyên an toàn, không nhận `NaN`, vô cực hay số thập phân ở trường đếm.
- Nước trong bình thuộc đoạn đóng `[0, 5]`.
- ID thuộc miền được biết; số phần tử và độ dài chuỗi có giới hạn.
- Không có ID vật phẩm, hạt, bằng chứng hay biên nhận trùng lặp.
- Phiên bản schema và bản nội dung đúng bộ hợp đồng đang dùng.

Không tự `clamp` số nước 6 thành 5 trong quá trình tải. Giá trị đó có thể do bản dữ liệu khác, lỗi migration hoặc một bug cần điều tra. Phép clamp lúc tính gameplay và quyết định sửa snapshot không phải cùng một thao tác.

### Bất biến tham chiếu và sở hữu

Với mỗi vật phẩm:

1. UID phải duy nhất.
2. UID phải khớp loại đã đăng ký.
3. Chủ sở hữu phải là robot của snapshot.
4. UID được trang bị phải trỏ tới bình tưới thuộc robot.
5. Vật phẩm bắt buộc của chế độ này phải tồn tại đúng một lần.

Tài liệu [SQLite Foreign Key Support](https://sqlite.org/foreignkeys.html) minh họa quan hệ “bản ghi tham chiếu phải tồn tại”. Dù DTO ở đây không dùng cơ sở dữ liệu, cùng câu hỏi về tham chiếu vẫn phải được trả lời bằng mã. Khóa ngoại cũng không tự giải quyết các quy tắc như “chỉ bình tưới được trang bị vào ô này”.

Không sửa UID bị trùng bằng cách nối thêm một số ngẫu nhiên. Bạn chưa biết các tham chiếu nào cần đổi. Không bỏ vật phẩm có chủ sở hữu lạ rồi gọi quá trình ấy là tải thành công.

### Bất biến tiến trình và kinh tế

Mô hình có ba hạt `seed_a`, `seed_b`, `seed_c`; mỗi hạt đã nhặt cho 10 điểm. Nhiệm vụ `q_water` yêu cầu hai bằng chứng khác nhau `bed_a` và `bed_b`, cho 5 xu đúng một lần khi nhận thưởng. Khu `east` tốn 3 xu để mở.

Với hợp đồng giữ đủ biên nhận trong bài:

\[
\mathrm{score}=10\,|\mathrm{collected}|
\]

\[
\mathrm{coins}=\sum\mathrm{grants.amount}-\sum\mathrm{spends.amount}
\]

\[
\mathrm{questReady}=(|\mathrm{evidence}|=2)\land\neg\mathrm{claimed}
\]

Nhưng không tính công thức trước rồi bỏ qua lỗi:

- Hai lần `bed_a` không thay thế `bed_a` và `bed_b`.
- `claimed=true` cần cả bằng chứng đủ lẫn đúng một biên nhận phần thưởng hợp lệ.
- `east` có trong danh sách mở cần đúng một giao dịch chi đúng 3 xu.
- Biên nhận nhận thưởng và chi phải có ID duy nhất trong cùng mô hình.
- Có xu âm từ dữ liệu chính là mâu thuẫn, không phải cache cũ.

Bộ kiểm tra này chứng minh sự tự nhất quán theo hợp đồng. Nó không xác thực nguồn gốc thành tích, không chứng minh dữ liệu chưa bị sửa và không thay thế quyền xác nhận giao dịch của một dịch vụ trực tuyến.

### Bất biến không gian và khả năng tiếp tục

Bản đồ sáu nơi của bài:

- `S↔F`: từ điểm bắt đầu đến ngã rẽ.
- `F↔K`: nhánh lấy chìa; vào `K` tự lấy chìa vĩnh viễn.
- `F→C`: đi xuống điểm checkpoint theo một chiều.
- `C→G`: qua cửa khi có chìa; người có chìa có thể mở cửa.
- `G→E`: tới lối ra.

Trong snapshot ổn định, đứng ở `K` nghĩa là thao tác lấy chìa tự động đã hoàn tất. Đứng ở `G` hoặc `E` còn đòi hỏi cửa đã mở. Chìa không bị tiêu hao, không được bỏ xuống và không có đường mất chìa trong mô hình này.

Robot ở `C` mà không có chìa, cửa đóng, không có nút quay lại sẽ bị kẹt. Robot ở `F` chưa có chìa vẫn có thể sang `K` rồi hoàn thành. Vì vậy, điều kiện “chưa có chìa thì từ chối” là quá thô; cần xét đúng trạng thái.

Bài chỉ kiểm tra **có ít nhất một đường hoàn thành từ trạng thái vừa tải**. Nó không chứng minh mọi quyết định trong tương lai đều tránh được softlock. Muốn chứng minh điều thứ hai phải duyệt tập trạng thái có thể tới rồi kiểm tra khả năng về đích của từng trạng thái.

## 5. Phân loại kết quả và giới hạn quyền sửa

Bốn kết quả của hàm audit:

| Kết quả | Ý nghĩa | Chính sách của ví dụ |
| --- | --- | --- |
| `PASS` | Các kiểm tra đã chạy đều đạt | Cho phép tạo kế hoạch công bố |
| `REBUILD_CACHE` | Dữ liệu chính hợp lệ, chỉ phép chiếu cũ hoặc `null` | Trình bày thay đổi, chờ đồng ý dựng lại |
| `REFUSE` | Có mâu thuẫn hoặc không hiểu dữ liệu | Giữ nguyên trạng thái đang chơi |
| `UNKNOWN` | Chưa đủ bằng chứng, ví dụ tìm đường hết ngân sách | Không đổi thành đạt hay không thể hoàn thành |

Đây là chính sách minh họa có chủ ý thận trọng. Một sản phẩm có thể công bố sẵn chính sách luôn dựng lại cache không lưu bền. Nhưng cần bảo đảm cache ấy thực sự chỉ là dữ liệu dẫn xuất và quyết định đó không kéo theo mất tiến trình. Trong bài, dùng bước đồng ý rõ ràng để người học nhìn thấy ranh giới giữa kiểm tra và sửa.

### Sửa được phải thỏa một hợp đồng hẹp

Bản dựng lại cache cần thỏa:

- Chỉ đổi `/cache`.
- Không đổi danh sách vật phẩm, bằng chứng, biên nhận hoặc snapshot revision.
- Có kết quả xác định từ dữ liệu chính đã hợp lệ.
- Chạy lại không tạo thay đổi mới.
- Kiểm tra lại sau sửa phải trả `PASS`.
- Không phát sự kiện “vừa hoàn thành nhiệm vụ”, “vừa nhận thưởng” hay “vừa nhặt hạt”.

Nếu thiếu biên nhận mà `claimed=true`, hai cách “cho thêm 5 xu” và “bỏ cờ claimed” đều có thể làm thay đổi quyền lợi người chơi. Không chọn âm thầm. Cần một chính sách phục hồi riêng, nguồn sao lưu hoặc đường hỗ trợ có bằng chứng, không phải một nhánh sửa cache.

### Không để một lỗi che khuất lỗi khác

Nếu cache ghi sai xu **và** chủ sở hữu vật phẩm không tồn tại, kết quả cuối là từ chối. Không sửa cache rồi tuyên bố snapshot ổn. Chỉ chạy tìm đường và đề nghị dựng lại cache sau khi các bất biến chính đã đạt.

Ngược lại, một lỗi cấu trúc khiến các lớp sâu không đọc an toàn được thì nên dừng lớp ấy. Đừng tạo thêm hàng chục lỗi tham chiếu giả chỉ vì `items` thực ra không phải một mảng.

## 6. Luồng nghiệm thu không tạo tác dụng phụ gameplay

```mermaid
flowchart TD
  A["Dữ liệu giải mã vào vùng tạm"] --> B["Kiểm tra cấu trúc và phiên bản"]
  B -->|Không hiểu| R["Từ chối và giữ nguyên trạng thái sống"]
  B -->|Hợp lệ| C["Kiểm tra sự thật và liên kết chéo"]
  C -->|Mâu thuẫn| R
  C -->|Nhất quán| D["Tìm đường từ trạng thái tải với ngân sách"]
  D -->|Hết ngân sách| U["UNKNOWN: cần kiểm tra bổ sung"]
  D -->|Không có đường| R
  D -->|Có đường| E["So cache với phép chiếu được tính lại"]
  E -->|Khớp| P["Kế hoạch sẵn sàng"]
  E -->|Khác| Q["Hiển thị thay đổi cache và chờ đồng ý"]
  Q -->|Không đồng ý| R
  Q -->|Đồng ý| P
  P --> T["Kiểm tra lại ticket và trạng thái sống"]
  T -->|Đã lỗi thời| X["Bỏ kế hoạch cũ; không công bố"]
  T -->|Còn đúng| V["Kiểm tra lại và công bố một snapshot"]
```

Tách **báo cáo** và **kế hoạch đang giữ bên trong**. Giao diện có thể hiển thị “xu: 9 → 2”, nhưng sửa object báo cáo trên giao diện không được phép sửa snapshot thực sự sẽ dùng.

Nếu người chơi tiếp tục chơi trong lúc chờ đồng ý, một kế hoạch tải trước đó có thể ghi đè tiến trình mới. Có hai chiến lược:

- Khóa gameplay theo hợp đồng rõ ràng trong lúc tải.
- Cho chơi tiếp, nhưng gắn kế hoạch với phiên và số thứ tự trạng thái sống; thay đổi gameplay làm kế hoạch mất hiệu lực.

Ví dụ dùng chiến lược thứ hai ở mức giao thức bộ nhớ. Mã tích hợp thực tế phải gọi `markGameplayChanged` cho mọi thay đổi có liên quan, hoặc dùng một nguồn revision duy nhất đáng tin cậy. Quên thông báo thay đổi thì hàng rào stale không thể tự biết.

Công bố một tham chiếu bộ nhớ trong JavaScript không chứng minh tệp đã bền trên thiết bị. [Atomic Commit In SQLite](https://www.sqlite.org/atomiccommit.html) mô tả những cơ chế và giả định lưu trữ cụ thể, khác với thao tác gán biến ở đây. Đừng đem kết quả kiểm thử bộ nhớ gắn nhãn “an toàn khi mất điện”.

## 7. Ví dụ hoàn chỉnh: nghiệm thu một bản lưu nhà kính

**Đầu vào của case:** Một chuỗi JSON được tạo từ `fixture()` trong mục 8, hồ sơ đang chọn `p_demo`, một ticket mới và ngân sách tìm đường 12 trạng thái; các ca lỗi chỉ đổi trường được nêu. **Sản phẩm đầu ra:** Bộ hàm `shape → audit → LoadGate.prepare → LoadGate.commit` chạy độc lập, báo cáo có đường dẫn/mã lỗi và snapshot đã công bố hoặc trạng thái cũ còn nguyên. Kết quả nghiệm thu phải khớp object JSON cuối mục 8: `baseline=PASS`, `cacheOnly=REBUILD_CACHE`, `cappedRoute=UNKNOWN`, 20 điểm, 2 xu, một biên nhận thưởng sau 100 lần tải lại; chỉ ca cache hợp lệ và được đồng ý mới đi qua bước dựng lại.

Bản dữ liệu tốt có:

- Hồ sơ giả `p_demo`, schema 2, nội dung `garden-v3`.
- Robot ở `C`, có bình `can_1` và chìa `key_1`; chìa đã lấy, cửa chưa mở.
- Hai hạt đã nhặt: 20 điểm.
- Đủ hai bằng chứng tưới và đã nhận một phần thưởng 5 xu.
- Đã chi 3 xu mở `east`.
- Cache đúng: 20 điểm, 2 xu, không còn sẵn sàng nhận lại thưởng, một khu mở.

Bốn thử nghiệm cơ bản:

1. Tải bản tốt: audit `PASS`, kế hoạch `READY`, công bố `PUBLISHED`.
2. Chỉ sửa cache thành 99 điểm và 9 xu: audit `REBUILD_CACHE`, chờ đồng ý; sau dựng lại vẫn chỉ có 2 xu.
3. Bỏ chìa nhưng vẫn đánh dấu đã lấy: từ chối vì quan hệ sở hữu không khớp. Không tự sinh chìa.
4. Chỉ cho tìm đường tối đa hai trạng thái: `UNKNOWN`. Từ `C` có chìa cần phát hiện `C`, `G` và `E` trong cách duyệt này; ngân sách ba đủ cho ca đó.

Tại sao thiết kế như vậy?

- **Tách cache:** tránh cộng lại phần thưởng khi UI khởi tạo.
- **Giữ biên nhận cố định:** có một điều kiện xác định để kiểm tra claimed/grant và unlock/spend.
- **Từ chối mâu thuẫn chính:** không quyết định thay người chơi rằng vật phẩm hay tiến trình nào nên biến mất.
- **Ticket và serial riêng:** revision của tệp mô tả snapshot; nó không thay thế việc phát hiện phiên đang chạy đã đổi trong lúc chờ.
- **Tìm kiếm có trạng thái:** cùng vị trí `C` nhưng mang chìa hay không tạo ra kết quả khác nhau.

Mô hình không có trao đổi vật phẩm, nhân vật thứ hai, chìa dùng một lần, quest lặp vô hạn hoặc mua hàng thật. Những tính năng ấy cần bất biến và trạng thái bổ sung, không chỉ nới giới hạn mảng.

## 8. Ví dụ chạy độc lập: audit, đề nghị dựng cache và công bố

Chép toàn bộ khối sau vào một tệp do bạn tự tạo, chẳng hạn `post-load-audit.cjs`, rồi chạy bằng `node post-load-audit.cjs`. Chương trình không đọc, ghi hay làm hỏng bất kỳ tệp lưu nào. Dữ liệu lỗi đều là bản sao trong bộ nhớ.

Hàm `shape` nhận DTO JSON thuần với tập khóa đóng. Hàm `audit` không sửa đầu vào. `LoadGate` giữ ứng viên riêng, chỉ nhận một kiểu đồng ý hẹp cho cache và không gọi các handler thưởng gameplay. Những đặc tính đó được kiểm tra ở cuối chương trình.

```javascript
"use strict";
const assert = require("node:assert/strict");
const clone = value => structuredClone(value);
const plain = x => x !== null && typeof x === "object" &&
  !Array.isArray(x) && Object.getPrototypeOf(x) === Object.prototype;
const ident = x => typeof x === "string" &&
  /^[a-zA-Z0-9:_-]{1,64}$/.test(x);
const integer = (x, lo, hi) =>
  Number.isSafeInteger(x) && x >= lo && x <= hi;
const freeze = x => {
  if (x !== null && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
};
// Stable only for this bounded, already validated JSON DTO; not JCS.
const stable = x => {
  if (Array.isArray(x)) return "[" + x.map(stable).join(",") + "]";
  if (plain(x)) return "{" + Object.keys(x).sort()
    .map(k => JSON.stringify(k) + ":" + stable(x[k])).join(",") + "}";
  return JSON.stringify(x);
};
const PLACES = new Set(["S", "F", "K", "C", "G", "E"]);
const SEEDS = new Set(["seed_a", "seed_b", "seed_c"]);
const BEDS = new Set(["bed_a", "bed_b"]);
const NEXT = { S: ["F"], F: ["S", "K", "C"], K: ["F"],
  C: ["G"], G: ["E"], E: [] };

function shape(s) {
  const errors = [];
  const issue = (path, code) => errors.push({ path, code });
  const object = (x, keys, path) => {
    if (!plain(x)) { issue(path, "OBJECT"); return false; }
    const actual = Object.keys(x).sort();
    if (JSON.stringify(actual) !== JSON.stringify([...keys].sort())) {
      issue(path, "EXACT_KEYS"); return false;
    }
    return true;
  };
  const check = (yes, path, code) => {
    if (!yes) issue(path, code);
  };
  const list = (xs, path, row) => {
    if (!Array.isArray(xs) || xs.length > 8) {
      issue(path, "BOUNDED_ARRAY"); return;
    }
    xs.forEach((x, i) => row(x, path + "/" + i));
  };
  if (!object(s, ["schemaV", "contentV", "profileId", "revision", "tick",
    "player", "world", "items", "collected", "quest", "grants",
    "unlocks", "spends", "cache"], "")) return errors;
  check(integer(s.schemaV, 0, 100), "/schemaV", "INTEGER");
  check(ident(s.contentV), "/contentV", "ID");
  check(ident(s.profileId), "/profileId", "ID");
  check(integer(s.revision, 0, 1_000_000), "/revision", "INTEGER");
  check(integer(s.tick, 0, 1_000_000), "/tick", "INTEGER");
  if (object(s.player, ["id", "place", "waterUnits", "equippedUid"],
    "/player")) {
    check(ident(s.player.id), "/player/id", "ID");
    check(typeof s.player.place === "string" &&
      PLACES.has(s.player.place), "/player/place", "PLACE");
    check(integer(s.player.waterUnits, 0, 5), "/player/waterUnits", "RANGE");
    check(s.player.equippedUid === null || ident(s.player.equippedUid),
      "/player/equippedUid", "NULL_OR_ID");
  }
  if (object(s.world, ["keyTaken", "gateOpen"], "/world")) {
    check(typeof s.world.keyTaken === "boolean",
      "/world/keyTaken", "BOOLEAN");
    check(typeof s.world.gateOpen === "boolean",
      "/world/gateOpen", "BOOLEAN");
  }
  list(s.items, "/items", (x, p) => {
    if (object(x, ["uid", "kind", "owner"], p)) {
      for (const k of ["uid", "kind", "owner"]) check(ident(x[k]), p+"/"+k, "ID");
    }
  });
  for (const key of ["collected", "unlocks"]) {
    list(s[key], "/" + key, (x, p) => check(ident(x), p, "ID"));
  }
  if (object(s.quest, ["evidence", "claimed"], "/quest")) {
    list(s.quest.evidence, "/quest/evidence",
      (x, p) => check(ident(x), p, "ID"));
    check(typeof s.quest.claimed === "boolean", "/quest/claimed", "BOOLEAN");
  }
  list(s.grants, "/grants", (x, p) => {
    if (object(x, ["receiptId", "questId", "amount"], p)) {
      check(ident(x.receiptId), p+"/receiptId", "ID");
      check(ident(x.questId), p+"/questId", "ID");
      check(integer(x.amount, 0, 100), p+"/amount", "RANGE");
    }
  });
  list(s.spends, "/spends", (x, p) => {
    if (object(x, ["receiptId", "unlockId", "amount"], p)) {
      check(ident(x.receiptId), p+"/receiptId", "ID");
      check(ident(x.unlockId), p+"/unlockId", "ID");
      check(integer(x.amount, 0, 100), p+"/amount", "RANGE");
    }
  });
  if (s.cache !== null &&
      object(s.cache, ["score", "coins", "questReady", "unlockedCount"],
        "/cache")) {
    check(integer(s.cache.score, 0, 100), "/cache/score", "RANGE");
    check(integer(s.cache.coins, 0, 100), "/cache/coins", "RANGE");
    check(typeof s.cache.questReady === "boolean", "/cache/questReady", "BOOLEAN");
    check(integer(s.cache.unlockedCount, 0, 8), "/cache/unlockedCount", "RANGE");
  }
  return errors;
}

function derive(s) {
  return {
    score: 10 * s.collected.length,
    coins: s.grants.reduce((n, x) => n + x.amount, 0) -
      s.spends.reduce((n, x) => n + x.amount, 0),
    questReady: s.quest.evidence.length === 2 && !s.quest.claimed,
    unlockedCount: s.unlocks.length
  };
}

// Existential route from the loaded state, NOT all-state recoverability.
// Entering K automatically picks up the permanent virtual key.
function route(s, maxStates = 12) {
  const initial = { place: s.player.place,
    key: s.items.some(x => x.uid === "key_1") };
  const tag = x => x.place + ":" + Number(x.key);
  const queue = [initial];
  const visited = new Set([tag(initial)]);
  let truncated = false;
  for (let head = 0; head < queue.length; head++) {
    const a = queue[head];
    if (a.place === "E") return { status: "CAN_FINISH", visited: visited.size };
    for (const place of NEXT[a.place]) {
      if (a.place === "C" && place === "G" && !a.key && !s.world.gateOpen)
        continue;
      const b = { place, key: a.key || place === "K" };
      const key = tag(b);
      if (visited.has(key)) continue;
      if (visited.size === maxStates) { truncated = true; continue; }
      visited.add(key); queue.push(b);
    }
  }
  return { status: truncated ? "UNKNOWN" : "STUCK", visited: visited.size };
}

function audit(s, profileId, maxStates = 12) {
  if (!ident(profileId) || !integer(maxStates, 1, 12))
    throw new Error("invalid audit configuration");
  const issues = shape(s);
  const add = (path, code) => issues.push({ path, code });
  const result = (status, extra = {}) => ({ status, issues, ...extra });
  if (issues.length) return result("REFUSE");
  if (s.schemaV !== 2) add("/schemaV", "SCHEMA_VERSION");
  if (s.contentV !== "garden-v3") add("/contentV", "CONTENT_VERSION");
  if (s.profileId !== profileId) add("/profileId", "PROFILE_SCOPE");
  if (s.player.id !== "robot") add("/player/id", "ACTOR_ID");
  if (issues.length) return result("REFUSE");
  const unique = (xs, path, key = x => x) => {
    const seen = new Set();
    xs.forEach((x, i) => {
      const k = key(x);
      if (seen.has(k)) add(path + "/" + i, "DUPLICATE");
      seen.add(k);
    });
  };
  unique(s.items, "/items", x => x.uid);
  unique(s.collected, "/collected");
  unique(s.quest.evidence, "/quest/evidence");
  unique(s.unlocks, "/unlocks");
  unique([...s.grants, ...s.spends], "/receipts", x => x.receiptId);
  const kinds = { can_1: "wateringCan", key_1: "gateKey" };
  s.items.forEach((x, i) => {
    if (!Object.hasOwn(kinds, x.uid) || x.kind !== kinds[x.uid])
      add("/items/" + i, "ITEM_DEFINITION");
    if (x.owner !== s.player.id) add("/items/" + i + "/owner", "OWNER_REF");
  });
  if (s.items.filter(x => x.uid === "can_1").length !== 1)
    add("/items", "REQUIRED_CAN");
  const equipped = s.items.find(x => x.uid === s.player.equippedUid);
  if (s.player.equippedUid !== null &&
      (!equipped || equipped.kind !== "wateringCan" ||
       equipped.owner !== s.player.id))
    add("/player/equippedUid", "EQUIPMENT_REF");
  const hasKey = s.items.some(x => x.uid === "key_1");
  if (s.world.keyTaken !== hasKey) add("/world/keyTaken", "KEY_OWNERSHIP");
  if (s.world.gateOpen && !hasKey) add("/world/gateOpen", "GATE_WITHOUT_KEY");
  if (["K", "G", "E"].includes(s.player.place) && !hasKey)
    add("/player/place", "POST_PICKUP_LOCATION");
  if (["G", "E"].includes(s.player.place) && !s.world.gateOpen)
    add("/world/gateOpen", "CROSSED_GATE_CLOSED");
  s.collected.forEach((x, i) => {
    if (!SEEDS.has(x)) add("/collected/" + i, "SEED_ID");
  });
  s.quest.evidence.forEach((x, i) => {
    if (!BEDS.has(x)) add("/quest/evidence/" + i, "BED_ID");
  });
  if (s.quest.claimed && s.quest.evidence.length !== 2)
    add("/quest/claimed", "PREMATURE_CLAIM");
  s.grants.forEach((x, i) => {
    if (x.questId !== "q_water" || x.receiptId !== "claim:q_water" ||
        x.amount !== 5) add("/grants/" + i, "GRANT_CONTRACT");
  });
  if (s.grants.length !== Number(s.quest.claimed))
    add("/grants", "CLAIM_GRANT_PAIR");
  s.unlocks.forEach((x, i) => {
    if (x !== "east") add("/unlocks/" + i, "UNLOCK_ID");
  });
  s.spends.forEach((x, i) => {
    if (x.unlockId !== "east" || x.receiptId !== "unlock:east" ||
        x.amount !== 3) add("/spends/" + i, "SPEND_CONTRACT");
  });
  if (s.spends.length !== s.unlocks.length)
    add("/spends", "UNLOCK_SPEND_PAIR");
  const expectedCache = derive(s);
  if (expectedCache.coins < 0 || expectedCache.coins > 100)
    add("/spends", "CURRENCY_BALANCE");
  // No route claim is made if primary facts already contradict the contract.
  if (issues.length) return result("REFUSE");
  const reachability = route(s, maxStates);
  if (reachability.status === "STUCK") {
    add("/player/place", "NO_ROUTE_FROM_LOADED_STATE");
    return result("REFUSE", { reachability });
  }
  if (reachability.status === "UNKNOWN")
    return result("UNKNOWN", { reachability });
  if (stable(s.cache) !== stable(expectedCache)) {
    add("/cache", "REBUILD_DERIVED");
    return result("REBUILD_CACHE", { expectedCache, reachability });
  }
  return result("PASS", { expectedCache, reachability });
}

function fromText(text, profileId, maxStates = 12) {
  // The cap is UTF-16 code units; not a network-byte or parser-memory limit.
  if (typeof text !== "string" || text.length > 65_536)
    return { status: "REFUSE", issues: [{ path: "", code: "TEXT_LIMIT" }] };
  let data;
  try { data = JSON.parse(text); }
  catch { return { status: "REFUSE",
    issues: [{ path: "", code: "JSON_PARSE" }] }; }
  return { ...audit(data, profileId, maxStates), data };
}

class LoadGate {
  #profile; #ticket = null; #epoch = 0; #request = 0;
  #serial = 0; #live = null; #pending = null; #last = null;
  constructor(profileId) {
    if (!ident(profileId)) throw new Error("invalid profile");
    this.#profile = profileId;
  }
  beginLoad() {
    if (!Number.isSafeInteger(this.#epoch + 1)) throw new Error("epoch exhausted");
    this.#pending = null;
    this.#ticket = Object.freeze({ epoch: ++this.#epoch });
    return this.#ticket;
  }
  markGameplayChanged() {
    if (!Number.isSafeInteger(this.#serial + 1)) throw new Error("serial exhausted");
    this.#serial++; this.#pending = null; this.#last = null;
  }
  state() { return clone(this.#live); }
  serial() { return this.#serial; }
  prepare(text, ticket, maxStates = 12) {
    if (ticket !== this.#ticket || ticket === null) return { status: "STALE" };
    this.#pending = null; // A new request invalidates an old approval card.
    const r = fromText(text, this.#profile, maxStates);
    if (!["PASS", "REBUILD_CACHE"].includes(r.status))
      return { status: r.status, issues: clone(r.issues) };
    if (!Number.isSafeInteger(this.#request + 1)) throw new Error("request exhausted");
    const id = ++this.#request;
    this.#pending = { id, ticket, serial: this.#serial, maxStates,
      candidate: freeze(clone(r.data)), needsApproval: r.status === "REBUILD_CACHE" };
    return {
      status: r.status === "PASS" ? "READY" : "NEEDS_APPROVAL", requestId: id,
      issues: clone(r.issues),
      changes: r.status === "REBUILD_CACHE" ?
        [{ path: "/cache", before: clone(r.data.cache), after: clone(r.expectedCache) }] : []
    };
  }
  commit(requestId, ticket, approveCache = false) {
    if (ticket !== this.#ticket || ticket === null) return { status: "STALE" };
    if (this.#last && this.#last.id === requestId &&
        this.#last.ticket === ticket && this.#last.serial === this.#serial)
      return { status: "ALREADY_PUBLISHED" };
    const p = this.#pending;
    if (!p || p.id !== requestId || p.ticket !== ticket ||
        p.serial !== this.#serial) return { status: "STALE" };
    if (p.needsApproval && approveCache !== true) return { status: "NEEDS_APPROVAL" };
    // Recompute, do not trust an edited public report or its "after" values.
    const r = audit(p.candidate, this.#profile, p.maxStates);
    if (!["PASS", "REBUILD_CACHE"].includes(r.status)) return { status: r.status };
    const next = clone(p.candidate);
    if (r.status === "REBUILD_CACHE") next.cache = clone(r.expectedCache);
    if (audit(next, this.#profile, p.maxStates).status !== "PASS")
      return { status: "REFUSE" };
    const same = this.#live !== null && stable(next) === stable(this.#live);
    if (!same && !Number.isSafeInteger(this.#serial + 1))
      throw new Error("serial exhausted");
    // Only this in-memory reference publication is atomic in the model.
    if (!same) { this.#live = freeze(next); this.#serial++; }
    this.#pending = null;
    this.#last = { id: requestId, ticket, serial: this.#serial };
    return { status: same ? "NO_CHANGE" : "PUBLISHED" };
  }
}

function fixture() {
  return {
    schemaV: 2, contentV: "garden-v3", profileId: "p_demo", revision: 7, tick: 120,
    player: { id: "robot", place: "C", waterUnits: 3, equippedUid: "can_1" },
    world: { keyTaken: true, gateOpen: false },
    items: [{ uid: "can_1", kind: "wateringCan", owner: "robot" },
      { uid: "key_1", kind: "gateKey", owner: "robot" }],
    collected: ["seed_a", "seed_b"],
    quest: { evidence: ["bed_a", "bed_b"], claimed: true },
    grants: [{ receiptId: "claim:q_water", questId: "q_water", amount: 5 }],
    unlocks: ["east"],
    spends: [{ receiptId: "unlock:east", unlockId: "east", amount: 3 }],
    cache: { score: 20, coins: 2, questReady: false, unlockedCount: 1 }
  };
}

let checks = 0;
function eq(a, b) { checks++; assert.deepStrictEqual(a, b); }
function ok(x) { checks++; assert.ok(x); }
function throws(fn) { checks++; assert.throws(fn); }
function checkedAudit(s, budget = 12) {
  const before = stable(s);
  const r = audit(s, "p_demo", budget);
  eq(stable(s), before);
  return r;
}
const good = fixture();
eq(checkedAudit(good).status, "PASS");
eq(checkedAudit(good).reachability, { status: "CAN_FINISH", visited: 3 });
eq(checkedAudit(good, 1).status, "UNKNOWN");
eq(checkedAudit(good, 2).status, "UNKNOWN");
eq(checkedAudit(good, 3).status, "PASS");
throws(() => audit(good, "p_demo", 0));
eq(fromText("{", "p_demo").issues[0].code, "JSON_PARSE");
eq(fromText(" ".repeat(65_537), "p_demo").issues[0].code, "TEXT_LIMIT");
eq(fromText("null", "p_demo").status, "REFUSE");
eq(fromText("[]", "p_demo").status, "REFUSE");

const corruptions = [
  ["extra field", s => { s.extra = true; }],
  ["bad version", s => { s.schemaV = 3; }],
  ["content mismatch", s => { s.contentV = "garden-v4"; }],
  ["profile mismatch", s => { s.profileId = "p_other"; }],
  ["unsafe revision", s => { s.revision = Number.MAX_SAFE_INTEGER + 1; }],
  ["unknown place", s => { s.player.place = "Z"; }],
  ["out of range water", s => { s.player.waterUnits = 6; }],
  ["duplicate uid", s => { s.items.push(clone(s.items[0])); }],
  ["missing can", s => { s.items.shift(); }],
  ["unknown owner", s => { s.items[0].owner = "missing_robot"; }],
  ["bad equipment", s => { s.player.equippedUid = "key_1"; }],
  ["wrong item definition", s => { s.items[0].kind = "gateKey"; }],
  ["unknown item uid", s => { s.items[0].uid = "can_2"; }],
  ["key mismatch", s => { s.world.keyTaken = false; }],
  ["duplicate seed", s => { s.collected.push("seed_a"); }],
  ["unknown seed", s => { s.collected.push("seed_z"); }],
  ["duplicate evidence", s => { s.quest.evidence = ["bed_a", "bed_a"]; }],
  ["unknown evidence", s => { s.quest.evidence[0] = "bed_z"; }],
  ["premature claim", s => { s.quest.evidence.pop(); }],
  ["missing grant", s => { s.grants = []; }],
  ["double grant", s => { s.grants.push(clone(s.grants[0])); }],
  ["wrong grant amount", s => { s.grants[0].amount = 6; }],
  ["missing spend", s => { s.spends = []; }],
  ["missing unlock", s => { s.unlocks = []; }],
  ["wrong spend", s => { s.spends[0].amount = 2; }],
  ["unknown unlock", s => { s.unlocks[0] = "west"; }],
  ["negative currency", s => { s.quest.claimed = false; s.grants = []; }],
  ["bad cache type", s => { s.cache.coins = "2"; }]
];
for (const [name, mutate] of corruptions) {
  const s = fixture(); mutate(s);
  const r = checkedAudit(s);
  ok(r.status === "REFUSE" && r.issues.length > 0);
}
const stranded = fixture();
stranded.items.pop(); stranded.world.keyTaken = false;
eq(checkedAudit(stranded).issues.at(-1).code, "NO_ROUTE_FROM_LOADED_STATE");
stranded.player.place = "F"; eq(checkedAudit(stranded).status, "PASS");
stranded.world.gateOpen = true;
ok(checkedAudit(stranded).issues.some(x => x.code === "GATE_WITHOUT_KEY"));
const staleCache = fixture(); staleCache.cache.score = 99; staleCache.cache.coins = 9;
eq(checkedAudit(staleCache).status, "REBUILD_CACHE");
eq(checkedAudit(staleCache).expectedCache, good.cache);
const missingCache = fixture(); missingCache.cache = null;
eq(checkedAudit(missingCache).status, "REBUILD_CACHE");

// Many valid fact combinations, with derived-cache rebuilding and no mutation.
for (let n = 0; n < 512; n++) {
  const s = fixture();
  s.collected = [...SEEDS].filter((_, i) => (n & (1 << i)) !== 0);
  s.quest.evidence = [...BEDS].filter((_, i) => (n & (1 << (i+3))) !== 0);
  s.quest.claimed = s.quest.evidence.length === 2 && (n & 32) !== 0;
  s.grants = s.quest.claimed ? clone(good.grants) : [];
  s.unlocks = s.quest.claimed && (n & 64) !== 0 ? ["east"] : [];
  s.spends = s.unlocks.length ? clone(good.spends) : [];
  const key = (n & 128) !== 0;
  if (!key) s.items.pop();
  s.world.keyTaken = key;
  s.player.place = key ? ["S", "F", "K", "C", "G", "E"][n % 6] :
    ["S", "F"][n % 2];
  s.world.gateOpen = key && (["G","E"].includes(s.player.place) || (n & 256) !== 0);
  s.cache = derive(s);
  eq(checkedAudit(s).status, "PASS");
  const bad = clone(s); bad.cache = null;
  const r = checkedAudit(bad);
  eq(r.status, "REBUILD_CACHE"); eq(r.expectedCache, s.cache);
}

const gate = new LoadGate("p_demo");
const ticket = gate.beginLoad();
const first = gate.prepare(JSON.stringify(good), ticket);
eq(first.status, "READY");
eq(gate.commit(first.requestId, ticket).status, "PUBLISHED");
eq(gate.state(), good);
const baseline = gate.state(), serial = gate.serial();
const pending = gate.prepare(JSON.stringify(staleCache), ticket);
eq(pending.status, "NEEDS_APPROVAL");
eq(gate.commit(pending.requestId, ticket).status, "NEEDS_APPROVAL");
eq(gate.state(), baseline); eq(gate.serial(), serial);
pending.changes[0].after.coins = 100; // Public report cannot edit private plan.
eq(gate.commit(pending.requestId, ticket, true).status, "NO_CHANGE");
eq(gate.state(), baseline);
eq(gate.commit(pending.requestId, ticket, true).status, "ALREADY_PUBLISHED");
const waiting = gate.prepare(JSON.stringify(staleCache), ticket);
gate.markGameplayChanged();
eq(gate.commit(waiting.requestId, ticket, true).status, "STALE");
const newer = gate.beginLoad();
eq(gate.prepare(JSON.stringify(good), ticket).status, "STALE");
const a = gate.prepare(JSON.stringify(good), newer);
eq(gate.prepare("{", newer).status, "REFUSE");
eq(gate.commit(a.requestId, newer).status, "STALE");
eq(gate.state(), baseline);
const limited = gate.prepare(JSON.stringify(good), newer, 1);
eq(limited.status, "UNKNOWN"); eq(gate.state(), baseline);
const detached = gate.state(); detached.cache.coins = 100;
eq(gate.state().cache.coins, 2);
for (let i = 0; i < 100; i++) {
  const t = gate.beginLoad(), p = gate.prepare(JSON.stringify(good), t);
  eq(gate.commit(p.requestId, t).status, "NO_CHANGE");
  eq(gate.state().cache.coins, 2);
  eq(gate.state().grants.length, 1);
}

console.log(JSON.stringify({
  checks, baseline: audit(good, "p_demo").status,
  cacheOnly: audit(staleCache, "p_demo").status,
  cappedRoute: audit(good, "p_demo", 2).status,
  score: gate.state().cache.score, coins: gate.state().cache.coins,
  grants: gate.state().grants.length, loadReplays: 100
}, null, 2));

```

Đầu ra được kiểm tra từ chương trình:

```json
{
  "checks": 2961,
  "baseline": "PASS",
  "cacheOnly": "REBUILD_CACHE",
  "cappedRoute": "UNKNOWN",
  "score": 20,
  "coins": 2,
  "grants": 1,
  "loadReplays": 100
}
```

### Đọc con số kiểm thử đúng phạm vi

`2961` là số lần gọi assertion được wrapper trong chương trình đếm. Một assertion có thể so sánh cả object; không nên diễn giải thành 2961 bug độc lập hoặc một chứng nhận chất lượng.

Vòng 512 ca thay đổi các tập hạt, bằng chứng, trạng thái nhận thưởng, mở khu và vị trí. Nó kiểm tra rằng:

- Dữ liệu chính hợp lệ tạo ra cache dự kiến.
- Thay cache bằng `null` chỉ chuyển kết quả sang dựng lại cache.
- Hàm audit không đổi object đầu vào.
- Những ca lỗi được liệt kê bị từ chối.
- Tải lại cùng dữ liệu nhiều lần không làm tăng xu hoặc số biên nhận.

Đây là một tập tổ hợp hữu hạn, có chủ đích. Nó không bao phủ mọi JSON, mọi sự kiện gameplay hay mọi trạng thái engine.

## 9. Giải thích những ranh giới dễ bị bỏ qua trong mã

### Giới hạn văn bản khác giới hạn byte

`fromText` giới hạn 65.536 code unit UTF-16 của chuỗi JavaScript đã có trong bộ nhớ. Con số này:

- Không phải giới hạn kích thước tệp theo byte.
- Không ngăn chi phí xảy ra trước khi chuỗi được truyền vào hàm.
- Không phải công cụ cô lập một parser khỏi tài nguyên hệ thống.
- Không thay chính sách đọc luồng, giới hạn độ sâu và hủy tác vụ của sản phẩm.

Với trò chơi thật, đặt giới hạn ở nguồn đọc lẫn DTO. Ví dụ cố ý đơn giản hóa đường nhận chuỗi để tập trung vào ngữ nghĩa sau tải.

### Audit dữ liệu thuần, không nhận một node sống

`shape` yêu cầu object thường và những trường đã biết. Bộ kiểm tra sâu không chạy trên node có getter, callback, tài nguyên engine hoặc tham chiếu scene.

`structuredClone` được dùng để tách snapshot trong bộ nhớ, theo API [Node.js globals](https://nodejs.org/api/globals.html#structuredclonevalue-options). Clone không xác nhận tính hợp lệ. Sau clone, dữ liệu vẫn cần qua cùng bất biến. Ngược lại, clone một object runtime không biến nó thành định dạng lưu phù hợp.

### Chỉ kiểm tra đường từ trạng thái vừa tải

`route` tìm đường trong đồ thị sáu nơi với chìa vĩnh viễn. Số trạng thái tối đa theo miền là 12: sáu vị trí nhân hai giá trị có/không chìa. Tuy nhiên một ca cụ thể có thể chỉ đi qua vài trạng thái.

Khi ngân sách chặn khám phá một trạng thái mới, thuật toán ghi nhận bị cắt. Nó vẫn tiếp tục các trạng thái đã giữ; nếu đã tìm được lối ra thì có bằng chứng tồn tại đường. Nếu chưa tìm được và có nhánh bị chặn vì ngân sách, kết quả là `UNKNOWN` chứ không phải `STUCK`.

Ca `C` không chìa có thể kết luận kẹt ngay với ngân sách một: nó không có cạnh hợp lệ. Ca `C` có chìa nhưng ngân sách một lại chưa đủ bằng chứng. Cùng ngân sách không có nghĩa cùng kết luận.

Một witness trên đồ thị không chứng minh robot đi qua được cánh cửa thật trong engine. Chiều rộng collider, lớp va chạm, điểm spawn, trạng thái cửa và quyền điều khiển cần kiểm tra tích hợp riêng.

### Dựng lại cache không đổi revision dữ liệu chính

Ví dụ giữ `revision` vì đây là số phiên bản snapshot nghiệp vụ đã đọc, không phải bộ đếm mỗi lần dựng HUD. `LoadGate.serial` là bộ đếm runtime riêng. Trong sản phẩm, nếu lưu một bản đã sửa cache ra đĩa, lớp lưu có thể có generation hoặc revision lưu trữ khác theo chính sách của nó.

Không tự tăng số revision nghiệp vụ chỉ để che một mâu thuẫn. Cũng không dùng revision thấp hơn hay cao hơn làm bằng chứng về tính đúng đắn của toàn bộ nội dung.

### Hai dạng lặp lại khác nhau

- Gọi `commit` lần hai cho đúng request đã công bố trả `ALREADY_PUBLISHED` trong cửa sổ nhận diện của mô hình.
- Tạo request mới từ cùng snapshot đã chuẩn hóa có thể trả `NO_CHANGE`.

Hai kết quả đều không chạy lại hành động nhận thưởng. Đây là khác biệt quan trọng giữa **nạp trạng thái đã hoàn thành** và **thực thi lại sự kiện hoàn thành**.

Bộ nhớ `#last` chỉ giữ lần commit gần nhất của ticket hiện tại. Nó không phải sổ idempotency bền xuyên khởi động, đa thiết bị hay mạng. Việc không phát thưởng trong ví dụ đến từ thiết kế công bố snapshot thay cho phát lại handler gameplay, không phải lời hứa “exactly once” của một hệ thống phân tán.

### Báo cáo không phải quyền công bố

Đổi `pending.changes[0].after.coins` trên object công khai không đổi ứng viên riêng. Khi đồng ý, mã tính lại cache từ dữ liệu chính đang giữ.

Nếu có một yêu cầu chuẩn bị mới, báo cáo cũ hết hiệu lực. Nếu phiên tải mới bắt đầu hoặc serial gameplay thay đổi, kế hoạch cũ cũng không được dùng. Không đồng ý một lần rồi dùng sự đồng ý đó cho mọi tệp hoặc mọi phiên khác.

## 10. Nối lớp kiểm tra với engine và quy trình nghiệm thu

### Trong Godot

Có thể tổ chức luồng tích hợp như sau:

1. Đọc dữ liệu vào DTO, kiểm tra lỗi parse và kiểu.
2. Kiểm tra đúng schema, bản nội dung, miền ID và ràng buộc nghiệp vụ.
3. Tạo báo cáo không đụng tới SceneTree đang chơi.
4. Nếu được chấp nhận, dựng nhánh scene tạm theo thứ tự phụ thuộc.
5. Xác nhận các node và tài nguyên cần thiết thực sự tồn tại.
6. Nối tín hiệu và dịch vụ theo cơ chế không phát lại thưởng cũ.
7. Chuyển quyền đọc trạng thái, đầu vào, camera và HUD sang nhánh mới tại ranh giới được chọn.
8. Bỏ nhánh tạm nếu dựng thất bại; báo rõ vẫn giữ phiên cũ.

Đây là một phác thảo tích hợp, không phải đoạn mã Godot đã được chạy. Không dùng tên node runtime làm ID lưu duy nhất nếu vòng đời và phép đổi tên của nó không có hợp đồng ổn định.

### Trong Unity

Tách DTO của serializer khỏi MonoBehaviour và các tham chiếu scene. Sau deserialize, kiểm tra trường bắt buộc, miền dữ liệu và tham chiếu nội dung trước khi cho các component đọc. Một component `OnEnable` tự phát thưởng khi thấy `quest.completed` là nguy cơ lặp lại nghiệp vụ, ngay cả khi DTO đã đúng.

Nên có chế độ khởi tạo từ snapshot: đặt giá trị hiện có, nối observer, rồi đồng bộ giao diện từ trạng thái cuối. Những thông báo như “vừa nhận 5 xu” chỉ nên đi từ giao dịch gameplay mới được xác nhận, không đi từ việc phục hồi một snapshot cũ.

Không có tuyên bố về thứ tự callback cụ thể trên mọi phiên bản engine trong ví dụ JavaScript. Hãy dựng một kiểm thử tích hợp cho chính vòng đời component của dự án.

### Bốn loại bằng chứng nên lưu riêng

| Bằng chứng | Trả lời được | Chưa trả lời được |
| --- | --- | --- |
| Assertion DTO | Có vi phạm bất biến mô hình không? | Có prefab hoặc font thật không? |
| Kiểm thử adapter/engine | Có dựng và liên kết thực thể đúng không? | Người chơi có hiểu trạng thái không? |
| Kiểm thử lưu trữ trên nền tảng | ACK, thay thế và phục hồi tệp có đúng hợp đồng không? | Tất cả tiến trình có hợp lý không? |
| Chơi thử có nhiệm vụ rõ | Người chơi có thể tiếp tục và nhận biết đúng không? | Tính đúng cho mọi snapshot tương lai |

Tránh gom tất cả thành một dấu “load passed”. Một báo cáo tốt có thể ghi “DTO PASS; scene chưa kiểm tra; kiểm thử mất điện chưa thực hiện; chưa chơi thử”. Sự phân tách này giúp nhóm biết còn gì cần xác nhận.

## 11. Ma trận hồi quy cho kiểm tra sau tải

Bộ hồi quy nên có ít nhất các nhóm sau:

| Nhóm | Ca cần giữ | Kết quả cần kiểm tra |
| --- | --- | --- |
| Cấu trúc | Thiếu trường bắt buộc, thêm trường lạ, sai kiểu | Từ chối trước khi kiểm tra sâu |
| Tương thích | Schema mới, nội dung khác | Không tự ép về phiên bản đang dùng |
| ID | Trùng UID, vật phẩm lạ, chủ sở hữu mất | Không xóa phần tử để đạt |
| Nhiệm vụ | Claimed thiếu bằng chứng hoặc biên nhận | Từ chối dữ liệu chính mâu thuẫn |
| Giao dịch | Mở khu thiếu chi, số dư âm | Không clamp hoặc phát bù tự động |
| Cache | Sai giá trị hoặc `null` với dữ liệu chính đúng | Đề nghị đúng phép dựng lại |
| Đường đi | Vị trí có chìa, thiếu chìa, đủ/thiếu ngân sách | Phân biệt đạt, kẹt, chưa biết |
| Lặp lại | Tải cùng snapshot 100 lần | Không tăng xu, không thêm biên nhận |
| Vòng đời | Ticket cũ, request bị thay, gameplay đã đổi | Giữ nguyên live state khi stale |
| Cô lập | Sửa báo cáo và snapshot trả cho caller | Không sửa ứng viên hoặc trạng thái riêng |
| Phục hồi thất bại | Snapshot mới không đạt | Snapshot đang chạy không bị đổi từng phần |
| Tích hợp | Thiếu tài nguyên khi dựng scene thật | Không công bố mô hình với runtime chưa sẵn sàng |

### Báo lỗi đủ dùng, không ghi toàn bộ hồ sơ

Trong ví dụ, lỗi có `path` và `code`. Giao diện có thể ánh xạ `OWNER_REF` thành một giải thích phù hợp với người chơi, còn log kỹ thuật giữ chi tiết có giới hạn.

Không log toàn bộ tệp lưu mặc định. Dữ liệu thật có thể chứa tên người chơi, ID tài khoản, nội dung tự đặt hoặc lịch sử nhạy cảm. Dùng mã lỗi, phiên bản, ID snapshot giả hoặc đã xử lý phù hợp và trạng thái kiểm thử cần thiết. Một mã băm không tự làm một hồ sơ thành dữ liệu vô danh.

Nếu cần nhận tệp lỗi để hỗ trợ, dùng quy trình đồng ý và quyền truy cập của sản phẩm. Bài không thu thập hoặc gửi tệp của bất kỳ người chơi thật nào.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có khả năng | Cách sửa cụ thể |
| --- | --- | --- |
| Parse xong nhưng chơi được vài giây rồi lỗi | Chưa kiểm tra quan hệ giữa hệ thống | Chạy audit DTO trước công bố; tạo fixture cho quan hệ sai đầu tiên |
| Vật phẩm biến mất sau tải nhưng không có cảnh báo | Lọc bỏ ID không biết để né lỗi | Từ chối hoặc dùng migration/khôi phục có chính sách; giữ nguyên bản nguồn |
| Xu tăng mỗi lần mở lại màn hình tải | Dùng handler nhận thưởng để dựng giao diện | Công bố số dư/phép chiếu hiện có; chỉ phát hiệu ứng cho giao dịch mới |
| Cache được sửa trong khi tiến trình vẫn mâu thuẫn | Ưu tiên sửa trường hiển thị trước kiểm tra dữ liệu chính | Tách lỗi chặn và lỗi cache; chặn dựng cache nếu dữ liệu chính chưa đạt |
| Nhân vật không kẹt về hình học nhưng không mở được cửa | Bỏ qua trạng thái chìa, cờ nhiệm vụ hoặc tài nguyên | Duyệt trạng thái đủ cho luật; không kiểm tra vị trí đơn thuần |
| Màn hợp lệ bị báo vô nghiệm khi tăng kích thước | Hết ngân sách bị đổi thành thất bại | Trả `UNKNOWN`, ghi số trạng thái đã xét, chọn ngân sách hay công cụ kiểm tra khác |
| Người chơi đồng ý sửa A nhưng B được công bố | Báo cáo không gắn với request và phiên cụ thể | Giữ ứng viên riêng; kiểm tra ticket, request ID và serial khi commit |
| Báo cáo GUI bị chỉnh rồi xu trong save cũng đổi | Chia sẻ cùng object giữa view và ứng viên | Trả bản sao báo cáo; tính lại phép chiếu từ ứng viên riêng |
| Snapshot mới lỗi làm phiên cũ mất vật phẩm | Sửa live state trước khi kiểm tra xong | Dùng vùng tạm; không ghi từng trường vào live state |
| Trùng UID được “sửa” nhưng trang bị trỏ nhầm | Đổi ID mà không biết toàn bộ quan hệ | Từ chối dữ liệu mơ hồ; chỉ migration khi có ánh xạ xác định |
| Số dư không khớp khi lịch sử dài | Dùng đoạn log đã cắt như sổ hoàn chỉnh | Lưu mốc tổng hợp có hợp đồng hoặc thay bất biến theo chính sách retention |
| Người thử thấy nút bị khóa dù audit đạt | Engine hoặc HUD chưa đồng bộ với mô hình | Kiểm thử adapter, focus, state binding và một tác vụ tiếp tục chơi thật |
| Gọi “atomic” rồi tưởng chống mất điện | Lẫn gán tham chiếu với ghi bền | Tách báo cáo công bố runtime khỏi bằng chứng nền tảng lưu trữ |
| Sửa dữ liệu lại làm thay đổi thêm ở lần chạy sau | Repair không có điểm cố định hoặc phụ thuộc thời gian | Kiểm tra repair hai lần, không dùng random/thời gian hiện tại làm mặc định |
| Tải hồ sơ khác vẫn qua vì ID đúng dạng | Chỉ kiểm tra regex, không kiểm tra scope | So với hồ sơ đã chọn bên ngoài; nhớ so khớp ID không phải xác thực tài khoản |
| Quay lại save cũ bị từ chối chỉ vì tick nhỏ hơn | Áp dụng đơn điệu giữa các phiên không có chính sách | Phân biệt tải lại có chủ ý với sự kiện gameplay trong một phiên |

## 13. Bài thực hành

Các bài độc lập. Mỗi bài bắt đầu lại từ `fixture()` và một `LoadGate("p_demo")` mới nếu có dùng gate, trừ khi đề yêu cầu chuỗi thao tác liên tiếp. Không cần đọc bài khác để có đủ dữ kiện.

### Bài 1: Chọn chính sách, không chỉ chọn đúng/sai

Với mỗi ca sau, ghi trạng thái của `audit` và lý do chính. Giữ mọi trường không nhắc tới giống fixture:

- A: cache đổi `score=99`, `coins=9`.
- B: `grants=[]` nhưng `quest.claimed=true`.
- C: bỏ vật phẩm `key_1`, đặt `world.keyTaken=false`; robot vẫn ở `C`, cửa đóng.
- D: fixture nguyên vẹn, ngân sách tìm đường là 2.
- E: `profileId="p_other"`.
- F: cache sai như A, đồng thời chủ bình tưới là `missing_robot`.

Đầu ra: bảng sáu dòng, mỗi dòng có trạng thái, mã lỗi hoặc phạm vi chưa biết, và có được dựng cache hay không.

### Bài 2: Tính lại phép chiếu và tìm mâu thuẫn chính

Tạo ca có đủ ba hạt, đủ hai bằng chứng, đã nhận đúng một phần thưởng 5 xu, đã mở `east` với đúng một khoản chi 3 xu. Giữ chìa và robot ở `C` như fixture.

1. Tính bốn trường cache.
2. Đặt `cache=null` rồi chạy audit.
3. Ở một bản sao khác, đặt `claimed=false` và `grants=[]` nhưng vẫn giữ mở khu và khoản chi. Có thể dựng cache về số xu 0 để cứu ca này không?

Đầu ra: object cache đúng, kết quả hai lần audit và lý do có/không sửa.

### Bài 3: Sửa tham chiếu hay giữ nguyên nguồn?

Đổi UID bình tưới từ `can_1` sang `can_2`. Không đổi loại `wateringCan`, chủ sở hữu `robot` hay `equippedUid="can_1"`.

1. Liệt kê ba nhóm bất biến bị vi phạm.
2. Vì sao không nên chỉ đặt trang bị thành `null`?
3. Nếu đây là một thay đổi hợp lệ của bản nội dung mới, đặt việc chuyển ID ở đâu trong pipeline?
4. Cần giữ những bằng chứng nào trước khi từ chối hoặc phục hồi?

Đầu ra: danh sách mã lỗi dự kiến và một quyết định không làm mất tiến trình âm thầm. Không viết một nhánh tự xóa vật phẩm.

### Bài 4: Phân biệt chưa biết và kẹt

Dùng ba ca:

- A: fixture ở `C` có chìa.
- B: bỏ chìa, `keyTaken=false`, ở `C`, cửa đóng.
- C: như B nhưng chuyển robot sang `F`.

Với A, chạy ngân sách 1, 2, 3. Với B, chạy ngân sách 1. Với C, chạy ngân sách 8 và 9.

Đầu ra: trạng thái route và audit cho từng lần chạy. Giải thích tại sao cùng ngân sách một vẫn có thể cho kết quả khác nhau, và vì sao tìm được đường từ C không phải chứng minh toàn màn không có softlock.

### Bài 5: Kế hoạch lỗi thời và tải lại

Bắt đầu bằng gate mới. Dùng một ticket `t` để chuẩn bị và công bố fixture. Sau đó:

1. Chuẩn bị một bản sao fixture chỉ đổi `cache.score=99` và `cache.coins=9`, nhận request `r1`.
2. Gọi commit cho `r1` nhưng không truyền đồng ý.
3. Gọi `markGameplayChanged()`.
4. Đồng ý commit `r1`.
5. Bắt đầu phiên tải mới, lấy `t2`; chuẩn bị fixture và commit request mới `r2`.
6. Commit lại `r2` một lần nữa.
7. Bắt đầu một request mới từ cùng fixture và commit.

Đầu ra: trạng thái từng commit, số xu cuối, số biên nhận cuối. Không yêu cầu serial cuối tuyệt đối; hãy nêu lúc nào serial thay đổi do thông báo gameplay và lúc nào không đổi vì snapshot giống nhau.

### Bài 6: Thiết kế ca hồi quy cho một quyền sửa hẹp

Trong một gate mới, công bố fixture làm trạng thái tốt ban đầu. Viết bốn kiểm thử:

- Cache cần dựng lại, nhưng người dùng chưa đồng ý: live state và serial không đổi.
- Sửa object `changes.after` mà `prepare` trả ra: không được sửa kế hoạch riêng.
- Chuẩn bị dữ liệu tốt rồi gửi một chuỗi JSON lỗi với cùng ticket: request tốt trước đó không còn được commit.
- Tải cùng fixture 100 lần: xu luôn 2, biên nhận grant luôn 1, không có thao tác phát thưởng từ load.

Đầu ra: assertion hoặc pseudocode có đầu vào cụ thể, cùng mô tả một kiểm thử engine cần bổ sung để kiểm tra tín hiệu gameplay thật. Không coi việc không có callback trong model là bằng chứng rằng engine cũng không phát callback.

<details>
<summary>Đáp án và hướng đối chiếu cho sáu bài tập</summary>

**Bài 1**

| Ca | Kết quả | Bằng chứng | Dựng cache? |
| --- | --- | --- | --- |
| A | `REBUILD_CACHE` | `REBUILD_DERIVED` ở `/cache` | Chỉ sau đồng ý theo chính sách bài |
| B | `REFUSE` | `CLAIM_GRANT_PAIR` và `CURRENCY_BALANCE` | Không |
| C | `REFUSE` | `NO_ROUTE_FROM_LOADED_STATE` sau kiểm tra chính | Không |
| D | `UNKNOWN` | Chưa đủ ngân sách khám phá lối ra | Không công bố |
| E | `REFUSE` | `PROFILE_SCOPE` | Không |
| F | `REFUSE` | `OWNER_REF` và tham chiếu trang bị không hợp lệ | Không |

Ở F, cache không được dùng để hạ mức lỗi. Với sai owner của bình đang trang bị, `EQUIPMENT_REF` cũng có thể xuất hiện theo bộ kiểm tra này. Danh sách lỗi là chẩn đoán của hợp đồng, không phải thứ tự ưu tiên hỗ trợ người dùng.

**Bài 2**

Cache đúng:

```json
{
  "score": 30,
  "coins": 2,
  "questReady": false,
  "unlockedCount": 1
}
```

Với dữ liệu chính hợp lệ và `cache=null`, kết quả là `REBUILD_CACHE`. Trường hợp bỏ grant và bỏ claimed nhưng vẫn giữ chi 3 xu tạo số dư chính `0-3=-3`. Kết quả là `REFUSE` với `CURRENCY_BALANCE`. Đặt cache về 0 chỉ che mâu thuẫn, không sửa giao dịch.

**Bài 3**

Ba mã cần tìm là `ITEM_DEFINITION`, `REQUIRED_CAN` và `EQUIPMENT_REF`. Đổi riêng trang bị thành null không làm `can_2` thành vật phẩm được bản nội dung hiện tại hiểu. Xóa bình cũng mất tài sản và vẫn thiếu bình bắt buộc.

Nếu nội dung mới chính thức đổi ID, dùng bước migration có phiên bản và ánh xạ xác định trước audit theo hợp đồng đích. Giữ bản nguồn, phiên bản nguồn/đích, mã lỗi, bản nội dung được chọn và báo cáo migration theo chính sách riêng tư. Bài không cung cấp thao tác migration đó và không sửa phiên bản để lách kiểm tra.

**Bài 4**

| Ca và ngân sách | Route | Audit |
| --- | --- | --- |
| A, 1 | `UNKNOWN` | `UNKNOWN` |
| A, 2 | `UNKNOWN` | `UNKNOWN` |
| A, 3 | `CAN_FINISH` | `PASS` |
| B, 1 | `STUCK` | `REFUSE` |
| C, 8 | `UNKNOWN` | `UNKNOWN` |
| C, 9 | `CAN_FINISH` | `PASS` |

A cần ba trạng thái `C1→G1→E1`. B không có cạnh đi được nên không bị cắt một nhánh còn có thể mở rộng. C có thể sang `K` để lấy chìa; với thứ tự duyệt trong mã, chín trạng thái được phát hiện trước khi có lối ra. Kết quả số trạng thái phụ thuộc thuật toán và thứ tự cạnh; kết luận tồn tại đường không nên phụ thuộc thứ tự khi đủ ngân sách.

Ca C vẫn có một lựa chọn tương lai `F0→C0` bị kẹt. Audit chỉ đang trả lời có đường từ trạng thái tải ở F0, không cam kết mọi lựa chọn tiếp theo đều thắng.

**Bài 5**

| Bước | Kết quả |
| --- | --- |
| Công bố fixture ban đầu | `PUBLISHED` |
| Commit r1 chưa đồng ý | `NEEDS_APPROVAL` |
| Commit r1 sau `markGameplayChanged` | `STALE` |
| Commit r2 ở t2 | `NO_CHANGE` |
| Commit lại r2 | `ALREADY_PUBLISHED` |
| Request mới, cùng fixture | `NO_CHANGE` |

`markGameplayChanged` tăng serial và hủy kế hoạch đang chờ. Trong mô hình này nó chỉ mô phỏng việc một nguồn gameplay báo thay đổi; không sửa object fixture. Do live data vẫn bằng fixture nên r2 là `NO_CHANGE`. Nếu tích hợp thật có dữ liệu gameplay mới khác fixture và người chơi chủ ý tải lại, hành vi công bố sẽ phụ thuộc snapshot mới và chính sách cho phép rollback của sản phẩm.

Số xu cuối là 2, số grant là 1. Không có lời gọi nhận thưởng mới trong quá trình tải.

**Bài 6**

Một cách kiểm thử hợp lệ là dùng `state()` và `serial()` trước/sau để so sánh; dùng request ID thật của từng `prepare`; sửa bản sao báo cáo rồi xác nhận kết quả vẫn tính từ dữ liệu chính; sau một `prepare("{", ticket)`, commit request cũ phải `STALE`.

Vòng lặp 100 lần cần kiểm tra cả số xu và số grant, không chỉ dòng chữ trên HUD. Mã mẫu đã có các assertion này.

Kiểm thử tích hợp bổ sung: nối một observer đếm sự kiện nhận thưởng trong bản chạy engine, tải fixture vào scene qua đúng adapter, mở/đóng HUD và tải lại. Số sự kiện nhận thưởng gameplay mới phải không tăng chỉ vì load; HUD vẫn phải hiện 2 xu. Cần phân biệt “đồng bộ trạng thái ban đầu” với “thông báo phần thưởng mới”. Chỉ sau khi thực sự chạy mới ghi kết quả kiểm thử ấy.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một JSON hợp lệ vẫn có thể chứa tiến trình không được chấp nhận?
2. Khi nào được tính lại số dư từ grants và spends?
3. Vì sao mất biên nhận phần thưởng không được xử lý như cache cũ?
4. Trong đồ thị của bài, ở F không chìa và ở C không chìa khác nhau thế nào?
5. Vì sao ngân sách tìm đường hết phải có kết quả UNKNOWN riêng?
6. Vì sao báo cáo GUI và ứng viên công bố phải tách object?
7. Tải lặp cùng một snapshot cần idempotent ở những tác dụng phụ nào?
8. Một audit PASS còn thiếu những bằng chứng nào để nói rằng người chơi tiếp tục được trong engine?

<details>
<summary>Hướng trả lời tự kiểm tra</summary>

1. JSON chỉ kiểm tra được cú pháp theo parser. Nó không biết quan hệ sở hữu, luật phần thưởng, phiên bản nội dung hay đường đi của trò chơi.
2. Chỉ khi hợp đồng xác nhận đoạn dữ liệu đủ làm nguồn sự thật, không bị cắt hoặc đã có mốc tổng hợp đúng, và từng giao dịch cùng các quan hệ liên quan đã qua kiểm tra.
3. Biên nhận thuộc dữ liệu chính trong mô hình. Tự thêm hay bỏ nó thay đổi bằng chứng quyền lợi và có thể tạo hoặc làm mất xu; cần chính sách phục hồi riêng.
4. F còn đường đến K để lấy chìa. C nằm sau đoạn đi một chiều, không có đường quay lại và không mở được cửa khi thiếu chìa.
5. Không tìm thấy trong phần đã duyệt khác với chứng minh không tồn tại. Nhầm hai việc có thể từ chối một bản lưu hoàn toàn chơi được.
6. View được quyền hiển thị và bị caller sửa. Ứng viên cần được giữ riêng, gắn với ticket và kiểm tra lại; đồng ý không được trở thành một ô nhập giá trị tùy ý cho trạng thái.
7. Không nhân vật phẩm, không phát lại thưởng, không tăng chỉ số thành tích, không gửi lại giao dịch mở khóa hoặc tự xếp thêm thông báo “vừa đạt”. View vẫn cần đồng bộ về trạng thái hiện tại.
8. Còn tài nguyên/scene, tham chiếu runtime, collider và điểm spawn, vòng đời input/camera/animation/HUD, khả năng đọc thông tin và một tác vụ tiếp tục chơi thực tế. Lưu bền và phục hồi sau gián đoạn cũng cần bằng chứng riêng.

</details>

## 15. Checklist nghiệm thu

- [ ] Mỗi trường lưu được phân loại dữ liệu chính, dẫn xuất hoặc không nên lưu.
- [ ] Phiên bản schema, bản nội dung và scope hồ sơ được kiểm tra trước bất biến sâu.
- [ ] UID duy nhất, tham chiếu và chủ sở hữu được kiểm tra theo quan hệ.
- [ ] Quy tắc nhiệm vụ, nhận thưởng, chi tiêu và mở khóa có fixture mâu thuẫn.
- [ ] Cache chỉ được dựng lại khi dữ liệu chính đã hợp lệ, với chính sách đã được xác định.
- [ ] Không có nhánh tự xóa vật phẩm hoặc cấp thêm quyền lợi để làm dữ liệu “đạt”.
- [ ] Tìm kiếm có ngân sách báo đúng UNKNOWN, và phạm vi witness được ghi rõ.
- [ ] Báo cáo công khai không chia sẻ object với ứng viên riêng.
- [ ] Commit kiểm tra ticket, request và thay đổi gameplay trong lúc chờ.
- [ ] Tải lặp không tạo phần thưởng, vật phẩm hoặc thông báo nghiệp vụ mới.
- [ ] Thất bại hoặc stale giữ nguyên live state; adapter engine chưa sẵn sàng thì chưa cho chơi.
- [ ] Kết quả unit test, engine test, lưu trữ và chơi thử được báo riêng, không suy rộng thành chứng nhận.

## 16. Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu khi biên soạn. Luật nhà kính, schema, giá trị 5/3 xu, đồ thị sáu nơi, chương trình và bài tập là mô hình học tập tự xây dựng. Tài liệu nguồn hỗ trợ API hoặc khái niệm được dẫn; không xác nhận mô hình này là một hệ thống save hoàn chỉnh. Đối chiếu đúng phiên bản engine/runtime của dự án trước khi tích hợp.

1. [Godot: Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): tổ chức dữ liệu cần lưu và đường serialize/load; không thay thế bất biến của trò chơi.
2. [Godot: JSON](https://docs.godotengine.org/en/stable/classes/class_json.html): kết quả parse, kiểu dữ liệu và giới hạn hành vi parser.
3. [Unity: JsonUtility.FromJson, nhánh 6000.0](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/jsonutility/fromjson): yêu cầu serializer và hành vi deserialize theo phiên bản.
4. [JSON Schema: object](https://json-schema.org/understanding-json-schema/reference/object): properties, required và chính sách trường bổ sung.
5. [SQLite: Foreign Key Support](https://sqlite.org/foreignkeys.html): ràng buộc tham chiếu tồn tại; không đồng nghĩa với toàn bộ quy tắc gameplay.
6. [SQLite: Atomic Commit](https://www.sqlite.org/atomiccommit.html): cơ chế commit với giả định lưu trữ cụ thể, giúp phân biệt công bố bộ nhớ với độ bền tệp.
7. [Node.js: structuredClone](https://nodejs.org/api/globals.html#structuredclonevalue-options): API clone dùng cho các bản sao DTO trong ví dụ.
8. [Node.js: assert](https://nodejs.org/api/assert.html): deepStrictEqual, ok và throws để tạo các kiểm thử có thể chạy lại.
