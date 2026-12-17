# Xử lý tệp hỏng, gián đoạn ghi và sao lưu

> **Trọng tâm bài học:** Thiết kế đường lưu giữ được một snapshot đã biết hợp lệ khi staging, thay thế hoặc phục hồi bị gián đoạn; phân biệt lỗi byte, lỗi ngữ nghĩa và phiên bản chưa hỗ trợ trước khi chọn nguồn tải. **Nguyên tắc cốt lõi:** Không phá bản tốt cuối cùng để chuẩn bị bản mới, không coi readback là bằng chứng độ bền vật lý, và trả `UNKNOWN` khi một thao tác có thể đã công bố nhưng chưa xác nhận được kết quả.

## Mục tiêu học tập

- Phân biệt lỗi cú pháp, sai checksum, sai ngữ nghĩa, phiên bản chưa hỗ trợ và lỗi đọc tạm thời.
- Giữ bản đã biết hợp lệ trong lúc chuẩn bị ứng viên, thay vì ghi đè trực tiếp lên bản duy nhất.
- Tách tính nguyên vẹn của snapshot, tính nguyên tử của công bố và độ bền sau sự cố.
- Chọn bản phục hồi theo chính sách công khai; không tự biến tệp hỏng thành trò chơi mới.
- Đánh dấu kết quả chưa rõ là `UNKNOWN`, không báo đã lưu hoặc đã hoàn tác khi chưa có bằng chứng.
- Dùng kiểm thử cắt ngang từng bước để kiểm tra bất biến; hiểu phạm vi mà mô hình không bao phủ.

Một trò chơi có thể vẽ mượt, trả thưởng đúng và vẫn làm người chơi mất tiến trình chỉ vì một thao tác lưu bị cắt giữa chừng. Bài này xây dựng cách suy nghĩ về lỗi lưu dữ liệu: nhận diện bản có thể tin cậy, chuẩn bị bản thay thế mà không phá bản đang dùng, phục hồi có chủ đích và mô tả trung thực điều hệ thống thực sự biết.

Ví dụ xuyên suốt là **Vườn Nhỏ**, trò chơi thu thập hạt giống và tìm đài phun nước. Bản đã xác nhận có 10 điểm, 2 hạt giống, checkpoint `entry`. Sau một lượt, ứng viên mới có 25 điểm, 3 hạt giống và checkpoint `fountain`. Không được tải một tổ hợp nửa cũ nửa mới như 25 điểm nhưng chỉ 2 hạt giống.

Đây là bài phòng vệ cho dữ liệu trò chơi của chính ứng dụng. Chương trình minh họa chỉ thao tác trên `Map` trong bộ nhớ, không mở, xóa, làm hỏng hay thay thế tệp trên thiết bị. Việc chèn lỗi có kiểm soát diễn ra trong mô hình giả lập, không phải chỉ dẫn thử nghiệm trên dữ liệu thật của người chơi.

## 1. Bối cảnh, kiến thức cần có và phạm vi bảo đảm

Sau bài học, người học cần giải thích được vì sao “hàm ghi trả về” chưa đồng nghĩa với “dữ liệu sống sót sau mất điện”, thiết kế được đường lưu có staging và bản dự phòng đã kiểm tra, đồng thời tạo được bảng phục hồi cho từng điểm bị ngắt.

Cần biết JSON, số nguyên an toàn, snapshot trạng thái và kiểm thử assertion. Phần chạy được dùng Node.js với `node:crypto`, không cần package bên ngoài. Chỉ cần môi trường Node hỗ trợ ES module và `createHash`.

**Giới hạn quan trọng:** ví dụ giả định một writer tuần tự, một slot của hồ sơ hư cấu, namespace trong cùng miền lưu trữ và các primitive tuân thủ hợp đồng đã nêu. Không có đồng bộ cloud, nhiều tiến trình, xác thực người dùng, mã hóa, journal cơ sở dữ liệu hay chứng minh an toàn của ổ đĩa thật. Chạy được 2.059 kiểm tra không chứng minh một bản build chịu được mọi sự cố phần cứng.

## 2. Đặt tên đúng cho các loại thất bại

### 2.1. Không phải mọi lần tải thất bại đều là tệp hỏng

| Kết quả quan sát | Ví dụ trong Vườn Nhỏ | Quyết định ban đầu |
| --- | --- | --- |
| Không có tệp | Slot chưa từng được tạo | Kiểm tra metadata slot; có thể cho phép bắt đầu mới bằng quy trình riêng |
| Không đọc được | Thiết bị chưa sẵn sàng, quyền truy cập thay đổi | Giữ nguyên dữ liệu, thông báo có thể thử lại; chưa kết luận nội dung hỏng |
| JSON không hoàn chỉnh | Chuỗi kết thúc giữa một thuộc tính | Phân loại không hợp lệ; thử bản dự phòng theo chính sách |
| Sai checksum | Byte đọc không khớp thông tin kiểm tra của envelope | Không tải như bản bình thường |
| JSON và checksum đều đúng nhưng sai luật | Số hạt giống âm | Từ chối ngữ nghĩa, không gọi đây là bản tốt |
| Phiên bản chưa hỗ trợ | Container do build mới hơn tạo | Chặn việc hạ cấp âm thầm; cần build tương thích hoặc lựa chọn phục hồi rõ ràng |
| Dữ liệu cũ nhưng hợp lệ | Bản dự phòng vẫn ở `entry` | Có thể phục hồi, nhưng phải nói rõ tiến trình đã lùi |

Thao tác đọc có thể thất bại trước khi thu được chuỗi byte. Vì vậy adapter thật cần trả loại lỗi I/O riêng, không chuyển mọi exception thành `INVALID_JSON`. Mô hình trong bài cố ý không mô phỏng đầy đủ hệ điều hành: `read()` trả chuỗi hoặc `undefined`; production phải bổ sung `UNAVAILABLE`, `ACCESS_DENIED`, `IO_ERROR` hay nhóm tương đương của nền tảng.

### 2.2. Bốn câu hỏi độc lập

1. **Đọc được không?** Đây là trạng thái kênh I/O.
2. **Byte có nguyên vẹn không?** Checksum giúp phát hiện một số sai khác ngoài ý muốn.
3. **Snapshot có hợp lệ với trò chơi này không?** Lược đồ, ID và ràng buộc liên trường trả lời.
4. **Snapshot nào có quyền là bản hiện hành?** Chính sách commit và recovery trả lời, không phải timestamp tùy tiện.

Một checksum đúng chỉ góp phần trả lời câu 2. Nó không chứng minh người tạo được phép ghi, không sửa quan hệ chìa khóa–cửa, không xác nhận bản mới đã được người chơi đồng ý và không bảo đảm dữ liệu đã ra khỏi cache.

### 2.3. Tránh một lời hứa sai dễ mắc

Thông báo “Đã khôi phục thành công” cần gắn với điều đã làm. Nếu chỉ chọn bản backup vào RAM, câu chính xác hơn là “Đã tải bản dự phòng hợp lệ; tiến trình hiện ở checkpoint entry”. Chưa thể hứa bản chính đã được sửa bền vững. Việc ghi lại bản chính phải là giao dịch lưu mới, có kết quả riêng.

## 3. Ba thuộc tính thường bị gộp làm một

### 3.1. Snapshot nhất quán

Snapshot phải thu từ cùng một ranh giới mô phỏng. Nếu điểm đã tăng ở tick hiện tại còn túi đồ được đọc từ tick trước, lưu hoàn hảo vẫn bảo tồn một trạng thái sai. Hãy tạo DTO bất biến ở thời điểm an toàn của game, kiểm tra liên kết và chỉ đưa DTO đó cho luồng lưu.

Với dữ kiện bài này, hai trạng thái cho phép là:

- N = `{score:10, seeds:2, checkpoint:entry}`.
- N+1 = `{score:25, seeds:3, checkpoint:fountain}`.

Trộn thuộc tính của hai snapshot không phải một phương án phục hồi. Đây là lý do lưu world, nhân vật và vật phẩm thành nhiều tệp độc lập cần một giao thức commit chung hoặc manifest thế hệ, chứ không chỉ đặt cùng tiền tố tên.

### 3.2. Công bố nguyên tử

Công bố nguyên tử là ranh giới mà reader thấy bản cũ hoặc bản mới, không thấy ứng viên đang viết dở. Mẫu staging chuẩn bị ứng viên dưới tên riêng, đọc lại, sau đó dùng primitive thay thế phù hợp của nền tảng.

Đừng coi `copy(new,current)` hoặc chuỗi `delete(current); rename(new,current)` tự nhiên tương đương một replace nguyên tử. Khoảng trống giữa hai thao tác có thể là thời điểm tiến trình dừng. Hơn nữa, thay thế trong cùng filesystem, thay giữa hai volume và API container save của console có hợp đồng khác nhau. Mã trong bài dùng primitive giả `replace`, không tuyên bố một lệnh phổ quát cho tất cả hệ điều hành.

### 3.3. Độ bền sau sự cố

Reader có thể thấy tên mới trong khi metadata đổi tên vẫn chưa được duy trì qua sự cố. Byte ứng viên cũng có thể mới ở cache. Do đó mô hình tách:

- `write`: thay đổi góc nhìn đang chạy.
- `flushFile`: đưa nội dung blob vào tầng được mô hình coi là ổn định.
- `replace`: đổi ánh xạ tên hiện hành theo một bước.
- `flushDirectory`: xác nhận ánh xạ tên vào tầng ổn định của mô hình.

Hợp đồng này có tính giảng dạy. Trên nền tảng thật, thao tác flush nội dung, metadata, directory hay save container cần được ánh xạ và kiểm chứng riêng. Tài liệu Node mô tả `sync()` phụ thuộc hệ điều hành và thiết bị; Windows có API flush và replace với điều kiện, cờ và trạng thái lỗi riêng. Không thể suy từ tên hàm giả sang bảo đảm mất điện ngoài thực tế.

### 3.4. Biên nhận cũng có thể bị mất

Giả sử đổi `current` xong nhưng chương trình mất kết nối với giao diện trước khi trả lời. Bản mới có thể đã hiện diện, nhưng caller chỉ thấy timeout. Không được đồng nhất “không nhận ACK” với “giao dịch không xảy ra”.

Bài dùng `commitId` và `generation` để đối chiếu lần lưu. Chúng là danh tính của giao dịch cục bộ, không phải token bảo mật. Việc đối chiếu bản đang hiện diện giúp xử lý kết quả chưa rõ; một lần đọc bình thường không tự chứng minh độ bền trước mất điện.

## 4. Envelope kiểm tra được và chính sách phục hồi

### 4.1. Vì sao tách envelope khỏi payload

Envelope của ví dụ có `kind`, `version`, `generation`, `commitId`, `body`, `digest`. `body` là chuỗi JSON chính xác; digest được tính trên một mảng đóng khung chứa định danh định dạng, version, thế hệ, commit và chuỗi body.

Không nối chuỗi không phân cách như `generation + commitId + body`: cách đóng khung phải tránh hai bộ trường khác nhau vô tình tạo cùng thông điệp đầu vào vì cách ghép. Mảng JSON ở đây phục vụ miền dữ liệu nhỏ đã kiểm tra; đây không phải tiêu chuẩn canonical JSON liên ngôn ngữ.

Kiểm tra theo tầng:

1. Giới hạn số byte đầu vào.
2. Parse envelope; xác nhận đúng tập khóa và định danh.
3. Xử lý version bằng chính sách tương thích.
4. Kiểm tra kiểu/miền header và digest.
5. Tính lại digest trên đúng chuỗi body, không parse rồi serialize lại trước bước này.
6. Parse body và xác nhận ngữ nghĩa payload.

Giới hạn 16.384 byte trong mã chỉ là hằng số của fixture. Adapter thật cần giới hạn lượng dữ liệu đọc trước khi đưa cả tệp vào RAM; kiểm tra sau `readFile` không bảo vệ chi phí đọc ban đầu. Mô hình nhận sẵn chuỗi nên chỉ kiểm tra ở biên hàm `inspect`.

### 4.2. Phát hiện lỗi không phải chống gian lận

SHA-256 ở đây được dùng như checksum để phát hiện sai khác ngoài ý muốn. Không có secret, nên ai có quyền sửa dữ liệu cũng có thể thay cả payload lẫn digest. Nội dung “được băm đúng” vẫn phải qua kiểm tra hạt giống không âm, điểm trong miền và checkpoint thuộc danh mục.

Nếu sản phẩm cần quyền sở hữu vật phẩm trên máy chủ, đó là thẩm quyền của hệ thống riêng; không nâng checksum cục bộ thành bằng chứng entitlement. Bài không triển khai, kiểm thử hay vượt qua bất kỳ cơ chế quyền truy cập nào.

### 4.3. Ưu tiên current, không săn tệp có thời gian mới nhất

Chính sách minh họa:

- `current` hợp lệ: dùng `current`.
- `current` có version chưa hỗ trợ: trả `INCOMPATIBLE`, không tự tải backup cũ để người chơi tưởng đang dùng tiến trình mới nhất.
- `current` thiếu hoặc không hợp lệ, `backup` hợp lệ: tải backup với trạng thái `RECOVERED`.
- Không có bản đã commit hợp lệ: trả `BLOCKED`, giữ chứng cứ; không tự tạo save rỗng.
- `candidate.tmp` và `backup.tmp` không được tự thăng thành bản đã commit.

Tại sao không chọn generation lớn nhất trong mọi tệp? Một ứng viên mới hơn có thể đã được viết đầy đủ nhưng chưa được công bố. Lấy nó chỉ vì số lớn nhất sẽ thay đổi ý nghĩa commit. Ngược lại, nếu thiết kế dùng manifest chỉ thế hệ hiện hành, reader phải tuân manifest cùng quy trình phục hồi được định nghĩa, không áp dụng máy móc chính sách `current` của bài này.

Version chưa hỗ trợ khác với tệp chắc chắn hỏng. Kiểm tra version sớm có thể khiến một byte version bị đổi ngoài ý muốn tạo kết quả `INCOMPATIBLE`; đây là chặn bảo thủ, không khẳng định đã biết nguyên nhân. Cần lưu chẩn đoán để người chơi có thể mở bằng build phù hợp thay vì bị hạ cấp lặng lẽ.

### 4.4. Backup cũng cần danh tính và kiểm tra

Backup trong giao thức luôn lấy từ **nguồn đã qua inspect**, có thể là `current` tốt hoặc backup tốt đang được dùng để cứu. Không sao chép mù tệp primary bị hỏng sang backup trước khi kiểm tra, vì như thế có thể phá bản duy nhất còn đọc được.

Mô hình có một backup liền trước, không có lịch sử vô hạn. Ở đầu một lần lưu mới, backup được thay bằng nguồn tốt đang dùng; nếu dừng ở đó thì current và backup có thể cùng thế hệ. Điều này vẫn giữ tính phục hồi nhưng không giữ mọi điểm khôi phục cũ.

## 5. Giao thức staging, backup và công bố

### 5.1. Tiền điều kiện

Trong ví dụ phải đã có một nguồn commit hợp lệ. Khởi tạo slot mới là quy trình khác, không dùng `BLOCKED` như tín hiệu cho phép ghi đè. Caller phải giữ quyền writer tuần tự cho slot trong toàn bộ thao tác; kiểm tra generation đơn lẻ không phải khóa liên tiến trình.

Ứng viên được dựng và validate trong bộ nhớ trước khi sửa tên nào. Nếu payload sai hoặc generation tràn miền số nguyên an toàn, trả `REJECTED` ngay. Snapshot runtime không được tiếp tục thay đổi ngầm trong khi serializer đang làm việc.

### 5.2. Mười ranh giới có thể chèn lỗi

| Thứ tự | Bước | Mục đích |
| --- | --- | --- |
| 1 | `backup.write` | Ghi đúng byte nguồn tốt vào staging backup |
| 2 | `backup.flush` | Xác nhận blob backup theo hợp đồng mô hình |
| 3 | `backup.readback` | Đọc lại, đối chiếu byte và inspect |
| 4 | `backup.replace` | Thay tên backup hiện hành bằng staging đã kiểm tra |
| 5 | `backup.directory` | Duy trì tên backup trước khi đụng current |
| 6 | `candidate.write` | Tạo ứng viên mới dưới tên staging |
| 7 | `candidate.flush` | Xác nhận blob ứng viên |
| 8 | `candidate.readback` | Đối chiếu byte và kiểm tra toàn bộ envelope/payload |
| 9 | `current.replace` | Điểm có thể công bố thế hệ mới |
| 10 | `current.directory` | Duy trì ánh xạ tên mới theo mô hình |

Có thể tối ưu cách giữ backup hoặc dùng hai slot và manifest; trước hết hãy có một giao thức rõ ràng để tối ưu mà không xóa điều kiện an toàn.

```mermaid
flowchart TD
  A["Snapshot bất biến và writer tuần tự"] --> B["Kiểm tra nguồn commit và generation"]
  B --> C{"Nguồn hợp lệ?"}
  C -- "Không" --> X["Chặn; giữ dữ liệu và báo lý do"]
  C -- "Có" --> D["Stage backup từ nguồn tốt"]
  D --> E["Flush, đọc lại và công bố backup"]
  E --> F["Stage ứng viên mới"]
  F --> G{"Flush và readback đạt?"}
  G -- "Không" --> Y["Không công bố current; giữ nguồn tốt"]
  G -- "Có" --> H["Thử replace current"]
  H --> I{"Xác nhận durability theo backend?"}
  I -- "Có" --> J["Trả biên nhận theo hợp đồng"]
  I -- "Chưa rõ" --> K["UNKNOWN; đối chiếu commit khi phục hồi"]
```

### 5.3. Bất biến cần bảo vệ

Sau sự cố ở bất kỳ tiền tố nào của mười bước, reader của mô hình phải còn tìm được một snapshot commit hợp lệ. Nếu đã có bản N và đang lưu N+1, sau reboot mô hình chỉ cho phép tải N hoặc N+1 nguyên vẹn. Bản ứng viên chưa commit không được tự chọn.

