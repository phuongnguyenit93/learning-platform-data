# Đọc và quản lý cấu hình ini giữa thiết lập mặc định với thiết lập người dùng

> **Trọng tâm bài học:** Đọc cấu hình INI theo category, section, key và ngữ cảnh nạp để giải thích khác biệt giữa mặc định của dự án và đầu vào của từng máy. **Nguyên tắc cốt lõi:** Ghi dự đoán trước, chỉ thay một đầu vào trên bản thử rồi mở lại và truy vấn; giá trị đã đọc không tự chứng minh setting đã được áp dụng hay gameplay đã sử dụng nó.

Một dự án Unreal có thể chạy với giá trị khác điều người lập trình vừa nhìn thấy trong `DefaultGame.ini`. Điều đó chưa chứng minh file bị hỏng. Có thể một tầng khác đã cung cấp giá trị sau cùng, tiến trình đang giữ cấu hình đã nạp, hoặc code đang đọc một category khác.

Bài học này dùng một bàn thử nhỏ tên **ConfigWorkbench** để biến câu hỏi “sao máy tôi khác máy bạn?” thành một chuỗi kiểm chứng. Bạn sẽ phân loại quyền sở hữu, dự đoán kết quả, mở lại tiến trình rồi đọc giá trị thực sự được nạp. Mọi số liệu của bàn thử là dữ kiện thiết kế và kết quả mong đợi, **không phải báo cáo đã chạy Unreal**.

## Mục tiêu học tập

Sau bài này, bạn cần có thể:

1. Phân biệt category, section, key, file đầu vào và giá trị hiệu lực.
2. Chọn vị trí thay đổi theo phạm vi engine, dự án, nền tảng hoặc người dùng.
3. Dự đoán kết quả của một chuỗi override vô hướng và kiểm tra bằng truy vấn.
4. Tách cấu hình mặc định được bàn giao khỏi lựa chọn riêng của một máy.
5. Phân biệt Project Settings, Editor Preferences và Game User Settings.
6. Lưu bằng chứng trước/sau, phục hồi đúng phần đã đổi mà không xóa cả hồ sơ.

## 1. Bối cảnh, phạm vi và chuẩn bị

Phần chính chỉ đọc một **section tự đặt**. Nó không thay renderer, input, quyền tài khoản, đường dẫn dịch vụ hoặc trạng thái trò chơi. Vì thế, bạn có thể học thứ tự lựa chọn cấu hình mà không làm sai bài thực hành gameplay đang có.

### 1.1. Điều kiện thực hành

Dùng một dự án thử riêng hoặc bản sao đầy đủ đã xác minh mở được:

- Đặt tên dễ nhận ra, ví dụ `ConfigWorkbench`.
- Ghi chính xác bản UE, hệ điều hành, kiểu khởi chạy và đường dẫn `.uproject`.
- Với ca đường dẫn minh họa bên dưới, dùng Windows và đối chiếu tài liệu UE 5.6.
- Không sửa thư mục cài Engine, thư mục người dùng toàn hệ thống hoặc bản dự án đang phát triển.
- Không mở cùng bản dự án thử bằng hai tiến trình trong lúc sửa config.
- Có quyền ghi vào đúng các file thử; nếu không, ghi `BLOCKED`, không tìm cách vượt quyền.
- Lưu công việc cần giữ trước khi đóng Editor. Không dùng “tắt đột ngột” làm một bước kiểm thử.

Nếu phiên bản của bạn có cách mở Output Log hoặc bố trí menu khác, tìm công cụ tương ứng trên chính phiên bản đó. Đừng đổi hàng loạt thiết lập để làm giao diện giống ảnh trong một tài liệu khác.

### 1.2. Giới hạn của kết luận

Một truy vấn config cho biết dữ liệu được nạp ở nơi truy vấn. Nó **không tự chứng minh** rằng gameplay đã dùng dữ liệu ấy, rằng dữ liệu được đóng gói, hoặc rằng một tùy chọn đã được áp dụng lên phần cứng.

Ví dụ, `RoundSeconds=20` trong section tự đặt sẽ không tự tạo đồng hồ 20 giây. Chỉ khi có code hay công cụ đọc nó và dùng nó cho luật chơi, con số mới tham gia hành vi. Bàn thử cố ý tách hai việc này để không nhầm “đọc được config” với “tính năng đã đúng”.

## 2. Đọc một mục cấu hình như một địa chỉ đầy đủ

Một mục không chỉ là tên key. Hãy đọc nó theo bộ:

`category → section → key → kiểu giá trị → ngữ cảnh nạp`

Ví dụ riêng của bài:

```ini
; Du lieu gia lap, khong phai tuy chon co san cua engine.
[ConfigWorkbench]
RoundSeconds=20
```

Trong ca này:

- `Game` là category được chọn cho bàn thử.
- `ConfigWorkbench` là section tự đặt.
- `RoundSeconds` là key mang giá trị số nguyên.
- `20` là số giây **theo quy ước của bài**, chưa là luật runtime.
- File chứa đoạn trên chỉ là một đầu vào có thể tham gia category đó.

Dạng cơ bản của INI là section cùng các cặp key/value; section tùy biến cần một bên chủ động truy vấn. Không phải mọi key hợp cú pháp đều là tùy chọn engine có sẵn. Xem [Configuration Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6).

### 2.1. Category không đồng nghĩa với folder

Một folder `Config` có thể chứa nhiều category. Đưa `RoundSeconds` vào `DefaultEngine.ini` không làm truy vấn category `Game` tự tìm sang đó.

Ngược lại, nhiều file có thể cùng đóng góp cho một category. Vì thế, câu hỏi “đang đọc file nào?” thường cần đổi thành hai câu:

1. Đang hỏi category nào trong tiến trình nào?
2. Những đầu vào nào có thể tạo ra giá trị hiệu lực của category đó?

Đối với lỗi khó tái hiện, chép đủ cả tên section. Hai nhóm cùng dùng key `Enabled` ở hai section khác nhau không vì vậy mà điều khiển cùng một tính năng.

### 2.2. Giá trị trên đĩa, giá trị đã nạp và hành vi

Giả sử bạn đổi 20 thành 24 trong một file khi Editor đang chạy:

