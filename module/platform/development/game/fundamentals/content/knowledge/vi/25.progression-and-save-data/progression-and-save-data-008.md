# Di chuyển dữ liệu lưu khi thay đổi phiên bản trò chơi

> **Trọng tâm bài học:** Thiết kế đường chuyển dữ liệu lưu theo từng phiên bản, kiểm tra cả hình dạng lẫn ý nghĩa tiến trình trước khi công bố snapshot mới. **Nguyên tắc cốt lõi:** Không đoán hoặc âm thầm bỏ dữ liệu khi ánh xạ chưa xác định; giữ nguồn, từ chối kế hoạch đã cũ và phân biệt chuyển DTO thành công với xác nhận lưu bền của backend.

## Mục tiêu học tập

1. Tách phiên bản ứng dụng, phiên bản schema và phiên bản nội dung, thay vì coi chúng là một con số.
2. Viết chuỗi chuyển đổi nhỏ, có kiểm tra đầu vào và đầu ra ở từng bước.
3. Chọn và kiểm tra các bất biến như định danh hồ sơ, điểm, số lượng vật phẩm và đơn vị thời gian.
4. Phân biệt dữ liệu cũ hợp lệ với dữ liệu có thể chuyển tự động mà không phải đoán.
5. Dàn dựng snapshot mới và bản sao nguồn trước một điểm công bố duy nhất, đồng thời từ chối kế hoạch dựa trên nguồn đã cũ.
6. Thiết kế bộ kiểm thử cho bản cũ, bước chuyển lỗi, chạy lại, dữ liệu mới hơn và gián đoạn, rồi nêu đúng giới hạn bằng chứng.

Một bản cập nhật có thể mở trò chơi bình thường nhưng vẫn làm mất tiến trình của người chơi. Nguyên nhân không nhất thiết là tệp hỏng. Tệp cũ có thể hoàn toàn đúng theo luật của bản trước: số điểm nằm ở field khác, vật phẩm còn dùng mã cũ, một checkpoint đã bị xóa khỏi bản đồ, hoặc thời gian được lưu bằng giây thay vì mili giây.

**Di chuyển dữ liệu lưu**, thường gọi là *save migration*, là chuyển một snapshot đã có từ hợp đồng cũ sang hợp đồng mới, với chính sách rõ ràng về những gì phải giữ, những gì có thể đổi và những gì không đủ dữ kiện để đổi. Đây không phải thao tác chuyển tệp sang thư mục khác, cũng không phải chỉ sửa con số phiên bản rồi thử tải.

Trong module nền tảng phát triển trò chơi, công việc này nối ba phần thường được triển khai riêng: luật tiến trình, dữ liệu thế giới và quy trình phát hành. Một nguyên mẫu chơi tốt ở bản mới vẫn chưa chứng minh rằng hồ sơ của người đã chơi bản cũ tiếp tục dùng được. Ngược lại, JSON tải thành công cũng chưa chứng minh rằng người chơi xuất hiện ở nơi có đường đi, giữ đúng vật phẩm hay không được nhận phần thưởng thêm lần nữa.

Bài dùng trò chơi giả lập **Vườn Nhỏ**: người chơi chăm một nhà kính, thu hạt giống, mang bình tưới, mở checkpoint và hoàn thành màn. Toàn bộ chương trình chạy trong bộ nhớ với dữ liệu hư cấu. Không mở tệp lưu thật, không kết nối tài khoản, không ghi đĩa và không thực hiện đồng bộ cloud.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết object/array, hàm thuần, định danh ổn định và khái niệm snapshot. Không cần engine cụ thể để chạy ví dụ. Phần chương trình dùng Node.js có sẵn structuredClone, không cần cài thư viện ngoài.

Bài không xây dựng định dạng lưu tổng quát cho mọi trò chơi. Nó chủ động giới hạn số vật phẩm, miền số và số màn để các luật có thể được đọc, chạy và đối chiếu trong một tài liệu.

## 2. Ba phiên bản khác nhau đang cùng tồn tại

### 2.1. Phiên bản ứng dụng không phải schema

Giả sử:

- bản ứng dụng 1.4.2 sửa âm thanh nhưng không đổi save;
- bản 1.5.0 chuyển field score thành progress.score;
- bản 1.5.1 đổi bố cục nhà kính nhưng không đổi cấu trúc JSON;
- bản 1.6.0 thêm một màn mới.

Nếu chỉ lưu gameVersion bằng một chuỗi build, bộ tải phải suy đoán cấu trúc và ý nghĩa dữ liệu từ lịch sử phát hành. Cách này dễ sai khi có hotfix, nhánh thử nghiệm hoặc hai nền tảng phát hành không đồng thời.

Nên định nghĩa riêng:

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong bài |
|---|---|---|
| format | Đây có phải loại tài liệu mà bộ tải hiểu không? | little-garden-save |
| schemaVersion | Các field, kiểu và quy tắc cấu trúc nào áp dụng? | 1, 2, 3 |
| contentVersion | Danh mục ID và ngữ nghĩa nội dung nào áp dụng? | garden-catalog-1 |
| Phiên bản build, nếu lưu | Mã ứng dụng nào đã tạo bản lưu này? | Chỉ là thông tin hỗ trợ chẩn đoán |
| revision | Đây là lần thay đổi tiến trình nào theo luật trò chơi? | Giữ nguyên trong migration của bài |
| Generation của kho lưu | Kế hoạch có còn dựa trên head đang công bố không? | Tăng khi thay head trong mô hình |

Trong ví dụ, schemaVersion và contentVersion chỉ có ba tổ hợp được hỗ trợ. Không có suy luận rằng mọi schemaVersion bằng 2 đều mang cùng một danh mục vật phẩm. Một cặp phiên bản không có trong hợp đồng phải bị từ chối hoặc được xử lý bằng một đường chuyển riêng đã kiểm thử.

Revision và generation cũng không thay thế nhau. Migration của bài không tạo thành tích mới nên giữ revision tiến trình. Tuy nhiên, nó công bố một biểu diễn lưu khác nên generation của kho tăng. Khi tích hợp backend thật, bạn phải thiết kế token so sánh của backend, không mặc định field revision trong JSON là đủ để giải quyết mọi lần ghi đồng thời.

### 2.2. Thay schema không đồng nghĩa thay luật chơi

Đổi score thành progress.score chủ yếu là đổi biểu diễn. Đổi mỗi hạt giống thành hai đơn vị tài nguyên là thay luật chuyển đổi tài sản. Xóa checkpoint có thể thay điều kiện có thể tiếp tục chơi.

Ba loại thay đổi cần ba cách giải thích:

- **Đổi biểu diễn:** cùng một ý nghĩa, biểu diễn khác; có thể kiểm tra tương đương.
- **Đổi nội dung nhưng còn ánh xạ xác định:** ID cũ có một đích duy nhất, với chính sách được phê duyệt.
- **Thay đổi mất thông tin hoặc cần lựa chọn:** không có phép suy ra duy nhất; phải dừng, hỏi hoặc áp dụng chính sách bù/khôi phục cụ thể.

Không gọi một quyết định thiết kế mới là “sửa dữ liệu”. Ví dụ, đưa mọi người về đầu màn vì checkpoint cũ biến mất có thể là một chính sách hợp lệ, nhưng phải nêu rõ ảnh hưởng đến vị trí, vật phẩm, câu đố và khoảng chơi lại. Nó không tự động đúng chỉ vì bộ tải hết báo lỗi.

