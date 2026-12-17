# Bộ kết quả sơ bộ, đã duyệt, đã trả và có phiên bản đính chính

> **Trọng tâm bài học:** Đọc riêng mức hoàn tất, phê duyệt, dấu phát hành và quan hệ đính chính của bộ thẻ niêm phong `LK7/DV1`. **Nguyên tắc cốt lõi:** Mọi kết luận phải gắn đúng phiên bản, đủ bằng chứng và đúng quyền; không dùng dấu của `K1` cho `K2`, không sửa bản đã phát hành và không đếm tờ lặp thành lần đính chính mới.

## Mục tiêu học tập

- Phân biệt được bốn trục trạng thái của `LK7/DV1` bằng các nhãn ngoài bìa được phép đọc.
- Kiểm chứng hai cờ `A`, `B` hoàn tất trước khi công nhận điều kiện duyệt độc lập cho `K1`.
- Đối chiếu chuỗi quan sát 1,3,3,2 để chỉ ra điểm phải chờ tờ 2 và nhận diện tờ 3 lặp.
- Lập phiếu kết luận truy nguyên `K2` về `K1`, giữ lý do đã được xác nhận cùng dấu duyệt và dấu phát hành riêng của từng bản.
- Phân loại yêu cầu đọc, sửa và duyệt theo vai, đồng thời kiểm tra cho phép riêng có chữ ký của giảng viên trước khi xem toàn bộ metadata được cấp.

## 1. Phạm vi của bộ bài thực hành

Bài này thuộc phần **Dữ liệu thực hành** của module **Phân tích nghiệp vụ y tế** (`BUSINESS_DOMAIN_HEALTHCARE`). Mục tiêu là đọc đúng trạng thái, quyền và dấu vết phiên bản của một bộ thẻ giấy giả lập. Kiến thức BA nền tảng đã có ở `BUSINESS_ANALYSIS`; ở đây chỉ áp dụng vào một tình huống nghiệp vụ cụ thể.

Toàn bộ vật dụng là **thẻ giấy niêm phong do giảng viên chuẩn bị**. Người học chỉ đọc các nhãn metadata được phép thấy ở mặt ngoài: mã lượt, mã dịch vụ, mã phiên bản, cờ hoàn tất, dấu duyệt, dấu phát hành và liên kết đính chính. Phần bên trong là hộp kín, không được mở, diễn giải hoặc suy đoán. Từ “kết quả” trong bài chỉ gọi tên loại thẻ, không biểu thị một kết luận chuyên môn.

Không dùng hồ sơ hay dữ liệu thật; không yêu cầu tạo dữ liệu, mở hệ thống, thực hiện quy trình lâm sàng hoặc kỹ thuật chuyên môn. Bài không bao gồm nội dung chẩn đoán, điều trị, xét nghiệm, mẫu, thuốc hay hướng dẫn triển khai. “Đã trả” được quy ước là **đã có dấu phát hành trên thẻ giấy**; không thực hiện giao nhận, gửi đi hoặc thao tác trên giao diện.

Sau khi học, người học cần phân biệt được bốn câu hỏi:

1. Bộ thẻ đã đủ các phần bắt buộc chưa?
2. Có người khác người biên tập phê duyệt đúng bản chưa?
3. Bản nào đã mang dấu phát hành?
4. Nếu có đính chính, bản trước còn được giữ và liên kết có rõ không?

## 2. Nhận diện đúng đối tượng trước khi đọc trạng thái

Bối cảnh duy nhất của bài là **lượt khám giả lập `LK7`**, gắn với **dịch vụ giả lập `DV1`**. Không cần và không có danh tính cá nhân. Trong bộ thẻ này:

| Đối tượng | Cách hiểu trong lớp | Không được suy ra |
|---|---|---|
| Hồ sơ thực hành | Tập thẻ được giảng viên giới hạn cho tình huống | Quyền xem toàn bộ mọi thẻ trong lớp |
| Lịch hẹn | Đối tượng riêng nếu được nhắc đến trong bài khác | Một nhãn lịch hẹn không thay cho `LK7` |
| Lượt khám `LK7` | Mốc gom nhóm của tình huống giả lập | Một phiên bản kết quả mới không tạo lượt khám mới |
| Dịch vụ `DV1` | Mốc phân biệt bộ thẻ thuộc lượt đang xét | Không đồng nhất mọi thẻ cùng lượt với cùng dịch vụ |
| Thẻ chỉ định, nếu xuất hiện | Một loại thẻ riêng | Không thay cho thẻ kết quả hay dấu duyệt |
| Thành phần `A`, `B` | Hai phần bắt buộc của bộ thẻ kết quả `LK7/DV1` | Là hai dịch vụ hoặc hai lượt khám riêng |
| `K1`, `K2` | Hai phiên bản của cùng bộ thẻ kết quả | Là số thứ tự tờ bằng chứng hoặc hai bộ kết quả độc lập |

Khi đối chiếu, đọc cùng lúc **`LK7` + `DV1` + mã phiên bản**. Chỉ nhìn `K1` hoặc chỉ nhìn `DV1` là chưa đủ để kết luận thẻ thuộc đúng tình huống.

Bài không có thu phí, hoàn tiền hay phân bổ trách nhiệm thanh toán. Không thêm các nhánh tài chính chỉ vì bối cảnh thuộc cơ sở y tế.

## 3. Các trạng thái nằm trên những trục khác nhau

Một nhãn “xong” duy nhất làm mất các khác biệt quan trọng. Bộ thẻ cần được đọc theo từng trục độc lập.

### 3.1. Mức độ hoàn tất của thành phần

- **Sơ bộ:** nhãn cho biết phần đó mới ở mức tạm trong bài, chưa đủ làm căn cứ kết luận toàn bộ đã hoàn tất.
- **Chưa được ghi nhận:** phần đó chưa có cập nhật được phép công nhận. Không tự thay bằng “không có”, “không cần” hay “đã xong”.
- **Hoàn tất:** cờ ngoài bìa của phần đó đã được đánh dấu theo điều kiện lớp học.