Điều này không có nghĩa mọi sự cố đều trả về bản mới nhất. Trước khi namespace mới được mô hình duy trì, reboot có thể quay về N. Nếu bản N thực sự bị hỏng về sau, backup N−1 có thể là lựa chọn còn lại. Giảm mất tiến trình và trung thực về số tiến trình còn giữ là hai việc phải cùng làm.

### 5.4. Sau lỗi có nhất thiết rollback không?

Không. Nếu chưa thử công bố current, một lỗi có thể được phân loại `NOT_SAVED`: ứng viên chưa thay current. Nhưng khi lệnh replace đã có khả năng chạy, một exception không đủ chứng minh rollback.

Mã đặt `mayHavePublished = true` **trước** lời gọi replace để tránh giả định exception luôn xảy ra trước tác dụng phụ. Sau ranh giới đó, trả `UNKNOWN` nếu không hoàn tất giao thức. Việc dọn staging, thử lại hoặc chuyển giao diện phải chờ bước đối chiếu trạng thái, không xóa chứng cứ ngay trong nhánh catch.

## 6. Ví dụ hoàn chỉnh: phục hồi save trên ổ đĩa giả trong RAM

### 6.1. Hợp đồng đầu-cuối và lựa chọn thiết kế

**Đầu vào:** một slot hư cấu `garden-demo`, một writer tuần tự và fixture `fresh()` đã commit generation 1 với P1 = 10 điểm, 2 hạt giống, checkpoint `entry`. Yêu cầu lưu P2 = 25 điểm, 3 hạt giống, checkpoint `fountain`, dùng `expectedGeneration=1` và `commitId="save-2"`. Mỗi lần cắt ngang trong ma trận bắt đầu từ fixture riêng; không nối mười lần lỗi thành một lượt lưu.

**Sản phẩm bàn giao:** chương trình Node.js tự chứa ở mục 6.2, một ma trận mười ranh giới lỗi và JSON kiểm chứng. Lượt thành công phải tải generation 2/P2 sau `crash()`, giữ backup generation 1/P1; dãy generation của ma trận là chín số 1 rồi số 2, còn status là tám `NOT_SAVED` rồi hai `UNKNOWN`. Khối JSON dưới mã và bảng mục 7 cho đầu ra hoàn chỉnh để đối chiếu, không chỉ một thông báo “pass”.

Bốn quyết định thiết kế gắn trực tiếp với hợp đồng:

1. **Envelope bao phủ header lẫn body:** digest đóng khung generation, commit ID và chuỗi body giúp phát hiện sai khác ngoài ý muốn ở cả metadata lẫn payload; kiểm tra ngữ nghĩa vẫn bắt buộc vì checksum không phải xác thực.
2. **Bảo vệ nguồn tốt trước ứng viên:** backup được stage từ nguồn đã inspect và đọc lại trước khi thay tên. Khi current hỏng, nguồn đó có thể chính là backup đang cứu; rotation mù sẽ làm mất bản cuối còn dùng được.
3. **Tách tên hiện hành và nội dung ổn định:** `MemoryDisk` biểu diễn riêng names/bytes và stableNames/stableBytes để quan sát “reader thấy mới” khác với “crash mô hình giữ mới”. Tách này không tự mô tả mọi kết quả của filesystem thật.
4. **Biên nhận không thay chính sách recovery:** đặt `mayHavePublished` trước replace để không hứa rollback khi exception tới sau tác dụng phụ. Retry đối chiếu đúng commit ID/body, còn reader chỉ chọn current hoặc backup đã commit theo chính sách.

**Ngoại lệ phải kiểm chứng:** staging bị đổi thành `bad` bị từ chối trước publish; current lỗi dùng backup với trạng thái `RECOVERED`; version chưa hỗ trợ trả `INCOMPATIBLE`; không có bản hợp lệ trả `BLOCKED` và không tự khởi tạo slot mới. Hai điểm cắt cuối minh họa ACK mất nhưng kết quả sau crash khác nhau. Tất cả diễn ra trong RAM, không chèn lỗi lên tệp hay thiết bị thật.

### 6.2. Chương trình và kết quả có thể tái hiện

Chép khối mã dưới vào một tệp học tập mới, chẳng hạn `save-recovery-demo.mjs`, rồi chạy `node save-recovery-demo.mjs` trong môi trường thử của bạn. Chương trình không import `node:fs`; mọi thao tác mang tên write, replace hay crash chỉ thay `Map` nội bộ.

Trong `MemoryDisk`, tên và blob được tách riêng. Một tên có thể đổi mà nội dung chưa được duy trì, hoặc blob đã được duy trì nhưng tên mới chưa được xác nhận. `crash()` loại bỏ góc nhìn chưa ổn định theo quy tắc **xác định** của mô hình. Thiết bị thật có thể tồn tại nhiều trạng thái sau crash hơn; đây là một mô hình có chủ đích, không phải mô phỏng chi tiết filesystem.

Ứng viên và backup dùng cùng schema để kiểm tra, nhưng bài không triển khai migration. Một version chưa hiểu bị chặn. Hàm `fresh()` chỉ dựng fixture đã commit, không phải đường tự khởi tạo slot khi phát hiện lỗi.

