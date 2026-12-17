# Thiết kế mục tiêu ngắn hạn và hành trình dài hạn

> **Trọng tâm bài học:** Liên kết mục tiêu trước mắt với cột mốc và đích dài hạn bằng kết quả gameplay có thể kiểm chứng, thay vì chỉ kéo dài danh sách công việc.
> **Nguyên tắc cốt lõi:** Sự thật tiến trình đã xác nhận phải tách khỏi gợi ý và ghim của người chơi; phương án thay thế và nội dung tùy chọn không được biến thành khoản nợ để đạt kết thúc chính.

## Mục tiêu học tập

- Phân biệt hành động tức thời, mục tiêu ngắn hạn, cột mốc trung hạn và đích dài hạn bằng kết quả quan sát được.
- Viết một mục tiêu có động từ, đối tượng, điều kiện hoàn thành và lý do gắn với hành trình.
- Biểu diễn quan hệ bắt buộc, lựa chọn thay thế và nhánh tùy chọn mà không bắt người chơi làm mọi việc.
- Tách tiến trình đã được gameplay xác nhận khỏi gợi ý, mục tiêu đang ghim và phần trình bày.
- Thiết kế màn quay lại trò chơi không đòi người chơi nhớ mọi chi tiết từ phiên trước.
- Kiểm tra logic mở khóa và đường đến kết thúc, đồng thời nêu rõ điều gì vẫn cần kiểm chứng trong bản dựng và với người chơi thật.

Trong một trò chơi chơi đơn, người chơi không có đồng đội luôn nhắc mình nên làm gì tiếp theo. Thế giới, luật chơi, phản hồi và nhật ký phải cùng giúp họ trả lời ba câu hỏi: **việc trước mắt là gì, việc đó làm thay đổi điều gì, và thay đổi ấy có ý nghĩa gì với hành trình lớn hơn?**

Bài học xây dựng một nguyên mẫu nhà kính phi bạo lực: người chơi khôi phục nguồn nước, chăm cây, thắp sáng lối đi và mở kho hạt giống. Ví dụ tập trung vào thiết kế mục tiêu và mô hình tiến trình. Chương trình chạy được bằng JavaScript, không phụ thuộc engine và không phát sinh tệp lưu thật. Mọi khoảng thời gian trong bảng thiết kế là **ước lượng của tác giả**, không phải số đo chơi thử.

## 1. Bối cảnh và kiến thức chuẩn bị

Kiến thức đầu vào gồm biến, hàm, mảng, tập hợp, điều kiện và ý tưởng trạng thái trong game loop. Đọc được JavaScript cơ bản sẽ giúp chạy phần thực hành; không cần biết trước một hệ thống nhiệm vụ cụ thể.

Sản phẩm sau bài không phải một danh sách việc làm dài hơn. Đó là một **hợp đồng trải nghiệm**: người chơi có thể chọn việc hợp lệ, thấy hậu quả phù hợp, dừng ở một điểm có nghĩa và quay lại mà vẫn hiểu hành trình.

## 2. Bốn độ gần của một mục tiêu

### 2.1. Hành động không đồng nghĩa với mục tiêu

“Nhấn nút tương tác” mô tả một thao tác. “Bật đèn lối đi” mô tả một thay đổi mong muốn trong thế giới. “Khôi phục nhà kính” gom nhiều thay đổi có quan hệ. “Mở lại kho hạt giống để chuẩn bị mùa sau” đem lại bối cảnh dài hơn.

Một nút có thể kích hoạt nhiều hành động mà không tạo ra mục tiêu có ý nghĩa. Ngược lại, một mục tiêu có thể đạt bằng nhiều cách điều khiển hoặc nhiều phương án giải quyết. Vì vậy, không nên đồng nhất số lần nhấn nút, số thao tác thành công và tiến độ của toàn hành trình.

| Tầng | Câu hỏi người chơi đang giải quyết | Ví dụ trong nhà kính | Loại bằng chứng |
| --- | --- | --- | --- |
| Hành động tức thời | Tôi điều khiển thế nào? | Tương tác với bảng khảo sát | Đầu vào và kết quả gameplay |
| Ngắn hạn | Tôi có thể hoàn thành việc gì tiếp? | Lắp máng hứng nước | Nguồn nước đã được xác nhận |
| Trung hạn | Một phần thế giới đã thay đổi ra sao? | Khôi phục nhà kính | Cây ổn định và lối đi có đèn |
| Dài hạn | Tôi đang hướng đến điều gì? | Mở kho hạt giống | Kết thúc một chặng hành trình |

Không có quy tắc chung rằng mục tiêu ngắn phải kéo dài đúng vài phút hoặc đích dài phải kéo dài vài giờ. Một câu đố ngắn vẫn có các tầng này; một trò chơi dài có thể lồng nhiều chặng tương tự. Quan hệ nhân quả quan trọng hơn một ngưỡng thời gian tùy tiện.

### 2.2. Kết quả phải có trước phần thưởng

Giả sử phần thưởng là mở một trang nhật ký. Nếu người chơi chỉ biết “làm để nhận trang”, việc sửa bơm có thể trở thành thao tác đổi vé. Nếu nước thực sự chảy vào luống cây, đường đi mới có ngữ cảnh và trang nhật ký giải thích tác động ấy, phần thưởng trở thành một cách ghi nhận.

Đây không phải yêu cầu mọi trò chơi đều phải có cốt truyện dài. Trong trò giải đố, bản thân việc hiểu một quy luật có thể là ý nghĩa dài hạn. Trong trò xây dựng tự do, người chơi có thể tự chọn dự án. Điều cần tránh là hệ thống tuyên bố có hành trình nhưng các mục tiêu không làm thay đổi năng lực, khả năng lựa chọn hoặc trạng thái có thể nhận ra.

### 2.3. Đích dài hạn là định hướng, không phải khoản nợ

Một đích dài hạn tốt tạo lý do tiếp tục nhưng không làm người chơi cảm thấy phải hoàn thành ngay. Nhà kính có thể cho xem hình ảnh kho hạt giống từ sớm, nhưng không cần liên tục che màn hình bằng lời nhắc “còn thiếu”. Phiên chơi có thể kết thúc sau khi có nguồn nước, với lời tóm tắt điều đã làm và nơi tiếp tục.