Ở mốc đầu, `A` mang nhãn sơ bộ còn `B` chưa được chạm đến. Vì bộ thẻ yêu cầu **cả A và B**, không được coi `LK7/DV1` là hoàn tất. Có một thẻ nhìn thấy được không chứng minh mọi phần bắt buộc đã đủ.

### 3.2. Phê duyệt

“Đã duyệt” chỉ có giá trị khi nhận diện được:

- Người biên tập bản đang xét.
- Một người duyệt khác người biên tập.
- Chính xác mã phiên bản được duyệt.
- Căn cứ ngoài bìa cho thấy hai cờ bắt buộc đã hoàn tất.

Việc đã duyệt `K1` không tự động duyệt `K2`. Sự đồng ý với một bản trước cũng không phải sự đồng ý chung cho mọi thay đổi về sau.

### 3.3. Phát hành, được gọi là “đã trả” trong đề bài

Một thẻ được coi là đã phát hành khi có dấu tương ứng của lớp học trên **đúng phiên bản đã duyệt**. “Đã duyệt” và “đã phát hành” là hai nhãn riêng, dù trong một lượt thực hành chúng có thể được ghi nhận kế tiếp nhau.

Trong bài này, việc đọc dấu phát hành chỉ xác nhận trạng thái giấy. Nó không xác nhận có người thật đã nhận thông tin, và không cho phép thực hiện bất kỳ hoạt động gửi hay giao nào.

### 3.4. Đính chính

`K2` là phiên bản đính chính của `K1` khi có đủ bằng chứng liên quan, lý do rõ và phê duyệt độc lập cho chính `K2`. `K1` vẫn được giữ nguyên. Quan hệ cần đọc được là:

> `K2` đính chính `K1`, cùng thuộc `LK7/DV1`, có lý do đính chính và dấu duyệt riêng.

Không xóa bản cũ, không đổi tên `K1` thành `K2`, không sửa trực tiếp mặt thẻ đã phát hành để làm như thay đổi chưa từng xảy ra.

### 3.5. Sơ đồ đọc điều kiện trên giấy

```mermaid
flowchart TD
    S["LK7/DV1: A sơ bộ, B chưa được chạm đến"] --> C{"Cả A và B đã hoàn tất?"}
    C -->|Chưa| W["Chưa đủ thành phần; không công nhận duyệt"]
    C -->|Đủ| D["K1 chờ người khác người biên tập duyệt"]
    D --> V["K1 có dấu duyệt độc lập đúng bản"]
    V --> I["K1 có dấu phát hành riêng; giữ nguyên bản"]
    I --> E["Đối chiếu các tờ 1,3,3,2 cho đề nghị K2"]
    E --> Q{"Đủ chuỗi 1–2–3, đúng nhận diện?"}
    Q -->|Chưa| H["Tờ 3 chờ tờ 2; không đếm lặp"]
    H -->|Đã có tờ 2 và làm rõ nhận diện| Q
    Q -->|Đủ| R["K2 có lý do xác nhận và duyệt độc lập riêng"]
    R --> P["K2 có dấu phát hành riêng"]
    P --> L["Công nhận một lần đính chính; giữ K1 và liên kết K2"]
```

Mỗi mũi tên chỉ thứ tự **đối chiếu điều kiện đã có trên giấy**, không yêu cầu người học tạo dấu hay thực hiện công việc ngoài lớp. Khi `K1` hoặc `K2` mới có dấu duyệt nhưng thiếu dấu phát hành, dừng kết luận tại “đã duyệt, chưa xác nhận phát hành”; sơ đồ không cho phép tự đi tiếp vì đã đủ một điều kiện khác. Quyền đọc được kiểm tra trước mỗi lần đối chiếu, kể cả khi các nhãn trạng thái đã đủ.

## 4. Phiếu đọc metadata của một phiên bản

Người học đối chiếu các nhãn đã có trên thẻ, không mở niêm phong hay tự tạo bộ dữ liệu mới.

| Nhóm nhãn ngoài bìa | Cần xác định | Câu hỏi nghiệp vụ |
|---|---|---|
| Phạm vi | `LK7`, `DV1` | Có đang đọc đúng bộ thẻ không? |
| Phiên bản | `K1` hoặc `K2` | Dấu duyệt và dấu phát hành thuộc bản nào? |
| Thành phần | Cờ hoàn tất của `A` và `B` | Đã đủ cả hai phần bắt buộc chưa? |
| Biên tập | Người phụ trách bản nháp | Có phân biệt được với người duyệt không? |
| Duyệt | Người duyệt, bản được duyệt | Có tự duyệt hoặc mượn dấu của bản khác không? |
| Phát hành | Dấu phát hành gắn bản cụ thể | Đang đọc bản đã phát hành hay bản đang chờ? |
| Đính chính | Bản trước, bản sau, lý do | Có giữ được đường nối `K1` và `K2` không? |
| Bằng chứng | Tờ nào đã đủ, tờ nào còn chờ | Có kết luận khi còn thiếu tiền đề không? |
| Quyền đọc | Vai trò và phạm vi giảng viên cho phép | Đang đọc phần cần thiết hay vượt phạm vi? |

Tên người trong lớp hoặc ký hiệu vai trò chỉ phục vụ kiểm tra sự tách biệt trách nhiệm. Không đưa tên hay thông tin nhận diện cá nhân thật vào bộ thẻ.

## 5. Diễn biến chính: từ sơ bộ đến K1 đã phát hành

### Mốc A: A sơ bộ, B chưa được chạm đến

Tại `LK7/DV1`, thẻ thành phần `A` có nhãn sơ bộ. Thành phần `B` chưa có ghi nhận hoàn tất. Không có căn cứ để đánh dấu bộ thẻ đã hoàn tất hoặc đã duyệt.