```javascript
import { createHash } from "node:crypto";

let checks = 0;
function check(condition, label) {
  checks++;
  if (!condition) throw new Error("CHECK: " + label);
}
function record(x) {
  return x !== null && typeof x === "object" && !Array.isArray(x);
}
function exact(x, keys) {
  return record(x) &&
    Object.keys(x).sort().join(",") === keys.slice().sort().join(",");
}
function integer(x, lo, hi) {
  return Number.isSafeInteger(x) && x >= lo && x <= hi;
}
function validPayload(p) {
  return exact(p, ["profile", "score", "seeds", "checkpoint"]) &&
    p.profile === "garden-demo" &&
    integer(p.score, 0, 1000000) &&
    integer(p.seeds, 0, 99) &&
    ["entry", "fountain", "exit"].includes(p.checkpoint);
}
function bodyOf(p) {
  if (!validPayload(p)) throw new Error("PAYLOAD");
  return JSON.stringify({
    profile: p.profile, score: p.score,
    seeds: p.seeds, checkpoint: p.checkpoint
  });
}
function digest(generation, commitId, body) {
  // Framed array: no ambiguous concatenation of header/body strings.
  return createHash("sha256")
    .update(JSON.stringify(["garden-save", 1, generation, commitId, body]), "utf8")
    .digest("hex");
}
function encode(p, generation, commitId) {
  if (!integer(generation, 1, Number.MAX_SAFE_INTEGER) ||
      typeof commitId !== "string" ||
      !/^[a-z0-9-]{1,40}$/.test(commitId)) throw new Error("HEADER");
  const body = bodyOf(p);
  return JSON.stringify({
    kind: "garden-save", version: 1, generation, commitId, body,
    digest: digest(generation, commitId, body)
  });
}
function inspect(text) {
  if (text === undefined) return { kind: "MISSING" };
  if (typeof text !== "string" ||
      Buffer.byteLength(text, "utf8") > 16384)
    return { kind: "INVALID", reason: "SIZE_OR_TYPE" };
  let e;
  try { e = JSON.parse(text); }
  catch { return { kind: "INVALID", reason: "JSON" }; }
  if (!exact(e, ["kind", "version", "generation", "commitId", "body", "digest"]) ||
      e.kind !== "garden-save" ||
      !integer(e.version, 1, Number.MAX_SAFE_INTEGER))
    return { kind: "INVALID", reason: "ENVELOPE" };
  if (e.version !== 1) return { kind: "UNSUPPORTED", version: e.version };
  if (!integer(e.generation, 1, Number.MAX_SAFE_INTEGER) ||
      typeof e.commitId !== "string" ||
      !/^[a-z0-9-]{1,40}$/.test(e.commitId) ||
      typeof e.body !== "string" ||
      typeof e.digest !== "string" ||
      !/^[0-9a-f]{64}$/.test(e.digest))
    return { kind: "INVALID", reason: "HEADER" };
  if (digest(e.generation, e.commitId, e.body) !== e.digest)
    return { kind: "INVALID", reason: "CHECKSUM" };
  let payload;
  try { payload = JSON.parse(e.body); }
  catch { return { kind: "INVALID", reason: "BODY_JSON" }; }
  if (!validPayload(payload))
    return { kind: "INVALID", reason: "SEMANTIC" };
  return { kind: "VALID", generation: e.generation, commitId: e.commitId,
    payload, body: e.body, text };
}

// A teaching model, NOT a real filesystem adapter.
class MemoryDisk {
  constructor() {
    this.names = new Map(); this.bytes = new Map();
    this.stableNames = new Map(); this.stableBytes = new Map();
    this.nextId = 1;
  }
  read(name) { return this.bytes.get(this.names.get(name)); }
  write(name, text) {
    const id = this.nextId++;
    this.bytes.set(id, text);
    this.names.set(name, id);
  }
  flushFile(name) {
    const id = this.names.get(name);
    if (id === undefined || !this.bytes.has(id)) throw new Error("NO_BLOB");
    this.stableBytes.set(id, this.bytes.get(id));
  }
  replace(from, to) {
    const id = this.names.get(from);
    if (id === undefined) throw new Error("NO_SOURCE");
    this.names.set(to, id);
    this.names.delete(from);
  }
  flushDirectory() { this.stableNames = new Map(this.names); }
  crash() {
    this.names = new Map(this.stableNames);
    this.bytes = new Map(this.stableBytes);
  }
  clone() {
    const x = new MemoryDisk();
    for (const k of ["names", "bytes", "stableNames", "stableBytes"])
      x[k] = new Map(this[k]);
    x.nextId = this.nextId;
    return x;
  }
}
function recover(disk) {
  const primary = inspect(disk.read("current"));
  const backup = inspect(disk.read("backup"));
  const reports = { current: primary.kind, backup: backup.kind };
  // Do not silently downgrade an unsupported CURRENT to an old backup.
  if (primary.kind === "UNSUPPORTED") return { status: "INCOMPATIBLE", reports };
  if (primary.kind === "VALID")
    return { status: "READY", source: "current", value: primary, reports };
  if (backup.kind === "VALID")
    return { status: "RECOVERED", source: "backup", value: backup, reports };
  if (backup.kind === "UNSUPPORTED")
    return { status: "INCOMPATIBLE", reports };
  return { status: "BLOCKED", reports };
}
const STEPS = [
  "backup.write", "backup.flush", "backup.readback",
  "backup.replace", "backup.directory",
  "candidate.write", "candidate.flush", "candidate.readback",
  "current.replace", "current.directory"
];
function save(disk, p, expectedGeneration, commitId, after = () => {}) {
  // Precondition: one serialized writer owns this fictional save slot.
  const base = recover(disk);
  if (!base.value) return { status: "BLOCKED", cause: base.status };
  let body;
  try { body = bodyOf(p); }
  catch { return { status: "REJECTED", reason: "PAYLOAD" }; }
  if (base.value.commitId === commitId) {
    return base.value.body === body
      ? { status: "ALREADY_PRESENT", source: base.source,
          generation: base.value.generation }
      : { status: "CONFLICT", reason: "COMMIT_ID_REUSED" };
  }
  if (base.value.generation !== expectedGeneration)
    return { status: "CONFLICT", reason: "GENERATION" };
  const next = expectedGeneration + 1;
  let candidate;
  try { candidate = encode(p, next, commitId); }
  catch { return { status: "REJECTED", reason: "HEADER_OR_GENERATION" }; }
  let phase = "prepare";
  let mayHavePublished = false;
  const step = (name, action) => {
    phase = name;
    action();
    after(name, disk);
  };
  try {
    step("backup.write", () => disk.write("backup.tmp", base.value.text));
    step("backup.flush", () => disk.flushFile("backup.tmp"));
    step("backup.readback", () => {
      if (disk.read("backup.tmp") !== base.value.text ||
          inspect(disk.read("backup.tmp")).kind !== "VALID")
        throw new Error("BACKUP_READBACK");
    });
    step("backup.replace", () => disk.replace("backup.tmp", "backup"));
    step("backup.directory", () => disk.flushDirectory());
    step("candidate.write", () => disk.write("candidate.tmp", candidate));
    step("candidate.flush", () => disk.flushFile("candidate.tmp"));
    step("candidate.readback", () => {
      if (disk.read("candidate.tmp") !== candidate ||
          inspect(disk.read("candidate.tmp")).kind !== "VALID")
        throw new Error("CANDIDATE_READBACK");
    });
    // Set BEFORE the call: an exception may occur after an OS operation ran.
    mayHavePublished = true;
    step("current.replace", () => disk.replace("candidate.tmp", "current"));
    step("current.directory", () => disk.flushDirectory());
    return { status: "SAVED_MODEL", generation: next, commitId };
  } catch (error) {
    return { status: mayHavePublished ? "UNKNOWN" : "NOT_SAVED",
      phase, reason: error.message };
  }
}
const P1 = { profile: "garden-demo", score: 10, seeds: 2, checkpoint: "entry" };
const P2 = { profile: "garden-demo", score: 25, seeds: 3, checkpoint: "fountain" };
function fresh() {
  const d = new MemoryDisk();
  // Fixture setup, not a general initialization/recovery algorithm.
  d.write("current", encode(P1, 1, "save-1"));
  d.flushFile("current"); d.flushDirectory();
  return d;
}

// 1. Successful protocol and exact retry.
const ok = fresh();
check(save(ok, P2, 1, "save-2").status === "SAVED_MODEL", "save");
ok.crash();
check(recover(ok).value.generation === 2, "generation after crash");
check(recover(ok).value.payload.score === 25, "score after crash");
check(inspect(ok.read("backup")).generation === 1, "backup old generation");
check(save(ok, P2, 1, "save-2").status === "ALREADY_PRESENT", "retry");
check(save(ok, P1, 1, "save-2").status === "CONFLICT", "ID reuse");

// 2. A lost acknowledgement at each of ten boundaries.
const cuts = [];
for (const cut of STEPS) {
  const d = fresh();
  const result = save(d, P2, 1, "save-2", name => {
    if (name === cut) throw new Error("INJECTED_STOP");
  });
  check(result.status === (cut.startsWith("current.") ? "UNKNOWN" : "NOT_SAVED"),
    "result at " + cut);
  d.crash();
  const r = recover(d);
  const expected = cut === "current.directory" ? 2 : 1;
  check(r.value?.generation === expected, "recover generation at " + cut);
  check(r.value.payload.score === (expected === 2 ? 25 : 10),
    "whole payload at " + cut);
  check(r.value.payload.seeds === (expected === 2 ? 3 : 2),
    "whole inventory at " + cut);
  cuts.push({ cut, status: result.status, generation: r.value.generation });
}

// 3. Corruption and conservative version policy, all only in memory.
const corrupt = ok.clone();
corrupt.write("current", '{"truncated":');
corrupt.flushFile("current"); corrupt.flushDirectory(); corrupt.crash();
check(recover(corrupt).status === "RECOVERED", "backup selected");
check(recover(corrupt).value.payload.score === 10, "rollback is explicit");
const committedBefore = corrupt.read("backup");
check(save(corrupt, P2, 1, "repair-2").status === "SAVED_MODEL", "repair save");
corrupt.crash();
check(recover(corrupt).value.payload.score === 25, "repair published");
check(corrupt.read("backup") === committedBefore, "good backup not poisoned");

const bothBad = fresh();
bothBad.write("current", "bad");
bothBad.write("backup", "bad");
bothBad.flushFile("current"); bothBad.flushFile("backup");
bothBad.flushDirectory();
check(recover(bothBad).status === "BLOCKED", "no reset on corruption");
const incompatible = fresh();
const future = JSON.parse(incompatible.read("current"));
future.version = 2;
incompatible.write("current", JSON.stringify(future));
incompatible.write("backup", encode(P1, 1, "save-1"));
check(recover(incompatible).status === "INCOMPATIBLE", "no silent downgrade");
const e = JSON.parse(encode(P2, 2, "save-2"));
e.generation = 3;
check(inspect(JSON.stringify(e)).reason === "CHECKSUM", "header covered");
const semantic = JSON.parse(encode(P2, 2, "save-2"));
semantic.body = JSON.stringify({ ...P2, seeds: -1 });
semantic.digest = digest(semantic.generation, semantic.commitId, semantic.body);
check(inspect(JSON.stringify(semantic)).reason === "SEMANTIC", "hash not semantics");
check(inspect("x".repeat(16385)).reason === "SIZE_OR_TYPE", "bounded input");
check(save(fresh(), P2, 7, "save-2").reason === "GENERATION", "stale writer");

// 4. Readback refusal protects CURRENT.
const tamper = fresh();
const rejected = save(tamper, P2, 1, "save-2", (name, d) => {
  if (name === "candidate.flush") d.write("candidate.tmp", "bad");
});
check(rejected.status === "NOT_SAVED", "bad readback not published");
tamper.crash();
check(recover(tamper).value.generation === 1, "old current preserved");

// 5. Crash matrix also holds when starting from backup recovery.
let repeated = 0;
for (let score = 0; score < 40; score++) {
  for (const cut of STEPS) {
    const d = ok.clone();
    d.write("current", "corrupt");
    d.flushFile("current"); d.flushDirectory(); d.crash();
    const p = { ...P2, score };
    const result = save(d, p, 1, "repair", name => {
      if (name === cut) throw new Error("STOP");
    });
    d.crash();
    const r = recover(d);
    check(Boolean(r.value), "still recoverable");
    check(r.value.generation === (cut === "current.directory" ? 2 : 1),
      "repair cut generation");
    check(r.value.payload.score === (cut === "current.directory" ? score : 10),
      "repair cut score");
    check(inspect(d.read("backup")).kind === "VALID", "backup valid");
    check(result.status !== "SAVED_MODEL", "no false success");
    repeated++;
  }
}
console.log(JSON.stringify({
  successGeneration: recover(ok).value.generation,
  backupGeneration: inspect(ok.read("backup")).generation,
  cutGenerations: cuts.map(x => x.generation),
  cutStatuses: cuts.map(x => x.status),
  repeatedRecoveryCuts: repeated,
  checks
}, null, 2));
```