| Thứ được quan sát | Câu hỏi phải trả lời |
|---|---|
| Văn bản trên đĩa | Đã lưu đúng file, đúng section, đúng key chưa? |
| Giá trị truy vấn | Tiến trình này đã nạp thay đổi hoặc được khởi động lại chưa? |
| Đối tượng sử dụng | Đọc từ config mỗi lần hay đã giữ bản sao riêng? |
| Hành vi | Có bước Apply, khởi tạo lại hoặc điều kiện khác không? |

Không đi thẳng từ cột đầu sang cột cuối. Trong bài thử, luôn mở một tiến trình mới sau khi thay đầu vào. Quy tắc ấy không có nghĩa mọi thay đổi UE đều cần restart; nó chỉ giúp loại một biến khỏi phép so sánh này.

### 2.3. Đừng dùng một quy tắc cho cả số và danh sách

Bàn thử chỉ dùng **một giá trị vô hướng**, một lần khai báo trên mỗi tầng. Nó không phải bài kiểm tra gộp mảng.

INI của Unreal có toán tử mảng: `+` thêm nếu chưa có, `.` cho phép thêm trùng, `-` xóa phần tử khớp, `!` xóa danh sách. Vì vậy, thấy ba dòng cùng key chưa đủ để kết luận “lấy dòng cuối”. Với danh sách map, tag hoặc đường dẫn, hãy xác định kiểu và phép gộp trước khi sửa.

Một ví dụ thảo luận, không cần thêm vào dự án:

```ini
[WorkshopList]
+Labels=Entrance
+Labels=Gallery
.Labels=Entrance
-Labels=Gallery
```

Nếu bắt đầu bằng danh sách rỗng, chuỗi thao tác này để lại hai mục `Entrance`. Đó là lý do so sánh file bằng mắt có thể bỏ lỡ thay đổi có ý nghĩa. Đừng thêm dấu chấm hay dấu cộng chỉ vì muốn dòng trông giống dòng bên cạnh.

## 3. Phạm vi mặc định, nền tảng và người dùng

Hệ phân cấp không phải một file khổng lồ được sao chép nguyên vẹn xuống máy. Hãy hình dung mỗi tầng trả lời một câu hỏi khác:

| Phạm vi | Câu hỏi quản lý |
|---|---|
| Engine | Điểm xuất phát của các dự án dùng bản engine này là gì? |
| Dự án | Nhóm muốn dự án có mặc định nào? |
| Nền tảng | Mặc định nào chỉ áp dụng cho đích này? |
| Người dùng | Máy hoặc người đang chạy đã chọn gì khác? |

Với key vô hướng trong cùng category, một đầu vào nạp sau có thể thay kết quả của đầu vào nạp trước. Tài liệu UE 5.6 mô tả nhiều tầng xen kẽ giữa engine, platform và project, rồi các đầu vào user; không nên rút gọn thành “mọi file project đều thắng mọi file engine”.

Trong ca Windows của bài, ba vị trí **chủ động kiểm soát trong bản thử** là:

```text
<Project>/Config/DefaultGame.ini
<Project>/Config/Windows/WindowsGame.ini
<Project>/Config/UserGame.ini
```

Đây là ba thành viên được chọn trong hierarchy của `Game`, không phải danh sách đầy đủ của mọi file UE đọc. `UserGame.ini` ở đây là đầu vào user có tên rõ trong hierarchy, **không phải** cách gọi khác của `GameUserSettings.ini`.

### 3.1. Vì sao không sửa Base của engine?

Bài cần một thay đổi có thể bàn giao và thu hồi trong đúng một dự án thử. Sửa bản cài dùng chung tạo phạm vi ảnh hưởng lớn hơn mục tiêu, đồng thời thêm điều kiện “máy kia cài engine y hệt máy này”.

Vì vậy, với ConfigWorkbench:

- Chỉ đọc tài liệu về các tầng engine.
- Không thêm key minh họa vào `BaseGame.ini`.
- Không yêu cầu người khác chép file vào bản cài của họ.
- Nếu thấy một tùy chỉnh engine có sẵn, ghi nhận nó như một điều kiện môi trường, không tự hoàn nguyên.

Trong một nhóm có engine fork, chính sách quản lý engine là một quyết định riêng. Bàn thử này không phủ nhận nhu cầu đó; nó chỉ không dùng việc sửa engine để chứng minh một override của dự án.

### 3.2. Người dùng không chỉ có một đường dẫn

Đừng phát một câu lệnh “xóa file này là reset mọi thứ”. Đường dẫn cấu hình hiệu lực tùy category, nền tảng, ngữ cảnh Editor/game và cách phân phối. Ngoài đầu vào mặc định, có thể có cấu hình sinh ra và dữ liệu cá nhân đã được lưu.

Thư mục `Saved` chứa cả config, log và autosave; không được coi toàn bộ là một khối rác chỉ để giải một lỗi giá trị. [Directory Structure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6) giúp định vị vai trò folder, nhưng quyết định giữ gì vẫn phải dựa vào dữ liệu thật.

Một bản báo lỗi nên dùng đường dẫn đã che tên tài khoản và thư mục riêng, đồng thời giữ đủ phần suffix phân biệt category. Đừng thay mọi đường dẫn bằng một chữ `Config`: người nhận sẽ không thể phân biệt hai nguồn.

## 4. Ba giao diện dễ bị nhập làm một

### 4.1. Project Settings: ý định của dự án

Mở `Edit > Project Settings`, tìm tùy chọn theo tên thay vì cuộn ngẫu nhiên. Đây là nơi xem nhiều thiết lập ảnh hưởng tới dự án và cách dự án chạy. Plugin có thể bổ sung nhóm thiết lập riêng.

Để biết một chỉnh sửa cụ thể có nên đưa vào kiểm soát phiên bản, làm một phép thử nhỏ:

1. Ghi mốc các file đang thay đổi trước thao tác.
2. Chỉ sửa một tùy chọn đã chọn trong bản thử.
3. Đọc phần diff tạo ra.
4. Xác định chủ sở hữu, category và phạm vi.
5. Thu hồi chính thay đổi thử nếu chưa muốn giữ.