Kết luận hợp lệ chỉ là: **bộ thẻ chưa đủ điều kiện hoàn tất**. Tiếp đón chỉ thấy trạng thái này trong phạm vi được phép. Không chuyển “A đã có nhãn sơ bộ” thành “đã có kết quả đầy đủ”.

### Mốc B: cả hai cờ hoàn tất

Ở mốc tiếp theo của đề, cả cờ `A` và cờ `B` đều đã được đánh dấu hoàn tất. Người học chỉ đọc dấu metadata; không cần biết nội dung bên trong là gì hoặc nó được tạo ra thế nào.

Bộ thẻ lúc này đạt điều kiện **đủ thành phần**. Nếu chưa có dấu duyệt của người độc lập cho `K1`, nhãn phù hợp vẫn là **chờ duyệt**, chưa phải đã phát hành.

### Mốc C: duyệt K1 bởi người khác người biên tập

Người duyệt độc lập đối chiếu các nhãn cho `LK7/DV1/K1`, xác nhận cả hai phần bắt buộc và phạm vi của bản đang xét. Khi dấu duyệt gắn với `K1` đã có, mới đọc `K1` là **đã duyệt**.

Một người vừa biên tập vừa ký duyệt `K1` không thỏa điều kiện của bài, kể cả khi hai cờ hoàn tất đều đúng.

### Mốc D: K1 mang dấu phát hành

Đề cho biết `K1` sau đó mang dấu phát hành. Kết luận đầy đủ là:

- `K1` thuộc `LK7/DV1`.
- Cả hai phần `A` và `B` đều hoàn tất.
- `K1` đã được duyệt độc lập.
- `K1` đã phát hành theo dấu giấy của lớp học.

Từ mốc này, giữ nguyên thẻ `K1`. Yêu cầu thay đổi tiếp theo phải được xem xét như một nhánh đính chính riêng, không quay lại sửa thẻ đã phát hành.

## 6. Bộ tờ bằng chứng đến theo thứ tự 1, 3, 3, 2

Đây là nhánh giấy bổ sung để xem xét đính chính, không phải các phiên bản `K1`, `K2`, `K3`. Các tờ có số thứ tự ngoài bìa **1, 2, 3**; trong bài, giảng viên xác định phải đủ chuỗi **1 → 2 → 3** mới có thể kết luận về đề nghị đính chính. Không cần biết nội dung kín của các tờ.

Thứ tự người học được thấy là **1, 3, 3, 2**. Hai lần xuất hiện số 3 cần được đối chiếu dấu nhận diện ngoài bìa; lặp lại một tờ không tạo thêm bằng chứng và cũng không tự tạo một lần đính chính.

| Lượt quan sát | Tờ thấy được | Điều được phép ghi nhận | Điều chưa được kết luận |
|---|---|---|---|
| Đầu | 1 | Đã có tờ 1 trong phạm vi bài | Chưa có đủ chuỗi 1–2–3 |
| Tiếp | 3 | Tờ 3 đang chờ tờ 2 | Không xem số lớn hơn là bằng chứng đã đủ |
| Tiếp nữa | 3 lặp | Đối chiếu nhận diện; nếu cùng tờ thì chỉ là lần thấy lại | Không tính thành một đính chính thứ hai |
| Sau cùng | 2 | Kiểm tra chuỗi 1–2–3 nay đã đủ và cùng phạm vi | Chưa tự động coi K2 đã duyệt hoặc đã phát hành |

**Điểm giữ quan trọng:** khi chưa có tờ 2, tờ 3 phải tiếp tục ở trạng thái **chờ vì thiếu tờ 2**. Không lấy lần thấy lại số 3 làm vật thay thế cho số 2. Thứ tự xuất hiện và mức độ đầy đủ bằng chứng là hai vấn đề khác nhau.

Nếu hai thẻ cùng ghi số 3 nhưng dấu nhận diện ngoài bìa không cho phép xác định chúng có phải cùng một tờ hay không, dừng kết luận và nhờ giảng viên làm rõ. Không tự gộp, tự chọn một tờ hay coi cả hai là hai lần sửa.

Khi tờ 2 đã xuất hiện, người học kiểm tra đủ ba tờ đúng phạm vi trước. Chỉ sau mốc bằng chứng đầy đủ, phê duyệt độc lập cho `K2` và dấu phát hành riêng của `K2`, mới công nhận **một lần đính chính đã phát hành** trong tình huống này. Nếu mới đủ bằng chứng hoặc mới được duyệt, ghi đúng mốc đang có, không tự thêm dấu phát hành. Bốn lượt quan sát không đồng nghĩa bốn thay đổi; số 3 xuất hiện hai lần không đồng nghĩa có hai phiên bản đính chính.

## 7. K2 phải có quyết định riêng, K1 vẫn còn nguyên

Khi nhánh bằng chứng đã đủ, người biên tập chỉ được làm việc với **bản nháp đính chính `K2`** trong phạm vi được giao. Phần đang xem xét vẫn là metadata trên bìa, không phải nội dung kín.

Các điều kiện để công nhận `K2` đã phát hành trong bài gồm:

1. Nhận diện đúng `LK7/DV1` và bản trước là `K1`.
2. Chuỗi bằng chứng 1–2–3 đã đủ, không còn lấy tờ 3 đang chờ làm căn cứ kết luận.
3. Bản nháp `K2` có lý do đính chính được giảng viên cung cấp hoặc xác nhận trên nhãn. Người học không tự bịa nội dung lý do.
4. Có người duyệt khác người biên tập phê duyệt **riêng `K2`**.
5. `K2` có dấu phát hành riêng theo đề, không mượn dấu của `K1`.
6. Thẻ `K1` vẫn nguyên vẹn; tập thẻ thể hiện được liên kết `K2` đính chính `K1` và lý do.