Đầu ra rút gọn phải có các giá trị sau:

```json
{
  "successGeneration": 2,
  "backupGeneration": 1,
  "cutGenerations": [1,1,1,1,1,1,1,1,1,2],
  "cutStatuses": ["NOT_SAVED","NOT_SAVED","NOT_SAVED","NOT_SAVED","NOT_SAVED","NOT_SAVED","NOT_SAVED","NOT_SAVED","UNKNOWN","UNKNOWN"],
  "repeatedRecoveryCuts": 400,
  "checks": 2059
}
```

Khoảng trắng của JSON có thể khác nếu bạn tự chỉnh cách in; các giá trị mới là điều cần đối chiếu. Nếu sửa luật hoặc bổ sung kiểm tra, số `checks` sẽ đổi. Không được giữ số cũ trong báo cáo sau khi đã thay chương trình.

## 7. Đọc kết quả theo hợp đồng, không theo tên hàm

### 7.1. Chương trình chứng minh điều gì?

Trong lần lưu thành công, reboot mô hình thấy thế hệ 2, điểm 25; backup giữ thế hệ 1. Ma trận mười điểm cắt bắt đầu từ cùng fixture N=1, mỗi hàng chạy độc lập. Chín hàng đầu reboot về 1, hàng cuối về 2.

| Dừng sau | Kết quả caller nhận trong mô hình | Thế hệ sau `crash()` | Diễn giải |
| --- | --- | --- | --- |
| Ghi staging backup | `NOT_SAVED` | 1 | Chưa thử thay current |
| Flush staging backup | `NOT_SAVED` | 1 | Blob backup có thể ổn định, nhưng chưa có commit current mới |
| Readback staging backup | `NOT_SAVED` | 1 | Kiểm tra thành công không đồng nghĩa công bố ứng viên |
| Replace backup | `NOT_SAVED` | 1 | Chỉ đổi đường dự phòng |
| Duy trì tên backup | `NOT_SAVED` | 1 | Đã bảo vệ nguồn tốt trước bước ứng viên |
| Ghi staging ứng viên | `NOT_SAVED` | 1 | Tên staging không là bản hiện hành |
| Flush ứng viên | `NOT_SAVED` | 1 | Blob mới có thể còn sau crash dưới dạng không được chọn |
| Readback ứng viên | `NOT_SAVED` | 1 | Ứng viên tốt nhưng chưa được commit |
| Replace current | `UNKNOWN` | 1 | Góc nhìn live đã đổi; namespace bền trong mô hình vẫn là cũ |
| Duy trì tên current | `UNKNOWN` | 2 | Bản mới tồn tại bền theo mô hình nhưng ACK bị mất |

Bảng không nói một filesystem thật luôn quay về bản cũ sau lỗi ở hàng 9. Trong hệ thống thật, rename có thể tự được đẩy xuống trước thời điểm caller dự đoán; adapter cần chấp nhận tập kết quả hợp lệ phù hợp tài liệu nền tảng. Điều không đổi là không tải một snapshot bị trộn và không suy đoán từ timeout.

### 7.2. Vì sao thử cả điểm lẫn túi đồ

Một assertion chỉ nhìn `generation` chưa đủ. Có thể header đã được cập nhật nhưng body vẫn của thế hệ trước nếu encoder sai. Ma trận kiểm tra cả generation, điểm và hạt giống; inspect kiểm tra digest và semantic payload. Đây là các lớp độc lập, không thay thế nhau.

Trong sản phẩm, thêm các bất biến liên miền thực sự: vật phẩm ở một nơi sở hữu duy nhất, checkpoint tồn tại trong content version được chọn, nhiệm vụ CLAIMED có biên nhận tương ứng, cánh cửa cần chìa phải khôi phục đồng bộ. Đừng “sửa” từng trường riêng để vừa miền rồi bỏ qua quan hệ.

### 7.3. Phục hồi từ backup cũng phải chịu được lỗi

Bốn trăm ca cuối bắt đầu từ primary bị hỏng trong RAM giả và backup hợp lệ. Với 40 giá trị điểm ứng viên và mười điểm cắt, mô hình phải vẫn có một nguồn hợp lệ sau reboot. Điều này kiểm tra một tình huống hay bị quên: đường “sửa bản chính” cũng có thể bị ngắt, không chỉ đường lưu thông thường.

Không phải 400 seed ngẫu nhiên và không phải benchmark. Chúng là 400 tổ hợp xác định của hai vòng lặp. Điểm khác nhau giúp phát hiện việc hàm giữ nhầm payload cũ hoặc biến dùng chung, không tạo bằng chứng xác suất về tần suất hỏng ổ đĩa.

### 7.4. Readback kiểm tra gì và không kiểm tra gì?

Ví dụ so sánh byte ứng viên với byte đã tạo rồi inspect. Cố tình thay staging thành chuỗi `bad` sau bước flush khiến readback từ chối trước replace current.

Tuy nhiên, readback từ cùng cache có thể trả đúng dữ liệu ngay cả khi thiết bị chưa duy trì nội dung qua mất điện. Trong mô hình, `flushFile` và `flushDirectory` có hiệu lực chính xác như định nghĩa. Với backend thật, bài test đọc lại chỉ là một phần của quy trình, không tự thay thế flush và kiểm thử sự cố nền tảng.

### 7.5. Bộ nhớ giả không có dọn rác blob

`MemoryDisk` giữ blob mồ côi để tách rõ nội dung và tên; không tự thu gom sau mỗi replace. Vì thế nó **không** là mô hình bộ nhớ ổn định qua một triệu lần lưu. Tính đúng của protocol ở ví dụ không cấp phép tích lũy tệp staging hoặc backup vô hạn trong sản phẩm.

Khi triển khai backend, định nghĩa chính sách dọn rác sau khi đã biết commit/recovery ổn định. Chỉ xóa artifact do save service sở hữu, có danh tính và không còn được manifest/slot sống tham chiếu. Không dọn theo mẫu tên quá rộng và không xóa tệp chưa rõ nguồn gốc trong nhánh phục hồi.

## 8. Đưa thiết kế vào game thật mà không mang theo giả định sai

### 8.1. Adapter là nơi phải chứng minh hợp đồng

Không sao chép `MemoryDisk` thành `DiskAdapter` chỉ bằng thay `Map.set` với một API ghi. Hãy viết tài liệu cho từng primitive:

| Primitive trừu tượng | Câu hỏi phải trả lời trên nền tảng đích |
| --- | --- |
| Tạo staging | Có tạo tên riêng an toàn? Có tránh hai writer dùng chung tên? Quota và lỗi hết dung lượng được báo thế nào? |
| Ghi đủ byte | API có ghi ngắn không? Phải lặp cho tới đủ hay wrapper đã làm? Lỗi/hủy có để lại phần đã ghi không? |
| Flush nội dung | Mức cam kết với thiết bị là gì? Cần API/flag nào? Có giới hạn filesystem/container không? |
| Readback | Đọc đúng path/handle và đúng byte? Phân loại lỗi I/O riêng được không? |
| Replace | Cùng volume? Có atomic theo hợp đồng không? Reader/antivirus/handle khác ảnh hưởng thế nào? Lỗi có trạng thái trung gian nào? |
| Duy trì metadata | Cần bước riêng hay container transaction đã bao phủ? Callback biểu thị điều gì? |
| Khóa writer | Trong tiến trình, nhiều tiến trình và đồng bộ nền có thực sự cùng phối hợp không? |
| Recovery | Chính sách chọn nguồn, quarantine và giữ lịch sử có hoạt động sau mọi trạng thái được hỗ trợ không? |

Tài liệu Node cảnh báo việc sửa cùng tệp đồng thời cần phối hợp và việc hủy ghi không nhất thiết dừng mọi byte đã đi vào hệ điều hành. Từ đó rút ra yêu cầu thiết kế: caller phải chờ kết quả, quản lý quyền writer và không hiểu abort là rollback. Đây không phải mời gọi viết trực tiếp lên save thật để thử.

### 8.2. Với Godot hoặc engine tương tự

Nhóm đối tượng persistent và dữ liệu JSON có thể giúp xây snapshot. Nhưng ví dụ serialization trong tài liệu engine không tự là giao thức crash-safe hoàn chỉnh. Phân biệt:

- Scene/runtime adapter thu DTO ở ranh giới nhất quán.
- Serializer/validator kiểm tra dữ liệu.
- Save backend công bố và xác nhận theo nền tảng.
- Recovery service chọn bản và trả chẩn đoán.
- UI chỉ phản ánh kết quả đã được backend xác nhận.

Đừng lưu cả node, handle âm thanh hay con trỏ vật lý. DTO chỉ giữ ID và trạng thái cần tái tạo; runtime mới được dựng sau khi snapshot được chấp nhận. Nếu đang dùng save API của nền tảng, theo giao thức container và giới hạn quota của API đó, không lén thao tác thêm các tệp nội bộ mà backend quản lý.

### 8.3. Với SQLite

Nếu chọn cơ sở dữ liệu, dùng transaction, backup API và cấu hình đúng của cơ sở dữ liệu. Không áp dụng giao thức tự rename tệp lên một database đang mở rồi cho rằng đó là snapshot nhất quán. Tài liệu SQLite có cơ chế commit riêng và API backup để tạo bản nhất quán theo hợp đồng của thư viện.