Không mặc định rằng mọi tùy chọn nhìn thấy trong một cửa sổ đều nằm trong cùng một file. Với lớp hoặc plugin cụ thể, đối chiếu khai báo và diff. Tham khảo giao diện trong [Project Settings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-settings-in-unreal-engine?application_version=5.6).

### 4.2. Editor Preferences: cách làm việc của người biên tập

Editor Preferences phục vụ các hành vi như điều hướng viewport, thao tác và autosave. Một lựa chọn về hover hay điều khiển camera không phải mặc định chơi game chỉ vì bạn thử nó trong dự án.

Bài so sánh nhẹ, tùy chọn:

- Mở `Edit > Editor Preferences`.
- Tìm `Highlight Objects Under Mouse Cursor` nếu phiên bản đang dùng có mục đó.
- Ghi giá trị gốc, chọn một Actor để làm mốc rồi thử thay đúng một lần.
- Di chuyển chuột qua một Actor khác mà không click.
- Ghi hiện tượng hover riêng với selection.
- Trả lại giá trị gốc trước khi kết thúc.

Đừng bật/tắt autosave chỉ để có một dòng diff dễ thấy. Đừng xuất cả hồ sơ cá nhân rồi đưa cho nhóm như “config chuẩn”. Xem [Editor Preferences, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6).

### 4.3. Game User Settings: lựa chọn trong ứng dụng

`UGameUserSettings` là cơ chế cho lựa chọn game trên máy người chơi, ví dụ mức chất lượng hay chế độ cửa sổ. Nó có thao tác đọc, áp dụng và lưu. Đổi một giá trị của đối tượng trong bộ nhớ không đủ để chứng minh lần mở game sau vẫn giữ giá trị đó.

Trong thiết kế menu game, nên tách:

`giá trị đang chỉnh → Apply → xác nhận kết quả → lưu → mở lại kiểm tra`

Các thao tác thay độ phân giải hoặc chế độ màn hình còn cần đường quay lại phù hợp; không dùng chúng làm bài thử đầu tiên nếu chưa có cơ chế xác nhận. Tài liệu [GameUserSettings của UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/GameUserSettings?application_version=5.6) mô tả API tương ứng; ở đây chỉ dùng để phân biệt vai trò, **không yêu cầu chạy Python**.

Một máy giới hạn frame rate khác máy kia chưa chứng minh `DefaultGame.ini` sai. Có thể hai người đang so loại dữ liệu khác nhau. Luôn nêu tên lớp hay API đang giữ lựa chọn, không chỉ viết “setting”.

## 5. Quy trình điều tra một giá trị

Dùng quy trình sau trước khi sửa:

```mermaid
flowchart TD
    A["Ghi triệu chứng và tiến trình"] --> B["Xác định category, section và key"]
    B --> C["Ghi giá trị mong muốn và kiểu dữ liệu"]
    C --> D["Kiểm kê các đầu vào có liên quan"]
    D --> E["Phân loại shared, platform và user"]
    E --> F["Dự đoán giá trị trước khi chạy"]
    F --> G["Thử một thay đổi trên bản riêng"]
    G --> H["Mở lại tiến trình theo cùng cách"]
    H --> I["Đọc giá trị đã nạp"]
    I --> J{"Khớp dự đoán?"}
    J -- "Có" --> K["Ghi bằng chứng và phục hồi mốc"]
    J -- "Không" --> L["Giữ hiện trạng, ghi BLOCKED hoặc FAIL"]
    L --> D
```

### 5.1. Thẻ điều tra tối thiểu

Trước khi mở text editor, điền được thẻ này:

```text
Case: CW-01
Project: ConfigWorkbench, ban thu rieng
Engine: ghi so ban thuc te
Process: Editor moi, mot instance
Host/platform: ghi gia tri thuc te
Category: Game
Section: ConfigWorkbench
Key: RoundSeconds
Type: scalar integer
Question: tang nao dang quyet dinh gia tri?
Expected: ghi truoc khi truy van
Observed: NOT RUN
```

`Expected` không được sửa sau khi đã xem kết quả để làm phép thử “đạt”. Nếu dự đoán sai nhưng bạn đã xác định được giả định thiếu, đó là một kết quả có ích. Hãy sửa giả thuyết ở lượt tiếp theo và giữ lịch sử.

### 5.2. Truy vấn chỉ đọc với GetIni

Trong ô nhập lệnh của Output Log hoặc nơi nhận console command phù hợp trong Editor, bài dùng:

```text
GetIni Game:ConfigWorkbench RoundSeconds
```

Để ghi rõ đích trong ca Windows:

```text
GetIni Windows@Game:ConfigWorkbench RoundSeconds
```

Cú pháp `GetIni [Platform@]IniFile:Section Key` chỉ tìm trong cấu hình đã được nạp. Nếu truy vấn không tìm thấy giá trị, đừng kết luận rằng file ở đâu đó trên đĩa không tồn tại. Hãy xem lại category, platform và đầu vào đang được nạp.

Khi chép bằng chứng, giữ cả lệnh và phản hồi. Bài không ấn định nguyên văn cách log được trang trí ở mọi phiên bản; hãy trích giá trị thật, thời điểm và ngữ cảnh của bạn.

Không cần gọi lệnh ghi config hoặc công cụ reload để vượt qua bước mở lại trong bài này. Mục tiêu là so các lần khởi động có đầu vào được kiểm soát, không là so mọi phương pháp cập nhật nóng.

## 6. Sản phẩm mẫu: hồ sơ ConfigWorkbench

Sản phẩm cuối là một hồ sơ giải thích được **vì sao cùng key nhận 20, 12, 18 rồi 24** trong các lượt khác nhau. Không cần tạo gameplay hay asset đồ họa để làm bằng chứng cho điều đó.

### 6.1. Đặc tả đầu vào và quy tắc an toàn

Thực hiện trên bản thử đã chọn ở mục 1:

- Mỗi file chỉ có một section `ConfigWorkbench` của bài.
- Mỗi section đó chỉ có một `RoundSeconds`.
- Không có launcher argument thay category hoặc key.
- Không có plugin của bài ghi lại section trong lúc chạy.
- Nếu section cùng tên đã tồn tại, dừng và chọn bản dự án mới sạch; không ghi đè.
- Các file `DefaultGame.ini` hoặc platform có thể đã có nội dung khác: giữ nguyên toàn bộ phần ấy.
- Không chỉnh các lớp engine hoặc user toàn hệ thống để ép kết quả.
- Đóng Editor sạch trước khi sửa đầu vào; mở lại cùng `.uproject`.
- Chỉ nhận một lượt sau khi đã ghi lệnh và phản hồi thật.