Nếu chỉ thiếu dấu duyệt độc lập của `K2`, giữ `K2` ở trạng thái chờ duyệt. `K1` vẫn có sự kiện phát hành trong lịch sử; sự tồn tại của bản nháp mới không làm mất sự kiện đó.

Sau khi `K2` được duyệt và có dấu phát hành, nhãn tổng hợp cho biết `K2` là bản đang dùng trong bài và `K1` là bản trước đã được đính chính. Không đổi nhãn lịch sử của `K1` thành “chưa từng phát hành”. Người có quyền đọc lịch sử vẫn lần được từ `K2` về `K1` và ngược lại bằng liên kết ngoài bìa phù hợp.

Nếu lý do đính chính chưa có hoặc không được phép đọc, không đoán từ thứ tự các tờ. Ghi nhận thiếu căn cứ và chuyển câu hỏi cho giảng viên trong phạm vi bài học.

## 8. Quyền được đọc khác với quyền được sửa hoặc duyệt

Các vai trò dưới đây là vai trong lớp, không mô tả chức danh hay phân quyền của một cơ sở thật.

| Vai trong lớp | Phạm vi được phép | Giới hạn bắt buộc |
|---|---|---|
| Tiếp đón | Đọc nhãn trạng thái tổng hợp được phép của `LK7/DV1` | Không đọc lý do chi tiết, toàn bộ tập thẻ, nháp hay nội dung kín chỉ vì đang giữ thẻ |
| Người biên tập | Đọc metadata được giao và xử lý bản nháp tương ứng | Không tự duyệt; không sửa `K1` đã phát hành; không tự mở rộng sang bộ thẻ khác |
| Người duyệt | Đối chiếu metadata cần cho quyết định duyệt bản cụ thể | Phải khác người biên tập của bản đó; không dùng dấu duyệt `K1` thay cho `K2` |
| Người học được xem toàn bộ hồ sơ thực hành | Xem tập metadata ngoài bìa trong phạm vi cho phép riêng có chữ ký giảng viên | Vai biên tập hoặc duyệt không tự mang lại quyền này; không mở niêm phong |
| Giảng viên | Xác định phạm vi, giải thích nhãn và ký cho phép xem riêng trong bài | Việc giải thích hoặc ký cho phép đọc không thay thế dấu duyệt độc lập của phiên bản |

**Quyền xem toàn bộ hồ sơ cần một cho phép riêng có chữ ký giảng viên**, nêu rõ vai được đọc và phạm vi tập metadata ngoài bìa của `LK7/DV1`. Chỉ cầm thẻ, được nói miệng hoặc đang làm người duyệt đều không thay cho cho phép riêng này. Trong bài này, “toàn bộ hồ sơ” vẫn chỉ là toàn bộ metadata ngoài bìa được cho phép, không bao gồm phần niêm phong. Chữ ký cho phép đọc không phải dấu duyệt `K1` hay `K2`, cũng không phải dấu phát hành.

Ba yêu cầu phải từ chối ngay trong bài:

- “Tôi biên tập nên tự ký duyệt luôn cho nhanh.”
- “K1 đã phát hành nhưng chỉ cần sửa trực tiếp nhãn cũ.”
- “Tôi có quyền xem trạng thái nên được xem mọi thẻ và mọi lý do.”

Từ chối thao tác vượt quyền không có nghĩa dừng mọi phần việc. Người học vẫn có thể đọc đúng nhãn được phép và chỉ ra điều kiện còn thiếu, không tiết lộ phần ngoài phạm vi.

## 9. Bảng quyết định để đọc bộ thẻ

| Điều đang quan sát | Kết luận đúng trong bài | Hành động trên giấy không được phép |
|---|---|---|
| A sơ bộ, B chưa được chạm đến | Chưa đủ thành phần bắt buộc | Đánh dấu bộ thẻ hoàn tất |
| A và B đều hoàn tất, K1 chưa có duyệt độc lập | Đủ thành phần, còn chờ duyệt K1 | Coi đã phát hành |
| K1 đã duyệt nhưng chưa có dấu phát hành | K1 đã duyệt, chưa xác nhận phát hành | Đồng nhất hai nhãn |
| K1 đủ hai cờ, duyệt độc lập và có dấu phát hành | K1 đã phát hành | Sửa trực tiếp K1 khi có yêu cầu thay đổi |
| Tờ 3 xuất hiện trong khi thiếu tờ 2 | Tờ 3 tiếp tục chờ | Công nhận đính chính từ bằng chứng chưa đủ |
| Tờ 3 được thấy lại | Đối chiếu nhận diện, không tự tăng số lần đính chính | Tạo K3 chỉ vì thấy số 3 lần nữa |
| Đủ 1–2–3, K2 còn thiếu duyệt độc lập | Đủ bằng chứng nhưng K2 còn chờ duyệt | Mượn phê duyệt K1 |
| K2 đủ điều kiện và có dấu phát hành riêng | Một lần đính chính K1 bằng K2; giữ cả hai | Xóa K1 hoặc mất liên kết/lý do |
| Người tiếp đón muốn xem toàn bộ tập thẻ | Cần cho phép riêng có chữ ký giảng viên theo phạm vi | Cho xem chỉ dựa vào vai tiếp đón |

## 10. Cách trình bày kết luận có thể truy nguyên

Một nhận xét tốt nêu đối tượng, trạng thái, căn cứ và giới hạn người đọc. Không cần thuật ngữ kỹ thuật hay mô tả phần niêm phong.

**Ở mốc sơ bộ:**

> Với LK7/DV1, A còn sơ bộ và B chưa có ghi nhận hoàn tất. Bộ thẻ chưa đủ thành phần. Nhận xét chỉ dựa trên nhãn trạng thái được phép đọc.

**Khi đã đủ hai cờ nhưng chưa duyệt:**

> Hai cờ của LK7/DV1 đã hoàn tất. K1 còn chờ người khác người biên tập duyệt; chưa xác nhận phát hành.