Điều này cũng là một bài học về ranh giới trách nhiệm: càng dựa vào hệ thống có giao thức phục hồi sẵn, càng cần hiểu cách sử dụng nó thay vì chồng một lớp sao chép tệp tùy ý lên trên. Bài không triển khai SQLite, không đánh giá chế độ journal và không đưa ra bảo đảm cho cấu hình database cụ thể.

### 8.4. Đọc xong chưa được xóa bản cũ

Một bản tải vào RAM thành công chưa làm bản mới bền hơn. Nếu recovery đã chọn backup, giữ backup cho tới khi một save-repair mới hoàn tất hợp đồng của backend. Có thể giữ bản hỏng dưới dạng quarantine để chẩn đoán, nhưng cần giới hạn dung lượng, tránh tự upload dữ liệu và cho phép người chơi quản lý theo chính sách sản phẩm.

Quarantine là thao tác có thể thay đổi hiện trạng; thứ tự của nó phải nằm trong thiết kế recovery. Mô hình chỉ đọc nguồn khi recover và chưa thực hiện quarantine để không gộp thêm tác dụng phụ vào đường tải.

## 9. Chiến lược backup và trải nghiệm phục hồi

### 9.1. Bản dự phòng cùng slot khác với sao lưu độc lập

Một `backup` cùng volume giúp khi snapshot mới bị hỏng hoặc commit chưa xong. Nó không giúp nếu người chơi mất cả thiết bị, quota bị xóa, thư mục bị mất hoặc hệ thống lưu trữ hỏng toàn miền. Sao lưu ngoài thiết bị, version history hay cloud có thể giải quyết rủi ro khác, nhưng cần quyền, danh tính, mã hóa khi phù hợp và chính sách conflict riêng.

Không tự thêm truyền dữ liệu ra ngoài chỉ để gọi đó là backup. Người dùng cần biết dữ liệu nào rời thiết bị và ai có thể truy cập. Khi thiết kế trong game, hãy tách save cục bộ khỏi đồng bộ, trạng thái online và biên nhận server.

### 9.2. Chọn độ sâu lịch sử theo mục tiêu phục hồi

Nếu chỉ giữ một backup, bản hỏng có thể chưa được phát hiện ngay. Nhiều lần lưu hợp lệ về mặt checksum nhưng sai logic có thể thay hết lịch sử tốt. Có thể giữ vòng snapshot theo thế hệ hoặc mốc quan trọng, song chi phí tăng và mọi bản cũng cần kiểm tra.

Hai câu hỏi hữu ích:

- **Mất tối đa bao nhiêu tiến trình còn chấp nhận được?** Ví dụ muốn có bản trước khi vào một khu mới.
- **Mất bao lâu để người chơi trở lại trạng thái chơi được?** Có cần tải màn dự phòng hoặc bỏ qua hiệu ứng tùy chọn không?

Đây là mục tiêu sản phẩm, không phải số đo sinh ra từ chương trình trong RAM. Lịch sử nhiều bản không thể chữa mọi lỗi logic nếu validator và quy trình thu snapshot cùng sai.

### 9.3. Thông báo ngắn nhưng đủ quyền quyết định

| Tình huống | Nội dung giao diện nên truyền đạt | Hành động tránh tự làm |
| --- | --- | --- |
| Có backup tốt, current lỗi | Có bản dự phòng; nêu checkpoint/thế hệ/thời điểm đáng tin cậy và phần tiến trình có thể mất | Không lặng lẽ tải rồi báo như không có gì xảy ra |
| Không rõ kết quả lưu | Đang kiểm tra lần lưu; chưa nhận thêm lệnh ghi cho cùng slot | Không nhắc người chơi bấm Lưu liên tục |
| Version mới hơn | Bản này cần phiên bản trò chơi phù hợp | Không ghi mặc định đè lên file |
| Cả hai bản không dùng được | Chưa thể tải; giữ bản hiện có; chỉ rõ lựa chọn khôi phục/nhập bản khác theo sản phẩm | Không tự reset và autosave ngay |
| Hết dung lượng | Chưa lưu được; tiến trình trong phiên vẫn còn nếu runtime còn chạy | Không xóa backup tốt để cố giành chỗ mà không có giao thức thay thế an toàn |

Thông báo “backup cũ 12 phút” chỉ dùng khi mốc thời gian thật sự có nguồn đáng tin. Clock thiết bị có thể thay đổi; generation hữu ích cho thứ tự trong slot nhưng không đo thời lượng đã mất.

### 9.4. Nhật ký chẩn đoán tối thiểu

Ghi commit ID, slot nội bộ giả danh hóa phù hợp, phase, mã lỗi chuẩn hóa, generation, version, kích thước và kết quả validate. Không ghi toàn bộ payload của người chơi vào log mặc định; thông tin tên nhân vật, nội dung người dùng nhập hoặc ID có thể riêng tư.

Nếu lỗi bị lặp, giới hạn tốc độ log và giữ một số báo cáo đại diện. Không để telemetry của chính hệ thống phục hồi làm đầy chỗ lưu. Trong mã, `reason` chỉ là nhãn mô hình; production cần chuyển lỗi thành thông điệp ổn định thay vì phơi path hoặc chi tiết hệ thống không cần thiết ra UI.

## 10. Kế hoạch kiểm thử ngoài ví dụ

### 10.1. Từ bảng cắt tới fault model

Đầu tiên liệt kê từng primitive có thể có tác dụng phụ. Chèn lỗi trước và sau lời gọi; thêm trường hợp tác dụng phụ đã chạy nhưng callback bị mất. Ví dụ trong bài chỉ chèn sau mười bước, đủ minh họa prefix states nhưng chưa bao phủ mọi trạng thái lỗi nội tại.

Với adapter thật, kế hoạch kiểm thử chuyên biệt nên bao gồm lỗi I/O, ghi ngắn, quota, mất quyền, tệp khóa, đóng ứng dụng, thiết bị suspend và các tình huống mà nền tảng cho phép thử trong sandbox của nhà phát triển. Không gây mất điện hay làm hỏng thiết bị cá nhân để chứng minh ý tưởng; dùng cơ chế test được nền tảng hỗ trợ và dữ liệu dùng một lần.

### 10.2. Các trục cần tách

- Bản nguồn: current hợp lệ; current lỗi/backup tốt; không có nguồn; version không tương thích.
- Nội dung ứng viên: hợp lệ; sai kiểu; thiếu trường; tham chiếu content cũ; tràn giới hạn.
- Điểm dừng: trước staging, giữa chuẩn bị backup, giữa ứng viên, trong replace, sau commit trước ACK.
- Caller: retry đúng commit; retry đổi payload; yêu cầu generation cũ; runtime mới với callback cũ.
- Tài nguyên: dung lượng, số snapshot, thời gian làm việc mỗi frame, tuổi của snapshot.
- Backend: file cục bộ, save container hoặc database; mỗi loại có hợp đồng và suite riêng.

Không nhân số tổ hợp rồi gọi đó là độ phủ hoàn chỉnh. Ghi rõ tổ hợp nào đã chạy, tổ hợp nào bị bỏ, điều kiện môi trường và phiên bản. Một ma trận có định danh giúp tái hiện tốt hơn câu “đã test crash”.

### 10.3. Bất biến quan trọng hơn đường đi vui vẻ

Các assertion nên hỏi:

- Có ít nhất một nguồn commit hợp lệ sau mọi prefix trong fault model đã khai báo không?
- Bản được tải có thuộc đúng profile/content schema không?
- Nếu kết quả chưa rõ, caller có ngăn writer kế tiếp cho tới khi đối chiếu không?
- Lỗi ở đường sửa current có làm mất backup đang cứu không?
- Không một nhánh lỗi nào tự tạo save mặc định rồi ghi đè chứng cứ?
- Số tệp staging/backup và chi phí validator có giới hạn không?

Một checksum sai là kết quả mong đợi trong ca chèn lỗi; đừng làm test pass bằng cách bỏ xác minh hoặc nới validator. Ngược lại, nếu ứng viên bị từ chối đúng nhưng UI vẫn báo “Đã lưu”, đây vẫn là lỗi sản phẩm.

### 10.4. Tách hồi quy dữ liệu với test nền tảng

Giữ các fixture chuỗi hỏng, schema cũ, payload sai liên kết và trạng thái sau lỗi như dữ liệu học tập nhỏ. Không đưa save thật của người chơi vào repository test nếu chưa có quyền và xử lý riêng tư phù hợp.