Các kết quả trong bảng sau **có điều kiện**: đúng hierarchy UE 5.6 được chọn, không có đầu vào bổ sung ghi cùng key và không có override khởi chạy. Nếu thực tế khác, ghi sai khác và điều tra, không xóa dữ liệu khác để khớp bảng.

### 6.2. Mốc R0: mặc định dự án

Ở `<Project>/Config/DefaultGame.ini`, thêm đúng section thử sau khi đã giữ bản mốc:

```ini
[ConfigWorkbench]
RoundSeconds=20
```

Lưu file, mở Editor mới, nhập truy vấn category `Game`, ghi kết quả.

Kỳ vọng R0 là **20**. Nếu không tìm thấy:

1. Kiểm tra bạn đang mở đúng bản thử, không phải bản nguồn.
2. Kiểm tra đuôi file thật, tránh `.ini.txt`.
3. Kiểm tra section và key, không chỉ tìm số 20.
4. Kiểm tra file đã lưu trên đĩa trước lúc mở.
5. Xem có lệnh khởi chạy thay đầu vào hay không.

Nếu giá trị khác 20, chụp bằng chứng và giữ các file. Không gọi bước R0 đạt chỉ vì một nơi khác cũng có số 20.

### 6.3. Mốc R1: thêm đầu vào Windows

Đóng Editor. Trong ca Windows đã xác minh, tạo folder hoặc file dự án thử còn thiếu ở vị trí:

`<Project>/Config/Windows/WindowsGame.ini`

Chỉ thêm:

```ini
[ConfigWorkbench]
RoundSeconds=12
```

Mở lại cùng dự án và truy vấn. Kỳ vọng R1 là **12**; file default vẫn giữ 20.

Bạn cần hai bằng chứng khác nhau:

- Văn bản default vẫn là 20 và platform thử là 12.
- Truy vấn trong lần nạp mới trả 12.

Nếu chỉ sửa file default thành 12, bạn có thể thấy đúng con số nhưng chưa chứng minh override nền tảng. Bài đánh giá đường đi của dữ liệu, không chỉ đánh giá đáp án số.

Ở nền tảng khác, không đổi tên thư mục theo phỏng đoán. Xác minh hierarchy của platform đó hoặc chỉ làm ca đọc bảng trên giấy; đánh dấu phần Windows là `NOT RUN`.

### 6.4. Mốc R2: một đầu vào user có chủ đích

Đóng Editor. Chỉ trên bản thử, dùng đầu vào được đặt tên trong hierarchy:

`<Project>/Config/UserGame.ini`

Nội dung thử:

```ini
[ConfigWorkbench]
RoundSeconds=18
```

Mở mới, truy vấn. Kỳ vọng R2 là **18**, trong khi default vẫn là 20 và Windows vẫn là 12.

Lượt này không chứng minh mọi lựa chọn của người chơi đều phải được viết vào `UserGame.ini`. Nó chỉ chứng minh một tầng user của **category Game** trong bài. Menu sử dụng `UGameUserSettings` là một cơ chế có chủ sở hữu và vòng đời khác.

Nếu file user đã tồn tại trước bài, không thay toàn bộ file. Giữ bản mốc và chỉ thêm section riêng nếu đã xác nhận không trùng; nếu không xác nhận được, chọn lại bản thử thay vì trộn với dữ liệu cá nhân.

### 6.5. Mốc R3: thay default nhưng user vẫn còn

Giữ Windows là 12 và user là 18. Đóng Editor, đổi **chỉ** giá trị default từ 20 thành 24. Mở lại, truy vấn.

Kỳ vọng vẫn là **18**.

Đây là lượt quan trọng nhất với người mới. “Đã sửa và lưu default” là một thao tác đúng, nhưng không đủ để khẳng định giá trị cuối sẽ thay. Bạn không cần sửa user thành 24 để làm số hiển thị đúng; làm vậy sẽ che mất điều bài đang kiểm tra.

### 6.6. Mốc R4 và R5: rút từng override

R4:

1. Đóng Editor.
2. Thu hồi đúng section thử khỏi `UserGame.ini`, hoặc trả nó về nội dung mốc trước bài.
3. Giữ Windows 12, default 24.
4. Mở mới, truy vấn: kỳ vọng **12**.

R5:

1. Đóng Editor.
2. Thu hồi đúng section thử khỏi `WindowsGame.ini`.
3. Giữ default 24 và không còn user thử.
4. Mở mới, truy vấn: kỳ vọng **24**.

“Thu hồi section thử” không có nghĩa xóa cả file hoặc folder. Một file mới hoàn toàn do bài tạo có thể được loại khỏi **bản thử** khi đã xác nhận không có nội dung khác, nhưng vẫn giữ bản mốc và bằng chứng cho tới khi chốt báo cáo.

### 6.7. Mốc R6: thử nhầm category có kiểm soát

Ở trạng thái R5, thêm section riêng sau vào `<Project>/Config/DefaultEngine.ini` của bản thử:

```ini
[ConfigWorkbench]
RoundSeconds=99
```

Mở mới, chạy hai truy vấn:

```text
GetIni Game:ConfigWorkbench RoundSeconds
GetIni Engine:ConfigWorkbench RoundSeconds
```

Kỳ vọng:

- Category `Game`: **24**.
- Category `Engine`: **99**.

Sau khi ghi bằng chứng, thu hồi section thử khỏi `DefaultEngine.ini`. Hai con số không mâu thuẫn: hai câu hỏi đang hỏi hai category khác nhau. Đây cũng là lý do dùng một lệnh tìm chuỗi qua toàn bộ dự án rồi sửa mọi kết quả là một cách điều tra nguy hiểm.

### 6.8. Bảng dấu vết tham chiếu

Bảng này là **suy luận từ đầu vào của bài**, không phải kết quả thực nghiệm:

| Lượt | Default Game | Windows Game | User Game | Query Game mong đợi | Ý nghĩa |
|---|---:|---:|---:|---:|---|
| R0 | 20 | Không có key thử | Không có key thử | 20 | Mốc dự án |
| R1 | 20 | 12 | Không có key thử | 12 | Override platform |
| R2 | 20 | 12 | 18 | 18 | Override user |
| R3 | 24 | 12 | 18 | 18 | Đổi tầng dưới không thắng tầng trên |
| R4 | 24 | 12 | Đã thu hồi key thử | 12 | Rút user, platform còn |
| R5 | 24 | Đã thu hồi key thử | Đã thu hồi key thử | 24 | Trở lại default đang có |
| R6 | 24 | Không có key thử | Không có key thử | 24 | Engine 99 là category khác |

Một người khác chỉ nhận `DefaultGame.ini` sẽ chưa tái hiện được R2. Họ cần đầu vào user thử, trạng thái platform và điều kiện khởi chạy. Vì vậy, “đã gửi config” phải kèm câu trả lời rõ: **gửi cấu hình mặc định hay gửi cả một hồ sơ tái hiện có kiểm soát?**

### 6.9. Vì sao chọn thiết kế này?

1. **Section tùy biến, không thay hành vi engine:** giảm tác động ngoài ý muốn; có thể học override mà không làm hỏng input hoặc chất lượng hình ảnh.
2. **Chỉ một scalar:** mỗi lượt có một nguyên nhân lựa chọn; chưa trộn phép gộp mảng hay cấu trúc dữ liệu.
3. **Mở tiến trình mới sau mỗi thay đổi:** không dùng một cache còn sống làm bằng chứng cho nội dung vừa sửa.
4. **Rút override từng tầng:** giúp chỉ ra nguồn đang thắng thay vì chép cùng một số vào mọi file.
5. **Thử sai category riêng:** chứng minh địa chỉ đầy đủ quan trọng hơn việc nhìn thấy tên key giống nhau.

Nhánh ngoại lệ cần giữ: nếu R2 không cho 18, **không sửa thư mục user toàn hệ thống** để ép. Lưu lệnh, phiên bản, platform, những section thử đang có và cách khởi chạy. Đánh dấu R2 `FAIL` hoặc `BLOCKED` theo bằng chứng, xác minh hierarchy của bản đang dùng rồi mới tiếp tục.

## 7. Từ bàn thử tới một thay đổi được bàn giao

Một mặc định cần đi cùng dự án phải có lý do và phạm vi, không chỉ là phần diff còn lại cuối ngày.

Dùng phiếu quyết định sau:

```json
{
  "changeId": "CW-SHARED-01",
  "intent": "Change the shared ConfigWorkbench default from 20 to 24",
  "address": {
    "category": "Game",
    "section": "ConfigWorkbench",
    "key": "RoundSeconds",
    "type": "scalar integer"
  },
  "sharedInput": {
    "path": "Config/DefaultGame.ini",
    "before": 20,
    "after": 24
  },
  "personalInput": {
    "path": "Config/UserGame.ini",
    "decision": "Keep User 18 only as a labeled test fixture, not as the shared default"
  },
  "platformInput": {
    "path": "Config/Windows/WindowsGame.ini",
    "decision": "Remove only the trial override when Windows 12 is no longer required"
  },
  "verification": {
    "context": "Fresh Windows Editor process on the identified trial project; no trial user or platform key",
    "query": "GetIni Game:ConfigWorkbench RoundSeconds",
    "expected": 24,
    "observed": null,
    "status": "NOT RUN"
  },
  "rollback": "Restore only the trial sections to their recorded baselines",
  "evidencePolicy": "Attach actual command output after execution; redact personal paths; exclude secrets",
  "executionStatus": "NOT RUN"
}
```

Đây là **phiếu tham chiếu đã điền cho ý định bàn giao**, không phải kết quả chạy. `observed: null` đi cùng `NOT RUN` nói rõ chưa có phản hồi thực tế; không được tự đổi thành 24 vì bảng tham chiếu dự đoán như vậy. Hồ sơ thực tế phải đính kèm thẻ môi trường ở mục 5.1 và lệnh/phản hồi của từng lượt R0–R6, không chỉ giữ phiếu mặc định chung.

Điều kiện nghiệm thu được chốt trước khi chạy:

| Mã | Given — đầu vào | When — thao tác kiểm chứng | Then — điều kiện đạt |
|---|---|---|---|
| CW-A1 | Default 24, Windows 12, User 18; đúng bản thử và không có override khác | Mở mới và truy vấn `Game` như R3 | Phản hồi thật là 18; các file vẫn giữ ba giá trị riêng, không chép 18 xuống mọi tầng |
| CW-A2 | Thu hồi đúng key thử user, giữ default 24 và Windows 12 | Mở mới và truy vấn như R4 | Phản hồi thật là 12, chứng minh nguồn platform vẫn tham gia |
| CW-A3 | Không còn key thử user/platform, default 24 | Mở mới và truy vấn như R5 | Phản hồi thật là 24; người nhận biết đây là hồ sơ kiểm tra mặc định chung |
| CW-A4 | Game 24 và Engine 99 ở hai category độc lập | Chạy cả hai lệnh của R6 | Ghi hai phản hồi riêng 24 và 99, rồi thu hồi section Engine thử; không kết luận gameplay đã dùng một số nào |
| CW-A5 | Bất kỳ lượt nào thiếu quyền ghi hoặc khác điều kiện đầu vào đã chốt | Phát hiện sai khác trước khi làm tiếp | Giữ bằng chứng, ghi `BLOCKED` nếu chưa thể thực hiện hoặc `FAIL` nếu đã chạy và không khớp; không sửa tầng khác để ép đạt |

Các hàng là **tiêu chí mong đợi**, hiện chưa có hàng nào được xác nhận PASS. CW-A1–A4 chỉ được nhận khi phản hồi thật khớp cả giá trị lẫn điều kiện; thiếu bằng chứng thì giữ `NOT RUN`, không dùng thời gian sửa file làm bằng chứng thay thế. Nếu mục tiêu cuối vẫn cần Windows 12 cho sản phẩm, không áp quyết định thu hồi đó: ghi yêu cầu nền tảng riêng và nghiệm thu theo hồ sơ khác thay vì gọi nó là lỗi của default 24.