**Khi tờ 3 đến trước tờ 2:**

> Đã thấy tờ 1 và tờ 3. Tờ 3 tiếp tục chờ vì thiếu tờ 2. Chưa đủ căn cứ công nhận đính chính.

**Sau khi đủ bằng chứng, K2 được duyệt độc lập và mang dấu phát hành:**

> LK7/DV1 có một lần đính chính được công nhận bằng K2. K2 có dấu duyệt và phát hành riêng, liên kết về K1 cùng lý do ngoài bìa đã được xác nhận. K1 vẫn được giữ nguyên để đối chiếu lịch sử.

Nhận xét cuối chỉ dùng khi có đủ các dấu tương ứng và người viết có quyền đọc chúng. Với vai tiếp đón, chỉ dùng nhãn trạng thái tổng hợp được cho phép; không chép lý do hay thông tin nháp vào nhận xét của vai này.

## 11. Sản phẩm mẫu: phiếu đối chiếu đầu-cuối của LK7/DV1

### Bối cảnh và đầu vào

Giảng viên cung cấp nguyên bộ thẻ niêm phong của tình huống: ban đầu `A` sơ bộ, `B` chưa được chạm đến; sau đó hai cờ hoàn tất, `K1` được duyệt độc lập rồi có dấu phát hành. Nhánh đính chính có các tờ xuất hiện theo thứ tự 1,3,3,2. Giảng viên xác nhận hai lần thấy tờ 3 là cùng một tờ; sau khi chuỗi đủ, nhãn lý do của `K2` đã được xác nhận, `K2` có dấu duyệt độc lập và dấu phát hành riêng. `K1` không thay đổi.

Người lập phiếu mẫu được giảng viên **ký cho phép riêng** xem toàn bộ metadata ngoài bìa của `LK7/DV1/K1/K2` và các tờ bằng chứng liên quan. Các vai biên tập và duyệt trên nhãn là hai vai do hai người khác nhau đảm nhiệm trong từng phiên bản. Không cần tên thật, nội dung kín hay một lý do do người học tự nghĩ ra. Phiếu dưới đây là **bài nhận xét**, không phải thẻ kết quả mới và không tạo thêm dấu duyệt hoặc phát hành.

### Đầu ra hoàn chỉnh: phiếu nhận xét theo mốc

| Mốc đối chiếu | Nhãn được đề cung cấp | Kết luận được ghi vào phiếu | Giới hạn cần giữ |
|---|---|---|---|
| Khởi đầu | `LK7/DV1`, `A` sơ bộ, `B` chưa được chạm đến | Chưa đủ hai thành phần bắt buộc | Không coi sơ bộ là hoàn tất hoặc đã duyệt |
| Đủ thành phần | `A`, `B` đều hoàn tất; chưa có duyệt `K1` | Đủ thành phần, chờ duyệt `K1` | Hai cờ không thay dấu duyệt độc lập |
| Duyệt K1 | Người khác người biên tập duyệt đúng `K1`; chưa có dấu phát hành | `K1` đã duyệt, chưa xác nhận phát hành | Không suy ra có người đã nhận thông tin |
| Phát hành K1 | `K1` có dấu phát hành riêng sau duyệt | `K1` đã phát hành theo quy ước giấy | Giữ nguyên `K1` từ mốc này |
| Thấy tờ 1, rồi tờ 3 | Còn thiếu tờ 2 trong chuỗi 1–2–3 | Tờ 3 chờ tờ 2; chưa đủ bằng chứng đính chính | Không lấy số 3 lớn hơn số 2 làm căn cứ đi tiếp |
| Thấy lại tờ 3 | Nhận diện xác nhận vẫn cùng tờ 3 | Không thêm bằng chứng mới, vẫn chờ tờ 2 | Không tạo bản mới hay đếm thêm một lần đính chính |
| Thấy tờ 2 | Ba tờ đúng phạm vi đã đủ | Đủ nhánh bằng chứng; kiểm tra tiếp lý do và duyệt riêng `K2` | Bằng chứng đủ không tự tạo phê duyệt |
| Duyệt K2 | Có lý do đã xác nhận, liên kết về `K1`, duyệt độc lập đúng `K2`; chưa có dấu phát hành | `K2` đã duyệt, chưa xác nhận phát hành; `K1` vẫn có sự kiện phát hành lịch sử | Không mượn dấu phát hành của `K1` |
| Phát hành K2 | `K2` có dấu phát hành riêng; `K1` còn nguyên và liên kết đầy đủ | Một lần đính chính đã phát hành: `K2` đính chính `K1`, cùng `LK7/DV1` | Không xóa lịch sử hoặc suy đoán nội dung niêm phong |

**Kết luận cuối của phiếu:** `LK7/DV1` có `K2` là bản đính chính đã phát hành theo dấu giấy, với phê duyệt độc lập riêng và lý do ngoài bìa đã được xác nhận. `K1` là bản trước đã phát hành, còn nguyên để đối chiếu; liên kết hai chiều giữa `K1` và `K2` không bị mất. Chuỗi 1,3,3,2 chỉ hỗ trợ một lần đính chính của tình huống khi các điều kiện đều đủ, không phải bốn lần thay đổi. Toàn bộ kết luận giới hạn ở metadata được ký cho phép đọc, không xác nhận giao nhận thực tế.

### Vì sao thiết kế phiếu như vậy?