Fixture mô hình có thể chạy nhanh ở mỗi thay đổi. Test filesystem/container cần chạy trên target build và các nền tảng được hỗ trợ. Cả hai bổ sung nhau: model test bắt lỗi thứ tự; test nền tảng kiểm tra adapter có thực sự thỏa các giả định đó không.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể kiểm chứng | Cách sửa theo trách nhiệm đúng |
| --- | --- | --- |
| Save thỉnh thoảng kết thúc giữa JSON | Ghi trực tiếp current; tiến trình dừng hoặc hủy sau một phần byte | Stage dưới tên riêng và chỉ publish sau validate |
| Có backup nhưng cả hai cùng hỏng | Sao chép current lỗi sang backup trước khi kiểm tra | Chỉ giữ nguồn đã qua kiểm tra đầy đủ |
| JSON parse được nhưng túi đồ sai | Validator chỉ kiểm tra cú pháp | Kiểm tra miền và ràng buộc liên trường trước publish |
| Tải nhầm tiến trình chưa hoàn thành lưu | Recovery lấy staging có số thế hệ lớn nhất | Tuân chính sách commit, bỏ qua staging chưa công bố |
| Lỗi đồng bộ nhưng UI nói đã rollback | Catch mọi lỗi và gán “không xảy ra” | Tách ranh giới may-have-published; trả UNKNOWN và đối chiếu |
| Đọc lại đúng nhưng sau reboot vẫn mất | Confuse cache readback với durability | Ánh xạ/kiểm tra flush và metadata theo backend |
| Một save mới ghi đè save khác | Nhiều writer cùng slot, kiểm tra generation không đồng bộ | Tuần tự hóa quyền writer xuyên toàn giao dịch |
| Bấm hủy làm mất bản đang lưu | Abort bị hiểu thành hủy nguyên tử | Chặn xuất bản nếu chưa bắt đầu; sau publish cần reconcile |
| Game reset khi mở bằng build cũ | Unsupported bị coi như corrupt rồi khởi tạo mặc định | Phân loại tương thích riêng và không ghi đè |
| Sửa current một lần nữa lại mất backup | Đường repair không được test chèn lỗi | Chạy crash matrix cả từ trạng thái RECOVERED |
| Backup dung lượng tăng vô hạn | Artifact/retention không có lifecycle | Dọn theo tham chiếu sau commit an toàn, với giới hạn rõ |
| Save hợp lệ nhưng người chơi mất hạt giống | DTO trộn tick hoặc restore không đồng bộ world/inventory | Thu snapshot nhất quán và publish runtime theo giao dịch |
| Log báo tệp không tồn tại dù thực tế chỉ chưa đọc được | Gộp mọi I/O exception thành missing | Giữ loại lỗi và chỉ khởi tạo mới theo bằng chứng slot trống |
| Chọn backup cũ nhưng không báo gì | UX không thể hiện rollback tiến trình | Nêu rõ nguồn được tải và lựa chọn tiếp tục |
| Hash đúng nên cho rằng không thể bị sửa | Checksum bị nhầm với xác thực/thẩm quyền | Giới hạn claim; dùng nguồn thẩm quyền riêng khi cần |
| Bộ test giả cho cảm giác đã chống mọi crash | Mô hình chỉ có một kết quả persistence cho mỗi prefix | Công bố fault model, bổ sung kiểm thử adapter target |

Điều tra bằng cách giữ snapshot byte và nhật ký phase của ca thử, dựng lại trạng thái trong sandbox rồi chạy validator. Không “thử sửa” trên bản duy nhất còn lại. Nếu không biết một lỗi là corruption hay incompatibility, giữ nguyên dữ liệu và trả trạng thái chặn có thể giải thích.

## 12. Bài thực hành

Mỗi bài là một ca độc lập; không mang thế hệ, buffer hay checksum từ bài trước sang. Các dữ kiện kích thước trong bài 6 là giả định tính toán riêng, không phải số byte của chương trình.

### Bài 1. Đọc ma trận mười điểm cắt

Bắt đầu mỗi lần từ `fresh()`, lưu P2 với `expectedGeneration=1`, `commitId=save-2`. Chèn lỗi sau đúng một bước trong `STEPS`, rồi gọi `crash()` và `recover()`.

**Yêu cầu:** lập hai dãy mười phần tử: status caller nhận và generation tải được sau crash. Giải thích vì sao hai hàng cuối cùng đều UNKNOWN nhưng khác kết quả tải. Không dùng việc điểm đã đổi trong góc nhìn live để kết luận durability.

### Bài 2. Chọn nguồn, không chọn file mới nhất

Xét ba ca riêng:

- A: current bị cắt giữa JSON; backup hợp lệ generation 7, score 40; candidate.tmp hợp lệ generation 9, score 100 nhưng chưa commit.
- B: current có envelope version 2; backup là version 1 hợp lệ generation 7.
- C: current và backup đều sai JSON; metadata chưa cho phép tạo slot mới.

**Yêu cầu:** ghi status, nguồn/score nếu có và hành động tuyệt đối không tự làm trong từng ca. Version 2 chưa được chương trình hiểu.

### Bài 3. Phân biệt checksum, ngữ nghĩa và tương thích

Tạo bốn bản độc lập từ `encode(P2, 2, "save-2")` trong bộ nhớ:

1. Đổi generation thành 3, không tính lại digest.
2. Đổi body thành P2 có `seeds=-1`, tính lại digest khớp header và body.
3. Đổi version thành 2.
4. Truyền chuỗi 16.385 ký tự ASCII vào inspect.

**Yêu cầu:** nêu nhãn kết quả theo thứ tự kiểm tra của mã. Ca 2 cho thấy điều gì về checksum? Ca 3 có chứng minh tệp do build mới thật sự tạo không?

### Bài 4. Mất ACK và retry

Từ `fresh()`, dùng cùng P2 và save-2 cho hai lần thử độc lập:

- A: dừng sau current.replace, quan sát generation live, rồi crash.
- B: dừng sau current.directory, rồi crash.

**Yêu cầu:** ghi generation live trước crash ở A, generation sau crash ở A/B. Với B, retry đúng save-2/P2/expectedGeneration 1 cho kết quả gì? Retry cùng ID nhưng đổi score về 10 cho kết quả gì? Vì sao trạng thái ALREADY_PRESENT không nên được dịch thành một bằng chứng độ bền phần cứng phổ quát?

### Bài 5. Không đầu độc backup

Từ một disk có current generation 2/P2 và backup generation 1/P1 đã ổn định như biến `ok`, tạo clone rồi làm current không hợp lệ **chỉ trong mô hình**, flush theo mô hình. Recovery đang dùng backup generation 1.

Sau đó lưu P2 với commitId repair-2 và expectedGeneration 1, nhưng ngay sau backup.flush dùng callback giả thay backup.tmp bằng chuỗi `bad`.

**Yêu cầu:** xác định phase từ chối, status, nguồn và generation sau crash. Kiểm tra backup đã commit còn nguyên. Không mở bất kỳ tệp thật nào để làm bài.

### Bài 6. Tính dung lượng mà không bịa bảo đảm

Giả sử byte có tên live của current là 3.000, backup cũ 3.000, ứng viên mới 4.500. Sao chép nguồn tốt tạo staging backup 3.000. Chỉ xét một writer và đúng giao thức bài học, bỏ qua chi phí filesystem để tính phần có tên:

- Ở sau backup.write có bao nhiêu byte mang tên live?
- Sau backup.directory rồi candidate.write có bao nhiêu?
- Sau lưu thành công, hai tên current và backup tổng bao nhiêu?
- Con số lớn nhất vừa tính có đủ làm quota vật lý an toàn cho mọi filesystem hoặc cho MemoryDisk chạy lặp vô hạn không? Nêu ít nhất ba chi phí/ràng buộc còn thiếu.

## 13. Đáp án và lập luận đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

### Đáp án 1

Status: tám lần NOT_SAVED, rồi hai lần UNKNOWN. Generation: chín lần 1, rồi 2. Hàng current.replace đã đổi góc nhìn live nhưng stableNames vẫn chỉ current cũ, nên crash mô hình tải 1. Hàng current.directory đã chốt namespace mới trước khi callback chèn lỗi, nên crash tải 2 mặc dù caller chưa nhận thành công.

Đây là kết quả của chính fault model, không phải lời khẳng định về mọi kết quả rename của filesystem thật. Nếu một adapter cho phép tên mới tự bền trước flush cuối, ma trận adapter phải chấp nhận kết quả đó nhưng vẫn bảo vệ snapshot toàn vẹn.

### Đáp án 2

A trả RECOVERED, nguồn backup, generation 7 và score 40. candidate 9 không được commit nên bỏ qua. Không tải nó hoặc xóa backup vì timestamp mới hơn.

B trả INCOMPATIBLE và không cung cấp snapshot chơi được theo chính sách tự động. Có thể sản phẩm cho người chơi lựa chọn phục hồi bản cũ sau khi hiểu mất tiến trình; đó là luồng khác, không phải lén hạ cấp rồi ghi đè.

C trả BLOCKED. Không tự reset, không auto-save một DTO rỗng. Cần giữ nguyên dữ liệu và trình bày phương án khôi phục/slot mới nếu người chơi chọn rõ ràng.

### Đáp án 3

1. INVALID/CHECKSUM vì digest bao gồm generation.
2. INVALID/SEMANTIC dù digest khớp: số hạt giống âm vi phạm schema và miền.
3. UNSUPPORTED từ inspect; nếu là current, recover trả INCOMPATIBLE.
4. INVALID/SIZE_OR_TYPE trước parse.