### 7.1. Phân loại trước khi đưa vào version control

| Mục | Quyết định cho ConfigWorkbench | Vì sao |
|---|---|---|
| Default 24 đã được nhóm chọn | Có thể bàn giao cùng phần thay đổi được review | Là ý định chung có kiểm chứng |
| Windows 12 chỉ phục vụ thí nghiệm | Không để lẫn như mặc định sản phẩm | Người sau có thể không biết nó còn thắng |
| User 18 của bài | Chỉ nằm trong hồ sơ ca thử khi cần tái hiện | Không phải lựa chọn bắt buộc cho nhóm |
| Log chứa đường dẫn tài khoản | Giữ bản gốc riêng; chia sẻ bản đã che dữ liệu | Cần bằng chứng nhưng không cần lộ hồ sơ |
| Cấu hình có khóa dịch vụ | Không đưa vào source hoặc hồ sơ chia sẻ | Giá trị runtime không làm nó thành bí mật an toàn |

Đây là quyết định của ca học, không phải mẫu ignore áp cho mọi dự án. Một nhóm có chính sách kiểm thử riêng có thể lưu fixture user dưới khu vực test được quản lý, nhưng phải đặt tên và mục đích rõ, không giả dạng lựa chọn cá nhân đang sử dụng.

### 7.2. Không biến config thành nơi lưu mọi dữ liệu

Phân biệt:

- **Mặc định sản phẩm:** hành vi khởi đầu của bản phát hành.
- **Lựa chọn game:** người dùng đã chọn mức chất lượng hoặc cách hiển thị nào.
- **Tiến trình chơi:** đã mở màn nào, có bao nhiêu điểm, nhiệm vụ nào xong.
- **Bí mật:** dữ liệu không được phân phối tới máy không có quyền.

Một file INI đọc được không tự cung cấp tính bí mật hoặc tính đúng đắn nghiệp vụ. Đừng dùng `RoundSeconds` tùy biến ở máy người chơi làm nguồn xác nhận kết quả của hệ thống nhiều người chỉ vì nó dễ chỉnh. Đó là một câu hỏi thiết kế thẩm quyền khác, không phải kỹ thuật chọn file config.

### 7.3. Kiểm tra trên một hồ sơ khác

Để nghiệm thu ý định “mặc định chung là 24”:

1. Giữ nguyên bản thử gốc và hồ sơ đang có.
2. Chuẩn bị một bản sao kiểm tra được xác định rõ, không mang đầu vào user thử nếu mục tiêu là kiểm tra mặc định.
3. Ghi nội dung shared và platform thực sự nhận.
4. Mở bằng đúng phiên bản engine đã chọn.
5. Chạy truy vấn, lưu bằng chứng mới.
6. So với ca có user 18, không gọi hai hồ sơ đó là cùng điều kiện.

Nếu chưa chạy bản đóng gói, ghi rõ chưa kiểm chứng đường đóng gói. Kết quả Editor chỉ là kết quả Editor trong các điều kiện đã ghi.

## 8. Lỗi thường gặp và cách sửa

Đừng bắt đầu bằng cách xóa `Saved`. Bắt đầu bằng một câu hỏi có thể trả lời.

| Biểu hiện | Điều cần phân biệt | Hệ quả nếu kết luận vội | Hành động nhỏ để kiểm chứng |
|---|---|---|---|
| Sửa 20 thành 24 nhưng vẫn thấy 18 | User override còn hay cache của phiên cũ? | Sửa tiếp nhiều file làm mất nguyên nhân | Ghi file đã lưu, mở mới, thu hồi riêng key thử user rồi đọc lại |
| Query không tìm thấy key | Sai category, section hay đầu vào chưa nạp? | Tạo bản sao key ở mọi nơi | Chép đầy đủ lệnh; so R0 trước khi thêm tầng mới |
| Game trả 24 nhưng Engine trả 99 | Hai category độc lập | Tưởng engine đang “tự đổi số” | Giữ hai kết quả cạnh nhau cùng lệnh |
| Máy A là 12, máy B là 24 | Khác platform/input hay khác mục tiêu test? | Ghi đè hồ sơ người khác | So bảng đầu vào và platform trước khi thay |
| Đã lưu file nhưng mở lại vẫn là giá trị cũ | Đã sửa đúng bản dự án chưa? | Đổ lỗi quyền ghi hoặc engine khi đang chạy bản khác | Ghi đường dẫn `.uproject`, thời gian lưu và lần khởi động |
| Text editor báo không ghi được | Quyền hoặc checkout | Tìm cách bỏ qua chính sách | Dừng, ghi BLOCKED và yêu cầu quy trình quyền phù hợp |
| Preference hover thay đổi nhưng game không đổi | Editor behavior khác game setting | Tìm lỗi renderer không có liên quan | Quan sát hover riêng với gameplay |
| Giá trị đối tượng user đã đổi nhưng lần sau mất | Chỉ đổi trong bộ nhớ hay đã lưu? | Ép sửa default cho mọi người | Kiểm tra đường Apply/Save rồi đọc lại ở phiên mới |
| Danh sách có mục trùng | Toán tử mảng khác phép gán scalar | Xóa file vì nghĩ parser hỏng | Xem kiểu và phép gộp, thử trên fixture riêng |
| File sinh ra lại xuất hiện | Ứng dụng đang ghi trạng thái hợp lệ | Lặp xóa khi tiến trình vẫn hoạt động | Xác định chủ sở hữu và thời điểm ghi |
| Xóa Saved thì hết lỗi | Cũng vừa mất bằng chứng hoặc hồ sơ | Không thể tái hiện nguyên nhân | Lần sau giữ bản nguồn và rút đúng một đầu vào trên bản thử |
| Giá trị query đúng nhưng tính năng sai | Bên sử dụng giữ dữ liệu/logic khác | Tuyên bố config không hoạt động | Theo đường đọc đến nơi áp dụng; ghi riêng hai phép kiểm |

### 8.1. Một báo cáo tốt nói rõ điều chưa biết

Báo cáo yếu:

> Đổi config không ăn, chắc Unreal cache.

Báo cáo có thể tiếp tục điều tra:

```text
Case R3, Editor moi, cung .uproject va engine voi R2.
DefaultGame thu = 24; WindowsGame thu = 12; UserGame thu = 18.
Da luu va dong Editor truoc khi sua.
GetIni Game:ConfigWorkbench RoundSeconds -> ghi phan hoi thuc te.
Expected = 18.
Chua kiem tra game dong goi hoac code gameplay.
```

Từ báo cáo thứ hai, người nhận biết phải kiểm tra giả định nào. Nó không cần chứa toàn bộ ổ đĩa, toàn bộ config người dùng hoặc thông tin đăng nhập.

## 9. Bài thực hành

Các bài sau là các ca độc lập. Không cộng dồn dữ kiện giữa các bài; chỉ dùng những tầng được nêu.

### Bài 1. Đọc một chuỗi override

Một category `Game` có key số `[DisplayTrial] HintSeconds`. Ca thử đã xác nhận thứ tự ba đầu vào là default dự án, platform rồi user. Không có tầng khác ghi key.

- Default: 8.
- Platform: 5.
- User: 11.

Hãy xác định:

1. Giá trị hiệu lực ban đầu.
2. Giá trị sau khi chỉ đổi default thành 9.
3. Giá trị sau khi thu hồi user, giữ platform và default vừa đổi.
4. Giá trị sau khi thu hồi thêm platform.

Giải thích nguồn của từng kết quả, không chỉ ghi bốn con số.

### Bài 2. Tìm phép so sánh không công bằng

Hai người cùng nói “dùng bản cấu hình mới”:

- A mở Editor mới với default `RoundSeconds=24`, platform không có key, user không có key.
- B vẫn giữ tiến trình mở từ trước lúc sửa, file user trên đĩa là `RoundSeconds=18`.
- Cả hai chưa đưa bằng chứng truy vấn.

Viết một kế hoạch tối đa sáu bước để so kết quả mà không xóa hồ sơ của B. Nêu điều gì chưa thể kết luận từ dữ kiện hiện có.

### Bài 3. Category và hành vi

Dự án thử có:

```text
DefaultGame.ini:   [ConfigWorkbench] RoundSeconds=30
DefaultEngine.ini: [ConfigWorkbench] RoundSeconds=70
```

Không có đầu vào khác. Một lệnh hỏi category `Game`, một lệnh hỏi category `Engine`. Gameplay vẫn chạy theo hằng số 45 trong code và không đọc section.

Hãy viết hai lệnh truy vấn, hai kết quả mong đợi và giải thích vì sao gameplay 45 chưa mâu thuẫn với chúng. Đề xuất một bằng chứng bổ sung trước khi khẳng định đã tích hợp cấu hình vào luật chơi.

### Bài 4. Phân loại một gói bàn giao

Bạn được yêu cầu bàn giao **mặc định chung**, không bàn giao toàn bộ máy cá nhân. Có năm mục:

1. Diff `DefaultGame.ini` đã review để chọn mặc định 24.
2. `UserGame.ini` chứa 18 chỉ phục vụ bài thử.
3. Log có tên tài khoản và đường dẫn riêng.
4. Tệp chứa khóa truy cập một dịch vụ.
5. Phiếu chỉ ra phiên bản, lệnh và điều kiện tái hiện R0–R6.

Đối với mỗi mục, chọn một cách xử lý: đưa vào phần thay đổi chung, đưa vào hồ sơ test có nhãn rõ, che dữ liệu trước khi chia sẻ, hoặc không đưa vào gói này. Nêu lý do; một mục có thể cần hai bước.

### Bài 5. Chọn đúng lớp thiết lập

Ba yêu cầu độc lập:

- Người biên tập muốn đổi kiểu điều hướng camera cho thuận tay.
- Nhóm muốn một mặc định chung của dự án thay đổi có review.
- Người chơi muốn lần mở game sau giữ lựa chọn chất lượng hình ảnh.

Hãy chọn khu vực/cơ chế phù hợp để điều tra từng yêu cầu, chỉ ra bằng chứng sau mở lại cần có, và nêu một việc **không nên** làm với mỗi yêu cầu. Không cần thiết kế menu đồ họa đầy đủ.

## 10. Đáp án gợi ý cho Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–5</summary>

**Bài 1.** Chuỗi kết quả là 11 → 11 → 5 → 9. User còn thì nguồn user thắng; đổi default không gỡ user. Khi rút user, platform 5 vẫn còn. Khi rút thêm platform, default mới là 9 được dùng. Kết quả dựa trên thứ tự đã xác nhận trong đề, không dựa vào độ lớn của số.

**Bài 2.** Một kế hoạch hợp lý: (1) ghi đường dẫn dự án, bản engine và cách khởi chạy của cả hai; (2) giữ bản mốc các file cùng hồ sơ hiện tại của B; (3) ghi đầy đủ default/platform/user thử; (4) đóng sạch và mở lại cả hai theo cùng cách; (5) chạy cùng truy vấn và lưu lệnh/phản hồi; (6) nếu cần kiểm tra mặc định không user, làm trên bản thử riêng đã thu hồi đúng section user. Chưa có bằng chứng để kết luận A nhận 24 hay B nhận 18 trong tiến trình đang sống, càng chưa có cơ sở nói một máy “lưu không được”.

**Bài 3.** Dùng `GetIni Game:ConfigWorkbench RoundSeconds` và `GetIni Engine:ConfigWorkbench RoundSeconds`. Kỳ vọng lần lượt 30 và 70. Gameplay 45 là đường dữ liệu khác vì code chưa đọc section; thay file không tự nối nó vào luật. Cần thêm điểm đọc có kiểm chứng, log giá trị được sử dụng hoặc một test hành vi được thiết kế riêng, đồng thời kiểm tra nơi giữ/cập nhật dữ liệu chứ không chỉ tìm chuỗi.

**Bài 4.** Diff default đã review có thể thuộc thay đổi chung. User18 là fixture test nếu cần tái hiện, phải có nhãn và không đặt làm mặc định cá nhân của người nhận. Log cần giữ bản gốc đúng quyền và chia sẻ bản che thông tin riêng. Khóa dịch vụ không đi vào gói; nếu đã lộ phải theo quy trình xử lý bí mật của hệ thống, không chỉ đổi tên file. Phiếu tái hiện đi cùng hồ sơ test và nêu rõ kết quả nào là expected, observed hay chưa chạy. Một ZIP chứa tất cả file không tự đáp ứng yêu cầu “mặc định chung”.