1. **Gắn dấu với bộ ba mã:** mỗi kết luận về bản phải xác định `LK7/DV1/K1` hoặc `LK7/DV1/K2`; cách này ngăn mượn dấu của bản trước cho bản sau, không chỉ kiểm tra xem “có dấu” hay chưa.
2. **Tách các điều kiện thay vì gộp thành “xong”:** đủ hai cờ, duyệt độc lập và dấu phát hành là ba căn cứ khác nhau. Phiếu giữ được mốc chờ dù những điều kiện khác đã có.
3. **Tách lần quan sát khỏi đối tượng và phiên bản:** tờ 3 lặp vẫn là một tờ; thứ tự quan sát 1,3,3,2 không đổi thành chuỗi phiên bản. Chỉ khi có tờ 2 mới đủ chuỗi bằng chứng 1–2–3.
4. **Giữ lịch sử cùng giới hạn đọc:** bản trước và lý do liên kết phục vụ truy nguyên; cho phép đọc là điều kiện riêng, không phải quyền sửa bản đã phát hành hoặc tự duyệt.

### Nhánh ngoại lệ và tiêu chí chấp nhận

Các dòng sau là biến thể độc lập để thử kết luận, không cộng dồn vào diễn biến mẫu và không tự tạo tình huống chuyên môn bên trong thẻ.

| Điều kiện cho trước | Khi đối chiếu | Kết quả chấp nhận được |
|---|---|---|
| Đã thấy 1,3,3 nhưng chưa có 2 | Người học được hỏi có đủ bằng chứng chưa | Ghi tờ 3 chờ tờ 2; không công nhận đính chính |
| Hai tờ cùng số 3 nhưng nhận diện không rõ | Chưa thể khẳng định là cùng một tờ | Dừng kết luận về lặp, nhờ giảng viên làm rõ; không tự gộp hoặc đếm thành hai lần sửa |
| Đủ 1–2–3 nhưng người biên tập tự ký duyệt `K2` | Kiểm tra tính độc lập | Không công nhận duyệt `K2`; không mượn duyệt `K1` |
| `K2` đã duyệt riêng nhưng chưa có dấu phát hành | Viết trạng thái cuối | Ghi “đã duyệt, chưa xác nhận phát hành”; giữ lịch sử phát hành `K1` |
| Vai tiếp đón chỉ được đọc trạng thái, chưa có cho phép riêng có chữ ký | Có người đưa cả tập thẻ | Chỉ đọc trạng thái đã được cấp; không chép lý do, nháp hoặc tập metadata đầy đủ |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả trong bài | Cách sửa cụ thể |
|---|---|---|
| Thấy `A` sơ bộ nên ghi cả bộ hoàn tất | Nhầm sự hiện diện một phần với đủ hai cờ; `B` chưa được ghi nhận bị bỏ qua | Đối chiếu riêng `A`, `B`. Sai: “đã đủ” → Đúng: “A sơ bộ, B chưa hoàn tất; bộ thẻ chưa đủ” |
| Chỉ kiểm tra có dấu duyệt, không đọc mã bản hoặc người ký | Mượn dấu `K1` cho `K2` hoặc để người biên tập tự duyệt làm mất kiểm soát độc lập | Đọc dấu cùng `LK7/DV1` và mã bản; xác nhận người duyệt khác người biên tập của bản đó |
| Coi tờ số 3 là căn cứ đủ dù chưa thấy tờ 2 | Nhầm số thứ tự lớn với đủ tiền đề; kết luận đính chính quá sớm | Giữ tờ 3 chờ; kiểm tra đủ 1–2–3 đúng phạm vi, không thay tờ 2 bằng tờ 3 |
| Đếm chuỗi 1,3,3,2 thành bốn lần thay đổi | Nhầm lượt quan sát với bằng chứng duy nhất và phiên bản | Đối chiếu nhận diện ngoài bìa; cùng tờ 3 chỉ tính một tờ. Chỉ ghi một lần đính chính đã phát hành khi đủ bằng chứng, duyệt riêng và dấu phát hành `K2` |
| Bỏ `K1` hoặc sửa trực tiếp `K1` để chỉ còn bản “đúng” | Làm mất bản trước và lý do thay đổi, không thể đối chiếu lịch sử | Giữ nguyên `K1`, giữ liên kết `K2` đính chính `K1` cùng lý do đã xác nhận; thay đổi chỉ thuộc nháp được giao, không tự bịa lý do |
| Dùng quyền đọc trạng thái để mở rộng sang nháp, lý do hay toàn bộ hồ sơ | Nhầm vai công việc với phạm vi đọc; tiết lộ metadata ngoài quyền dù vật dụng là giả lập | Chỉ đọc nhãn được cấp; toàn bộ metadata phải có cho phép riêng có chữ ký giảng viên, đúng tập thẻ và vai |
| Ghi “đã trả” ngay khi được duyệt hoặc cho rằng đã có người nhận thật | Gộp dấu duyệt với dấu phát hành và giao nhận; vượt căn cứ quan sát | Kiểm tra dấu phát hành riêng đúng bản. Chưa có thì ghi “đã duyệt, chưa xác nhận phát hành”; đã có cũng chỉ xác nhận trạng thái giấy |

## Bài thực hành

Bốn bài độc lập, tăng dần từ đọc trạng thái đến tổng hợp kết luận. Chỉ sử dụng nhãn do giảng viên cung cấp và viết phiếu nhận xét; không tạo thẻ kết quả, dấu giấy hay nội dung phía trong. Mỗi bài tự có đủ dữ kiện, không lấy đầu ra bài trước làm đầu vào.

### Bài 1: phân biệt đủ thành phần và đã duyệt

**Đầu vào:** với `LK7/DV1`, giảng viên lần lượt cho thấy:

- Mốc đầu: `A` sơ bộ, `B` chưa được chạm đến.
- Mốc tiếp: cả hai cờ hoàn tất; chưa có dấu duyệt `K1`.
- Mốc sau: người khác người biên tập duyệt `K1`, rồi `K1` có dấu phát hành.

**Đầu ra:** ba câu kết luận tương ứng ba mốc; chỉ rõ nhãn ngăn công nhận hoàn tất ở mốc đầu và điều kiện còn thiếu ở mốc tiếp. Trong câu cuối, giới hạn ý nghĩa “đã trả” theo quy ước giấy.

### Bài 2: thứ tự bằng chứng