Checksum không thay semantic validation và không chứng minh tính xác thực. Version 2 chỉ là tín hiệu chưa hiểu định dạng; có thể là corruption ở trường version. Chặn bảo thủ giúp tránh hạ cấp mù, không xác nhận nguyên nhân lịch sử của byte.

### Đáp án 4

A có generation live bằng 2 nhưng sau crash là 1. B sau crash là 2. Retry đúng save-2 và đúng body trả ALREADY_PRESENT trước kiểm tra expectedGeneration; cùng ID nhưng body khác trả CONFLICT/COMMIT_ID_REUSED.

ALREADY_PRESENT nói rằng snapshot được chọn hiện mang commitId và body đó. Nó không tự thực hiện flush thêm, không giữ receipt vô hạn và không xác nhận mọi phần cứng. Nếu bản khớp đến từ backup, kết quả còn ghi rõ source=backup; không được che việc tiến trình mới hơn có thể đã mất.

### Đáp án 5

Readback backup thất bại ở backup.readback, trước mayHavePublished. Hàm trả NOT_SAVED. Tên backup chưa bị replace nên sau crash vẫn RECOVERED từ backup generation 1; current vẫn hỏng. Dữ liệu P1 của backup đã commit không bị thay bởi chuỗi bad.

Điều quan trọng không phải “có bắt exception” mà là exception xảy ra trước khi tên backup được thay. Nếu hệ thống copy current hỏng trực tiếp vào backup đang dùng, catch sau đó cũng không khôi phục lại byte tốt đã mất.

### Đáp án 6

Sau backup.write: 3.000 + 3.000 + 3.000 = 9.000 byte có tên. Sau backup.directory và candidate.write: 3.000 + 3.000 + 4.500 = 10.500 byte có tên. Sau thành công: 4.500 + 3.000 = 7.500 byte giữa current và backup.

10.500 chỉ là đỉnh của các tên live trong giả định. Nó bỏ qua block allocation/metadata/journal, tệp tạm còn từ lần trước, blob cũ còn được handle/transaction giữ, quota container và overhead mã hóa/nén nếu có. MemoryDisk còn giữ blob mồ côi nên chạy nhiều vòng có thể tích lũy vượt hẳn con số này. Không dùng phép cộng đó làm bảo đảm dung lượng thực tế; cần backend quota/reservation và cleanup đã kiểm chứng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Snapshot nhất quán khác với công bố nguyên tử ở điểm nào?
2. Vì sao nguồn backup phải được validate trước khi rotation?
3. Candidate có checksum đúng và generation lớn hơn current có được tự tải không?
4. Lệnh replace trả lỗi có chứng minh current chưa thay đổi không?
5. Vì sao unsupported version không nên bị gộp vào reset mặc định?
6. Đọc lại đúng byte có chứng minh thiết bị chịu được mất điện không?
7. Một backup cùng volume không giải quyết rủi ro nào?
8. Mô hình 400 ca recovery đã test gì, và chưa test gì?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. **Snapshot nhất quán** giữ các trường cùng một trạng thái logic, còn **công bố nguyên tử** kiểm soát reader thấy bản cũ hoặc bản mới khi thay bản. Công bố một DTO trộn tick một cách hoàn hảo vẫn lưu sai tiến trình.
2. Validate nguồn trước rotation để không sao chép primary đã hỏng lên bản tốt cuối cùng. Khi đang chạy từ backup, chính backup đã được kiểm tra phải tiếp tục được bảo vệ qua mọi bước repair.
3. Không. Checksum đúng chỉ xác nhận thông điệp khớp digest; generation lớn không cấp quyền commit. Candidate chưa được công bố phải bị bỏ qua theo chính sách reader của bài.
4. Không. Replace có thể đã tạo tác dụng phụ trước khi báo lỗi. Từ ranh giới có thể publish, caller trả `UNKNOWN` và đối chiếu commit thay vì báo chắc chắn chưa lưu hoặc đã rollback.
5. Unsupported chỉ nói build hiện tại chưa hiểu định dạng, không chứng minh phải xóa dữ liệu. Cần build/migration tương thích hoặc lựa chọn phục hồi được giải thích; reset rồi autosave có thể phá bản tiến trình mới còn hợp lệ.
6. Không. Readback có thể đi qua cache; nó kiểm tra byte nhìn thấy, không xác nhận mọi tầng thiết bị đã giữ dữ liệu. Flush, công bố metadata và kiểm thử adapter đích là các hợp đồng riêng.
7. Backup cùng volume không bảo vệ khỏi mất cả thiết bị/miền lưu, xóa cả vùng lưu hoặc một lỗi logic đã lan qua hết lịch sử. Sao lưu độc lập có chính sách quyền và conflict riêng, không được tự truyền payload ra ngoài.
8. Bốn trăm ca xác định kiểm tra 40 payload điểm × 10 điểm cắt khi bắt đầu từ current hỏng và backup hợp lệ; chúng đối chiếu generation, điểm, backup và không báo thành công sai. Chưa kiểm tra OS, flash controller, engine, xác suất hỏng hay trải nghiệm người chơi thật.

</details>

## 15. Checklist nghiệm thu

Trước khi gọi một đường lưu là sẵn sàng, đối chiếu từng điều kiện với test hoặc hợp đồng backend cụ thể:

- [ ] Chụp DTO ở cùng ranh giới logic; validator từ chối sai profile, content version và quan hệ world–inventory.
- [ ] Phân loại riêng missing, lỗi đọc, corruption và incompatibility; không dùng một nhãn để tự cho phép reset.
- [ ] Chỉ một writer sở hữu slot xuyên toàn giao dịch; chứng minh quyền sở hữu không chỉ là nút UI đang khóa.
- [ ] Chạy ma trận staging, rotation và repair; sau mỗi prefix thuộc fault model vẫn còn một nguồn commit hợp lệ.
- [ ] Ghi rõ ranh giới công bố, ranh giới durability và ý nghĩa từng ACK; không dùng cache readback làm chứng nhận phần cứng.
- [ ] Có trạng thái `UNKNOWN`, đường reconcile đúng commit/body và ngăn writer kế tiếp trước khi kết quả được giải quyết.
- [ ] Thử tải backup qua kiểm tra byte và ngữ nghĩa; không chỉ kiểm tra rằng tên backup tồn tại.
- [ ] Giữ dữ liệu khi không còn bản dùng được hoặc gặp version lạ; không reset/ghi đè chứng cứ thiếu quyết định được phép.
- [ ] Giới hạn dung lượng, staging, backup và độ sâu lịch sử theo hợp đồng backend, kể cả artifact mồ côi sau lỗi.
- [ ] Ghi phiên bản, target, fault model, kết quả và ca chưa chạy trong ma trận; tách model test khỏi test nền tảng.
- [ ] Validate lại snapshot trước khi dựng runtime mới; chỉ publish world, nhân vật và vật phẩm sau khi mọi liên kết đạt.
- [ ] Kiểm tra log chỉ chứa chẩn đoán tối thiểu được phép; giới hạn tốc độ và không tự tải payload nhạy cảm ra ngoài.

Chấp nhận một bản cũ hợp lệ là quyết định phục hồi có thể giải thích. Chấp nhận một bản hỗn hợp vì muốn game tiếp tục chạy nhanh là lỗi thiết kế. Khi chưa biết giao dịch đã tới đâu, sự trung thực của trạng thái UNKNOWN bảo vệ cả tiến trình lẫn niềm tin của người chơi.

## 16. Tài liệu tham khảo

Các nguồn dưới được đối chiếu khi biên soạn. Mã, dữ kiện 10→25 điểm, mười điểm cắt và mọi kết quả kiểm thử trong bài là mô hình tự xây dựng; các tài liệu không xác nhận các số liệu đó. Hãy khóa phiên bản runtime/engine và kiểm tra tài liệu nền tảng đích trước khi viết adapter thật.

1. [Node.js — File system](https://nodejs.org/api/fs.html): hợp đồng ghi, đồng bộ và trách nhiệm phối hợp các sửa đổi đồng thời; không suy ra một bảo đảm crash-safe đa nền tảng chỉ từ wrapper ghi.
2. [Node.js — Crypto, createHash](https://nodejs.org/api/crypto.html#cryptocreatehashalgorithm-options): API tạo digest dùng trong ví dụ; checksum không được dùng làm bằng chứng thẩm quyền vật phẩm.
3. [SQLite — Atomic Commit](https://www.sqlite.org/atomiccommit.html): cách một hệ thống giao dịch tách các bước ghi và phục hồi; bài này không sao chép hay triển khai thuật toán SQLite.
4. [SQLite — Online Backup API](https://www.sqlite.org/backup.html): tham khảo khi dùng SQLite thay vì tự sao chép một database đang hoạt động.
5. [Microsoft — ReplaceFileW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-replacefilew): đối chiếu điều kiện và trạng thái lỗi của primitive thay thế trên Windows; đây không phải implementation adapter của ví dụ.
6. [Microsoft — FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers): đối chiếu flush với loại handle và backend được hỗ trợ, không gộp với thao tác rename.
7. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): xác định đối tượng persistent và dữ liệu cần serialize; bước này không tự thay cho protocol phục hồi đã kiểm chứng.