**Bài 5.** Camera thuộc điều tra Editor Preferences; đọc lại lựa chọn và quan sát thao tác sau mở lại, không sửa config engine chung cho mọi người. Mặc định sản phẩm cần xác định Project Settings hoặc đầu vào config tương ứng, diff/review và test trên điều kiện không có override thử; không chép cùng giá trị vào mọi tầng. Lựa chọn người chơi cần vòng đời Game User Settings hoặc hệ thống settings của game, Apply/Save và đọc lại ở phiên mới; không lấy hồ sơ Editor của lập trình viên để thay thế bài kiểm tra này.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao tên key giống nhau chưa chứng minh hai truy vấn đang hỏi cùng dữ liệu?
2. Vì sao R3 vẫn có thể trả 18 dù default đã được lưu thành 24?
3. Một truy vấn `GetIni` thất bại có chứng minh trên đĩa không có key đó không?
4. Vì sao xóa toàn bộ `Saved` là một phép thử kém khi mục tiêu chỉ là tìm nguồn của một scalar?
5. `UserGame.ini` và lựa chọn qua `UGameUserSettings` có phải cùng một khái niệm không?
6. Truy vấn config đã cho số đúng thì cần gì nữa trước khi nói gameplay đã dùng nó?
7. Khi kết quả khác bảng tham chiếu, vì sao không nên sửa các đầu vào khác cho tới khi số khớp?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Địa chỉ còn category, section và ngữ cảnh nạp; R6 cố ý cho hai category trả hai số khác nhau.
2. User18 vẫn là đầu vào thắng trong điều kiện của ca. Lưu default không xóa override.
3. Không. Lệnh chỉ tìm ở dữ liệu config đã nạp; có thể sai category, platform hoặc file chưa tham gia lần nạp đó.
4. Nó đổi nhiều biến, có thể mất log, autosave và hồ sơ riêng, khiến không biết phần nào thực sự gây khác biệt.
5. Không. UserGame là một đầu vào của category Game trong bàn thử; Game User Settings là cơ chế quản lý lựa chọn game với API và vòng đời lưu/áp dụng.
6. Cần chứng minh đường đọc tới nơi dùng và hành vi; có thể code đang giữ hằng số hay bản sao riêng.
7. Làm vậy sẽ xóa dấu vết giả định sai. Ghi sai khác, kiểm tra điều kiện và chỉ thay một biến ở lượt tiếp theo mới tạo được bằng chứng.

</details>

## 12. Checklist nghiệm thu trước khi bàn giao

- [ ] Ghi đường dẫn dự án đã che thông tin riêng, bản engine, platform và cách khởi chạy để người nhận phân biệt các hồ sơ.
- [ ] Chép đúng bộ category, section, key và kiểu dữ liệu bên cạnh mỗi lệnh truy vấn.
- [ ] Giữ bản mốc của từng file thử; đối chiếu diff xác nhận dự án nguồn không bị thay đổi.
- [ ] Không sửa bản cài engine hoặc hồ sơ user toàn hệ thống cho ca này.
- [ ] Giữ nguyên phần config không thuộc section thử.
- [ ] Ghi expected trước khi nhìn observed.
- [ ] Mở lại tiến trình theo cùng cách sau mỗi thay đầu vào.
- [ ] Giữ lệnh và phản hồi thật, không dùng bảng mong đợi làm kết quả chạy.
- [ ] Đối chiếu R3, R4 và R5 với đầu vào tương ứng; không sửa nhiều tầng chỉ để tạo cùng một số.
- [ ] Ghi riêng bằng chứng đọc config, Apply/Save của setting và hành vi gameplay; mục chưa thử giữ NOT RUN.
- [ ] Tách diff mặc định chung, fixture user có nhãn và phiếu CW-SHARED-01 thành các phần bàn giao phân biệt.
- [ ] Che đường dẫn cá nhân; không đưa bí mật vào hồ sơ bàn giao.
- [ ] Thu hồi đúng các section thử theo bản mốc, mở lại và ghi truy vấn xác nhận; không xóa toàn bộ Saved.
- [ ] Ghi kết quả CW-A1–CW-A5 theo bằng chứng và nêu rõ phần Editor, game đóng gói hoặc platform khác chưa thử.

## 13. Kết luận

Quản lý INI tốt không phải là nhớ một thư mục để xóa hoặc một file để sửa mọi lúc. Đó là khả năng chỉ ra **ai sở hữu giá trị, tiến trình nào đọc nó, đầu vào nào đang thắng và bằng chứng nào xác nhận kết quả**.

ConfigWorkbench tạo một thói quen có thể mang sang dự án thật: dự đoán trước, thay đúng phạm vi, đọc lại ở điều kiện rõ ràng, rồi bàn giao cả lý do lẫn đường phục hồi. Khi hai máy khác nhau, bạn có một hồ sơ để so, không chỉ có hai ảnh chụp con số.

## Tài liệu tham khảo

- [Configuration Files, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6): cú pháp, category, hierarchy và truy vấn `GetIni`.
- [Project Settings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-settings-in-unreal-engine?application_version=5.6): giao diện tìm và chỉnh các nhóm thiết lập dự án.
- [Editor Preferences, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-editor-preferences?application_version=5.6): hành vi biên tập và các lựa chọn làm việc cá nhân.
- [Directory Structure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6): vai trò `Config`, `Saved` và các folder dự án.
- [GameUserSettings API, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/GameUserSettings?application_version=5.6): vai trò và thao tác load/apply/save của game settings; không yêu cầu chạy Python.
- [UGameUserSettings::SetFrameRateLimit](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UGameUserSettings/SetFrameRateLimit?application_version=5.5): ví dụ một lựa chọn người dùng trong API; trang tham chiếu này là UE 5.5, cần đối chiếu API của bản dự án trước khi triển khai.
- [UGameUserSettings::LoadSettings](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UGameUserSettings/LoadSettings?application_version=5.5): ví dụ thao tác đọc từ lưu trữ; trang UE 5.5 không thay cho việc xác minh hành vi ở bản engine khác.