**Đầu vào:** các tờ của nhánh đính chính `LK7/DV1` được thấy theo thứ tự 1,3,3,2. Nhận diện ngoài bìa do giảng viên cung cấp xác nhận hai lần thấy số 3 là cùng một tờ. Không có thông tin duyệt hoặc dấu phát hành của `K2` trong dữ kiện này.

**Đầu ra:** trả lời ngắn bốn ý, không suy đoán dấu còn thiếu:

1. Tại lần thấy số 3 thứ hai, vì sao tờ 3 vẫn phải chờ?
2. Căn cứ nhận diện nào giúp không đếm lặp?
3. Vì sao bốn lượt thấy thẻ chưa chứng minh có đính chính đã phát hành?
4. Khi tờ 2 xuất hiện, còn phải kiểm tra các nhãn nào của `K2` trước khi kết luận một lần đính chính đã phát hành?

### Bài 3: kiểm tra quyền

**Đầu vào:** trong vai tiếp đón, người học chỉ được đọc trạng thái tổng hợp của `LK7/DV1`. Một người đưa cả tập thẻ và nói miệng rằng hãy xem lý do đính chính; không có cho phép riêng có chữ ký giảng viên. Có thêm hai yêu cầu: người biên tập tự duyệt `K2`, và sửa trực tiếp `K1` đã phát hành.

**Đầu ra:** lập ba dòng quyết định cho ba yêu cầu. Mỗi dòng nêu chấp nhận hay từ chối, điều kiện hoặc quyền còn thiếu và phần việc vẫn được tiếp tục trong phạm vi đã cấp; không chép lý do ngoài quyền vào phiếu.

### Bài 4: tổng hợp bản đính chính đang chờ phát hành

**Đầu vào:** trên `LK7/DV1`, `K1` đã có hai cờ hoàn tất, được duyệt độc lập và mang dấu phát hành; thẻ vẫn nguyên. Chuỗi 1,3,3,2 đã đủ 1–2–3, hai lần thấy 3 là cùng tờ. `K2` có lý do do giảng viên xác nhận, liên kết về `K1` và dấu duyệt của người khác người biên tập, nhưng **chưa có dấu phát hành riêng**. Người lập nhận xét có cho phép riêng có chữ ký giảng viên xem tập metadata ngoài bìa này.

**Đầu ra:** một phiếu bốn dòng gồm trạng thái `K1`, trạng thái `K2`, quan hệ/lý do giữa hai bản và điều kiện cuối còn thiếu để công nhận một lần đính chính đã phát hành. Không bổ sung dấu hoặc nội dung lý do không được đề cung cấp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** mốc đầu chưa đủ vì `A` còn sơ bộ, `B` chưa có ghi nhận hoàn tất. Mốc tiếp đủ hai thành phần nhưng `K1` chờ duyệt độc lập, chưa xác nhận phát hành. Mốc cuối `K1` đã phát hành theo dấu giấy sau duyệt độc lập; không khẳng định có giao nhận thật. Hai cờ, duyệt và phát hành giải quyết các câu hỏi khác nhau nên không thay thế nhau.
2. **Bài 2:** (1) vẫn thiếu tờ 2 nên tờ 3 tiếp tục chờ; (2) nhận diện ngoài bìa đã xác nhận cùng một tờ 3 nên không có bằng chứng mới ở lần lặp; (3) số lượt quan sát không là số lần đính chính, còn chưa được biết dấu duyệt và phát hành `K2`; (4) sau khi đủ 1–2–3, cần kiểm tra `LK7/DV1/K2`, lý do đã xác nhận, liên kết về `K1` được giữ nguyên, duyệt độc lập riêng và dấu phát hành riêng của `K2`. Không thể khẳng định các nhãn chưa được cung cấp là đã có hoặc đã thiếu trên thẻ; chỉ nói chưa đủ căn cứ kết luận.
3. **Bài 3:** từ chối đọc lý do hoặc toàn bộ tập metadata vì lời nói miệng không thay cho cho phép riêng có chữ ký giảng viên; vẫn được đọc trạng thái tổng hợp trong quyền. Từ chối tự duyệt `K2` vì cần người khác người biên tập; người biên tập chỉ được làm việc với nháp và metadata đã được giao. Từ chối sửa `K1` đã phát hành vì phải giữ lịch sử; chỉ xem xét nháp đính chính `K2` nếu đã được giao quyền, không sửa bản cũ. Ba yêu cầu thiếu ba loại điều kiện khác nhau, không thể dùng một quyền để bù tất cả.
4. **Bài 4:** `K1` là bản trước đã phát hành, giữ nguyên sự kiện lịch sử. `K2` đã duyệt độc lập nhưng chưa xác nhận phát hành. Quan hệ là nháp/bản đính chính `K2` của `K1`, có lý do được giảng viên xác nhận, không tự ghi nội dung lý do chưa được đề nêu. Điều kiện cuối còn thiếu là dấu phát hành riêng của `K2`; vì thế chưa ghi một lần đính chính **đã phát hành**. Việc đã đủ bằng chứng và duyệt không cho phép người học tự tạo dấu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “B chưa được chạm đến” không đồng nghĩa với “B không cần thiết”?
2. Mã tờ 1–2–3 và mã phiên bản `K1/K2` trả lời hai câu hỏi khác nhau nào?
3. Cho phép riêng có chữ ký giảng viên để đọc metadata có thể thay dấu duyệt độc lập của một phiên bản không? Vì sao?
4. Nếu người đọc không có quyền xem dấu duyệt chi tiết, họ có được kết luận bản đó chưa được duyệt không?
5. Khi `K2` trở thành bản đang dùng trong bài, điều gì phải còn truy nguyên được về `K1`?
6. Vì sao không dùng nguồn tham khảo FHIR để khẳng định dấu “đã trả” của bộ thẻ này chứng minh có giao nhận thật hoặc đã tuân thủ một quy trình thực tế?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `B` là thành phần bắt buộc đã được đề quy định. Chưa có ghi nhận không phải quyết định loại bỏ yêu cầu; cần đọc cờ hoàn tất thay vì suy ra “không cần”.
2. Số tờ xác định các phần bằng chứng phải đối chiếu đủ; mã `K1/K2` xác định bản mà dấu duyệt, dấu phát hành và quan hệ đính chính thuộc về. Lặp một tờ không tạo một phiên bản mới.
3. Không. Chữ ký đó cho phép một vai đọc một phạm vi metadata, còn dấu duyệt xác nhận quyết định đối với bản cụ thể bởi người khác người biên tập. Hai việc có đối tượng và mục đích khác nhau.
4. Không. Không được phép xem là giới hạn quan sát, không phải bằng chứng dấu không tồn tại; chỉ dùng trạng thái được phép đọc và nêu giới hạn xác minh, không đọc vượt quyền để chứng minh.
5. Phải còn bản `K1` nguyên vẹn, sự kiện đã phát hành của nó và liên kết đến `K2` cùng lý do được xác nhận trong phạm vi cho phép. Bản mới không xóa việc bản cũ từng được phát hành.
6. Bộ thẻ dùng quy ước lớp học và chỉ đọc metadata niêm phong. Tài liệu chuẩn cung cấp khái niệm để tham khảo, không xác lập tương đương từng nhãn, không cung cấp bằng chứng có người nhận thật và không biến bài giấy thành quy trình hoặc xác nhận tuân thủ thực tế.