Nghiên cứu gốc của Ryan, Rigby và Przybylski về động lực trong trò chơi ghi nhận mối liên hệ giữa cảm nhận tự chủ, năng lực và trải nghiệm chơi. Điều đó là cơ sở để đặt câu hỏi về ý nghĩa lựa chọn, **không** chứng minh đồ thị nhiệm vụ trong bài sẽ làm mọi người thích game hoặc chơi lâu hơn. Xem [nghiên cứu về nhu cầu tâm lý trong trò chơi](https://selfdeterminationtheory.org/SDT/documents/2006_RyanRigbyPrzybylski_MandE.pdf).

## 3. Viết mục tiêu như một hợp đồng

### 3.1. Một mẫu đủ cụ thể để kiểm tra

Mỗi mục tiêu nên có những thành phần sau, dù không phải tất cả đều xuất hiện cùng lúc trên HUD:

1. **Động từ:** khảo sát, nối, chăm, bật, mở.
2. **Đối tượng:** bảng điều khiển, nguồn nước, luống thử nghiệm.
3. **Điều kiện bắt đầu:** điều gì phải đúng trước khi việc này có nghĩa?
4. **Điều kiện hoàn thành:** bằng chứng gameplay nào xác nhận kết quả?
5. **Tác động:** mở ra lựa chọn, khu vực hoặc hiểu biết gì?
6. **Quyền lựa chọn:** bắt buộc, một phương án thay thế hay thực sự tùy chọn?
7. **Điểm tiếp tục:** nếu dừng, người chơi cần nhớ thông tin tối thiểu nào?

Ví dụ chưa rõ: “Chăm sóc nhà kính”.

Ví dụ đã rõ: “Cấp nước cho luống thử nghiệm. Có thể sửa bơm hoặc lắp máng hứng nước; khi một nguồn đã hoạt động, luống cây sẽ mở cho bước chăm sóc tiếp theo.”

Câu sau thể hiện cả điều kiện kết quả lẫn lựa chọn. Không bắt người chơi làm cả hai phương án chỉ vì có hai nút trong nhật ký.

### 3.2. Quan sát được không có nghĩa là phải hiện mọi biến

Bộ mô phỏng có thể giữ các cờ `known`, `water`, `plot`. Người chơi không cần đọc các tên đó. Họ cần nhìn hoặc tiếp cận được những biểu hiện tương đương: sơ đồ đã khảo sát, nguồn nước đã dùng được, cây đã ổn định.

Một nhật ký ghi “đã hoàn thành” trong khi thế giới chưa cập nhật tạo ra mâu thuẫn. Ngược lại, thế giới đã đổi nhưng không có phản hồi dễ hiểu khiến người chơi nghi ngờ việc vừa làm. Hai hướng đều cần được kiểm tra trong bản dựng.

Bài dùng cờ để mô hình hóa sự thật. Nó không biến một cờ thành bằng chứng người chơi đã thấy, hiểu, nhớ hoặc hài lòng.

### 3.3. Đừng gắn kết quả vào ý định

Một yêu cầu “bật đèn” có thể thất bại vì thiếu nguồn, đối tượng đã đổi, cảnh vừa đóng hoặc thao tác chưa tới thời điểm commit. Vì vậy:

- Nhận đầu vào không đồng nghĩa với hoàn thành.
- Chạy hoạt ảnh không đồng nghĩa với hoàn thành.
- Gửi yêu cầu tới đối tượng không đồng nghĩa với hoàn thành.
- Chỉ kết quả gameplay đã chấp nhận mới được đưa vào tiến trình.

Trong nguyên mẫu, hàm `complete` đại diện cho **cổng xác nhận nội bộ đáng tin** sau khi gameplay đã thực hiện việc tương ứng. Nó không được nối trực tiếp với nút “Tôi đã làm xong” trên UI trong sản phẩm thật.

## 4. Đồ thị nhân quả: bắt buộc, thay thế và tùy chọn

### 4.1. Nối bằng kết quả, không bằng một lộ trình cứng

Mô hình nhà kính có tám công việc nhưng chỉ sáu cột mốc chính:

- Khảo sát tạo `known`.
- Sửa bơm **hoặc** lắp máng tạo cùng kết quả `water`.
- Có nước cho phép chăm luống, tạo `plot`.
- Đã khảo sát cho phép bật đèn, tạo `lights`.
- Có cả `plot` và `lights` cho phép khôi phục, tạo `restored`.
- Khôi phục cho phép mở kho, tạo `ending`.
- Ghi chép màu hoa tạo `observed`, không phải điều kiện mở kho.

`AND` nghĩa là cần đủ mọi điều kiện trong một nhóm. `OR` nghĩa là đủ một nhóm thay thế. Với `requiresAny: [["plot", "lights"]]`, chỉ có một nhóm và cần đủ hai cờ. Với `requiresAny: [["a"], ["b"]]`, có thể có `a` hoặc `b`. Gốc dùng `[[]]`: nhóm điều kiện rỗng luôn thỏa.

Trong dữ liệu cụ thể, hai phương án nguồn nước cùng tạo một cờ, nên mục tiêu `bed` chỉ cần `[["water"]]`. Điều này ít phụ thuộc vào tên phương án hơn việc luống cây phải biết mọi nhiệm vụ cung cấp nước.

### 4.2. Nhánh tùy chọn không được bí mật thành bắt buộc

Nếu bài giới thiệu “ghi chép màu hoa là tùy chọn”, nhưng cuối game buộc có ghi chép mới mở kho, nhãn tùy chọn sai. Tương tự, nếu không làm nhánh phụ khiến một vật phẩm bắt buộc không thể có, lựa chọn ấy chỉ là hình thức.

Có thể chủ đích thiết kế kết thúc phụ hoặc phần thưởng riêng cho người khám phá. Khi đó cần phân biệt “không bắt buộc cho kết thúc chính” với “không ảnh hưởng bất cứ điều gì”. Trong ví dụ, ghi chép có giá trị riêng nhưng không thay đổi điều kiện `ending`.

### 4.3. Một cách hoàn thành không chứng minh mọi trạng thái đều ổn

Tìm được một chuỗi hợp lệ tới kho chỉ chứng minh **tồn tại** một cách hoàn thành trong mô hình. Nếu thao tác có thể tiêu vật phẩm, đóng đường hoặc làm mất điều kiện, vẫn có thể xuất hiện trạng thái mắc kẹt.

Chương trình cuối bài duyệt toàn bộ trạng thái tiến trình của ví dụ nhỏ và kiểm tra trạng thái nào còn đường tới kết thúc. Nó có kết quả tốt vì luật được giới hạn rõ: sự thật chỉ được thêm, không có tài nguyên tiêu hao, thời hạn, đường một chiều hay mất vật phẩm. Thêm bất cứ yếu tố nào trong số đó đều đòi mô hình trạng thái và kiểm thử khác.

Không lấy một chứng minh cho cờ tăng đơn điệu để tuyên bố level vật lý có thể đi qua hoặc mọi checkpoint đều an toàn.

## 5. Trao quyền chọn mà không bỏ mặc người chơi

### 5.1. Phân biệt gợi ý với mục tiêu do người chơi ghim

Hệ thống có thể gợi ý một việc đang sẵn sàng. Người chơi có thể ghim một việc khác đang sẵn sàng. Nếu họ ghim lắp máng rồi bật đèn trên đường đi, mục tiêu ghim vẫn nên là lắp máng, thay vì bị hệ thống đổi sang việc đầu tiên vừa mở.

Trong mô hình:

- `suggested` dùng thứ tự ưu tiên do tác giả nội dung đặt.
- `pinned` là lựa chọn rõ ràng của người chơi.
- `current` ưu tiên ghim hợp lệ; nếu không có, mới dùng gợi ý.
- Việc hoàn thành mục tiêu khác không xóa ghim nếu nó vẫn sẵn sàng.
- Ghim không tạo cờ tiến trình và không tự hoàn thành công việc.

Ưu tiên gợi ý không phải tối ưu thời gian, độ vui hay hiệu quả. Dữ liệu đặt sửa bơm trước lắp máng để tạo một đề xuất biên tập. UI nên vẫn trình bày cách khác và không gọi gợi ý ấy là “lựa chọn đúng”.

### 5.2. Lựa chọn phải đổi thứ người chơi quan tâm

Hai phương án có cùng kết quả vẫn có thể có ý nghĩa nếu khác cách thực hiện, cảnh quan thay đổi hoặc kỹ năng được dùng. Nhưng đổi một nhãn trong khi thao tác, đường đi, chi phí và phản hồi đều giống hệt không tự tạo cảm nhận tự chủ.

Với nguyên mẫu:

- Sửa bơm có thể là câu đố nối ống.
- Lắp máng có thể là câu đố sắp xếp hướng dẫn nước.
- Cả hai phục vụ kết quả chung “có nguồn nước”.
- Các khoảng thời gian thiết kế khác nhau không chứng minh một cách khó hơn.
- Không ép hoàn thành phương án còn lại để lấp phần trăm.

Code không triển khai hai câu đố đó. Nó chỉ triển khai sự thay thế ở tầng tiến trình. Chất lượng khác biệt giữa hai hoạt động vẫn phải được làm và quan sát trong game thật.

### 5.3. Không biến sự rõ ràng thành chỉ đường bắt buộc

Một mục tiêu rõ có thể nêu kết quả mà không tiết lộ lời giải. “Đưa nước đến luống phía đông” khác “đi ba bước, xoay van bên trái, nhấn nút màu xanh”. Tùy chọn trợ giúp có thể đi từ nhắc đích đến gợi ý thao tác, nhưng người chơi cần biết mức trợ giúp đang bật.

Một dấu chỉ đường luôn sáng có thể giúp một số người và làm mất ý nghĩa định hướng với người khác. Thiết kế nên cho điều chỉnh phù hợp, đồng thời không được loại bỏ khả năng tiếp cận mục tiêu nếu người chơi cần sự hỗ trợ đó. Không đánh đồng hỗ trợ tiếp cận với “chơi kém”.

## 6. Sản phẩm mẫu: một buổi trở lại nhà kính

### 6.1. Dữ kiện và sản phẩm cần làm

Người chơi điều khiển một robot làm vườn trong nhà kính hư hỏng nhẹ. Đích chính là mở kho hạt giống. Không có đối thủ, thương tích, thời gian đếm ngược hoặc cơ chế mất tiến trình vì nghỉ chơi.

| ID công việc | Điều kiện | Kết quả | Vai trò | Ước lượng thiết kế, phút |
| --- | --- | --- | --- | --- |
| `inspect` | Không có | `known` | Mở đầu | 1–2 |
| `pump` | `known` | `water` | Một phương án nguồn nước | 4–6 |
| `rain` | `known` | `water` | Phương án nguồn nước khác | 2–4 |
| `bed` | `water` | `plot` | Chăm luống | 3–5 |
| `lamps` | `known` | `lights` | Có thể làm sớm | 2–3 |
| `restore` | `plot` và `lights` | `restored` | Cột mốc trung hạn | 2–4 |
| `archive` | `restored` | `ending` | Đích của chặng | 1–2 |
| `journal` | `plot` | `observed` | Tùy chọn | 2–4 |

Sản phẩm gồm một bộ dữ liệu mục tiêu, bộ chuyển trạng thái, bản chiếu nhật ký và một bản tóm tắt quay lại. Không cộng các khoảng trên để hứa thời lượng chơi. Nếu chỉ cộng theo mô hình tác giả, lộ trình máng nước có khoảng 11–20 phút, lộ trình bơm 13–22 phút; chưa có thời gian khám phá, đọc, làm lại, di chuyển hoặc nghỉ.

**Đầu ra nghiệm thu của ca mẫu:** catalog tám công việc, state bất biến, bản chiếu nhật ký và recap ở mục 7 phải tái hiện đúng chuỗi ở mục 6.3. Bản chạy hoàn chỉnh phải cho `reachableProgressStates: 23`, `stranded: 0`, kết thúc chính `6/6` và vẫn để “Ghi chép màu hoa” ở danh sách tùy chọn sẵn sàng; đây là kết quả của mô hình đã khai báo, không phải chứng minh chất lượng trải nghiệm. Khi ghim hoặc snapshot không còn hợp lệ, phần xử lý phải giữ nguyên sự thật hợp lệ hoặc từ chối toàn bộ snapshot theo hợp đồng, không tự bắt làm nhánh phụ hay xóa tiến trình.

### 6.2. Sơ đồ thay đổi trạng thái

```mermaid
flowchart TD
    A["Bắt đầu: chưa có sự thật tiến trình"] --> B["Khảo sát bảng điều khiển"]
    B --> K["Đã hiểu khu nhà kính"]
    K --> P["Sửa bơm tưới"]
    K --> R["Lắp máng hứng nước"]
    K --> L["Bật đèn lối đi"]
    P --> W["Có nguồn nước"]
    R --> W
    W --> D["Chăm luống thử nghiệm"]
    D --> F["Luống cây ổn định"]
    L --> H["Lối đi có đèn"]
    F --> M{"Đủ cây và đèn?"}
    H --> M
    M --> S["Khôi phục nhà kính"]
    S --> E["Mở kho hạt giống"]
    F --> O["Tùy chọn: ghi chép màu hoa"]
```

Sơ đồ mô tả quan hệ điều kiện của ví dụ, không mô tả tuyến di chuyển. Mũi tên từ hai nguồn nước hội tụ không có nghĩa phải làm cả hai. `restore` cần cả cây và đèn; nhánh ghi chép không nối vào điều kiện mở kho.

### 6.3. Một chuỗi thao tác cố tình không theo thứ tự gợi ý

1. Khảo sát xong: bơm, máng và đèn cùng sẵn sàng.
2. Người chơi ghim máng nước.
3. Người chơi bật đèn trước vì đang ở gần lối đi.
4. Mục tiêu ghim vẫn là máng; tiến trình xác nhận đã khảo sát và có đèn.
5. Lắp máng xong: nguồn nước được xác nhận, phương án bơm chuyển sang “kết quả đã có bằng cách khác”.
6. Người chơi dừng. Snapshot giữ các công việc đã xác nhận, không giữ một animation hoặc callback đang chạy.
7. Quay lại: recap nói đã khảo sát, có nước, có đèn; việc kế tiếp là chăm luống.
8. Chăm luống, khôi phục, mở kho: chặng chính kết thúc dù ghi chép chưa làm.

Chuỗi này kiểm tra một lựa chọn thực: “làm trước cái gần mình” không bị coi là sai. Nó cũng kiểm tra khả năng quay lại, chứ không chỉ đường đi lý tưởng từ đầu tới cuối.

### 6.4. Bốn quyết định thiết kế và cái giá của chúng

**Dùng sự thật tăng đơn điệu.** Nguồn nước hoạt động rồi không tự mất. Điều này giúp recap ổn định và giảm trạng thái cần nhớ. Đổi lại, mô hình không diễn tả một hệ thống thời tiết phá hỏng nguồn nước hoặc cây cần tưới lặp.

**Hai công việc tạo cùng một kết quả.** Người chơi chọn cách có nước, không trả nợ hai nhiệm vụ giống nhau. Đổi lại, không thể dùng số nhiệm vụ đã làm làm phần trăm tổng một cách ngây thơ.

**Cho đèn làm song song.** Việc bên lề đường đi vẫn phục vụ đích chính. Đổi lại, phần trình bày phải giải thích vì sao đèn quan trọng trước khi người chơi tới bước khôi phục.

**Giữ ghim nhưng không giữ gợi ý cũ.** Ý định được tôn trọng, còn gợi ý có thể tính lại từ sự thật hiện tại. Đổi lại, khi một ghim hết hiệu lực, cần giải thích rõ thay vì làm mất nó không dấu vết.

Các trường hợp ngoài luồng gồm yêu cầu có revision cũ, snapshot thuộc content version khác, lịch sử sai điều kiện hoặc ghim không còn sẵn sàng. Code từ chối thay đổi tiến trình sai; riêng ghim là sở thích trình bày có thể bỏ với cảnh báo, không làm mất các công việc hợp lệ đã hoàn thành.

## 7. Thực hành chạy được: mô hình hành trình và nhật ký

Chép toàn bộ khối sau vào `journey.cjs`, chạy bằng `node journey.cjs`. Ví dụ dùng `node:assert/strict`, không cần cài package. Nó không mở UI, tải cảnh, đọc/ghi tệp lưu hay gọi dịch vụ bên ngoài.

Các hàm `fresh`, `apply`, `resume` và `view` làm việc với nội dung đã qua `compile` và state do chính mô hình tạo. State là dữ liệu nội bộ đáng tin, không phải đối tượng tùy ý lấy thẳng từ JSON hoặc từ UI. Chỉ payload snapshot đi qua cổng `resume`; chỉ yêu cầu có hình dạng hợp lệ đi qua `apply`.

`complete` mô phỏng xác nhận gameplay. Trong engine, phải đặt nó sau xác nhận thực của hoạt động tương ứng. Epoch/revision trong ví dụ chặn callback cũ trong mô hình, không phải cơ chế chống gian lận hay xác thực người dùng.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function eq(actual, expected) {
  checks++;
  assert.deepEqual(actual, expected);
}
function ok(value) {
  checks++;
  assert.ok(value);
}
function throws(fn, pattern) {
  checks++;
  assert.throws(fn, pattern);
}
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
function plain(x) {
  return x !== null && typeof x === "object"
    && !Array.isArray(x)
    && Object.getPrototypeOf(x) === Object.prototype;
}
function exact(x, keys) {
  if (!plain(x)
      || Object.keys(x).sort().join("|") !== [...keys].sort().join("|")) {
    throw Error("shape");
  }
}
const idOK = x => typeof x === "string"
  && /^[a-z][a-z0-9_]{0,39}$/.test(x);
function compile(raw) {
  exact(raw, ["version", "longGoalId", "milestones", "goals"]);
  if (typeof raw.version !== "string" || raw.version.length < 1
      || raw.version.length > 80
      || !Array.isArray(raw.goals)
      || raw.goals.length < 1 || raw.goals.length > 32
      || !Array.isArray(raw.milestones)
      || raw.milestones.length < 1 || raw.milestones.length > 32) {
    throw Error("catalog");
  }
  const ids = new Set(), orders = new Set(), outcomes = new Set();
  const goals = raw.goals.map(g => {
    exact(g, ["id", "title", "outcome", "optional",
      "order", "requiresAny", "minutes"]);
    if (!idOK(g.id) || ids.has(g.id) || !idOK(g.outcome)
        || typeof g.title !== "string" || !g.title.trim()
        || g.title.length > 200 || typeof g.optional !== "boolean"
        || !Number.isSafeInteger(g.order) || g.order < 0
        || orders.has(g.order)
        || !Array.isArray(g.minutes) || g.minutes.length !== 2
        || !g.minutes.every(n => Number.isFinite(n) && n > 0 && n <= 120)
        || g.minutes[0] > g.minutes[1]
        || !Array.isArray(g.requiresAny)
        || g.requiresAny.length < 1 || g.requiresAny.length > 16) {
      throw Error("goal");
    }
    ids.add(g.id); orders.add(g.order); outcomes.add(g.outcome);
    const requiresAny = g.requiresAny.map(clause => {
      if (!Array.isArray(clause) || clause.length > 16
          || !clause.every(idOK)
          || new Set(clause).size !== clause.length
          || clause.includes(g.outcome)) throw Error("clause");
      return [...clause];
    });
    return {...g, requiresAny, minutes: [...g.minutes]};
  }).sort((a, b) => a.order - b.order);
  if (!ids.has(raw.longGoalId)) throw Error("long_goal");
  if (goals.find(g => g.id === raw.longGoalId).optional) {
    throw Error("optional_ending");
  }
  for (const g of goals) for (const c of g.requiresAny) {
    for (const f of c) if (!outcomes.has(f)) throw Error("unknown_fact");
  }
  const milestoneIDs = new Set();
  const milestones = raw.milestones.map(m => {
    exact(m, ["outcome", "title"]);
    if (!outcomes.has(m.outcome) || milestoneIDs.has(m.outcome)
        || typeof m.title !== "string" || !m.title.trim()
        || m.title.length > 200) throw Error("milestone");
    milestoneIDs.add(m.outcome);
    return {...m};
  });
  // Feasibility under monotone facts, not a physical playability proof.
  const reachable = new Set();
  let changed = true;
  while (changed) {
    changed = false;
    for (const g of goals) {
      if (!reachable.has(g.outcome)
          && g.requiresAny.some(c => c.every(f => reachable.has(f)))) {
        reachable.add(g.outcome); changed = true;
      }
    }
  }
  if (goals.some(g => !reachable.has(g.outcome))) {
    throw Error("unreachable_outcome");
  }
  return freeze({version: raw.version, longGoalId: raw.longGoalId,
    goals, milestones});
}
const RAW = {
  version: "greenhouse-journey-v1",
  longGoalId: "archive",
  milestones: [
    {outcome: "known", title: "Hiểu khu nhà kính"},
    {outcome: "water", title: "Có nguồn nước"},
    {outcome: "plot", title: "Luống cây ổn định"},
    {outcome: "lights", title: "Lối đi có đèn"},
    {outcome: "restored", title: "Nhà kính được khôi phục"},
    {outcome: "ending", title: "Kho hạt giống đã mở"}
  ],
  goals: [
    {id: "inspect", title: "Khảo sát bảng điều khiển",
      outcome: "known", optional: false, order: 10,
      requiresAny: [[]], minutes: [1, 2]},
    {id: "pump", title: "Sửa bơm tưới",
      outcome: "water", optional: false, order: 20,
      requiresAny: [["known"]], minutes: [4, 6]},
    {id: "rain", title: "Lắp máng hứng nước",
      outcome: "water", optional: false, order: 30,
      requiresAny: [["known"]], minutes: [2, 4]},
    {id: "bed", title: "Chăm luống cây thử nghiệm",
      outcome: "plot", optional: false, order: 40,
      requiresAny: [["water"]], minutes: [3, 5]},
    {id: "lamps", title: "Bật đèn lối đi",
      outcome: "lights", optional: false, order: 50,
      requiresAny: [["known"]], minutes: [2, 3]},
    {id: "restore", title: "Khôi phục nhà kính",
      outcome: "restored", optional: false, order: 60,
      requiresAny: [["plot", "lights"]], minutes: [2, 4]},
    {id: "archive", title: "Mở kho hạt giống",
      outcome: "ending", optional: false, order: 70,
      requiresAny: [["restored"]], minutes: [1, 2]},
    {id: "journal", title: "Ghi chép màu hoa",
      outcome: "observed", optional: true, order: 80,
      requiresAny: [["plot"]], minutes: [2, 4]}
  ]
};
const C = compile(RAW);
function facts(c, history) {
  return new Set(history.map(id => c.goals.find(g => g.id === id).outcome));
}
function goalStatus(c, history, g) {
  if (history.includes(g.id)) return "done";
  const f = facts(c, history);
  if (f.has(g.outcome)) return "satisfied_elsewhere";
  return g.requiresAny.some(clause => clause.every(x => f.has(x)))
    ? "ready" : "locked";
}
function fresh(c) {
  return freeze({version: c.version, epoch: 1, revision: 0,
    history: [], pinned: null});
}
function view(c, s) {
  const f = facts(c, s.history);
  const ending = s.history.includes(c.longGoalId);
  const goals = c.goals.map(g => ({
    id: g.id, title: g.title, optional: g.optional,
    status: goalStatus(c, s.history, g),
    missingAlternatives: g.requiresAny.map(a => a.filter(x => !f.has(x)))
  }));
  const pin = goals.find(g => g.id === s.pinned && g.status === "ready");
  const suggestion = !ending
    ? goals.find(g => !g.optional && g.status === "ready") : null;
  const selected = pin || suggestion;
  const milestoneStates = c.milestones.map(m =>
    ({...m, done: f.has(m.outcome)}));
  return freeze({
    epoch: s.epoch, revision: s.revision, ending,
    pinned: pin ? pin.id : null,
    suggested: suggestion ? suggestion.id : null,
    current: selected ? selected.id : null,
    currentIsPlayerChoice: Boolean(pin),
    completedMilestones: milestoneStates.filter(m => m.done).length,
    totalMilestones: milestoneStates.length,
    milestoneStates, goals,
    recap: {
      longGoal: c.goals.find(g => g.id === c.longGoalId).title,
      accomplished: milestoneStates.filter(m => m.done).map(m => m.title),
      next: selected ? selected.title : null,
      optionalReady: goals.filter(g => g.optional && g.status === "ready")
        .map(g => g.title)
    }
  });
}
function apply(c, s, command) {
  const fail = reason => ({ok: false, reason, state: s});
  if (s.version !== c.version) return fail("state_content_mismatch");
  try {
    exact(command, ["type", "goalId", "epoch", "revision"]);
  } catch { return fail("bad_command"); }
  if (!["pin", "complete"].includes(command.type)
      || !idOK(command.goalId)
      || !Number.isSafeInteger(command.epoch)
      || !Number.isSafeInteger(command.revision)) return fail("bad_command");
  if (command.epoch !== s.epoch) return fail("stale_epoch");
  if (command.revision !== s.revision) return fail("stale_revision");
  const g = c.goals.find(x => x.id === command.goalId);
  if (!g) return fail("unknown_goal");
  const status = goalStatus(c, s.history, g);
  if (status !== "ready") return fail(status);
  if (s.revision === Number.MAX_SAFE_INTEGER) return fail("revision_limit");
  if (command.type === "pin") {
    if (s.pinned === g.id) return {ok: true, reason: "unchanged", state: s};
    return {ok: true, reason: "pinned",
      state: freeze({...s, revision: s.revision + 1, pinned: g.id})};
  }
  const history = [...s.history, g.id];
  const keepPin = c.goals.find(x => x.id === s.pinned);
  const pinned = keepPin
    && goalStatus(c, history, keepPin) === "ready" ? keepPin.id : null;
  return {ok: true, reason: "completed",
    state: freeze({...s, revision: s.revision + 1, history, pinned})};
}
function cmd(c, s, type, goalId) {
  return apply(c, s, {type, goalId, epoch: s.epoch, revision: s.revision});
}
function saved(c, s) {
  return {version: c.version, history: [...s.history], pinned: s.pinned};
}
function resume(c, current, payload) {
  const fail = reason => ({ok: false, reason, state: current});
  try {
    exact(payload, ["version", "history", "pinned"]);
  } catch { return fail("bad_snapshot"); }
  if (payload.version !== c.version) return fail("content_mismatch");
  if (!Array.isArray(payload.history)
      || payload.history.length > c.goals.length
      || !payload.history.every(idOK)
      || !(payload.pinned === null || idOK(payload.pinned))) {
    return fail("bad_snapshot");
  }
  if (current.epoch === Number.MAX_SAFE_INTEGER
      || current.revision === Number.MAX_SAFE_INTEGER) return fail("counter_limit");
  let test = fresh(c);
  for (const id of payload.history) {
    const next = cmd(c, test, "complete", id);
    if (!next.ok) return fail("invalid_history");
    test = next.state;
  }
  const g = c.goals.find(x => x.id === payload.pinned);
  const pinValid = Boolean(g && goalStatus(c, test.history, g) === "ready");
  const state = freeze({
    ...test, epoch: current.epoch + 1,
    revision: current.revision + 1,
    pinned: pinValid ? payload.pinned : null
  });
  return {ok: true, reason: "resumed", state,
    warnings: payload.pinned !== null && !pinValid ? ["pin_cleared"] : []};
}
function explore(c, maxStates = 256) {
  if (!Number.isSafeInteger(maxStates) || maxStates < 1 || maxStates > 4096) {
    throw Error("audit_budget");
  }
  const states = new Map();
  const key = s => [...s.history].sort().join(",");
  const start = fresh(c);
  states.set(key(start), {state: start, next: []});
  const queue = [key(start)];
  for (let n = 0; n < queue.length; n++) {
    const entry = states.get(queue[n]);
    for (const g of c.goals) {
      const r = cmd(c, entry.state, "complete", g.id);
      if (!r.ok) continue;
      const k = key(r.state);
      entry.next.push(k);
      if (!states.has(k)) {
        if (states.size >= maxStates) throw Error("audit_budget");
        states.set(k, {state: r.state, next: []}); queue.push(k);
      }
    }
  }
  // Large catalogs may exhaust maxStates: that is not a success result.
  const canFinish = new Set([...states].filter(([, e]) =>
    e.state.history.includes(c.longGoalId)).map(([k]) => k));
  let changed = true;
  while (changed) {
    changed = false;
    for (const [k, e] of states) {
      if (!canFinish.has(k) && e.next.some(t => canFinish.has(t))) {
        canFinish.add(k); changed = true;
      }
    }
  }
  return {states, stranded: [...states.keys()].filter(k => !canFinish.has(k))};
}
// Tests and a reproducible trace.
let s = fresh(C);
eq(view(C, s).current, "inspect");
eq(view(C, s).completedMilestones, 0);
const blocked = cmd(C, s, "complete", "archive");
eq(blocked.reason, "locked"); eq(blocked.state, s);
s = cmd(C, s, "complete", "inspect").state;
eq(view(C, s).goals.filter(g => g.status === "ready").map(g => g.id),
  ["pump", "rain", "lamps"]);
s = cmd(C, s, "pin", "rain").state;
s = cmd(C, s, "complete", "lamps").state;
eq(view(C, s).current, "rain");
eq(view(C, s).currentIsPlayerChoice, true);
const beforeRain = s;
s = cmd(C, s, "complete", "rain").state;
eq(view(C, s).goals.find(g => g.id === "pump").status,
  "satisfied_elsewhere");
eq(view(C, s).completedMilestones, 3);
eq(cmd(C, s, "complete", "pump").reason, "satisfied_elsewhere");
eq(apply(C, s, {type: "complete", goalId: "rain",
  epoch: beforeRain.epoch, revision: beforeRain.revision}).reason,
  "stale_revision");
const snapshot = saved(C, s);
const resumed = resume(C, s, snapshot);
ok(resumed.ok); s = resumed.state;
eq(view(C, s).recap.accomplished,
  ["Hiểu khu nhà kính", "Có nguồn nước", "Lối đi có đèn"]);
eq(apply(C, s, {type: "complete", goalId: "bed",
  epoch: beforeRain.epoch, revision: s.revision}).reason, "stale_epoch");
const currentBeforeBad = s;
eq(resume(C, s, {...snapshot, history: ["archive"]}).reason, "invalid_history");
eq(resume(C, s, {...snapshot, version: "greenhouse-journey-v2"}).reason,
  "content_mismatch");
eq(s, currentBeforeBad);
for (const id of ["bed", "restore", "archive"]) {
  const next = cmd(C, s, "complete", id); ok(next.ok); s = next.state;
}
eq(view(C, s).completedMilestones, 6);
eq(view(C, s).ending, true);
eq(view(C, s).current, null);
eq(view(C, s).recap.optionalReady, ["Ghi chép màu hoa"]);
const finished = s;
eq(cmd(C, s, "complete", "archive").reason, "done");
eq(cmd(C, s, "pin", "archive").reason, "done");
eq(cmd(C, s, "complete", "missing").reason, "unknown_goal");
eq(apply(C, s, {type: "complete", goalId: "journal",
  epoch: s.epoch, revision: s.revision, bonus: 1}).reason, "bad_command");
ok(Object.isFrozen(s)); ok(Object.isFrozen(C.goals[0].requiresAny[0]));
const detached = saved(C, s); detached.history.length = 0;
eq(s, finished);
const audit = explore(C);
eq(audit.stranded, []);
throws(() => explore(C, 1), /audit_budget/);
for (const g of C.goals) {
  ok([...audit.states.values()].some(e =>
    goalStatus(C, e.state.history, g) === "ready"));
}
const C2 = compile({...RAW, version: "greenhouse-journey-v2"});
eq(cmd(C2, fresh(C), "complete", "inspect").reason, "state_content_mismatch");
for (const [, entry] of audit.states) {
  const st = entry.state, v = view(C, st), f = facts(C, st.history);
  eq(new Set(st.history).size, st.history.length);
  eq(new Set(st.history.map(id => C.goals.find(g => g.id === id).outcome)).size,
    st.history.length);
  eq(v.completedMilestones, C.milestones.filter(m => f.has(m.outcome)).length);
  ok(v.completedMilestones <= 6);
  if (!v.ending) ok(v.current !== null);
  for (const g of C.goals) {
    const next = cmd(C, st, "complete", g.id);
    if (!next.ok) { eq(next.state, st); continue; }
    eq(next.state.history.length, st.history.length + 1);
    eq(next.state.revision, st.revision + 1);
    const nf = facts(C, next.state.history);
    ok([...f].every(x => nf.has(x)));
  }
  const restored = resume(C, st, saved(C, st));
  ok(restored.ok);
  eq(restored.state.history, st.history);
  eq(view(C, restored.state).completedMilestones, v.completedMilestones);
}
const invalid = JSON.parse(JSON.stringify(RAW));
invalid.goals[0].requiresAny = [["ending"]];
throws(() => compile(invalid), /unreachable_outcome/);
const unknown = JSON.parse(JSON.stringify(RAW));
unknown.goals[0].requiresAny = [["not_a_fact"]];
throws(() => compile(unknown), /unknown_fact/);
const duplicate = JSON.parse(JSON.stringify(RAW));
duplicate.goals[1].id = "inspect";
throws(() => compile(duplicate), /goal/);
const reordered = {...RAW, goals: [...RAW.goals].reverse()};
eq(view(compile(reordered), fresh(C)).goals.map(g => g.id),
  C.goals.map(g => g.id));
const badPin = resume(C, fresh(C), {version: C.version,
  history: ["inspect"], pinned: "archive"});
ok(badPin.ok); eq(badPin.warnings, ["pin_cleared"]);
const impossibleBoth = resume(C, fresh(C), {version: C.version,
  history: ["inspect", "pump", "rain"], pinned: null});
eq(impossibleBoth.reason, "invalid_history");
console.log(JSON.stringify({
  checks,
  reachableProgressStates: audit.states.size,
  stranded: audit.stranded.length,
  final: {
    history: s.history,
    milestones: view(C, s).completedMilestones + "/" + view(C, s).totalMilestones,
    ending: view(C, s).ending,
    optionalReady: view(C, s).recap.optionalReady
  }
}, null, 2));
```

Kết quả xác định của chương trình trên:

```json
{
  "checks": 477,
  "reachableProgressStates": 23,
  "stranded": 0,
  "final": {
    "history": [
      "inspect",
      "lamps",
      "rain",
      "bed",
      "restore",
      "archive"
    ],
    "milestones": "6/6",
    "ending": true,
    "optionalReady": [
      "Ghi chép màu hoa"
    ]
  }
}
```

Số assertion là số phép kiểm tra đã chạy, không phải số lỗi tìm thấy, số người chơi, mức bao phủ mọi trường hợp hay chứng nhận chất lượng. Với nội dung hiện tại, phép duyệt có 23 tập công việc đạt tới được; các thứ tự làm việc dẫn tới cùng một tập được gộp. Điều này hợp lệ vì điều kiện tương lai chỉ phụ thuộc các kết quả đã có, không phụ thuộc thứ tự trước đó hoặc thời gian.

## 8. Đọc kết quả mà không phóng đại bảo đảm

### 8.1. Tám công việc không có nghĩa tổng tiến trình là tám

Mô hình có tám công việc vì chứa hai cách cung cấp nước và một việc phụ. Tuyến chính chỉ cần sáu kết quả. Chia “số công việc đã làm” cho tám sẽ khiến người hoàn thành kết thúc chính vẫn có vẻ chưa xong.

Trong chuỗi mẫu, khi kho đã mở, sáu cột mốc chính đều đúng. Bơm không được sửa vì máng đã cung cấp nước; ghi chép chưa làm vì thật sự tùy chọn. Cả hai trường hợp không phải lỗi tiến trình.

Đây cũng không phải khẳng định “6/6” mô tả toàn bộ trải nghiệm. Nhãn cần chỉ rõ: “6/6 cột mốc khôi phục”, không phải “đã trải nghiệm 100% mọi nội dung”. Thời lượng, kỹ năng học được, vùng đã khám phá và vật phẩm sưu tầm có thể là những phép đo khác, với mẫu số riêng.

Nếu thêm một cột mốc trong bản nội dung mới, mẫu số có thể thay đổi. Không âm thầm lấy trạng thái phiên bản cũ chia cho mẫu số mới rồi nói người chơi bị mất tiến trình. Ví dụ từ chối khác content version; một sản phẩm thật cần chính sách tương thích hoặc di chuyển dữ liệu được kiểm thử.

### 8.2. Tính khả thi của kết quả khác tính khả thi của mọi phương án

Vòng fixpoint trong `compile` hỏi liệu các kết quả có thể được tạo ra từ điều kiện ban đầu theo quy tắc tăng đơn điệu hay không. Nó không chứng minh mọi công việc trong một catalog bất kỳ đều có lúc sẵn sàng. Một phương án viết sai có thể luôn dư thừa vì phương án khác đã tạo cùng kết quả.

Vì vậy, phần kiểm thử bổ sung hỏi riêng: với từng công việc, có trạng thái đạt tới được nào mà nó ở trạng thái `ready` không? Điều này phát hiện một lựa chọn chỉ tồn tại trên giấy trong catalog cụ thể.

Phép kiểm tra cũng không chứng minh hai phương án khác nhau về trải nghiệm. Nếu hai nút đều phát cùng animation, đồ thị vẫn đúng nhưng thiết kế lựa chọn có thể yếu.

### 8.3. Vì sao được gộp các thứ tự?

Tập `{"inspect", "rain", "lamps"}` và tập `{"inspect", "lamps", "rain"}` có cùng các kết quả khả dụng. Trong mô hình này, các bước tiếp theo giống nhau, nên bộ duyệt dùng cùng một khóa trạng thái.

Snapshot lại lưu một **lịch sử xác nhận có thứ tự**. `resume` phát lại đúng thứ tự ấy để kiểm tra tính hợp lệ. Hai vai trò không mâu thuẫn:

- Audit gộp trạng thái tương đương cho mục đích tìm đường tương lai.
- Snapshot giữ thứ tự công việc đã xác nhận để không chấp nhận một lịch sử tự mâu thuẫn.
- Recap chỉ nói điều đã đạt, không suy đoán “việc vừa xảy ra gần đây nhất” từ thứ tự cột mốc.
- Bộ duyệt không duyệt các ghim vì ghim không ảnh hưởng mở khóa.

Nếu luật tương lai phụ thuộc thứ tự, số lần thử, thời gian hoặc một lựa chọn loại trừ nội dung, khóa trạng thái phải chứa đủ dữ liệu đó. Giữ khóa cũ trong khi đổi luật là một lỗi mô hình, không phải tối ưu hợp lệ.

### 8.4. Bị chặn ngân sách không đồng nghĩa không có đường

`explore` có giới hạn số trạng thái. Nếu vượt giới hạn, nó ném lỗi `audit_budget`; không trả `stranded: 0`. Với RAW nhỏ, trần 256 đủ cho 23 trạng thái. Catalog có tối đa 32 công việc không có nghĩa duyệt toàn bộ mọi tổ hợp là rẻ.

Trong công cụ làm nội dung thật, nên biến tình huống vượt trần thành kết quả “chưa kết luận”, lưu cấu hình và bằng chứng đã kiểm tra. Không công bố “không mắc kẹt” chỉ vì bộ duyệt dừng trước khi tới khu vực có vấn đề.

## 9. Quay lại trò chơi: khôi phục ngữ cảnh, không bắt nhớ

### 9.1. Ba lớp của một bản tóm tắt

Một recap ngắn có thể gồm:

1. **Đích:** “Mở lại kho hạt giống.”
2. **Thành quả đã xác nhận:** “Bạn đã có nguồn nước và bật đèn lối đi.”
3. **Lựa chọn tiếp:** “Có thể chăm luống thử nghiệm. Xem nhật ký để chọn việc khác.”

Không cần phát lại mọi lời thoại hoặc liệt kê mọi biến trạng thái. Người chơi muốn đọc sâu vẫn có nhật ký theo nhóm. Người muốn tiếp tục nhanh có thể bỏ qua recap mà không mất khả năng mở lại sau đó.

Hướng dẫn chính thức [Xbox về sự rõ ràng của mục tiêu](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity) đề cập việc xem lại mục tiêu, những gì đã làm và phần tóm tắt hành trình. Trong nguyên mẫu này, cách chia ba lớp là lựa chọn thiết kế áp dụng cho nhà kính, không phải một mẫu bắt buộc cho mọi game.

### 9.2. Nhắc mục tiêu không phải nhắc lỗi của người chơi

Tránh “Bạn đã quên sửa bơm” khi người chơi đã chọn máng. Tránh “Bạn bỏ lỡ ghi chép” khi nhiệm vụ được mô tả là tùy chọn. Những câu ấy làm sai cả logic lẫn cảm giác được tôn trọng.

Tốt hơn:

- “Nguồn nước đã hoạt động nhờ máng hứng.”
- “Ghi chép màu hoa vẫn có thể làm sau.”
- “Mục tiêu từng ghim đã hoàn thành; bạn có thể chọn mục tiêu mới.”
- “Nội dung bản lưu không khớp phiên bản hiện tại; chưa áp dụng tiến trình.”

Câu cuối phải đi cùng đường xử lý thực, không chỉ một thông báo rồi xóa dữ liệu. Ví dụ trong bài giữ nguyên state hiện hành khi snapshot không hợp lệ; không tự di chuyển hoặc xóa bản lưu.

### 9.3. Mức trợ giúp và phương thức trình bày

Nhật ký không nên chỉ dựa vào một chấm màu hoặc một âm thanh thoáng qua. Kết quả cốt lõi cần có biểu diễn ngữ nghĩa để UI có thể hiển thị chữ, biểu tượng có nhãn hoặc cung cấp narration phù hợp.

`view` trong bài trả tên mục tiêu, trạng thái, các nhóm điều kiện còn thiếu và cột mốc đã đạt. Nó không triển khai narration hoặc khẳng định mọi người có thể dùng được UI. Lớp trình bày còn phải kiểm tra kích thước chữ, hỗ trợ tiếng Việt, thứ tự focus, nội dung đọc, thiết bị nhập và tương tác trong môi trường thật.

[Hướng dẫn Xbox về ngữ cảnh UI](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-114-ui-context) là nguồn tham khảo để xem lại nhãn và ý nghĩa thao tác. Trong màn mục tiêu, “Ghim việc này” phải khác “Bắt đầu hoạt động” và khác “Hoàn thành”; thay một nhãn mà giữ hành vi mơ hồ không sửa được vấn đề.

### 9.4. Giữ sự thật, tái tạo phần nhìn

Trong bản lưu thiết kế cho ví dụ, cần giữ content version và lịch sử công việc đã xác nhận. Ghim là sở thích có thể lưu, nhưng không phải sự thật thế giới.

Không lưu nguyên danh sách UI đã vẽ, vị trí con trỏ trong một widget đã mất hoặc callback đang chờ như thể chúng vẫn hợp lệ ở phiên sau. Khi mở lại, tạo bản chiếu mới từ state đã kiểm tra. Epoch mới làm các lệnh từ phiên cũ hết hiệu lực trong mô hình.

Tài liệu [Godot về lưu trò chơi](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html) nhấn mạnh xác định đối tượng và dữ liệu cần giữ giữa các phiên. Ví dụ ở đây mới dừng ở payload trong bộ nhớ; nó chưa có ghi tệp nguyên tử, sao lưu, kiểm tra lỗi thiết bị hoặc bảo đảm dữ liệu đã bền.

## 10. Từ mô hình sang một bản dựng

### 10.1. Phân chia quyền sở hữu

Một cách chia vai trò trong engine:

| Thành phần | Sở hữu | Không nên tự làm |
| --- | --- | --- |
| Catalog mục tiêu | ID, mô tả, điều kiện, thứ tự gợi ý | Lưu tiến trình riêng của từng người chơi |
| Gameplay hoạt động | Kiểm tra tương tác và xác nhận kết quả | Tự sửa phần trăm HUD |
| Journey state | Công việc đã xác nhận, revision, epoch | Tự giả lập hoạt ảnh thành công |
| Goal journal presenter | Chiếu state ra giao diện | Tạo sự thật chỉ vì widget được mở |
| Save adapter | Lưu/đọc payload theo hợp đồng | Tự đoán di chuyển phiên bản không được định nghĩa |
| Cảnh và âm thanh | Biểu hiện sự thay đổi có ngữ nghĩa | Trở thành nơi duy nhất chứa điều kiện mở khóa |

Tách dữ liệu nội dung khỏi trạng thái phiên giúp thử catalog khác mà không sửa mọi script. Trong Godot, `Resource` là một lựa chọn chứa dữ liệu; cần chú ý tài nguyên có thể được dùng chung qua cache. Không đặt `done = true` trực tiếp lên tài nguyên catalog dùng chung rồi nghĩ mỗi instance có state riêng. Xem [tài liệu Resource](https://docs.godotengine.org/en/stable/classes/class_resource.html).

### 10.2. Thứ tự một lần hoàn thành trong engine

Một trình tự tích hợp có thể là:

1. Hệ thống tương tác nhận ý định của người chơi.
2. Gameplay kiểm tra đối tượng, điều kiện và thời điểm.
3. Hoạt động tạo thay đổi thế giới được chấp nhận.
4. Tầng tiến trình nhận xác nhận với identity của phiên và revision phù hợp.
5. State được công bố một lần.
6. UI và hiệu ứng đọc kết quả mới.

Nếu hai công việc có thể cùng hoàn thành trong một frame, cần quyết định xếp hàng hoặc giao dịch nhất quán. Ví dụ JavaScript xử lý đồng bộ từng lệnh; nó không giải quyết mạng, đa luồng hoặc lỗi nửa chừng giữa world và state.

Một callback trễ sau khi người chơi đã tải lại trò chơi không được làm một mục tiêu của phiên trước hoàn thành trong phiên mới. Chặn bằng epoch trong mô hình là một bằng chứng logic nhỏ; engine phải truyền token từ lúc tạo công việc bất đồng bộ, không gán epoch hiện tại khi callback cũ quay về.

### 10.3. Cảnh độc lập với hệ thống mục tiêu

Một máy bơm trong cảnh có thể phát sự kiện “nguồn nước đã hoạt động”; hệ thống ở cấp cao hơn quyết định công việc nào được ghi nhận. Máy bơm không cần biết đường dẫn node của mọi nhật ký và mọi HUD.

Tài liệu [Godot về tổ chức scene](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html) giải thích việc giảm phụ thuộc giữa các cảnh và để ngữ cảnh cấp cao điều phối. Với bài này, đó là lý do kỹ thuật cho việc không nhét toàn hành trình vào script của một vật thể tương tác.

Không cần bắt mọi hoạt động phát cùng một thông điệp thiếu ngữ cảnh. Sự kiện vẫn cần mang ID ổn định, loại kết quả và identity phù hợp; chỉ là vật thể không nên trực tiếp điều khiển toàn bộ trải nghiệm chơi đơn.

### 10.4. Danh sách kiểm tra trong bản dựng thật

Sau khi logic thuần chạy đúng, cần thử tối thiểu:

- Chơi theo thứ tự khác nhau: đèn trước nước, nước trước đèn.
- Hoàn thành một phương án nước rồi quay lại nơi của phương án còn lại.
- Ghim một mục tiêu, hoàn thành việc khác rồi xem ghim có bị giật mất.
- Thoát sau ba cột mốc, mở lại và đối chiếu thế giới với recap.
- Tắt âm thanh rồi kiểm tra vẫn hiểu kết quả.
- Dùng bàn phím hoặc tay cầm để xem mục tiêu và đổi ghim.
- Tăng cỡ chữ, kiểm tra nhãn tiếng Việt và điều kiện khóa không bị cắt.
- Rời cảnh khi một hoạt động chưa kết thúc, rồi kiểm tra không ghi tiến trình nhầm.
- Đi tới kết thúc chính mà không làm ghi chép.
- Làm ghi chép sau kết thúc mà không làm state kết thúc bị đảo ngược.

Danh sách là kế hoạch kiểm thử, không phải các việc đã được thực hiện bởi chương trình console.

## 11. Đánh giá hành trình bằng câu hỏi đúng

### 11.1. Tách đúng logic, rõ trải nghiệm và có ý nghĩa

Ba loại câu hỏi cần bằng chứng khác nhau:

**Đúng logic:** một nhánh tùy chọn có vô tình chặn đích chính không? Có thể kiểm tra bằng mô hình trạng thái và ca hồi quy.

**Rõ trải nghiệm:** người chơi biết có thể làm gì tiếp, ghim có đúng như họ hiểu không? Cần quan sát UI, thiết bị và tác vụ thực tế.

**Có ý nghĩa:** lựa chọn nguồn nước có làm họ cảm thấy hành trình là của mình, cột mốc có đáng nhớ không? Cần trao đổi và quan sát phù hợp; không thể suy từ số assertion.

Không thay câu hỏi thứ ba bằng “họ ở trong game bao lâu”. Thời lượng có thể tăng vì khám phá, đọc chậm, lạc đường, bị gián đoạn hoặc thấy khó rời một việc chưa rõ đã lưu. Các nguyên nhân ấy khác nhau.

### 11.2. Một phép thử quay lại có thể tái hiện

Trong bản prototype thật, có thể mời người chơi tự nguyện thử một nhiệm vụ:

- Cho họ biết có thể dừng bất cứ lúc nào.
- Chơi đến sau khi có nguồn nước; không ép dùng một phương án.
- Ghi lại trạng thái thực và công việc đang ghim theo phạm vi đồng ý.
- Ở lần quay lại, cho dùng recap hoặc nhật ký như sản phẩm dự định cung cấp.
- Hỏi họ định làm gì tiếp và vì sao việc ấy liên quan đến đích lớn.
- Quan sát một hành động tiếp theo; không chỉ chấm câu trả lời thuộc lòng.

Khoảng nghỉ, thiết bị, bản nội dung, mức trợ giúp và kinh nghiệm trước đó cần được ghi theo kế hoạch. Không mặc định ai cũng có thể quay lại sau cùng một số giờ. Không dùng việc quên chi tiết để gán nhãn khả năng của người tham gia.

Bài không thực hiện tuyển người, ghi hình, thu thập dữ liệu cá nhân hoặc phép thử trên người. Khi làm thật, cần quy trình đồng ý và bảo vệ dữ liệu phù hợp.

### 11.3. Chỉ số gợi ý, không phải tiêu chuẩn phổ quát

Có thể theo dõi:

- Số lần phải mở lại nhật ký trước hành động tiếp theo.
- Tỷ lệ lần quay lại có thể nêu một mục tiêu hợp lệ.
- Lần ghim bị hệ thống đổi mà không có lý do dễ hiểu.
- Số trường hợp thông báo hoàn thành không khớp thế giới.
- Người hoàn thành đích chính nhưng tưởng còn bị buộc làm việc phụ.
- Trường hợp không thể tiếp cận recap do input hoặc phương thức trình bày.

Không có ngưỡng “mở nhật ký quá hai lần là thất bại” dùng cho mọi thể loại. Mở nhật ký có thể chính là một cách chơi có chủ đích. Đối chiếu hành vi với ý định thiết kế và lời giải thích của người chơi.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng sửa và phép kiểm tra |
| --- | --- | --- |
| Người chơi làm nhiều nhưng không thấy gần đích | Mục tiêu không có quan hệ nhân quả | Gắn mỗi kết quả với một cột mốc; thử hỏi tại sao việc vừa làm có ích |
| Kết thúc chính vẫn hiện chưa xong | Dùng tổng số task làm mẫu số | Đếm cột mốc đúng phạm vi, tách sưu tầm và nhánh thay thế |
| Hai phương án đều bị bắt làm | Điều kiện downstream nối theo tên task | Dùng kết quả chung, thêm ca hoàn thành bằng từng phương án độc lập |
| Ghim liên tục đổi | Tính lại gợi ý rồi ghi đè lựa chọn | Tách `pinned` và `suggested`; hoàn thành việc không liên quan phải giữ ghim hợp lệ |
| Nhánh “tùy chọn” chặn kết thúc | Điều kiện ẩn hoặc vật phẩm bắt buộc | Kiểm tra mọi điều kiện kết thúc, thử bỏ toàn bộ nhánh phụ |
| Đã nhấn nút là nhật ký đánh dấu xong | UI ghi trực tiếp tiến trình | Đưa xác nhận về gameplay, thử một tương tác bị từ chối |
| Quay lại không hiểu mình ở đâu | Chỉ lưu điểm, thiếu bối cảnh | Tái tạo recap từ state và catalog, không dùng chuỗi gợi ý cũ |
| Hoàn thành nhầm sau khi tải lại | Callback cũ được gắn identity mới | Giữ token từ lúc tạo tác vụ, kiểm tra epoch ở lúc nhận |
| Nhập snapshot lỗi vẫn đổi state | Sửa trực tiếp trong khi kiểm tra | Stage và phát lại trong model riêng; thất bại phải giữ nguyên state hiện hành |
| Bộ kiểm tra báo an toàn quá sớm | Cắt tìm kiếm nhưng coi như hoàn tất | Kết quả ngân sách phải là chưa kết luận, không phải không có lỗi |
| “Lựa chọn” không đổi trải nghiệm | Chỉ đổi nhãn hoặc phần thưởng | Prototype hai cách chơi có khác biệt, kiểm tra khả năng nhận biết thay vì chỉ count |
| Người chơi bị giục làm tiếp | Nhắc việc thiếu không có quyền tắt | Cho dừng, tóm tắt và tiếp tục rõ ràng; không phạt nghỉ |
| Chữ rõ nhưng không dùng được nhật ký | Thiếu focus/narration hoặc input thay thế | Kiểm tra toàn luồng mở, xem, ghim, đóng bằng phương thức hỗ trợ |
| Tuyên bố đã chứng minh game vui | Nhầm logic test với bằng chứng con người | Ghi rõ từng tầng bằng chứng, làm quan sát thực trước kết luận trải nghiệm |

## 13. Bài thực hành

Các bài dưới độc lập. Mỗi bài dùng lại catalog RAW ban đầu, trừ khi đề nêu một bản mở rộng riêng. Không mang state hoặc kết quả từ bài trước sang bài sau.

### Bài 1. Công việc hay cột mốc?

Xét ba snapshot tiến trình:

- A: lịch sử rỗng.
- B: `["inspect", "rain"]`.
- C: `["inspect", "rain", "bed"]`.

Với mỗi snapshot, liệt kê công việc chính sẵn sàng, công việc tùy chọn sẵn sàng và số cột mốc chính đã đạt. Cho biết trạng thái của `pump`, `restore`, `journal`. Giải thích vì sao không nên ghi tiến độ chính bằng số công việc đã làm chia tám.

Sản phẩm: một bảng ba dòng và hai câu giải thích phạm vi nhãn tiến trình.

### Bài 2. Thứ tự linh hoạt và thời lượng

Giữ nguyên bảng thời gian ước lượng:

- `inspect`: 1–2 phút.
- `pump`: 4–6.
- `rain`: 2–4.
- `bed`: 3–5.
- `lamps`: 2–3.
- `restore`: 2–4.
- `archive`: 1–2.
- `journal`: 2–4.

Không làm ghi chép. Sau `inspect`, người chơi chọn đúng một nguồn nước. Liệt kê mọi thứ tự ba công việc “nguồn nước, luống cây, đèn” vẫn hợp lệ trước `restore`. Tính khoảng tổng theo mô hình cho mỗi phương án nguồn nước.

Sau đó nêu hai thành phần thời gian chưa được tính và một lý do khoảng cộng ấy chưa phải dự báo thời lượng chơi thực.

### Bài 3. Ghim, revision và epoch

Bắt đầu `fresh(C)`, epoch 1, revision 0. Thực hiện lần lượt:

1. Hoàn thành `inspect` với token hiện tại.
2. Ghim `rain` với token hiện tại.
3. Hoàn thành `lamps` với token hiện tại.
4. Một lệnh hoàn thành `rain` đến với epoch 1, revision 2.
5. Gửi lại ý định hoàn thành `rain` với token hiện tại.
6. Resume snapshot của state bước 5, nhưng trường `pinned` trong payload là `"rain"`.
7. Một callback hoàn thành `bed` đến với epoch 1 và revision bằng revision hiện hành sau resume.

Ghi state counters, ghim và lý do chấp nhận/từ chối sau từng bước. Không tự suy callback cũ thành lệnh mới.

### Bài 4. Không áp dụng nửa snapshot

Mỗi trường hợp sau bắt đầu từ `fresh(C)` riêng:

- A: version v1 đúng đầy đủ `"greenhouse-journey-v1"`, history `["inspect", "lamps", "rain"]`, pinned `"bed"`.
- B: cùng version, history `["inspect", "pump", "rain"]`, pinned `null`.
- C: cùng version, history `["bed", "inspect", "rain"]`, pinned `null`.
- D: version `"greenhouse-journey-v2"`, history `["inspect"]`, pinned `null`.
- E: version v1, history `["inspect"]`, pinned `"archive"`.

Dự đoán kết quả và cảnh báo. Với trường hợp A, nêu epoch/revision mới: đừng nhầm revision của việc phát lại để kiểm tra với revision được công bố. Với mọi trường hợp lỗi, kiểm tra state gốc không bị thay đổi.

### Bài 5. Thêm nội dung nhưng giữ lời hứa tùy chọn

Tạo một bản clone RAW riêng, thêm công việc sau:

```javascript
{
  id: "photo",
  title: "Chụp ảnh luống cây",
  outcome: "photographed",
  optional: true,
  order: 90,
  requiresAny: [["plot"]],
  minutes: [1, 2]
}
```

Đây là hành động chụp ảnh trong trò chơi giả lập, không yêu cầu chụp hay ghi tệp ảnh thật. Không thêm cột mốc chính.

Một người sửa đồng thời điều kiện `archive` thành `[["restored", "photographed"]]`. Hãy chỉ ra lời hứa nào bị phá và sửa lại. Viết hai kiểm tra: một tuyến không chụp vẫn tới kết thúc, và chụp sau khi có luống không làm số cột mốc chính tăng.

Sản phẩm: bản vá dữ liệu tối thiểu, hai chuỗi đầu vào và kết quả mong đợi. Không cần triển khai renderer.

### Bài 6. Một bảng quay lại không phải bằng chứng hiệu quả

Bốn bản ghi sau hoàn toàn tổng hợp. Tác vụ là nêu một mục tiêu tiếp theo hợp lệ sau khi quay lại:

| Bản ghi | Recap đã được trình bày theo log thử nghiệm | Kết quả câu trả lời | Tình trạng |
| --- | --- | --- | --- |
| R1 | Có | Hợp lệ | Tiếp tục tự nguyện |
| R2 | Có | Không hợp lệ | Tiếp tục tự nguyện |
| R3 | Không | Chưa quan sát | Lỗi kỹ thuật trước recap |
| R4 | Không đánh giá | Chưa quan sát | Chủ động dừng trước tác vụ |

Đề xuất một báo cáo ngắn giữ cả bốn bản ghi, nhưng không gộp lỗi kỹ thuật và dừng tự nguyện thành “không nhớ mục tiêu”. Tính tỷ lệ mô tả trong nhóm đã có recap và có câu trả lời quan sát được. Nêu ít nhất ba điều bảng chưa chứng minh.

Cuối cùng, thiết kế một thay đổi UI duy nhất để kiểm tra ở vòng sau và một câu hỏi về đích dài hạn, thay vì chỉ hỏi thao tác tiếp theo.

### Tự đối chiếu bài tập

<details>
<summary>Mở lời giải và lý do</summary>

**Bài 1**

| Snapshot | Chính sẵn sàng | Phụ sẵn sàng | Cột mốc |
| --- | --- | --- | --- |
| A | `inspect` | Không có | 0/6 |
| B | `bed`, `lamps` | Không có | 2/6 |
| C | `lamps` | `journal` | 3/6 |

Ở A, `pump`, `restore`, `journal` đều khóa. Ở B, `pump` là `satisfied_elsewhere`, `restore` và `journal` khóa. Ở C, bơm vẫn đã được đáp ứng bằng cách khác, khôi phục còn thiếu đèn, ghi chép sẵn sàng.

B và C không phải hoàn thành 2/8 hoặc 3/8 hành trình chính. Tám là số công việc được tác giả định nghĩa, có nhánh thay thế và phụ; sáu là số kết quả chính có tên cụ thể. Nhãn đúng là số cột mốc khôi phục, không phải phần trăm mọi nội dung.

**Bài 2**

Gọi nguồn nước đã chọn là W. Ba thứ tự hợp lệ là:

1. W → bed → lamps.
2. W → lamps → bed.
3. lamps → W → bed.

`bed` không được đứng trước W. `inspect` luôn trước nhóm, còn `restore` và `archive` luôn sau nhóm theo thứ tự ấy. Có ba lịch sử với bơm và ba với máng, tổng sáu lịch sử chính theo cách liệt kê này.

Tuyến máng: thấp nhất \(1+2+3+2+2+1=11\) phút; cao nhất \(2+4+5+3+4+2=20\) phút. Tuyến bơm thay 2–4 bằng 4–6, thành 13–22 phút. Thứ tự trong nhóm không đổi tổng cộng mô hình.

Chưa tính di chuyển và làm lại câu đố; cũng có thể chưa tính đọc, tự do khám phá hoặc nghỉ. Ước lượng từng việc chưa được kiểm chứng và có thể tương quan với kinh nghiệm hoặc mức trợ giúp, nên không phải dự báo đã đo.

**Bài 3**

| Sau bước | Epoch | Revision | Ghim | Kết quả |
| --- | --- | --- | --- | --- |
| 1 | 1 | 1 | null | Hoàn thành khảo sát |
| 2 | 1 | 2 | rain | Ghim máng |
| 3 | 1 | 3 | rain | Đèn hoàn thành, không cướp ghim |
| 4 | 1 | 3 | rain | `stale_revision`, state giữ nguyên |
| 5 | 1 | 4 | null | Máng hoàn thành, ghim hết hiệu lực |
| 6 | 2 | 5 | null | Resume hợp lệ, cảnh báo `pin_cleared` |
| 7 | 2 | 5 | null | `stale_epoch`, state giữ nguyên |

Sau bước 5, các cột mốc known, water, lights đã đạt: 3/6. Bước 6 không thêm thành quả và không “đặt lại” revision thành số công việc trong lịch sử. Nó công bố một lần resume bằng revision hiện hành cộng một, đồng thời tăng epoch.

Lệnh ở bước 4 không phải cơ chế retry tự động: caller phải đọc trạng thái mới và quyết định có còn ý định thích hợp hay không. Callback ở bước 7 không được gắn lại epoch mới để vượt kiểm tra.

**Bài 4**

- A hợp lệ. History phát lại được; `bed` đang ready. State mới có epoch 2, revision 1, history giữ nguyên, pinned `bed`. Ba lần phát lại là kiểm tra trong state tạm, không phải ba lần công bố lên state hiện hành.
- B trả `invalid_history`. Sau pump, rain không còn ready vì kết quả water đã có. Không chấp nhận hai cách như hai cột mốc nước.
- C trả `invalid_history`. Bài lưu một lịch sử có thứ tự; bed trước nguồn nước là lịch sử không hợp lệ. Một định dạng khác lưu tập sự thật có thể có thuật toán chuẩn hóa riêng, nhưng không tự áp dụng cách đó cho hợp đồng này.
- D trả `content_mismatch`. Không đoán v2 có tương thích chỉ vì ID giống.
- E thành công, bỏ ghim với cảnh báo `pin_cleared`. Archive chưa ready, nhưng lịch sử khảo sát hợp lệ; thay đổi sở thích trình bày không được làm mất sự thật đã hoàn thành.

Mọi lỗi trả lại chính state gốc, còn nguyên lịch sử rỗng và counters ban đầu. Kiểm tra cả identity state lẫn giá trị sẽ giúp phát hiện một hàm đã sửa state trước khi từ chối.

**Bài 5**

Giữ archive cần duy nhất `[["restored"]]`. Điều kiện photographed làm một việc nhãn optional thành bắt buộc cho kết thúc chính. Nếu muốn một kết quả phụ cho người chụp, định nghĩa phần thưởng hoặc kết thúc phụ riêng và thông báo phạm vi rõ; không lén thay điều kiện cũ.

Ca không chụp:

`inspect → rain → bed → lamps → restore → archive`

Phải tới ending và 6/6. Ca chụp:

`inspect → rain → bed → photo`

Trước và sau photo đều 3/6 cột mốc chính; cờ photographed được thêm nhưng không có trong danh sách cột mốc chính. Phiên bản catalog mở rộng cần version mới; không dùng snapshot v1 cũ trực tiếp rồi giả vờ không có thay đổi nội dung.

**Bài 6**

Báo cáo giữ N=4 bản ghi tổng hợp: hai lần recap được trình bày và có câu trả lời, một lỗi kỹ thuật trước trình bày, một lần dừng tự nguyện. Trong nhóm đủ điều kiện mô tả câu trả lời, 1/2 = 50% hợp lệ. Không viết “ba người không nhớ” hoặc “recap thành công 25%” như một kết luận về khả năng hiểu.

Bảng chưa chứng minh: tác động nhân quả của recap; hiệu quả ở người chơi thật; người trả lời đúng có hiểu lý do dài hạn; hay bản trình bày dùng được bằng narration/thiết bị khác. Log “đã trình bày” cũng chưa tự chứng minh đã được nhìn hoặc nghe.

Một thay đổi hợp lệ là giữ nguyên nội dung, chỉ đưa câu “việc tiếp theo” lên trước danh sách thành quả, với cùng đường mở nhật ký. Câu hỏi dài hạn: “Việc bạn chọn tiếp theo giúp mở kho hạt giống như thế nào?” Cần kế hoạch và quan sát thật mới biết thay đổi có hữu ích.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một thao tác tương tác thành công chưa chắc là một mục tiêu có ý nghĩa?
2. Khác biệt giữa hai công việc cùng tạo `water` và một công việc cần cả `plot` lẫn `lights` là gì?
3. Khi người chơi bật đèn trong lúc ghim máng nước, hệ thống nên giữ gì và tính lại gì?
4. Vì sao 6/6 cột mốc không được ghi nhãn 100% mọi nội dung?
5. Một đồ thị có đường đến kết thúc còn có thể gây mắc kẹt như thế nào?
6. Snapshot hợp lệ về hình dạng nhưng sai lịch sử cần được xử lý khác ghim hết hiệu lực ra sao?
7. Vì sao một UI trả lời đúng các assertion chưa chứng minh người chơi biết nên làm gì?
8. Khi thay catalog sang v2, vì sao không được âm thầm dùng cùng mẫu số và dữ liệu v1?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Thao tác chỉ chứng minh một hành vi xảy ra. Mục tiêu có ý nghĩa còn cần kết quả, tác động và quan hệ với điều người chơi đang theo đuổi; một lần nhấn nút vô ích vẫn có thể được engine nhận chính xác.
2. Hai nguồn nước là các phương án cùng đáp ứng một kết quả, nên không cần cả hai. Plot và lights là hai điều kiện độc lập trong cùng một nhóm AND; thiếu một thì không khôi phục.
3. Giữ ghim nếu vẫn ready. Cập nhật sự thật đèn, các điều kiện mở khóa, cột mốc và gợi ý. Gợi ý không được ghi đè ý định còn hợp lệ.
4. Phạm vi sáu chỉ là các kết quả chính của chặng. Nội dung phụ và phương án thay thế không đồng nhất với mẫu số này.
5. Có thể tồn tại một tuyến thắng nhưng một lựa chọn khác tiêu vật phẩm hoặc đóng đường dẫn tới trạng thái không thể thắng. Cần kiểm tra mọi trạng thái liên quan hoặc nêu rõ giới hạn; ví dụ đơn điệu không bao gồm những luật mất trạng thái ấy.
6. Sai lịch sử làm sự thật tiến trình không đáng tin nên phải từ chối toàn bộ, giữ state hiện hành. Ghim là sở thích trình bày; có thể bỏ với cảnh báo sau khi lịch sử hợp lệ được kiểm tra.
7. Assertion kiểm tra mô hình và đầu ra đã định nghĩa. Nó không kiểm tra font, sự chú ý, phương thức nhập, trải nghiệm narration, việc hiểu hoặc giá trị của lựa chọn.
8. Nội dung mới có thể thêm điều kiện hoặc đổi nghĩa ID. Cần từ chối hoặc di chuyển có chính sách kiểm thử; không làm phần trăm lùi hay tiến mà không giải thích thay đổi phạm vi.

</details>

## 15. Checklist nghiệm thu

- [ ] Mỗi tầng mục tiêu có kết quả quan sát được, không chỉ một số lần bấm.
- [ ] Từng mục tiêu ngắn có thể giải thích vì sao liên quan tới chặng lớn.
- [ ] Phương án thay thế cùng kết quả không bị tính thành hai món nợ.
- [ ] Nhánh tùy chọn thực sự có thể bỏ qua mà vẫn kết thúc chính.
- [ ] Tiến trình có nhãn, mẫu số và content version đúng phạm vi.
- [ ] Gợi ý không cướp mục tiêu người chơi còn đang ghim hợp lệ.
- [ ] Nút ghim, bắt đầu và xác nhận hoàn thành không bị trộn ngữ nghĩa.
- [ ] Kết quả tới từ gameplay đã xác nhận, không từ widget hoặc animation.
- [ ] Quay lại có recap và đường mở lại nhật ký theo nhu cầu.
- [ ] Snapshot sai bị từ chối nguyên khối; callback phiên cũ không đổi state mới.
- [ ] Ngân sách kiểm tra hết được báo chưa kết luận, không báo an toàn.
- [ ] Bằng chứng logic được tách khỏi kiểm thử engine, UI và người chơi.

## 16. Tài liệu tham khảo

Các nguồn sau được mở đối chiếu khi biên soạn. Catalog nhà kính, thời gian ước lượng, mã và bài tập là mô hình tự xây dựng, không được các nguồn này chứng nhận. Khóa phiên bản engine/runtime khi đưa vào dự án.

1. [Ryan, Rigby và Przybylski — The Motivational Pull of Video Games: A Self-Determination Theory Approach](https://selfdeterminationtheory.org/SDT/documents/2006_RyanRigbyPrzybylski_MandE.pdf). Nghiên cứu gốc về nhu cầu tâm lý và trải nghiệm chơi; không phải công thức suy ra độ vui từ số mục tiêu.
2. [Xbox XAG 109 — Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity). Tham khảo việc xem lại mục tiêu và bối cảnh hành trình.
3. [Xbox XAG 114 — UI context](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-114-ui-context). Tham khảo nhãn, thao tác và ngữ cảnh của màn nhật ký.
4. [Godot — Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html). Biên phụ thuộc và điều phối giữa scene.
5. [Godot — Resource](https://docs.godotengine.org/en/stable/classes/class_resource.html). Dữ liệu tài nguyên và lưu ý tham chiếu dùng chung.
6. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html). Điểm bắt đầu cho tích hợp lưu thật, ngoài phạm vi backend trong bộ nhớ của bài.
7. [Node.js — Assert](https://nodejs.org/api/assert.html). API assertion dùng để kiểm tra bất biến trong chương trình minh họa.