Tài liệu PostgreSQL phân biệt sửa định nghĩa bảng với sửa dữ liệu trong bảng. Sự phân biệt này hữu ích để tư duy về save, dù ví dụ của bài không dùng PostgreSQL và không sao chép một quy trình migration cơ sở dữ liệu vào engine. [PostgreSQL: Modifying Tables](https://www.postgresql.org/docs/current/ddl-alter.html).

## 3. Hợp đồng chuyển đổi: giữ gì, đổi gì, từ chối gì?

### 3.1. Viết bất biến trước khi viết hàm chuyển

Một phép biến đổi có thể trả về object đúng schema nhưng sai tiến trình. Vì vậy, ngoài kiểm tra hình dạng, hãy viết các mệnh đề có thể đối chiếu.

Với Vườn Nhỏ:

- profileId giữ nguyên;
- revision tiến trình giữ nguyên;
- số điểm giữ nguyên;
- tổng số lượng theo ID vật phẩm có ý nghĩa giữ nguyên;
- trạng thái đã hoàn thành nhà kính giữ nguyên;
- checkpoint giữ nguyên khi đích còn được hỗ trợ;
- playedSeconds × 1000 = playTimeMs khi đổi đơn vị;
- bản nguồn không bị sửa tại chỗ;
- không có công bố mới khi một bước chưa hoàn tất kiểm tra.

Dùng hàm chiếu ý nghĩa:

\[
S_{\text{cũ}}(x) = S_{\text{mới}}(M(x))
\]

Trong đó M là phép migration; S lấy những thuộc tính có ý nghĩa cần bảo toàn. Hàm này không phải phép chứng minh thần kỳ. Nếu bạn quên số lần nhận thưởng trong S, so sánh có thể vẫn PASS dù migration làm mất field đó. Danh sách bất biến phải được rà theo luật chơi và schema, không chỉ theo những gì thuận tiện để kiểm thử.

**Bảo toàn tổng số vật phẩm không đủ.** Ba hạt cà rốt và hai hạt đậu không được thay bằng năm hạt cà rốt chỉ vì tổng bằng năm. Phải so theo định danh từng loại. Nếu vật phẩm có instance riêng, độ bền hoặc ownership riêng, tổng theo loại còn chưa đủ: cần bảo toàn từng instance và các liên kết liên quan.

### 3.2. Các nhóm thay đổi thường gặp

| Thay đổi | Cách xử lý có thể chấp nhận | Điều không nên tự làm |
|---|---|---|
| Đổi tên field | Đọc đúng field ở phiên bản nguồn, ghi field đích | Đọc cả hai bằng thứ tự ưu tiên tùy tiện |
| Thêm field | Gán giá trị xuất phát có ngữ nghĩa cho bản cũ | Dùng mặc định runtime rồi cho rằng đó là dữ liệu lịch sử |
| Đổi đơn vị | Kiểm tra miền số, phép đổi và quy tắc làm tròn | Nhân/chia mà không ghi đơn vị |
| Đổi ID | Bảng ánh xạ có phiên bản và một đích xác định | Dò theo tên hiển thị đã dịch |
| Gộp stack | Cộng có kiểm tra tràn và quy tắc số lượng | Cắt xuống giới hạn stack, làm mất phần dư |
| Tách một mục thành nhiều mục | Chính sách phân chia có dữ kiện xác định | Chia đôi, chọn ngẫu nhiên hoặc ưu tiên món đắt hơn |
| Loại bỏ nội dung | Chính sách bù/giữ legacy/từ chối riêng | Im lặng bỏ khỏi save |
| Đổi checkpoint | Ánh xạ và kiểm tra tính nhất quán thế giới | Đưa đến tọa độ mới mà không xét khóa/cửa/vật phẩm |
| Đổi thuật toán sinh màn | Giữ snapshot/phiên bản generator hoặc chuyển có kiểm tra | Dùng lại seed với generator mới rồi coi là cùng màn |
| Đổi schema lớn | Chuỗi bước nhỏ hoặc đường chuyển trực tiếp có test tương đương | Sửa thẳng object runtime trong lúc tạo scene |

### 3.3. Giá trị mặc định phải là một quyết định, không phải cách che lỗi

Có hai trường hợp rất khác nhau:

- Schema cũ chưa có tutorialSeen; thiết kế quyết định mọi save cũ nhận false, để người chơi có thể xem lại một hướng dẫn không gây hại.
- Schema cũ có coins, nhưng field bị thiếu trong một tệp bất thường; bộ tải gán 0 để tránh exception.

Trường hợp đầu là chính sách chuyển đổi. Trường hợp sau có thể biến dữ liệu hỏng thành tiến trình bị mất mà không còn dấu vết. “Đặt mặc định” không được thay vai trò kiểm tra bản nguồn.

Với field đã tồn tại và bắt buộc trong phiên bản nguồn, ví dụ chọn từ chối khi thiếu. Với field hoàn toàn mới, hãy nêu giá trị xuất phát, lý do và thử nó với một hồ sơ đã chơi lâu, không chỉ hồ sơ mới.

## 4. Chuỗi bước nhỏ và điểm dừng rõ ràng

### 4.1. Đọc bằng validator của nguồn, không bằng validator mới nhất

Một bộ tải chỉ hiểu schema mới có thể báo mọi save cũ là thiếu field. Cách đúng là:

1. Nhận diện format và version từ phần đầu đủ nhỏ.
2. Chọn validator dành cho version đó.
3. Kiểm tra bản nguồn trước khi dùng.
4. Chạy đúng phép chuyển của version nguồn.
5. Kiểm tra output theo version kế tiếp.
6. Kiểm tra bất biến.
7. Lặp đến version đích, với giới hạn số bước.
8. Kiểm tra snapshot cuối trước khi công bố.

Nếu schema hiện hành là 3 thì bản 1 đi qua 1→2→3. Không dùng các nhánh rời rạc kiểu “nếu thiếu bag thì tạo bag”, “nếu có coins thì cộng vào ví”, vì chạy lại có thể cộng thưởng lần nữa hoặc tạo tổ hợp field chưa từng tồn tại trong bản phát hành nào.

```mermaid
flowchart TD
    A["Nhận DTO nguồn và token kho"] --> B["Nhận diện format và version"]
    B --> C{"Nguồn được hỗ trợ?"}
    C -- "Không" --> X["Giữ nguồn, trả lỗi có thể giải thích"]
    C -- "Có" --> D["Kiểm tra schema và ngữ nghĩa nguồn"]
    D --> E{"Đã là version đích?"}
    E -- "Có" --> N["Không đổi biểu diễn"]
    E -- "Chưa" --> F["Chạy một bước trên bản sao"]
    F --> G["Kiểm tra version kế và bất biến"]
    G --> H{"PASS?"}
    H -- "Không" --> X
    H -- "Có" --> E
    N --> I["Dàn dựng backup và snapshot đích"]
    I --> J["Đọc lại snapshot đích"]
    J --> K{"Token nguồn còn khớp?"}
    K -- "Không" --> X
    K -- "Có" --> L["Công bố một lần"]
    L --> M["Biên nhận và kết quả cho UI"]
```

Ở bản đã hiện hành, có thể bỏ qua ghi backup và ghi head hoàn toàn. Sơ đồ gom hai nhánh ở bước chuẩn bị; chương trình bên dưới tách rõ đường UNCHANGED, không tạo bản sao lưu thừa.

### 4.2. Hàm thuần là lợi thế, không phải bằng chứng đủ

Một bước tốt có dạng:

\[
M_{1,2}: \text{SaveV1 hợp lệ} \rightarrow \text{SaveV2 hợp lệ hoặc lỗi có tên}
\]

Nó không đọc đồng hồ, không gọi mạng, không tạo ID ngẫu nhiên, không sửa file và không phụ thuộc ngôn ngữ UI hiện tại. Đầu vào giống nhau, bảng ánh xạ và luật giống nhau thì kết quả giống nhau.

Tuy nhiên, “thuần” không có nghĩa “đúng”. Một hàm luôn trả về số điểm 0 vẫn thuần. Vì vậy cần cả:

- fixture chứa giá trị cụ thể;
- kiểm tra bất biến;
- test biên;
- kiểm thử chuỗi nhiều bước;
- kiểm tra chạy lại trên bản đã chuyển;
- giới hạn miền dữ liệu mà chương trình tuyên bố hỗ trợ.

### 4.3. Không đoán version khi header không đáng tin

Nếu một bản cũ thực sự chưa có field phiên bản, có thể xây bộ nhận diện legacy dành riêng cho đúng định dạng đã phát hành. Bộ nhận diện phải chỉ chấp nhận dấu hiệu đủ đặc trưng, không coi mọi JSON có score là cùng một loại save.

Nếu hai định dạng cùng khớp, kết quả là mơ hồ. Đừng chọn định dạng có số version thấp nhất hoặc cao nhất theo cảm tính. Giữ bản gốc và trả trạng thái không thể tự phân loại. Ví dụ chính của bài không hỗ trợ thiếu schemaVersion, để tránh lẫn vấn đề nhận diện với phép chuyển.

## 5. Ví dụ hoàn chỉnh: chuyển bản lưu Vườn Nhỏ qua ba phiên bản

**Hợp đồng sản phẩm mẫu.** Đầu vào là DTO `source1()` của hồ sơ hư cấu `profile-A`, schema 1 và `garden-legacy`; các số, mã vật phẩm và checkpoint cụ thể được chốt ở mục 5.2. Sản phẩm bàn giao là toàn bộ chương trình Node.js ở mục 6, kết quả schema 3 cùng trace ở mục 6.3, và kho bộ nhớ cho phép chuẩn bị/commit có điều kiện. Chạy chương trình phải giữ 42 điểm, gộp đúng hai bí danh cà rốt thành 5, giữ 1 bình tưới, đổi 12 giây thành 12.000 ms và không sửa nguồn; nhánh writer xen giữa phải giữ tiến trình mới 43 điểm thay vì ghi lùi về 42.

Ca có các cổng từ chối thực sự, không chỉ đường thành công: mã `seed` mơ hồ, vật phẩm bị loại, số lượng vượt giới hạn, checkpoint `dock` chưa có chính sách và token nguồn đã cũ đều dừng trước công bố. Sáu lựa chọn thiết kế ở mục 5.3 giải thích vì sao các cổng này là một phần của sản phẩm, không phải lỗi bị che bằng giá trị mặc định. Các phép kiểm tra chỉ áp dụng cho DTO và kho bộ nhớ đã khai báo; không phải cam kết về byte nguồn hay độ bền lưu trữ.

### 5.1. Ba hợp đồng dữ liệu

Bảng dưới là toàn bộ phạm vi có chủ đích của ca thực hành.

| Version | Biểu diễn quan trọng | Danh mục nội dung |
|---|---|---|
| 1 | score; bag gồm legacyId và count; checkpoint; finished; playedSeconds | garden-legacy |
| 2 | progress gồm score và finished; bag gồm itemId và qty; location; playedSeconds | garden-catalog-1 |
| 3 | progress gồm score và clearedLevelIds; inventory; location; playTimeMs | garden-catalog-2 |

Cả ba giữ format, profileId, revision. Không version nào lưu đường dẫn scene, tên node runtime hay nội dung hiển thị tiếng Việt làm ID tiến trình.

Version 1 là món nợ kỹ thuật được đóng khung: mã vật phẩm legacy không phải tên hiển thị, nhưng một mã quá chung là seed chưa chỉ ra loại hạt. Bảng chuyển cho mã này có hai ứng viên. Đó là một nguồn hợp lệ theo validator cũ nhưng không thể tự chuyển không mất nghĩa.

Bảng ánh xạ có thể chuyển tự động:

| legacyId | ID ổn định ở version 2 và 3 | Ý nghĩa chính sách |
|---|---|---|
| carrot_packet | item.seed.carrot | Mã gốc của hạt cà rốt |
| carrot_old | item.seed.carrot | Bí danh cũ, được gộp có kiểm tra |
| bean_packet | item.seed.bean | Hạt đậu |
| watering_can | item.tool.can | Một bình tưới, số lượng bắt buộc bằng 1 |
| old_compost | item.compost.legacy ở v2 | Nội dung bị loại ở v3, không tự bù |
| seed | Hai loại hạt khả dĩ | Từ chối AMBIGUOUS_ITEM |

Giới hạn của ca:

- số điểm nguyên từ 0 đến 1.000.000;
- số giây đã chơi nguyên từ 0 đến 1.000.000;
- số lượng mỗi stack từ 1 đến 999;
- tối đa 16 dòng nguồn;
- bình tưới chỉ có số lượng 1;
- một màn level.greenhouse;
- hai checkpoint hiện hành cp.entry, cp.bench;
- cp.old-dock là địa điểm cũ hợp lệ nhưng chưa có phương án di chuyển sang bản hiện hành;
- hồ sơ hư cấu có dạng profile-A đến profile-Z.

Đây là giới hạn thiết kế của bài, không phải giới hạn chuẩn của Node, JSON hay engine. Bản thật phải đặt giới hạn dựa trên dữ liệu và nền tảng của mình, rồi kiểm thử đúng giới hạn đó.

### 5.2. Đầu vào cụ thể

Nguồn mẫu có:

- profileId = profile-A, revision = 7;
- 42 điểm;
- 3 gói cà rốt mã carrot_packet;
- 2 gói cà rốt mã bí danh carrot_old;
- 1 bình tưới;
- checkpoint bench;
- đã hoàn thành nhà kính;
- 12 giây đã chơi.

Kết quả mong đợi:

- vẫn đúng hồ sơ, revision và 42 điểm;
- hạt cà rốt thành một stack số lượng 5, bình tưới vẫn 1;
- location gồm levelId là level.greenhouse, checkpointId là cp.bench;
- clearedLevelIds chỉ chứa level.greenhouse;
- playTimeMs = 12000;
- trace gồm hai bước 1->2, 2->3;
- object nguồn không thay đổi.

Không có số ngẫu nhiên, thời gian hiện tại, phần thưởng mới hay checkpoint mặc định được thêm vào đường chuyển.

### 5.3. Vì sao chọn các quyết định này?

**Gộp bí danh theo ID có phiên bản.** Hai mã cà rốt được tài liệu hóa là cùng một loại. Vì vậy phép cộng 3 + 2 có căn cứ. Không áp dụng phép gộp ấy cho seed, vốn có hai nghĩa có thể đúng.

**Giữ revision tiến trình, tăng generation kho.** Dữ liệu không ghi nhận hành động chơi mới. Mô hình vẫn cần nhận ra head đã thay để loại kế hoạch cũ.

**Từ chối checkpoint bị loại.** Bài chưa định nghĩa điểm hồi phục thay thế, nên đưa về cp.entry sẽ là tự bịa chính sách. Giữ nguồn tốt hơn là tạo một bản lưu tải được nhưng không có căn cứ về vị trí.

**Đổi giây sang mili giây trong miền số hữu hạn.** Nguồn chỉ có giây nguyên. Kết quả bảo toàn độ chính xác có sẵn, không giả vờ khôi phục phần dưới một giây mà bản cũ chưa từng ghi lại.

**Kiểm tra output từng bước.** Nếu bước 1 tạo version 3 hoặc bước 2 tăng điểm, chuỗi dừng trước khi công bố, dù object có vẻ gần giống kết quả mong muốn.

**Không dùng chuyển ngược làm nút hoàn tác.** Từ clearedLevelIds hiện hành về finished cũ có thể mất khả năng biểu diễn màn mới khi trò chơi mở rộng. Bản nguồn được giữ riêng; đó mới là điểm khôi phục có thể đối chiếu của lần chuyển này.

## 6. Chương trình tự chứa: chuyển trên bản sao, công bố có điều kiện

### 6.1. Cách chạy và phạm vi

Lưu riêng khối JavaScript bên dưới thành một tệp học tập, chẳng hạn migration-demo.cjs, rồi chạy bằng Node.js có structuredClone. Không trỏ ví dụ đến thư mục lưu thật. Chương trình không gọi API filesystem.

Nó gồm bốn lớp:

1. Validator cho ba version.
2. Hai hàm chuyển oneToTwo, twoToThree.
3. Hàm migrate kiểm tra chuỗi và bất biến.
4. Kho bộ nhớ makeStore, dàn dựng bản sao nguồn và đích trước một phép thay tham chiếu đồng bộ.

Bộ kiểm thử cuối chương trình chạy trên dữ liệu tự tạo. Nó không cần save của người chơi.

**Ranh giới parser:** hàm nhận DTO plain-data đã được tạo/đọc qua một parser có hợp đồng riêng. Trong demo, DTO và JSON round-trip đều do chương trình tạo, không có tên property trùng. Bộ tải production từ byte ngoài phải kiểm tra dung lượng, encoding, độ sâu, property trùng và quy tắc số trước ranh giới này. JSON.parse đơn lẻ không đủ để phát hiện tên property trùng đã bị ghi đè trong lúc parse.

**Ranh giới lưu bền:** một phép thay tham chiếu JS không tương đương ghi nguyên tử trên đĩa hay cloud. Demo chỉ chứng minh trạng thái mà các phương thức đồng bộ của kho quan sát được. Mô hình không giả lập mất điện, buffer của hệ điều hành, disk full, API cloud, tiến trình khác hay runtime callback của engine.

### 6.2. Mã đầy đủ

```javascript
"use strict";

// node >= 18; no filesystem, network, engine, or real save is accessed.
const assert = require("node:assert/strict");
const FORMAT = "little-garden-save";
const LATEST = 3;
const MAX_SCORE = 1_000_000;
const MAX_SECONDS = 1_000_000;
const MAX_QTY = 999;
const C1 = "garden-catalog-1";
const C2 = "garden-catalog-2";
const ITEMS_1 = new Set([
  "item.seed.carrot", "item.seed.bean", "item.tool.can", "item.compost.legacy"
]);
const ITEMS_2 = new Set([
  "item.seed.carrot", "item.seed.bean", "item.tool.can"
]);
const CHECKPOINTS_1 = new Set(["cp.entry", "cp.bench", "cp.old-dock"]);
const CHECKPOINTS_2 = new Set(["cp.entry", "cp.bench"]);
const LEGACY = new Map([
  ["carrot_packet", ["item.seed.carrot"]],
  ["carrot_old", ["item.seed.carrot"]],
  ["bean_packet", ["item.seed.bean"]],
  ["watering_can", ["item.tool.can"]],
  ["old_compost", ["item.compost.legacy"]],
  ["seed", ["item.seed.carrot", "item.seed.bean"]]
]);
const CHECKPOINT_ALIAS = new Map([
  ["entry", "cp.entry"], ["bench", "cp.bench"], ["dock", "cp.old-dock"]
]);

function need(ok, code) { if (!ok) throw new Error(code); }
const copy = x => structuredClone(x);
const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;

function exact(o, names) {
  need(o !== null && typeof o === "object" && !Array.isArray(o), "OBJECT");
  const proto = Object.getPrototypeOf(o);
  need(proto === Object.prototype || proto === null, "PLAIN_DATA_ONLY");
  const keys = Reflect.ownKeys(o);
  need(keys.every(k => typeof k === "string"), "STRING_KEYS");
  need(keys.length === names.length &&
       names.every(k => Object.hasOwn(o, k)), "FIELDS");
  for (const k of keys) {
    const d = Object.getOwnPropertyDescriptor(o, k);
    need(Object.hasOwn(d, "value") && d.enumerable, "DATA_FIELDS_ONLY");
  }
}

function array(a, max) {
  need(Array.isArray(a) && a.length <= max, "ARRAY_LIMIT");
  const keys = Object.keys(a);
  need(keys.length === a.length &&
       keys.every((k, i) => k === String(i)), "DENSE_ARRAY");
  for (let i = 0; i < a.length; i++) {
    need(Object.hasOwn(Object.getOwnPropertyDescriptor(a, String(i)),
                       "value"), "ARRAY_DATA_ONLY");
  }
}

function int(n, max) {
  need(Number.isSafeInteger(n) && n >= 0 && n <= max, "INTEGER_RANGE");
}

function header(d, v, fields, content) {
  exact(d, fields);
  need(d.format === FORMAT && d.schemaVersion === v, "HEADER");
  need(d.contentVersion === content, "CONTENT_VERSION");
  need(typeof d.profileId === "string" &&
       /^profile-[A-Z]$/.test(d.profileId), "PROFILE_ID");
  int(d.revision, 1_000_000);
}

function rows(a, catalog, sorted = false) {
  array(a, 16);
  const seen = new Set();
  let last = "";
  for (const r of a) {
    exact(r, ["itemId", "qty"]);
    need(catalog.has(r.itemId) && !seen.has(r.itemId), "ITEM_ID_OR_DUPLICATE");
    int(r.qty, MAX_QTY);
    need(r.qty >= 1, "POSITIVE_QTY");
    need(r.itemId !== "item.tool.can" || r.qty === 1, "TOOL_COUNT");
    need(!sorted || cmp(last, r.itemId) < 0, "ITEM_ORDER");
    seen.add(r.itemId);
    last = r.itemId;
  }
}

function location(o, checkpoints) {
  exact(o, ["levelId", "checkpointId"]);
  need(o.levelId === "level.greenhouse" &&
       checkpoints.has(o.checkpointId), "LOCATION_ID");
}

function validate(d) {
  need(d !== null && typeof d === "object", "OBJECT");
  need(Number.isSafeInteger(d.schemaVersion), "VERSION_INTEGER");
  const v = d.schemaVersion;
  need(v <= LATEST, "NEWER_SCHEMA");
  need(v >= 1, "UNSUPPORTED_SCHEMA");
  if (v === 1) {
    header(d, 1, [
      "format", "schemaVersion", "contentVersion", "profileId", "revision",
      "score", "bag", "checkpoint", "finished", "playedSeconds"
    ], "garden-legacy");
    int(d.score, MAX_SCORE);
    int(d.playedSeconds, MAX_SECONDS);
    need(typeof d.finished === "boolean", "BOOLEAN");
    need(CHECKPOINT_ALIAS.has(d.checkpoint), "LEGACY_CHECKPOINT");
    array(d.bag, 16);
    const seen = new Set();
    for (const r of d.bag) {
      exact(r, ["legacyId", "count"]);
      need(LEGACY.has(r.legacyId) && !seen.has(r.legacyId), "LEGACY_ID");
      int(r.count, MAX_QTY);
      need(r.count >= 1, "POSITIVE_QTY");
      // A source format can be valid yet not migrate without a decision.
      seen.add(r.legacyId);
    }
  } else if (v === 2) {
    header(d, 2, [
      "format", "schemaVersion", "contentVersion", "profileId", "revision",
      "progress", "bag", "location", "playedSeconds"
    ], C1);
    exact(d.progress, ["score", "finished"]);
    int(d.progress.score, MAX_SCORE);
    need(typeof d.progress.finished === "boolean", "BOOLEAN");
    int(d.playedSeconds, MAX_SECONDS);
    rows(d.bag, ITEMS_1);
    location(d.location, CHECKPOINTS_1);
  } else {
    header(d, 3, [
      "format", "schemaVersion", "contentVersion", "profileId", "revision",
      "progress", "inventory", "location", "playTimeMs"
    ], C2);
    exact(d.progress, ["score", "clearedLevelIds"]);
    int(d.progress.score, MAX_SCORE);
    array(d.progress.clearedLevelIds, 1);
    need(d.progress.clearedLevelIds.every(x => x === "level.greenhouse"),
         "CLEARED_LEVEL");
    rows(d.inventory, ITEMS_2, true);
    location(d.location, CHECKPOINTS_2);
    int(d.playTimeMs, MAX_SECONDS * 1000);
  }
  return d;
}

function resolveLegacy(id) {
  const candidates = LEGACY.get(id);
  need(candidates && candidates.length === 1, "AMBIGUOUS_ITEM");
  return candidates[0];
}

function normalizeLegacy(bag) {
  const totals = new Map();
  for (const r of bag) {
    const id = resolveLegacy(r.legacyId);
    const qty = (totals.get(id) || 0) + r.count;
    need(Number.isSafeInteger(qty) && qty <= MAX_QTY, "MERGE_OVERFLOW");
    need(id !== "item.tool.can" || qty === 1, "TOOL_COUNT");
    totals.set(id, qty);
  }
  return [...totals].sort((a, b) => cmp(a[0], b[0]))
    .map(([itemId, qty]) => ({ itemId, qty }));
}

function oneToTwo(d) {
  return {
    format: FORMAT, schemaVersion: 2, contentVersion: C1,
    profileId: d.profileId, revision: d.revision,
    progress: { score: d.score, finished: d.finished },
    bag: normalizeLegacy(d.bag),
    location: {
      levelId: "level.greenhouse",
      checkpointId: CHECKPOINT_ALIAS.get(d.checkpoint)
    },
    playedSeconds: d.playedSeconds
  };
}

function twoToThree(d) {
  need(d.bag.every(r => ITEMS_2.has(r.itemId)), "RETIRED_ITEM");
  need(CHECKPOINTS_2.has(d.location.checkpointId), "LOCATION_REVIEW");
  return {
    format: FORMAT, schemaVersion: 3, contentVersion: C2,
    profileId: d.profileId, revision: d.revision,
    progress: {
      score: d.progress.score,
      clearedLevelIds: d.progress.finished ? ["level.greenhouse"] : []
    },
    inventory: copy(d.bag).sort((a, b) => cmp(a.itemId, b.itemId)),
    location: copy(d.location),
    playTimeMs: d.playedSeconds * 1000
  };
}

const STEPS = new Map([[1, oneToTwo], [2, twoToThree]]);

// Only semantic invariants declared for this toy world are compared.
// This is not a general proof that all game data have been preserved.
function meaning(d) {
  validate(d);
  const v = d.schemaVersion;
  const inv = v === 1 ? normalizeLegacy(d.bag)
    : copy(v === 2 ? d.bag : d.inventory)
      .sort((a, b) => cmp(a.itemId, b.itemId));
  return {
    profileId: d.profileId, revision: d.revision,
    score: v === 1 ? d.score : d.progress.score,
    finished: v === 1 ? d.finished : v === 2 ? d.progress.finished
      : d.progress.clearedLevelIds.includes("level.greenhouse"),
    inventory: inv,
    location: v === 1 ? {
      levelId: "level.greenhouse",
      checkpointId: CHECKPOINT_ALIAS.get(d.checkpoint)
    } : copy(d.location),
    playTimeMs: v < 3 ? d.playedSeconds * 1000 : d.playTimeMs
  };
}

function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

function migrate(input, steps = STEPS) {
  validate(input);
  const original = copy(input);
  const expected = meaning(original);
  let out = copy(original);
  const trace = [];
  for (let count = 0; out.schemaVersion < LATEST; count++) {
    need(count < LATEST - 1, "STEP_LIMIT");
    const from = out.schemaVersion;
    const fn = steps.get(from);
    need(typeof fn === "function", "MISSING_STEP");
    const next = fn(copy(out));
    need(next !== null && typeof next === "object" &&
         next.schemaVersion === from + 1, "STEP_VERSION");
    validate(next);
    need(same(expected, meaning(next)), "SEMANTIC_DRIFT");
    trace.push(from + "->" + next.schemaVersion);
    out = copy(next);
  }
  validate(out);
  need(same(expected, meaning(out)), "SEMANTIC_DRIFT");
  need(same(input, original), "SOURCE_MUTATED");
  return {
    value: out,
    trace,
    status: original.schemaVersion === LATEST ? "UNCHANGED" : "MIGRATED"
  };
}

function freezeDeep(x) {
  if (x !== null && typeof x === "object") {
    for (const value of Object.values(x)) freezeDeep(value);
    Object.freeze(x);
  }
  return x;
}

// A single-thread, in-memory publication model, NOT a disk transaction.
function makeStore(initial) {
  validate(initial);
  const profileId = initial.profileId;
  let state = freezeDeep({
    generation: 0, head: copy(initial), backups: []
  });
  const plans = new WeakMap();
  const faults = new Set([
    "none", "afterMigration", "afterBackup", "afterReadback", "beforeSwap"
  ]);
  function read() { return copy(state); }
  function prepare() {
    const observed = state;
    const migrated = migrate(observed.head);
    const token = freezeDeep({
      from: observed.head.schemaVersion, to: LATEST,
      action: migrated.status, steps: [...migrated.trace]
    });
    plans.set(token, {
      generation: observed.generation,
      source: copy(observed.head),
      candidate: copy(migrated.value),
      result: null
    });
    return token;
  }
  function commit(token, fault = "none") {
    need(faults.has(fault), "FAULT_POINT");
    const p = plans.get(token);
    need(p, "UNKNOWN_PLAN");
    if (p.result) return copy({
      status: "REPLAY", committedGeneration: p.result.generation
    });
    need(state.generation === p.generation &&
         same(state.head, p.source), "STALE_SOURCE");
    const fail = at => need(fault !== at, "SIMULATED_" + at);
    fail("afterMigration");
    validate(p.candidate);
    need(p.candidate.profileId === profileId &&
         same(meaning(p.source), meaning(p.candidate)), "SEMANTIC_DRIFT");

    if (token.action === "UNCHANGED") {
      p.result = { generation: state.generation };
      return { status: "UNCHANGED", generation: state.generation };
    }

    // Stage all changes without touching the published object.
    need(state.backups.length < 3, "BACKUP_CAPACITY");
    const backups = [
      ...copy(state.backups),
      { generation: p.generation, snapshot: copy(p.source) }
    ];
    fail("afterBackup");
    // Simulate encode/decode for this generated, duplicate-free JSON DTO.
    const candidate = JSON.parse(JSON.stringify(p.candidate));
    validate(candidate);
    need(same(candidate, p.candidate), "READBACK_MISMATCH");
    fail("afterReadback");
    const next = freezeDeep({
      generation: state.generation + 1, head: candidate, backups
    });
    fail("beforeSwap");
    state = next; // One synchronous publication point in this model.
    p.result = { generation: next.generation };
    return {
      status: "MIGRATED", generation: next.generation,
      backupGeneration: p.generation
    };
  }
  function simulateConcurrentWrite(snapshot, expectedGeneration) {
    validate(snapshot);
    need(snapshot.profileId === profileId, "PROFILE_MISMATCH");
    need(state.generation === expectedGeneration, "STALE_WRITER");
    state = freezeDeep({
      generation: state.generation + 1,
      head: copy(snapshot), backups: copy(state.backups)
    });
  }
  return Object.freeze({ read, prepare, commit, simulateConcurrentWrite });
}

let checks = 0;
function ok(value, label) { checks++; assert.ok(value, label); }
function eq(a, b, label) { checks++; assert.deepStrictEqual(a, b, label); }
function rejects(fn, code) {
  checks++;
  assert.throws(fn, e => e instanceof Error && e.message === code);
}

function source1() {
  return {
    format: FORMAT, schemaVersion: 1, contentVersion: "garden-legacy",
    profileId: "profile-A", revision: 7, score: 42,
    bag: [
      { legacyId: "carrot_packet", count: 3 },
      { legacyId: "carrot_old", count: 2 },
      { legacyId: "watering_can", count: 1 }
    ],
    checkpoint: "bench", finished: true, playedSeconds: 12
  };
}

const sample = source1();
const before = copy(sample);
const migrated = migrate(sample);
eq(sample, before, "source remains exact");
eq(migrated.trace, ["1->2", "2->3"]);
eq(migrated.value.inventory, [
  { itemId: "item.seed.carrot", qty: 5 },
  { itemId: "item.tool.can", qty: 1 }
]);
eq(migrated.value.playTimeMs, 12_000);
eq(migrated.value.progress.clearedLevelIds, ["level.greenhouse"]);
eq(migrate(migrated.value).status, "UNCHANGED");
eq(migrate(migrated.value).value, migrated.value);

for (let n = 1; n <= 250; n++) {
  const x = source1();
  x.score = n * 17;
  x.playedSeconds = n * 3;
  x.finished = n % 2 === 0;
  x.bag = [
    { legacyId: "carrot_packet", count: n },
    { legacyId: "carrot_old", count: 1 },
    { legacyId: "bean_packet", count: 251 - n }
  ];
  const saved = copy(x);
  const a = migrate(x);
  const b = migrate(oneToTwo(x));
  eq(x, saved);
  eq(a.value, b.value);
  eq(a.value.inventory[0].itemId, "item.seed.bean");
  eq(a.value.inventory[1].qty, n + 1);
  eq(a.value.playTimeMs, n * 3000);
  eq(meaning(a.value), meaning(x));
  eq(migrate(a.value).value, a.value);
}

let bad = source1(); bad.schemaVersion = 4;
rejects(() => migrate(bad), "NEWER_SCHEMA");
bad = source1(); bad.contentVersion = "wrong";
rejects(() => migrate(bad), "CONTENT_VERSION");
bad = source1(); bad.bag = [{ legacyId: "seed", count: 1 }];
rejects(() => migrate(bad), "AMBIGUOUS_ITEM");
bad = source1(); bad.bag = [{ legacyId: "old_compost", count: 1 }];
rejects(() => migrate(bad), "RETIRED_ITEM");
bad = source1(); bad.checkpoint = "dock";
rejects(() => migrate(bad), "LOCATION_REVIEW");
bad = source1(); bad.bag[0].count = 998;
rejects(() => migrate(bad), "MERGE_OVERFLOW");
bad = source1(); bad.score = -1;
rejects(() => migrate(bad), "INTEGER_RANGE");
bad = source1(); bad.extra = "do not silently discard";
rejects(() => migrate(bad), "FIELDS");
bad = source1(); bad.bag.push(copy(bad.bag[0]));
rejects(() => migrate(bad), "LEGACY_ID");
rejects(() => migrate(source1(), new Map([[1, oneToTwo]])), "MISSING_STEP");
rejects(() => migrate(source1(), new Map([
  [1, d => ({ ...oneToTwo(d), schemaVersion: 3 })],
  [2, twoToThree]
])), "STEP_VERSION");
rejects(() => migrate(source1(), new Map([
  [1, oneToTwo],
  [2, d => {
    const x = twoToThree(d);
    x.progress.score++;
    return x;
  }]
])), "SEMANTIC_DRIFT");

for (const point of [
  "afterMigration", "afterBackup", "afterReadback", "beforeSwap"
]) {
  const store = makeStore(source1());
  const original = store.read();
  const plan = store.prepare();
  rejects(() => store.commit(plan, point), "SIMULATED_" + point);
  eq(store.read(), original, "failed stage changes no published state");
  eq(store.commit(plan).status, "MIGRATED", "retry same prepared plan");
  eq(store.read().backups[0].snapshot, original.head);
  eq(store.read().head, migrated.value);
  eq(store.commit(plan), { status: "REPLAY", committedGeneration: 1 });
}

const store = makeStore(source1());
const stale = store.prepare();
const newer = source1(); newer.score = 43; newer.revision = 8;
store.simulateConcurrentWrite(newer, 0);
const newerRead = store.read();
rejects(() => store.commit(stale), "STALE_SOURCE");
eq(store.read(), newerRead, "never overwrite concurrent game progress");
const plan = store.prepare();
eq(store.commit(plan), {
  status: "MIGRATED", generation: 2, backupGeneration: 1
});
eq(store.read().head.progress.score, 43);
eq(store.read().backups[0].snapshot, newer);
const noOp = store.prepare();
eq(store.commit(noOp), { status: "UNCHANGED", generation: 2 });
eq(store.read().backups.length, 1);
const detached = store.read(); detached.head.progress.score = 0;
eq(store.read().head.progress.score, 43, "read returns detached DTO");
rejects(() => store.commit({ ...plan }), "UNKNOWN_PLAN");
ok(Object.isFrozen(plan));
eq(store.read().head.schemaVersion, 3);

console.log(JSON.stringify({
  checks,
  trace: migrated.trace,
  sample: migrated.value,
  concurrency: {
    generation: store.read().generation,
    score: store.read().head.progress.score,
    backups: store.read().backups.length
  }
}, null, 2));

```


### 6.3. Kết quả mẫu đã kiểm tra

Chương trình kết thúc với kết quả sau. Số checks là số lần gọi helper kiểm thử trong chính khối chương trình, không phải số loại dữ liệu mà một game production đã được chứng minh hỗ trợ.

```json
{
  "checks": 1804,
  "trace": ["1->2", "2->3"],
  "sample": {
    "format": "little-garden-save",
    "schemaVersion": 3,
    "contentVersion": "garden-catalog-2",
    "profileId": "profile-A",
    "revision": 7,
    "progress": {
      "score": 42,
      "clearedLevelIds": ["level.greenhouse"]
    },
    "inventory": [
      {"itemId": "item.seed.carrot", "qty": 5},
      {"itemId": "item.tool.can", "qty": 1}
    ],
    "location": {
      "levelId": "level.greenhouse",
      "checkpointId": "cp.bench"
    },
    "playTimeMs": 12000
  },
  "concurrency": {
    "generation": 2,
    "score": 43,
    "backups": 1
  }
}
```

Phần concurrency không dùng chính nguồn 42 điểm làm kết quả cuối. Nó cố tình tạo một lần ghi xen giữa lên 43 điểm, revision 8, rồi chứng minh kế hoạch lập trước lần ghi ấy không được ghi đè tiến trình mới.

### 6.4. Đọc code theo các ranh giới

**Validator nguồn không phải migrator.** validate chấp nhận seed ở version 1 vì schema cũ cho phép mã đó. resolveLegacy từ chối vì có hai đích. Đây là khác biệt giữa “đúng hợp đồng cũ” và “đủ thông tin để chuyển”.

**Field lạ không bị bỏ qua im lặng.** exact yêu cầu đúng tập field ở mỗi object trong miền DTO. Thêm một field extra gây FIELDS. Với game có extension do mod hoặc DLC, chính sách phải khác: dành namespace, version và quy tắc bảo tồn cụ thể. Nới validator bằng cách bỏ qua mọi field lạ không tự tạo ra khả năng tương thích.

**Hợp đồng kiểu và hợp đồng quan hệ khác nhau.** Một số lượng có thể là số nguyên dương nhưng vẫn không hợp lệ với item.tool.can. Một ID checkpoint có thể đúng kiểu chuỗi nhưng thuộc danh mục không còn được hỗ trợ. Validator của bài kiểm tra cả hai mức ở phạm vi nhỏ của ca.

**Thứ tự inventory là quy tắc nội bộ.** Version 3 yêu cầu sắp xếp theo so sánh chuỗi xác định của code, giúp so sánh fixture dễ hơn. Đây không phải quy tắc JSON chuẩn hay phép canonical hóa tổng quát. same dùng JSON.stringify cho những DTO đã được tạo theo cùng thứ tự field, không được quảng cáo như phép so sánh mọi JSON có cùng nghĩa hoặc chuẩn JCS.

**Mỗi bước nhận một bản sao.** Dù bước thử nghiệm có sửa tham số của nó, object nguồn được giao cho migrate không nên bị ảnh hưởng. Các output vẫn phải qua validate và meaning. Tuy vậy, pipeline không thể tự phát hiện mọi lỗi mà hai hàm kiểm tra cùng quên; cần fixture độc lập và review chính sách.

**Không cố tạo output cho mọi input.** NEWER_SCHEMA, CONTENT_VERSION, RETIRED_ITEM, LOCATION_REVIEW, MISSING_STEP là các tình huống khác nhau. Chúng đều không được biến thành “tạo hồ sơ mới”. Người chơi có thể mất rất nhiều tiến trình nếu một lỗi tương thích bị nhầm thành lần chơi đầu tiên.

## 7. Từ hàm chuyển đến giao dịch công bố

### 7.1. Dàn dựng không phải đã lưu

Trong makeStore có ba mốc:

| Mốc | Điều đã có | Điều chưa được phép kết luận |
|---|---|---|
| prepare hoàn tất | Candidate và trace hợp lệ trong bộ nhớ | Chưa thay head, chưa có save mới công bố |
| Stage backup và đọc lại candidate | Bản sao DTO nguồn và candidate có thể đối chiếu | Chưa chứng minh ghi bền trên thiết bị |
| state = next | Head, generation và danh sách backup được công bố cùng nhau trong mô hình | Chưa có giao dịch filesystem/cloud thật |

Đừng hiển thị “đã nâng cấp bản lưu” ngay khi hàm chuyển trả về. Nếu bước ghi, đọc lại hoặc so sánh token thất bại, người chơi vẫn đang dùng head cũ.

Tại fault afterBackup trong demo, backup chỉ mới nằm trong cấu trúc dàn dựng. Kho công bố chưa thay đổi, nên đọc kho vẫn thấy cả head và danh sách backup như trước. Điều đó là chủ đích. Nó không mô phỏng một backup file đã ghi ra đĩa rồi bị xóa sau lỗi.

Trong hệ thống thật, thường cần giữ nguyên **byte nguồn** trước khi thay thế durable head. Bản copy DTO của bài bảo toàn giá trị plain-data, không bảo toàn encoding, whitespace, tên property trùng đã parse hay raw byte của tệp đầu vào. Nếu muốn có bản khôi phục phục vụ hỗ trợ kỹ thuật, hãy nói rõ mình lưu byte nguồn, DTO đã parse hay cả hai, và bảo vệ quyền riêng tư tương ứng.

### 7.2. Kế hoạch cũ không được ghi đè tiến trình mới

Xét chuỗi:

1. Kho đang generation 0, score 42.
2. Lập kế hoạch P dựa trên generation 0.
3. Một hệ thống khác ghi score 43, revision 8; kho lên generation 1.
4. P yêu cầu commit.

Nếu P chỉ kiểm tra schemaVersion vẫn là 1, nó sẽ ghi lại score 42. Version mô tả hình dạng, không phải bằng chứng rằng nguồn chưa thay.

Demo so cả generation và bản head nguồn. P bị STALE_SOURCE. Sau đó lập kế hoạch mới từ head 43 điểm, chuyển và công bố generation 2. Backup giữ chính nguồn 43 điểm, không phải bản 42 điểm đã cũ.

Đây là mô hình so-sánh-rồi-thay trong một lượt gọi đồng bộ. Nó không mở rộng thành khóa liên tiến trình hoặc cloud compare-and-swap chỉ nhờ đặt tên generation. Khi bộ ghi là async, token phải được backend kiểm tra tại chính thao tác commit có quyền quyết định, không phải chỉ kiểm tra trong UI trước await.

Một lỗi điển hình:

- client đọc generation 5;
- kiểm tra thấy vẫn là 5;
- await một thao tác không giữ khóa;
- client ghi mà không có điều kiện;
- một writer khác đã công bố generation 6 trong khoảng chờ.

Kiểm tra phía trước không đủ. Điểm so sánh phải gắn với thao tác công bố thực tế hoặc có cơ chế loại writer cạnh tranh theo hợp đồng backend.

### 7.3. Chạy lại có hai nghĩa khác nhau

**Chạy lại migrate trên bản hiện hành:** trả UNCHANGED, trace rỗng, không nhân đôi vật phẩm hay thời gian.

**Gửi lại commit của cùng plan đã thành công:** trả REPLAY với committedGeneration cũ. Đây là biên nhận rằng plan từng hoàn tất, không phải lời khẳng định head hiện tại vẫn ở generation ấy.

Ví dụ một plan đã commit ở generation 1; sau đó game chơi tiếp và lên generation 2. Retry plan vẫn trả committedGeneration bằng 1. UI muốn hiển thị tiến trình hiện tại phải đọc head mới, không render snapshot cũ từ biên nhận như thể đó là trạng thái live.

Mô hình dùng WeakMap để gắn dữ liệu riêng vào token, không dùng một object tùy ý do caller tạo làm quyền commit. Điều này hỗ trợ ownership và chống sửa nhầm trong chương trình, không phải một cơ chế xác thực tài khoản qua mạng. Token chỉ sống trong tiến trình; khởi động lại không khôi phục được receipt.

### 7.4. Rollback ứng dụng và rollback dữ liệu là hai kế hoạch

Nếu đã phát hành schema 3 và người chơi tạo tiến trình chỉ schema 3 biểu diễn được, chạy lại build chỉ hiểu schema 2 có thể không tải được. Không nên giải quyết bằng cách giảm schemaVersion từ 3 xuống 2.

Các lựa chọn cần thiết kế trước:

- trì hoãn ghi format mới đến một mốc phát hành thích hợp;
- giữ một khoảng tương thích có chủ đích;
- phân tách slot/namespace theo nhánh không tương thích;
- phát hành công cụ chuyển ngược với chính sách mất dữ liệu rõ ràng, nếu có thể;
- giữ backup và nói rõ backup là tiến trình tại thời điểm nào;
- sửa nóng bộ đọc thay vì ép người chơi dùng build cũ.

Khôi phục backup trước migration có thể khôi phục được trạng thái cũ nhưng đồng thời mất phiên chơi diễn ra sau migration. Không gọi đó là rollback “không mất gì” nếu chưa so thời điểm và phạm vi dữ liệu.

Hướng dẫn EF Core nhấn mạnh việc xem xét và kiểm thử migration trước khi áp dụng; một thay đổi tưởng là đổi tên có thể bị tạo thành thao tác làm mất dữ liệu. Ta mượn nguyên tắc review đó cho save, không dùng lệnh database của tài liệu để sửa hồ sơ game. [Microsoft: Applying Migrations](https://learn.microsoft.com/en-us/ef/core/managing-schemas/migrations/applying).

## 8. Những thay đổi cần chính sách riêng ngoài demo

### 8.1. Vật phẩm bị loại và bù tài nguyên

Giả sử item.compost.legacy không còn trong game. Có ít nhất bốn chính sách khả dĩ:

1. Giữ nó dưới dạng vật phẩm legacy không sử dụng được nhưng còn hiển thị.
2. Chuyển sang một vật phẩm kế thừa có tỷ lệ cụ thể.
3. Bù bằng một loại tài nguyên với tỷ lệ, giới hạn và receipt riêng.
4. Từ chối tự chuyển cho đến khi có chính sách.

Demo chọn 4. Nếu chuyển sang 2 hoặc 3, cần bổ sung bất biến mới, ví dụ giá trị chuyển theo bảng đã chốt, số lượng đầu ra không tràn, receipt không áp dụng hai lần và phần dư được giữ theo quy tắc.

Đừng để chính code tự quyết định “món nào gần nhất”. Một bảng ánh xạ từ ID này sang ID kia là một phần dữ liệu phát hành, có version và test như mã nguồn.

Nếu một stack 900 cộng với stack 200 vượt max 999, cắt xuống 999 làm mất 101 đơn vị. Có thể tách thành nhiều stack nếu schema đích cho phép nhiều instance stack, hoặc dùng overflow storage theo thiết kế. Trong demo, một ID chỉ có một dòng, nên từ chối MERGE_OVERFLOW là phản hồi trung thực.

### 8.2. Instance ID không giống definition ID

Ví dụ chỉ có stack theo loại, trừ bình tưới duy nhất. Nếu game có hai bình cùng loại nhưng khác độ bền hoặc trang trí:

- itemId mô tả loại;
- instanceId mô tả món cụ thể;
- equipmentSlot tham chiếu instanceId;
- worldPickupId mô tả đối tượng ngoài thế giới đã nhặt.

Migration không được tạo một instanceId mới mỗi lần chạy. Cần ánh xạ xác định hoặc lưu bảng chuyển từ ID cũ đủ đặc trưng. Dùng vị trí array làm ID chỉ an toàn nếu version nguồn có quy tắc thứ tự bất biến thật sự; nếu array đã được sắp theo tên ở build khác, ánh xạ có thể gán nhầm món được trang bị.

Nếu dữ liệu nguồn không còn cách phân biệt hai instance, phải thừa nhận mất thông tin. Một hàm hash không thể khôi phục thông tin chưa từng lưu.

### 8.3. Checkpoint và tính có thể tiếp tục

Một snapshot có vị trí checkpoint hợp lệ vẫn có thể không chơi tiếp được:

- chìa khóa bị reset nhưng cửa vẫn khóa;
- thang đã biến mất nhưng nhân vật ở phía bên kia;
- nhiệm vụ đánh dấu hoàn tất nhưng phần thưởng cần cho đường ra chưa được cấp;
- vật phẩm vẫn ở túi và cũng xuất hiện lại ngoài thế giới;
- checkpoint nằm trong phòng có cổng một chiều nhưng không có trạng thái mở cổng đi kèm.

Tính nhất quán phải xem ít nhất bộ ba **vị trí, thế giới, vật phẩm/tiến trình**. Nếu cả ba không thể khôi phục cùng nhau, đừng công bố một phần rồi mong engine tự sửa.

Đối với một câu đố trừu tượng, có thể kiểm tra từ trạng thái restored xem có đường đến đích hoặc đường hồi phục được định nghĩa hay không. Với engine, còn phải kiểm tra collider, spawn clearance, logic tương tác, nội dung đã nạp và các hệ thống runtime. Kiểm tra đồ thị không chứng minh nhân vật thực sự đứng được ở vị trí đó.

Khi checkpoint cũ bị xóa, một fallback an toàn phải được mô tả đầy đủ: chuyển tới đâu, giữ hay reset gì, có cấp lại chìa bị mất không, có vô tình nhân đôi phần thưởng không, và người chơi được giải thích điều gì. Không có fallback trong demo cho cp.old-dock nên LOCATION_REVIEW là kết quả mong đợi.

### 8.4. Seed và phiên bản nội dung

Một seed không tự chứa bố cục. Nó chỉ có nghĩa khi đi cùng thuật toán, version, cấu hình, danh mục phòng và quy tắc gọi RNG. Nếu game mới dùng cùng seed nhưng tạo checkpoint khác, migration không thể giả định tọa độ cũ vẫn có nghĩa.

Tùy thiết kế, có thể lưu snapshot layout; giữ một generator phiên bản cũ; hoặc chuyển sang layout mới bằng một chính sách có khả năng hồi phục. Trong mọi trường hợp, không dùng việc “seed parse được” làm bằng chứng tương thích nội dung.

Nếu vật trang trí thay đổi collider hoặc che dấu tương tác, nó không còn chỉ là thay đổi trình bày. Khi đó version nội dung và kiểm tra khả năng tiếp tục phải phản ánh tác động gameplay.

### 8.5. Quest, thành tích và phần thưởng

Chuyển trạng thái nhiệm vụ cần phân biệt:

- đã đủ điều kiện;
- đã sẵn sàng nhận;
- đã nhận phần thưởng;
- phần thưởng đã được ghi bền;
- UI đã thông báo.

Chuyển tất cả nhiệm vụ finished ở bản cũ thành “ready to claim” có thể cấp phần thưởng thêm một lần. Chuyển chúng thành “claimed” cũng có thể tước phần thưởng người chưa nhận.

Nếu schema cũ không phân biệt hai trạng thái mà luật cũ cho phép cả hai, không có công thức tổng quát để suy ra. Cần dữ liệu phụ đáng tin hoặc một chính sách tương thích được nêu rõ. Demo finished chỉ có nghĩa “màn đã hoàn thành”, không đại diện cho hệ thống nhận thưởng hay entitlement thật.

## 9. Tích hợp vào engine mà không biến tải save thành một loạt side effect

### 9.1. Luồng tải nên có cổng công bố

Một cấu trúc thực tế có thể chia thành:

1. Adapter đọc nguồn theo scope đã chọn.
2. Bộ nhận diện và parse có giới hạn.
3. Validator của source version.
4. Migrator thuần.
5. Validator semantic của target cùng manifest nội dung.
6. Bộ dàn dựng runtime chưa active.
7. Cổng công bố hoặc phục hồi/fallback.
8. UI nhận kết quả phân loại.

Trong bước 6, nhiều engine phải instantiate object để kiểm tra liên kết hoặc tài nguyên. Điều đó khác với thuần dữ liệu. Hãy tắt hoặc trì hoãn callback có side effect như nhận thưởng, ghi autosave, gửi analytics hay phát lại sự kiện nhiệm vụ cho đến khi đã công bố thành công.

Nếu một object vừa được load đã phát “picked up”, inventory có thể tăng lần nữa. Nếu autosave chạy giữa chừng, snapshot chưa hoàn chỉnh có thể ghi đè bản tốt. Cần lifecycle cụ thể, không chỉ một biến isLoading kiểm tra ở vài nơi.

### 9.2. DTO ổn định, runtime có thể thay đổi

Tên node, địa chỉ object và đường dẫn scene có thể đổi khi refactor. Định danh dữ liệu nên được giải quyết qua manifest hoặc registry có version, thay vì trỏ trực tiếp vào cấu trúc scene bất kỳ.

Hướng dẫn lưu game của Godot trình bày việc xác định các đối tượng cần tồn tại qua phiên chơi, thu thập dữ liệu của chúng rồi serialize; nó cũng phân biệt lưu cấu hình qua ConfigFile. Khi thêm migration, hãy đặt lớp versioned DTO trước bước khôi phục runtime, không coi ví dụ serialize cơ bản là đã có sẵn chiến lược tương thích mọi phiên bản. [Godot: Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html).

Một thay đổi tên biến bằng cơ chế serializer của engine, nếu có, chỉ giải quyết một phần phạm vi. Nó không tự quyết định vật phẩm bị loại được bù thế nào hoặc checkpoint nào vẫn cho phép tiếp tục chơi.

### 9.3. Backend thực cần bảo đảm riêng

Nếu lưu bằng SQLite, transaction có quy tắc BEGIN/COMMIT/ROLLBACK riêng và writer cạnh tranh có thể bị BUSY. Phải sử dụng đúng API và xử lý kết quả của backend; thay một tham chiếu JS không mô phỏng các quy tắc ấy. [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html).

Nếu lưu bằng tệp:

- xác định thứ tự ghi candidate, xác nhận và thay head theo nền tảng;
- kiểm tra chính xác API rename/replace của nền tảng;
- phân biệt dữ liệu trong buffer với dữ liệu đã được backend cam kết;
- kiểm tra tệp backup trước khi coi nó là đường khôi phục;
- không tự xoá bản nguồn sau một exception chưa rõ trạng thái.

Nếu lưu cloud:

- xác định etag/version token;
- phân biệt lỗi chắc chắn chưa ghi với timeout không biết đã ghi hay chưa;
- dùng key/receipt phù hợp cho retry;
- giải quyết xung đột giữa hai thiết bị;
- không ghi đè một save version mới hơn chỉ vì client cũ chưa đọc được.

Bài không cung cấp triển khai tệp hoặc cloud. Các dòng trên là những hợp đồng phải kiểm tra, không phải lời đảm bảo rằng một chuỗi thao tác chung sẽ nguyên tử trên mọi nền tảng.

### 9.4. UI và log nên nói đúng việc đã xảy ra

Phân loại phản hồi có ích:

| Kết quả nội bộ | Ý nghĩa | Phản hồi cho người chơi có thể dùng |
|---|---|---|
| UNCHANGED | Save đã hiện hành và hợp lệ | Tiếp tục tải, không cần thông báo nâng cấp |
| MIGRATED, công bố thành công | Đã chuyển và commit theo backend cụ thể | “Đã cập nhật dữ liệu lưu.” |
| NEWER_SCHEMA | Save do định dạng mới hơn tạo | “Bản lưu này cần phiên bản trò chơi mới hơn.” |
| LOCATION_REVIEW | Chưa có ánh xạ địa điểm được hỗ trợ | “Không thể chuyển checkpoint này tự động. Bản cũ vẫn được giữ.” |
| STALE_SOURCE | Có thay đổi sau khi chuẩn bị | Làm mới và thử lại có kiểm soát, không báo dữ liệu hỏng |
| MISSING_STEP | Bản build thiếu đường chuyển cần thiết | Giữ nguồn, hướng xử lý là sửa build/hỗ trợ |
| Lỗi backend chưa rõ đã ghi chưa | Chưa biết kết quả công bố | “Đang kiểm tra trạng thái lưu”, không tạo lại hồ sơ ngay |

Thông báo ví dụ phải được điều chỉnh theo điều backend thật đã xác nhận. Nếu chỉ dàn dựng trong bộ nhớ, không nói “đã sao lưu an toàn trên thiết bị”.

Log chẩn đoán nên ưu tiên mã lỗi, source/target schema, content version, mã bước, token đã quan sát và build. Tránh gửi toàn bộ túi đồ, tên người chơi, đường dẫn cá nhân hay save thô vào log mặc định. Khi cần dữ liệu hỗ trợ, phải có phạm vi và sự cho phép phù hợp, cùng quy tắc giữ/xóa rõ ràng.

## 10. Kiểm thử migration như một hợp đồng phát hành

### 10.1. Bộ fixture không chỉ gồm save mới tạo

Tối thiểu nên có:

- save hợp lệ nhỏ nhất và lớn nhất trong từng version hỗ trợ;
- inventory trống, một món và gần giới hạn;
- ID bí danh hợp lệ, ID không ánh xạ được, ID bị loại;
- stack gộp vừa đúng giới hạn và vượt một đơn vị;
- checkpoint hiện hành và checkpoint bị xóa;
- revision biên, điểm biên và thời gian biên;
- field bắt buộc thiếu, kiểu sai, field lạ theo chính sách;
- schema mới hơn, content version không nhận diện;
- plan cũ sau một writer khác;
- fault ở từng ranh giới trước công bố;
- migrate bản hiện hành và retry commit;
- dữ liệu có thể parse nhưng sai quan hệ giữa các phần.

Một fixture golden nên được giữ từ bản phát hành nguồn hoặc được tạo theo hợp đồng cũ có kiểm tra độc lập. Nếu cả fixture nguồn và hàm chuyển cùng được sinh từ một bộ code mới có lỗi, test có thể tự đồng tình với lỗi đó.

Không cần lưu dữ liệu thật của người chơi để bắt đầu. Có thể tạo fixture tổng hợp đủ đặc trưng, tránh thông tin cá nhân. Nếu dùng tệp hỗ trợ thật, phải có quyền, tối thiểu hóa dữ liệu và không đưa nó vào repository công khai.

### 10.2. Các tính chất có thể kiểm tra tự động

Các vòng lặp trong ví dụ kiểm tra 250 biến thể hữu hạn. Chúng không phải kiểm tra mọi save khả dĩ. Những tính chất hữu ích gồm:

- đầu vào không thay đổi;
- chuyển từ v1 qua chuỗi bằng chuyển từ v2 tương đương;
- meaning đầu và cuối bằng nhau;
- migrate kết quả lần nữa không đổi;
- mọi fault trước swap không thay state công bố;
- bản sao nguồn sau commit khớp head nguồn đã quan sát;
- đọc ra rồi sửa DTO không làm đổi kho;
- không thể commit một object giả có cùng field như token;
- plan cũ không ghi đè tiến trình mới.

Ngoài test tính chất, vẫn cần expected output cụ thể cho ca 42 điểm, 5 hạt cà rốt, 1 bình tưới và 12.000 ms. Nếu oracle chỉ nói “hai hàm cho cùng kết quả”, cả hai có thể cùng sai.

### 10.3. Kiểm tra schema không thay thế kiểm tra semantics

JSON Schema hỗ trợ mô tả object, field bắt buộc và property bổ sung, nhưng cần cấu hình đúng: việc khai báo properties không tự khiến field thành bắt buộc, và property lạ có thể được chấp nhận nếu không cấm rõ. Dù dùng thư viện validator, vẫn phải kiểm tra các quan hệ như tổng stack, reference và khả năng tiếp tục. [JSON Schema: Object](https://json-schema.org/understanding-json-schema/reference/object).

Ví dụ không phụ thuộc thư viện JSON Schema; exact là validator nhỏ cho một hợp đồng đóng. Đừng thay nó bằng một schema mở rồi nói bộ test cũ vẫn chứng minh cùng mức nghiêm ngặt.

JSON chuẩn phân biệt array có thứ tự và object là tập name/value; tên thành viên nên duy nhất để tương tác đáng tin giữa implementation. Vì vậy không dùng việc JSON.parse “không throw” làm bằng chứng rằng mọi tên field nguồn đều không mơ hồ. [RFC 8259, mục Objects và Arrays](https://www.rfc-editor.org/rfc/rfc8259.html).

### 10.4. Các test cần build thật

Sau kiểm thử dữ liệu, cần một danh sách riêng:

1. Chạy build nguồn tạo save theo từng version đã phát hành.
2. Cập nhật sang build đích bằng đúng luồng phân phối dự kiến.
3. Thử cold start, đóng/mở lại và chọn đúng hồ sơ.
4. Kiểm tra vật phẩm, điểm, nhiệm vụ, checkpoint và đường đi sau load.
5. Kiểm tra save mới được bản hiện hành tải lại.
6. Mô phỏng các lỗi lưu thật bằng cơ chế test an toàn của nền tảng, không phá tệp của người dùng.
7. Kiểm tra nhiều writer hoặc nhiều thiết bị nếu tính năng đó có trong sản phẩm.
8. Kiểm tra thông báo, focus, ngôn ngữ và thao tác phục hồi.
9. Ghi rõ build, nền tảng, backend, version nguồn và kết quả.
10. Không gộp PASS của bộ test bộ nhớ với PASS về độ bền hay trải nghiệm người dùng.

Chương trình trong bài mới xác minh lớp logic thuần và mô hình kho bộ nhớ. Chưa có engine, thiết bị hay người chơi thật được thử nghiệm.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa cụ thể |
|---|---|---|
| Save cũ bỗng thành hồ sơ mới | Mọi lỗi load đều rơi vào create-default | Tách lần chơi đầu, lỗi parse và lỗi tương thích; giữ bản nguồn |
| Điểm mất sau cập nhật | Validator đích được dùng để đọc nguồn hoặc field được đặt 0 | Chọn validator theo header nguồn; so fixture trước/sau theo profile |
| Cà rốt biến thành đậu | Ánh xạ theo tên hiển thị hoặc chọn ứng viên đầu | Bảng ID có version; từ chối khi số ứng viên khác 1 |
| Tổng vật phẩm giảm ở stack lớn | Clamp sau khi gộp | Test tổng 999 và 1000; tách stack theo schema hoặc từ chối |
| Chạy lại nhận thêm phần thưởng | Migration phát event gameplay hoặc không có marker/receipt phù hợp | Chuyển DTO thuần; test kết quả hiện hành và retry commit riêng |
| Thời gian tăng 1.000 lần mỗi lần mở | Đổi đơn vị không gắn với source version | Chỉ chạy trong bước version cụ thể; output version phải tăng đúng 1 |
| Checkpoint tải được nhưng không có đường ra | World và inventory không chuyển cùng một hợp đồng | Kiểm tra cả vị trí, khóa/cửa và đồ đã nhặt; fallback phải có chính sách |
| Save mới hơn bị cắt mất field | Client cũ bỏ mọi field không hiểu rồi ghi lại | Từ chối NEWER_SCHEMA; giữ raw source và không autosave đè |
| Kế hoạch migration làm lùi điểm | Writer khác thay head sau prepare | Backend so token ngay khi công bố; lập lại kế hoạch từ head mới |
| Báo thành công nhưng mở lại vẫn bản cũ | Thành công hàm chuyển bị nhầm là commit bền | Chỉ xác nhận sau mức ACK backend đã định nghĩa và đọc lại phù hợp |
| Chuyển đổi treo vòng lặp | Bước không tăng version hoặc registry có chu kỳ | Đòi output version = input + 1 và giới hạn số bước |
| Hai lần chạy tạo ID khác nhau | Dùng RNG/đồng hồ để tạo instance ID | Ánh xạ xác định từ nguồn đủ dữ kiện hoặc lưu bảng chuyển |
| Lỗi khó tái hiện theo ngôn ngữ | Bảng ánh xạ dùng tên item đã dịch | Tách ID khỏi localization; test các locale cùng dữ liệu nguồn |
| Rollback build không đọc được save | Save hiện hành vượt khả năng đọc của build cũ | Có kế hoạch compatibility/rollback dữ liệu riêng; không hạ số version giả |
| Backup không khôi phục đúng tệp nguồn | Chỉ lưu DTO đã parse và gọi là raw archive | Phân biệt byte nguồn, DTO và snapshot mới; kiểm tra loại backup thật |
| Tất cả test xanh nhưng mất một field | Oracle bất biến không bao gồm field ấy | Đối chiếu schema và đặc tả; thêm golden độc lập và phép diff có ý nghĩa |

Một mã lỗi cụ thể giúp chẩn đoán, nhưng UI không nhất thiết hiển thị nguyên chuỗi kỹ thuật. STALE_SOURCE là tình huống đồng thời, không phải bằng chứng gian lận hoặc lỗi người chơi.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập. Bắt đầu từ source1 hoặc một kho mới, trừ khi đề nói rõ dùng trạng thái ở bước trước. Các số trong đề là dữ liệu hư cấu. Không sửa tệp lưu thật.

### Bài 1 — Tính kết quả và kiểm tra nguồn

Tạo nguồn bằng source1, sau đó thay bag bằng:

- carrot_packet có count 4;
- carrot_old có count 5;
- bean_packet có count 2;
- watering_can có count 1.

Đặt score = 75, playedSeconds = 31, finished = false. Giữ checkpoint bench, profile-A và revision 7.

Yêu cầu:

1. Viết inventory đích theo đúng thứ tự version 3.
2. Ghi playTimeMs và clearedLevelIds.
3. Nêu trace và hai giá trị định danh/revision phải giữ.
4. Thêm assertion chứng minh toàn bộ nguồn không bị sửa sau migrate.
5. Nêu vì sao không được cộng các loại hạt thành một stack 11.

### Bài 2 — Đường biên gộp và mơ hồ

Mỗi hàng sau là một nguồn mới, các field khác giữ nguyên source1. Chỉ thay bag bằng các dòng mô tả.

| Ca | Bag nguồn |
|---|---|
| A | carrot_packet 998 và carrot_old 1 |
| B | carrot_packet 998 và carrot_old 2 |
| C | seed 1 |
| D | old_compost 1 |
| E | watering_can 2 |

Yêu cầu: cho biết ca nào chuyển được; ca còn lại trả mã lỗi nào và lỗi xuất hiện ở ý nghĩa gì. Phân biệt “nguồn sai quy tắc đang được dùng” với “nguồn legacy hợp lệ nhưng chưa có cách chuyển bảo toàn”.

### Bài 3 — Writer xen giữa

Tạo kho mới từ source1, rồi thực hiện chính xác:

1. P = prepare().
2. Tạo W từ source1, đổi score thành 90 và revision thành 8.
3. simulateConcurrentWrite(W, 0).
4. commit(P).
5. Q = prepare(); commit(Q).
6. Gửi lại commit(Q).

Yêu cầu:

- Ghi lỗi ở bước 4.
- Ghi generation, score, revision và số backup sau bước 5.
- Ghi snapshot nào phải nằm trong backup.
- Ghi kết quả bước 6.
- Giải thích tại sao generation 2 không buộc revision tiến trình phải thành 9.

### Bài 4 — Fault trước công bố và retry

Tạo kho mới từ source1. Lưu read() ban đầu vào B, tạo P = prepare(). Gọi commit(P, "afterReadback") rồi bắt lỗi. Không có writer khác.

Yêu cầu:

1. So toàn bộ read() sau lỗi với B.
2. Gọi lại commit(P) không fault; ghi head version, generation và backupGeneration.
3. Sửa object nhận từ read().head.progress.score thành 0.
4. Đọc kho lần nữa; score phải là bao nhiêu?
5. Nêu những gì test này chưa chứng minh về tệp trên thiết bị.

### Bài 5 — Bước chuyển sai nhưng output hợp schema

Giữ oneToTwo nguyên gốc. Thay bước 2 bằng một hàm gọi twoToThree, sau đó:

- phương án A tăng progress.score thêm 1;
- phương án B chỉ đổi profileId sang profile-B;
- phương án C đặt schemaVersion trực tiếp bằng 5 trước khi return.

Mỗi phương án chạy riêng trên source1.

Yêu cầu: xác định lỗi mà migrate phát hiện trước khi trả kết quả, và tại sao chỉ validate schema không đủ cho A/B. Đề nghị thêm một bất biến thực tế nếu game còn có số lần nhận thưởng, vốn chưa nằm trong DTO của bài.

### Bài 6 — Chính sách cho checkpoint bị xóa

Một nguồn mới giống source1 nhưng checkpoint = dock. Thiết kế muốn thay cp.old-dock bằng cp.entry.

Không sửa chương trình ngay. Hãy viết một quyết định migration tối thiểu gồm:

- tại sao code hiện tại từ chối;
- các phần world/inventory/progress phải kiểm tra cùng vị trí;
- có giữ bản nguồn hay không;
- thông báo cho người chơi;
- ba fixture: hợp lệ, xung đột có thể khôi phục, và thiếu dữ kiện phải dừng;
- cách phân biệt kiểm thử đồ thị với kiểm thử build thật.

Không giả định “về đầu màn” luôn làm bài toán có thể hoàn thành, và không thêm phần thưởng bù tùy tiện.

<details>
<summary>Đối chiếu các bài tập</summary>

**Bài 1.** Inventory theo thứ tự so sánh ID của code:

1. item.seed.bean, qty 2;
2. item.seed.carrot, qty 9;
3. item.tool.can, qty 1.

playTimeMs = 31.000; clearedLevelIds rỗng; trace là 1->2 rồi 2->3. profileId vẫn profile-A, revision vẫn 7, score vẫn 75. Chụp copy nguồn trước migrate rồi deepStrictEqual nguồn với bản chụp sau migrate. Tổng hạt là 11 nhưng hai loại có ý nghĩa khác nhau; chỉ hai bí danh cà rốt mới có quyền gộp.

**Bài 2.**

| Ca | Kết quả |
|---|---|
| A | Thành công, một stack cà rốt 999 |
| B | MERGE_OVERFLOW; 998 + 2 = 1000 vượt hợp đồng một stack |
| C | AMBIGUOUS_ITEM; validator v1 nhận mã legacy nhưng bảng đích có hai ứng viên |
| D | RETIRED_ITEM; có ánh xạ v1→v2, nhưng danh mục đích không còn hỗ trợ và chưa có chính sách bù |
| E | TOOL_COUNT; nguồn đi qua kiểm tra hình dạng v1 nhưng không thể tạo số lượng bình hợp lệ theo chính sách chuyển |

Không sửa B bằng clamp. Không sửa C bằng chọn loại đầu. Không xóa D. Với E, bản legacy cho phép count dương chung, nhưng hợp đồng ngữ nghĩa của món đích chỉ có một bình; phải có quyết định riêng nếu save ngoài thực tế từng cho phép nhiều bình, không tự cắt xuống một.

**Bài 3.** Bước 4 lỗi STALE_SOURCE; kho vẫn generation 1, W chưa bị ghi đè. Q được lập từ W và commit lên generation 2. Head có score 90, revision 8, schema 3; có một backup của W ở generation 1, vẫn là source schema 1 với 90 điểm. Bước 6 trả REPLAY, committedGeneration 2. Revision 8 ghi nhận tiến trình game; generation 2 ghi nhận lần thay head của kho, hai miền không đồng nghĩa.

**Bài 4.** Lỗi là SIMULATED_afterReadback. Read sau lỗi phải deep-equal toàn bộ B, kể cả danh sách backup rỗng. Retry thành công cho generation 1, backupGeneration 0, head schema 3. Sửa DTO đọc ra không ảnh hưởng kho; đọc lại vẫn 42 điểm. Test chỉ kiểm tra copy, dàn dựng và công bố đồng bộ trong bộ nhớ; không chứng minh chống mất điện, flush, rename, cloud timeout hay durability.

**Bài 5.** A và B đều tạo schema 3 có hình dạng hợp lệ nhưng khác meaning, nên SEMANTIC_DRIFT. C vi phạm output version = source + 1 ngay ở cổng STEP_VERSION; không cần đợi validator đích diễn giải version 5. Nếu thêm rewardClaimCount hoặc claimedRewardIds vào game, phải đưa chúng vào schema đúng version, chính sách chuyển, hàm chiếu ý nghĩa hoặc bất biến nhận thưởng tương ứng, cùng fixture đã nhận và chưa nhận. Không chỉ thêm vào UI.

**Bài 6.** LOCATION_REVIEW xuất hiện vì cp.old-dock hợp lệ ở v2 nhưng không có trong CHECKPOINTS_2. Đề xuất không được chỉ thay chuỗi ID. Cần kiểm tra trạng thái cửa, vật đã nhặt/đang mang, quyền mở đường và việc nhận thưởng. Giữ nguồn cho đến khi backend xác nhận công bố và giữ backup theo chính sách; thông báo rằng checkpoint cũ được chuyển về điểm đầu và mô tả phần tiến trình bị đặt lại, nếu chính sách thực sự làm vậy.

Một bộ fixture có thể gồm:

- **Hợp lệ:** checkpoint mới cp.entry, giữ chìa đã nhặt, cửa vẫn có luật mở đúng, không xuất hiện thêm bản sao của vật phẩm.
- **Khôi phục có chính sách:** cổng/đối tượng ở khu dock đã bị loại, chuyển cả trạng thái liên quan sang một cấu hình đầu màn đã được thiết kế và chứng minh có đường tiếp tục; phần thưởng đã nhận vẫn được khóa theo receipt/flag.
- **Phải dừng:** không biết vật phẩm nguồn tương ứng với chìa nào hoặc không biết phần thưởng đã nhận chưa; không đoán.

Tên và giá trị cho world state phải được định nghĩa trong schema mở rộng trước khi triển khai. Một bộ duyệt đồ thị chỉ chứng minh tính có đường trong mô hình đó; build thật vẫn phải kiểm tra spawn clearance, collider, tài nguyên, tương tác và trải nghiệm thông báo.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một save v1 “hợp lệ” vẫn có thể không tự chuyển được?
2. Tại sao không dùng số phiên bản ứng dụng làm token chống ghi đè?
3. Vì sao migrate bản hiện hành và retry commit cần hai kết quả khác nhau?
4. Nếu validator đích PASS nhưng điểm tăng 1, cần loại kiểm tra nào để phát hiện?
5. Khi một checkpoint bị xóa, ba nhóm trạng thái tối thiểu nào phải xem cùng nhau?
6. Backup DTO và backup byte nguồn khác nhau ở đâu?
7. Nếu nhận schema mới hơn, tại sao bỏ field lạ rồi autosave lại là lựa chọn nguy hiểm?
8. Bộ test bộ nhớ xanh có chứng minh save đã ghi bền hoặc người chơi tiếp tục được trong engine không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Hợp lệ là theo hợp đồng cũ. Mã legacy có thể mơ hồ với danh mục mới, hoặc nội dung bị loại chưa có chính sách. Tính có thể chuyển là điều kiện bổ sung.
2. Build/schema mô tả khả năng đọc và cấu trúc, không xác định một head cụ thể đã thay đổi hay chưa. Writer cần token của backend được so tại công bố.
3. UNCHANGED mô tả dữ liệu hiện hành không cần chuyển. REPLAY mô tả cùng một yêu cầu commit đã từng thành công; committedGeneration có thể không còn là head hiện tại.
4. Kiểm tra bất biến semantic hoặc golden expected value độc lập. Hình dạng và kiểu không phát hiện mọi thay đổi tiến trình.
5. Vị trí nhân vật, trạng thái thế giới và vật phẩm/tiến trình. Cần xét liên kết giữa chúng, không chỉ kiểm tra từng phần tách rời.
6. DTO chỉ giữ giá trị sau parse và có thể đã mất chi tiết biểu diễn. Raw backup giữ byte gốc; nó vẫn cần quyền riêng tư, giới hạn và kiểm tra đọc lại.
7. Client cũ có thể xóa thông tin mà chỉ client mới hiểu. Từ chối ghi lại và giữ nguồn là cách tránh phá tiến trình không tương thích.
8. Không. Chỉ các hợp đồng được mô hình hóa đã được thử. Durability, engine, hình học và trải nghiệm người chơi cần phép thử riêng.

</details>

## 14. Checklist nghiệm thu

- [ ] Danh sách tổ hợp schema/content nguồn được hỗ trợ đã được chốt, không suy từ build tùy tiện.
- [ ] Mỗi version có validator nguồn riêng và fixture đại diện.
- [ ] Mỗi bước chỉ đổi một hợp đồng đã định nghĩa, tăng version đúng một bậc trong chuỗi của dự án.
- [ ] Các bất biến được viết theo ý nghĩa gameplay, không chỉ theo tổng số hoặc kiểu.
- [ ] ID ổn định và bảng ánh xạ có version, không phụ thuộc ngôn ngữ hiển thị.
- [ ] Mơ hồ, nội dung bị loại, overflow và checkpoint không biết chuyển đều có điểm dừng rõ.
- [ ] Nguồn không bị sửa tại chỗ; snapshot runtime và DTO được tách.
- [ ] Backup được định nghĩa rõ là raw bytes hay DTO, cùng thời điểm và chính sách giữ.
- [ ] Candidate được kiểm tra/đọc lại trước công bố; mức ACK của backend được ghi rõ.
- [ ] Token nguồn được so ở nơi quyết định commit, không chỉ trước một await ở UI.
- [ ] Chạy lại, writer xen giữa và fault ở từng ranh giới có test.
- [ ] Dữ liệu mới hơn không bị client cũ ghi đè hoặc tự biến thành hồ sơ mới.
- [ ] Kế hoạch rollback build và dữ liệu được xem riêng, không giả định chuyển ngược không mất thông tin.
- [ ] Test engine/backend/nền tảng và thông báo phục hồi được phân biệt với test bộ nhớ.

Điểm cốt lõi là **không phải làm mọi bản lưu đều tải được bằng mọi giá**. Một hệ thống migration đáng tin phải biết khi nào nó có đủ dữ kiện để chuyển, biết giữ nguồn khi chưa đủ, và chỉ nói “đã hoàn tất” sau đúng điểm công bố đã được backend xác nhận.

## 15. Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Ví dụ Vườn Nhỏ, ba schema, miền số, chính sách từ chối và toàn bộ chương trình là mô hình tự xây dựng của bài, không phải code trích từ các tài liệu. Đường stable/current và đặc tả đang phát triển có thể đổi; khi tích hợp hãy khóa phiên bản engine, runtime và backend của dự án.

1. [Godot: Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html). Cách nhận diện dữ liệu cần lưu, serialize và tổ chức load; không tự cung cấp hệ thống migration đa phiên bản hoàn chỉnh.
2. [RFC 8259: The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html). Ngữ nghĩa object/array, tính duy nhất của tên thành viên và khả năng tương tác của số/chuỗi.
3. [JSON Schema: Object reference](https://json-schema.org/understanding-json-schema/reference/object). Phân biệt properties, required và chính sách property bổ sung; không thay thế luật semantic của game.
4. [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse). Ngữ nghĩa parser của JavaScript; không coi parse thành công là đầy đủ kiểm tra save.
5. [SQLite: Transaction](https://www.sqlite.org/lang_transaction.html). Hợp đồng transaction, commit/rollback và cạnh tranh writer của một backend cụ thể.
6. [Microsoft EF Core: Applying Migrations](https://learn.microsoft.com/en-us/ef/core/managing-schemas/migrations/applying). Lý do phải xem xét, kiểm thử và hiểu trạng thái migration thay vì áp dụng mù; bài không triển khai EF Core.
7. [PostgreSQL: Modifying Tables](https://www.postgresql.org/docs/current/ddl-alter.html). Sự khác nhau giữa đổi cấu trúc và đổi dữ liệu, cùng tác động của ràng buộc và kiểu.