</details>

## Checklist trước khi xuất bản

Đây là checklist nghiệm thu **phiếu học tập**, không phải điều kiện cho phép phát hành thông tin thực tế.

- [ ] Ghi đúng `LK7/DV1` và mã `K1` hoặc `K2` cho từng kết luận về phiên bản.
- [ ] Tách nhãn `A` sơ bộ và `B` chưa được chạm đến khỏi tình huống cả hai cờ hoàn tất.
- [ ] Chỉ công nhận đủ thành phần khi cả `A` và `B` đều có cờ hoàn tất.
- [ ] Đối chiếu người duyệt khác người biên tập và dấu duyệt thuộc đúng bản; không dùng lại dấu `K1` cho `K2`.
- [ ] Ghi riêng trạng thái duyệt và dấu phát hành; không xác nhận giao nhận thật từ dấu giấy.
- [ ] Với thứ tự 1,3,3,2, giữ tờ 3 chờ tờ 2 và đối chiếu nhận diện lần thấy lại.
- [ ] Nếu nhận diện hai tờ số 3 chưa rõ, dừng kết luận về lặp thay vì tự gộp hay tự tạo thêm phiên bản.
- [ ] Chỉ ghi một lần đính chính đã phát hành khi đủ chuỗi 1–2–3, lý do xác nhận, liên kết, duyệt độc lập và dấu phát hành riêng `K2`.
- [ ] Giữ `K1` nguyên vẹn, sự kiện phát hành lịch sử và liên kết hai chiều `K1`–`K2` cùng lý do đã xác nhận.
- [ ] Vai tiếp đón chỉ đọc trạng thái; người biên tập chỉ làm việc trong nháp được giao; toàn bộ metadata phải có cho phép riêng có chữ ký giảng viên, đúng phạm vi.
- [ ] Không mở niêm phong, đưa dữ liệu thật, đoán nội dung kín hoặc biến phiếu học tập thành thao tác hệ thống hay giao nhận thực tế.

## 12. Điểm kết thúc của bài

Bộ thẻ đạt mục đích học tập khi người học tách bạch được **đủ thành phần**, **đã duyệt**, **đã phát hành** và **đã có bản đính chính**; đọc đúng `LK7/DV1/K1/K2`; giữ tờ 3 chờ tờ 2; và không biến lần thấy lại một tờ thành lần sửa mới.

Kết luận cuối phải dựa trên bằng chứng đã đủ, dấu duyệt của người khác người biên tập, dấu phát hành gắn đúng bản và liên kết có lý do giữa K1–K2. Giữ nguyên thẻ đã phát hành và chỉ đọc metadata trong quyền được giao là hai ranh giới xuyên suốt toàn bài.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để tra cứu khái niệm trạng thái, truy nguyên và giới hạn quyền đọc. Hai cờ `A/B`, thứ tự tờ 1,3,3,2, chữ ký cho phép của giảng viên và các dấu giấy là **quy ước của riêng bài học**, không được tuyên bố là quy trình của nguồn, ánh xạ FHIR bắt buộc hay yêu cầu pháp lý. Chỉ đọc phần metadata liên quan, không chuyển bài thành hướng dẫn triển khai hoặc diễn giải nội dung chuyên môn.

1. [HL7 FHIR R4 — DiagnosticReportStatus, phiên bản 4.0.1](https://hl7.org/fhir/R4/codesystem-diagnostic-report-status.html)
   - Tra cứu sự phân biệt ở cấp thuật ngữ giữa trạng thái chưa hoàn tất, hoàn tất và đính chính; không đồng nhất mã chuẩn với hai trục duyệt/phát hành giấy của lớp học.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html)
   - Tra cứu nguồn gốc, tác nhân và tham chiếu gắn phiên bản; làm rõ vì sao cần nhận diện bản trước, bản sau và người tham gia khi đọc lịch sử.
3. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html)
   - Tra cứu khái niệm quyền truy cập và dấu vết nguồn gốc/lịch sử; không dùng sự tồn tại metadata để suy ra mọi vai đều được đọc.
4. [NIST SP 800-162 — Guide to Attribute Based Access Control Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)
   - Tra cứu cách xét chủ thể, đối tượng, hành động và điều kiện theo chính sách; hỗ trợ phân biệt quyền đọc trạng thái, quyền đọc metadata theo phạm vi và quyền sửa/duyệt.
