# Thanh toán từng phần và phần công nợ bảo hiểm chưa tất toán

> **Trọng tâm:** “Khớp một phần” nghĩa là một tập quan sát giả lập mới bao phủ một phần các điểm đối chiếu trong bộ mẫu. “Điểm chưa khớp” là nhãn học tập chưa có quan sát phù hợp trong ảnh chụp đang xét. **Nguyên tắc cốt lõi:** Điểm không quy đổi được, không phải tiền, công nợ, nghĩa vụ hay trách nhiệm thanh toán của bất kỳ bên nào.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt một quan sát biên nhận với hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- Lập danh sách phiên bản được chọn cho một ảnh chụp so sánh, không trộn phiên bản cũ và mới của cùng một quan sát.
- Tính số điểm khớp phân biệt bằng phép hợp tập hợp, thay vì cộng số lần xuất hiện.
- Phân loại điểm chưa có quan sát, điểm xuất hiện ngoài bộ mẫu và trường hợp chưa đủ dữ liệu để so sánh.
- Giải thích sự thay đổi giữa hai ảnh chụp mà vẫn giữ nguyên lịch sử, giới hạn truy cập và ranh giới không suy diễn tài chính.

## 1. Cách đọc tiêu đề và ranh giới của bài

Trong chương **Đối soát bảo hiểm** của BUSINESS_DOMAIN_HEALTHCARE, tiêu đề trên là tên chủ đề được giữ nguyên. Tuy nhiên, bài học này **chỉ phân tích mức độ khớp của các quan sát biên nhận giả lập theo phiên bản**, không mô phỏng việc thanh toán hoặc xác định công nợ thực tế.

Mọi mã, người tham gia, biên nhận và diễn biến bên dưới đều được tạo riêng cho bài tập. “Biên nhận giả lập” là tên một vật thể dữ liệu trong mô hình lớp học, **không phải chứng từ xác nhận đã nhận tiền**. Không nhập dữ liệu vào hệ thống thật, không thu hay chuyển tiền, không lập hoặc nộp hồ sơ, không thực hiện đối soát thực tế. Bài không cung cấp mức giá, tỷ lệ chi trả, điều kiện hưởng quyền lợi, hướng dẫn pháp lý, tài chính hoặc lâm sàng.

Phân tích phải dừng ở ba câu hỏi:

1. Ảnh chụp này chọn những phiên bản nào của các quan sát giả lập?
2. Những điểm mẫu nào có bằng chứng khớp, trùng xuất hiện, ngoài phạm vi hoặc chưa thể đánh giá?
3. Kết luận có thể được tái hiện từ chính bộ phiên bản đã chọn không?

Không được biến câu trả lời thành “bên bảo hiểm còn nợ”, “người bệnh phải trả thêm” hoặc “đã thanh toán hết”. Cũng không suy ra phần viện phí của người bệnh, cơ sở y tế hay bên bảo hiểm từ dữ liệu bài tập này.

## 2. Đặt quan sát vào đúng ngữ cảnh vận hành y tế

Bộ mẫu giả lập dùng các đối tượng tách biệt sau:

| Đối tượng | Mã minh họa | Ý nghĩa trong bài | Không được coi là |
|---|---|---|---|
| Hồ sơ người bệnh giả lập | `NB-MAU-01` | Định danh ngữ cảnh của tình huống | Lịch hẹn hoặc bằng chứng đã phát sinh nghĩa vụ |
| Lịch hẹn giả lập | `LH-MAU-01` | Một kế hoạch đến cơ sở | Một lượt khám đã diễn ra |
| Lượt khám giả lập | `LK-MAU-01` | Ngữ cảnh hoạt động được dựng cho bài tập | Tất cả lịch hẹn của cùng hồ sơ |
| Chỉ định giả lập | `CD-MAU-01` | Tham chiếu nghiệp vụ, không chứa nội dung lâm sàng | Kết quả hoặc biên nhận |
| Kết quả giả lập | `KQ-MAU-01@v1` | Một vật thể có phiên bản riêng | Bằng chứng điểm đã khớp |
| Quan sát biên nhận giả lập | `QSA@v1` | Tập nhãn điểm xuất hiện trong một phiên bản quan sát | Phiếu thu thật, hóa đơn hoặc xác nhận tiền đã đến |
| Ảnh chụp so sánh | `SS-01` | Bộ tham chiếu phiên bản dùng để tái hiện một phép so sánh | Trạng thái tài khoản hoặc kết luận thanh toán |

Một lịch hẹn có vẻ trùng không làm cho hai quan sát trở thành cùng một quan sát. Hai hồ sơ được đánh dấu có liên hệ trong kịch bản cũng không cho phép gộp các điểm theo tên người bệnh. Khóa so sánh là mã bộ mẫu và mã điểm đã công bố, không phải tên hiển thị, thời điểm đặt lịch hoặc số dòng trên màn hình.

Nếu tham chiếu của một chỉ định hoặc kết quả đổi phiên bản, người học chỉ ghi nhận ảnh chụp nào đã đọc tham chiếu nào. Không tự sửa tập điểm, không sửa lịch sử và không suy ra việc hoàn, bù hay thu bổ sung. Bài chỉ quan sát sự nhất quán giữa các nhãn giả lập.

## 3. Mô hình điểm không quy đổi và dữ liệu tối thiểu

### 3.1. Điểm là nhãn phân biệt

Bộ mẫu `BM-08@v1` có tám điểm: `D01` đến `D08`. Mỗi điểm là một nhãn học tập không quy đổi. Các nhãn không mang mệnh giá, trọng số tiền, tỷ lệ quyền lợi hay thông tin lâm sàng. Số đếm chỉ thể hiện **bao nhiêu nhãn phân biệt** đã xuất hiện phù hợp.

Không gắn quy tắc “một điểm bằng một đơn vị tiền”, “một điểm bằng một dịch vụ có giá” hoặc “hai điểm còn thiếu là hai phần phải trả”. Không cộng điểm của hai bộ mẫu độc lập để tạo một số dư. Không tính lãi, phí hoặc phần trăm thanh toán trên các điểm.

### 3.2. Thuộc tính của một phiên bản quan sát

| Thuộc tính | Ví dụ | Mục đích |
|---|---|---|
| `observation_id` | `QSA` | Nhận diện một chuỗi phiên bản của cùng quan sát |
| `version` | `v1` | Chọn đúng nội dung được so sánh |
| `sample_ref` | `BM-08@v1` | Xác định bộ mẫu, bao gồm phiên bản |
| `encounter_ref` | `LK-MAU-01` | Ngăn lẫn ngữ cảnh lượt khám giả lập |
| `point_ids` | `D01, D02, D03` | Những nhãn xuất hiện trong phiên bản đó |
| `supersedes` | Rỗng hoặc `QSB@v1` | Ghi rõ quan hệ thay thế, nếu có |
| `change_note` | “Sửa nhãn bị chép trùng” | Giải thích thay đổi nội dung giả lập |

Phiên bản không nhất thiết có nghĩa “mới hơn thì tự động được dùng”. Ảnh chụp lịch sử có thể cố ý chọn phiên bản cũ để tái hiện bài làm trước đó. Điều bắt buộc là lựa chọn phải rõ, đầy đủ và nhất quán.

### 3.3. Thuộc tính của một ảnh chụp

Một ảnh chụp cần ghi:

- Mã ảnh chụp và bộ mẫu kèm phiên bản.
- Danh sách chính xác các phiên bản quan sát được chọn.
- Quy tắc so sánh: cùng bộ mẫu, cùng ngữ cảnh, đếm nhãn phân biệt.
- Các nhãn khớp, nhãn chưa có quan sát phù hợp và nhãn ngoài bộ mẫu.
- Các lần xuất hiện chồng lặp, cùng các cảnh báo dữ liệu chưa đủ.
- Quan hệ với ảnh chụp trước, nếu đang giải thích một thay đổi.

Ảnh chụp cũ không bị viết lại khi có phiên bản quan sát mới. Một người xem lại `SS-01` phải thấy đúng tập đầu vào ban đầu của `SS-01`, không phải nội dung hiện tại đã âm thầm thay thế.

## 4. Quy tắc so sánh trong mô hình lớp học

Gọi `E` là tập nhãn của bộ mẫu. Với mỗi phiên bản quan sát được chọn, chỉ lấy nhãn thuộc đúng bộ mẫu và ngữ cảnh. Gọi các tập hợp lệ đó là `A`, `B`, ...

```text
Tập khớp phân biệt = E ∩ (A ∪ B ∪ ...)
Tập chưa có quan sát phù hợp = E \ Tập khớp phân biệt
Tập ngoài bộ mẫu = các nhãn xuất hiện nhưng không thuộc E
```

Các phép trên là ký hiệu tập hợp cho bài tập, không phải thuật toán thực hiện thanh toán hoặc kết nối hệ thống thật.

### 4.1. Không cộng lần xuất hiện thành độ bao phủ

Nếu `QSA@v1` và `QSB@v1` cùng chứa `D03`, điểm đó có hai lần xuất hiện nhưng chỉ là **một nhãn khớp phân biệt**. Có thể lưu cả hai nguồn quan sát để giải thích chồng lặp, nhưng không được đếm thành hai điểm bao phủ.

Hai khái niệm cần tách:

- **Trùng nhãn trong cùng một phiên bản:** đầu vào có cùng nhãn lặp lại nhiều lần. Bài làm phải chỉ ra lỗi dữ liệu mẫu, không che giấu bằng số tổng.
- **Chồng lặp giữa các quan sát:** hai quan sát khác nhau cùng nêu một nhãn. Chưa đủ để kết luận quan sát nào sai; vẫn phải giữ quan hệ nguồn và chỉ đếm nhãn một lần.

### 4.2. Một chuỗi quan sát chỉ chọn một phiên bản cho một ảnh chụp

Nếu `QSB@v2` thay `QSB@v1`, một ảnh chụp so sánh thông thường chỉ chọn một trong hai. Chọn cả hai làm đầu vào bao phủ sẽ trộn lịch sử với hiện trạng của bài tập.

Có thể đặt `SS-01` và `SS-02` cạnh nhau để so sánh trước/sau. Khi đó mỗi ảnh chụp vẫn có danh sách phiên bản riêng; không hợp nhất hai danh sách thành một bộ đầu vào mới.

### 4.3. Chưa khớp khác với chưa đánh giá được

“Chưa khớp” chỉ dùng khi đã biết đầy đủ tập đầu vào của ảnh chụp, nhưng một nhãn trong `E` không có quan sát phù hợp.

“Chưa đánh giá được” dùng khi thiếu phiên bản, thiếu bộ mẫu, sai tham chiếu hoặc chưa xác định phạm vi. Không được tự xem phần dữ liệu thiếu là một tập rỗng rồi công bố số điểm chưa khớp như một kết luận đầy đủ.

Nếu đã đọc được một phần đầu vào, có thể nêu “đã quan sát thấy các nhãn sau trong phần dữ liệu hiện có”. Phải kèm nhãn **kết quả tạm thời, chưa đủ đầu vào**; không gọi đó là kết quả toàn ảnh chụp.

## 5. Sản phẩm mẫu: ba ảnh chụp của cùng bộ mẫu

### 5.1. Đầu vào công bố

Tất cả dữ liệu sau là hư cấu. Không có dòng nào biểu diễn số tiền, số dư hoặc nghĩa vụ của người bệnh, cơ sở hay bên bảo hiểm.

```text
Bộ mẫu: BM-08@v1
Ngữ cảnh: LK-MAU-01
E = {D01, D02, D03, D04, D05, D06, D07, D08}

QSA@v1: {D01, D02, D03}
QSB@v1: {D03, D04, D05}
QSB@v2: {D04, D05, D06}; thay thế QSB@v1
QSB@v3: {D04, D05, D06, D07}; thay thế QSB@v2
```

Ghi chú thay đổi giả lập:

- `QSB@v2` sửa nhãn `D03` từng được chép vào quan sát B thành `D06`.
- `QSB@v3` bổ sung quan sát về `D07`.
- `QSA@v1` không thay đổi. Quan hệ thay thế của B không tác động đến chuỗi A.

### 5.2. Kết quả được tái hiện theo từng ảnh chụp

| Ảnh chụp | Phiên bản được chọn | Nhãn khớp phân biệt | Số nhãn khớp | Nhãn chưa có quan sát phù hợp |
|---|---|---|---:|---|
| `SS-01` | `QSA@v1`, `QSB@v1` | `D01–D05` | 5 | `D06, D07, D08` |
| `SS-02` | `QSA@v1`, `QSB@v2` | `D01–D06` | 6 | `D07, D08` |
| `SS-03` | `QSA@v1`, `QSB@v3` | `D01–D07` | 7 | `D08` |

Ở `SS-01`, tổng số lần xuất hiện là sáu nhưng số nhãn khớp chỉ là năm vì `D03` xuất hiện trong cả A và B. Cảnh báo chồng lặp phải nêu rõ hai nguồn, không xóa một quan sát để làm đẹp kết quả.

Từ `SS-01` sang `SS-02`, `D03` không biến mất khỏi tập khớp: A vẫn chứa nhãn này. `D06` được bổ sung vào tập khớp thông qua phiên bản mới của B. Giải thích “B bỏ D03 nên tổng không đổi” là sai vì đã bỏ qua nguồn A.

Từ `SS-02` sang `SS-03`, điểm thay đổi là `D07` đã có quan sát trong `QSB@v3`. `D08` vẫn chưa có quan sát phù hợp trong ảnh chụp này. Đó là toàn bộ kết luận; không được diễn giải `D08` thành một khoản còn phải thu.

### 5.3. Mẫu diễn giải đúng

> `SS-03` sử dụng `BM-08@v1`, `QSA@v1` và `QSB@v3` trong ngữ cảnh `LK-MAU-01`. Có bảy nhãn khớp phân biệt; `D08` chưa có quan sát phù hợp. Kết quả chỉ mô tả độ bao phủ của bộ dữ liệu giả lập theo các phiên bản đã chọn, không xác nhận thanh toán hoặc công nợ.

Mẫu diễn giải sai: “Bảo hiểm đã trả bảy phần và còn nợ một phần”. Không có dữ kiện tài chính nào cho phép kết luận đó, và bản thân điểm không mang ý nghĩa quy đổi.

### 5.4. Khi có thêm nhãn ngoài bộ mẫu

Giả sử một phiên bản riêng `QSC@v1` chứa `{D08, X99}` và có đủ tham chiếu cùng bộ mẫu, cùng ngữ cảnh. Trong một ảnh chụp mới chọn A, B phiên bản 3 và C:

- `D08` có thể bổ sung vào tập khớp.
- `X99` được ghi riêng là nhãn ngoài bộ mẫu, không làm bộ mẫu tăng từ tám thành chín điểm.
- Tám nhãn khớp chỉ có nghĩa tất cả nhãn của `BM-08@v1` đã được quan sát phù hợp trong ảnh chụp này.
- Việc còn nhãn ngoài phạm vi vẫn phải hiện trong ghi chú chất lượng; không được gắn kết luận “hết công nợ” hay “không còn trách nhiệm” vào kết quả.

### 5.5. Gói đầu ra hoàn chỉnh và lý do thiết kế

Một bài làm đầu-cuối bàn giao bảng ba ảnh chụp ở trên, lời giải thích thay đổi và phiếu đọc lại dưới đây. Người rà soát chỉ sử dụng dữ liệu hư cấu đã công bố; không truy vấn hay thay đổi hệ thống bên ngoài.

| Trường của phiếu đọc lại | Giá trị cho ảnh chụp SS-03 |
|---|---|
| Phạm vi | `BM-08@v1`, `LK-MAU-01` |
| Phiên bản được chọn | `QSA@v1`, `QSB@v3` |
| Phiên bản lịch sử không chọn của B | `QSB@v1`, `QSB@v2`; chỉ giữ để giải thích thay đổi |
| Đủ đầu vào | Có; cả bộ mẫu và hai phiên bản được chọn đều đọc được |
| Nguồn từng nhãn khớp | `D01, D02, D03 ← QSA@v1`; `D04, D05, D06, D07 ← QSB@v3` |
| Kết quả | 7 nhãn điểm không quy đổi khớp phân biệt; `D08` chưa có quan sát phù hợp |
| Cảnh báo trong phạm vi này | Không có chồng lặp giữa hai quan sát được chọn; không có nhãn ngoài mẫu |
| Quan hệ với ảnh chụp trước | So với `SS-02`: thêm `D07`; không loại nhãn khớp nào; `SS-02` không đổi |
| Phân vai đọc lại | Người phân tích lập phiếu; người rà soát xem đủ nguồn giả lập; người xem tóm tắt chỉ xem phạm vi và kết luận không quy đổi |

Ba quyết định thiết kế cần giải thích khi bàn giao:

1. **Chốt đầu vào theo phiên bản:** ảnh chụp giữ tham chiếu chính xác thay vì nhãn “mới nhất”, để đọc lại `SS-01` vẫn có năm nhãn khớp dù B đã đổi. Đây là quy ước của bài tập, không giả định mọi hệ thống thật đều lưu đủ lịch sử.
2. **Giữ nguồn theo nhãn, không chỉ giữ tổng:** bảng nguồn làm rõ vì sao `D03` vẫn khớp sau khi B bỏ nhãn này, đồng thời phát hiện chồng lặp ở `SS-01`. Số tổng đơn lẻ không giải thích được thay đổi đó.
3. **Tách chất lượng đầu vào khỏi độ bao phủ:** nhãn ngoài mẫu được ghi cảnh báo; thiếu phiên bản thì kết quả toàn ảnh chụp chưa đánh giá được. Không ép hai trường hợp này thành nhãn chưa khớp hoặc một số đếm hoàn chỉnh.

Các tiêu chí chấp nhận dạng Cho trước–Khi–Thì:

| Cho trước | Khi | Thì |
|---|---|---|
| Có đủ dữ liệu `BM-08@v1`, `QSA@v1`, `QSB@v3` đúng `LK-MAU-01` | Lập phiếu `SS-03` | Có đúng bảy nhãn khớp và nguồn tương ứng như bảng; `D08` chưa khớp; kết luận chỉ là độ bao phủ mẫu |
| Phiếu `SS-03` đã nêu B phiên bản 3 nhưng nội dung phiên bản đó không được cung cấp | Rà soát tính đầy đủ | Ghi “chưa đủ đầu vào”; không âm thầm thay bằng B phiên bản 2 hoặc giữ kết luận bảy nhãn |
| Có thêm `QSC@v1 = {D08, X99}` cùng bộ mẫu và ngữ cảnh | Tạo ảnh chụp riêng `SS-04` chọn A phiên bản 1, B phiên bản 3, C phiên bản 1 | Có tám nhãn khớp; `X99` vẫn là cảnh báo ngoài mẫu; `SS-03` không đổi và không có kết luận tài chính |

## 6. Luồng phân tích và lưu vết

```mermaid
flowchart TD
    A["Chọn bộ mẫu giả lập kèm phiên bản"] --> B["Đọc danh sách phiên bản của ảnh chụp"]
    B --> C{"Đủ tham chiếu và đúng ngữ cảnh?"}
    C -- Không --> D["Ghi chưa đánh giá được và lý do"]
    C -- Có --> E{"Mỗi chuỗi chỉ chọn một phiên bản?"}
    E -- Không --> F["Ghi xung đột lựa chọn phiên bản"]
    E -- Có --> G["Tách nhãn hợp lệ và ngoài bộ mẫu"]
    G --> H["Hợp tập nhãn hợp lệ và giữ nguồn xuất hiện"]
    H --> I["Liệt kê khớp, chưa khớp, chồng lặp"]
    I --> J["Lưu kết quả gắn đúng đầu vào của ảnh chụp"]
```

Đây là luồng đọc và so sánh dữ liệu lớp học, không có bước gửi lệnh tới hệ thống bảo hiểm, thu tiền, hoàn tiền, điều chỉnh tài khoản hoặc nộp biểu mẫu.

Dấu vết cho mỗi kết quả cần trả lời được:

1. Bộ mẫu nào, phiên bản nào và những nhãn nào được coi là tập kỳ vọng?
2. Phiên bản quan sát nào đã được chọn, phiên bản nào bị loại khỏi ảnh chụp và vì sao?
3. Mỗi nhãn khớp đến từ những nguồn nào?
4. Nhãn chưa khớp là thực sự không xuất hiện trong đầu vào đầy đủ, hay đầu vào còn thiếu?
5. Điều gì đổi từ ảnh chụp trước, và nội dung cũ còn được giữ để đọc lại không?

Không sửa kết quả `SS-01` thành kết quả `SS-03` chỉ vì B đã có phiên bản 3. Cách thể hiện đúng là giữ ba ảnh chụp và chỉ rõ quan hệ so sánh giữa chúng.

## 7. Các nhánh ngoại lệ cần giữ riêng

| Quan sát trong bộ dữ liệu giả lập | Cách diễn giải trong bài | Điều không được suy diễn |
|---|---|---|
| Danh sách chọn có cả `QSB@v1` và `QSB@v3` | Xung đột lựa chọn phiên bản; chưa chốt phép so sánh một ảnh chụp | Cộng hai phiên bản để tăng độ bao phủ |
| Không đọc được `QSB@v3` | Thiếu đầu vào đã khai báo | Tự lấy `v2` mà không đổi danh sách đầu vào và ghi rõ |
| Cùng mã điểm nhưng khác bộ mẫu | Hai nhãn thuộc hai không gian khác nhau | Khớp chỉ vì cùng chuỗi ký tự |
| Quan sát tham chiếu lượt khám giả lập khác | Ngoài ngữ cảnh của ảnh chụp | Chuyển nhãn sang lượt đang xét để làm đủ số |
| Quan sát chứa `X99` | Nhãn ngoài bộ mẫu | Xóa cảnh báo hoặc tăng mẫu kỳ vọng |
| Ghi chú nói “đã hủy” nhưng tham chiếu không có phiên bản | Thiếu căn cứ để biết ảnh chụp nào thấy ghi chú nào | Tự bỏ điểm hoặc tạo bút toán |
| Tham chiếu kết quả đổi từ `KQ-MAU-01@v1` sang `@v2` | Thay đổi phiên bản ngữ cảnh cần lưu vết | Tự thay đổi điểm hoặc xác định ảnh hưởng chi trả |

Một số tình huống thường gặp trong module chỉ được nối với bài này qua dấu vết giả lập:

- **Đặt trùng lịch:** hai mã lịch hẹn không có nghĩa hai bộ quan sát đều thuộc cùng lượt khám. Phải đọc đúng tham chiếu đã công bố của bộ mẫu; không dùng lịch hẹn làm khóa thay thế lượt khám.
- **Hồ sơ bị đánh dấu trùng:** ghi nhận một liên kết hồ sơ giả lập có người duyệt trong kịch bản không làm thay đổi khóa điểm. Bài này không thực hiện gộp hồ sơ; lịch sử ảnh chụp vẫn giữ tham chiếu ban đầu.
- **Hủy dịch vụ có ghi chú từng thu tiền:** trong bài này, đó chỉ là một nhãn sự kiện hư cấu để kiểm tra việc giữ phiên bản tham chiếu. Không mô phỏng thu hoặc hoàn, không suy ra ai còn phải trả, không đổi tập mẫu nếu chưa có bộ mẫu phiên bản mới được công bố riêng.
- **Điều chỉnh kết quả:** giữ được quan hệ `v1 → v2` của kết quả giả lập; không ghi đè phiên bản cũ hoặc đưa nội dung chẩn đoán, điều trị vào bài so sánh.

## 8. Quyền xem và cách trình bày không gây hiểu nhầm

Trong mô hình lớp học, phân vai chỉ phục vụ đọc, chú giải và kiểm tra dữ liệu giả lập:

| Vai giả lập | Phạm vi xem/chú giải | Giới hạn |
|---|---|---|
| Người phân tích | Bộ mẫu, phiên bản quan sát và kết quả ảnh chụp được giao | Không sửa âm thầm đầu vào của ảnh chụp đã lưu |
| Người rà soát | Cùng đầu vào để tái hiện phép so sánh, kèm lịch sử chú giải | Không biến xác nhận phép đếm thành xác nhận tiền |
| Người xem tóm tắt | Mã ảnh chụp, số nhãn khớp, danh sách cảnh báo thích hợp | Không được suy ra thông tin người bệnh hoặc phần chi trả |

Không cần tên thật, mã bảo hiểm thật, thông tin liên hệ, kết quả lâm sàng hay thông tin tài khoản để giải bài. Không thay dữ liệu hư cấu bằng hồ sơ thật. Vai giả lập không cấp quyền tác động đến bất kỳ hệ thống bên ngoài nào.

Một bản tóm tắt an toàn phải đặt đơn vị “nhãn điểm không quy đổi” cạnh số đếm, hiển thị bộ mẫu kèm phiên bản và không giấu nhãn “chưa đủ đầu vào”. Tránh các nhãn “đã trả”, “còn nợ”, “đến hạn”, “tất toán” trên kết quả phép so sánh. Từ ngữ trong tiêu đề bài không được dùng để đổi nghĩa dữ liệu bên dưới.

## 9. Tiêu chí kiểm tra cho yêu cầu nghiệp vụ giả lập

| Mã | Điều kiện đưa vào | Kết quả phải quan sát được |
|---|---|---|
| `KT-01` | `SS-01` chọn A phiên bản 1 và B phiên bản 1 | Năm nhãn khớp; `D03` có hai nguồn; chưa khớp `D06–D08` |
| `KT-02` | `SS-02` chọn A phiên bản 1 và B phiên bản 2 | Sáu nhãn khớp; `D03` vẫn được A bao phủ; chưa khớp `D07, D08` |
| `KT-03` | Đọc lại `SS-01` sau khi B đã có phiên bản 3 | Kết quả `SS-01` vẫn giữ nguyên năm nhãn khớp |
| `KT-04` | Một ảnh chụp chọn hai phiên bản của B | Hiện xung đột, không công bố như một phép so sánh hợp lệ |
| `KT-05` | Thiếu nội dung một phiên bản được chọn | Hiện chưa đủ đầu vào; không gán số dư hoặc kết luận đầy đủ |
| `KT-06` | Thêm C chứa `D08` và `X99` vào `SS-03` | Tám nhãn khớp, `X99` ngoài mẫu và vẫn có cảnh báo |
| `KT-07` | Điểm cùng tên nhưng thuộc bộ mẫu khác | Không khớp vào `BM-08@v1` |
| `KT-08` | Tất cả nhãn của mẫu đã được quan sát | Chỉ kết luận đủ bao phủ mẫu; không có kết luận thanh toán hoặc nghĩa vụ |

Các tiêu chí này kiểm tra mô hình dữ liệu học tập. Chúng không phải quy trình triển khai, kiểm thử giao dịch hoặc hướng dẫn thao tác hệ thống thật.

## Lỗi thường gặp và cách sửa

### Lỗi 1: Cộng mọi lần xuất hiện

A có ba nhãn, B có ba nhãn nên kết luận sáu nhãn khớp. **Nguyên nhân/hệ quả:** nhầm số lần xuất hiện với số nhãn phân biệt khiến độ bao phủ bị đếm cao; nguồn của nhãn trùng bị che khuất. **Cách sửa:** viết tập hợp và bảng nguồn cho từng nhãn; `D03` chỉ đóng góp một nhãn phân biệt ở `SS-01`.

### Lỗi 2: Cho rằng phiên bản mới luôn làm số khớp tăng

**Biểu hiện/nguyên nhân:** suy từ số phiên bản thay vì đọc nội dung, nên có thể báo tăng độ bao phủ dù nhãn khớp đã bị loại. B phiên bản 2 có thể thay một nhãn bằng nhãn khác; cũng có thể loại một nhãn không còn được bất kỳ nguồn nào bao phủ. Cách sửa: so sánh hai tập hợp thực tế trong dữ liệu giả lập, không dự đoán từ số phiên bản. Ví dụ xuyên suốt tăng số khớp là do chính các tập đã công bố, không phải một quy luật nghiệp vụ phổ quát.

### Lỗi 3: Giữ cả phiên bản cũ để không mất điểm

**Biểu hiện/nguyên nhân/hệ quả:** chọn đồng thời `QSB@v1` và `QSB@v3` vì sợ mất nhãn, làm sai tập đầu vào của một ảnh chụp và khiến kết quả không tái hiện theo quy ước đã chọn. **Cách sửa:** tách so sánh lịch sử và tính một ảnh chụp. Phiên bản cũ còn trong dấu vết nhưng không trở thành đầu vào thứ hai của cùng chuỗi quan sát.

### Lỗi 4: Gọi phần dữ liệu thiếu là công nợ

**Biểu hiện/nguyên nhân/hệ quả:** gắn nhãn “còn nợ” cho `D08` hoặc phiên bản chưa đọc được do suy diễn từ tiêu đề; người đọc có thể hiểu sai một kết quả dữ liệu thành nghĩa vụ của một bên. **Cách sửa:** ghi đúng “thiếu đầu vào” hoặc “nhãn chưa có quan sát phù hợp”. Không đổi đơn vị điểm thành tiền, không gán trách nhiệm, không đề xuất hành động thu hoặc chuyển phần thiếu sang người bệnh.

### Lỗi 5: Sửa bộ mẫu sau khi nhìn thấy kết quả

**Biểu hiện/nguyên nhân/hệ quả:** xóa `D08` khỏi `BM-08@v1` để báo đủ nhãn, làm thay đổi chuẩn so sánh và phá khả năng tái hiện ảnh chụp cũ. **Cách sửa:** giữ `BM-08@v1` bất biến trong những ảnh chụp đã dùng nó. Nếu bài tập sau công bố bộ mẫu khác, ghi rõ mã/phiên bản mới và phân tích riêng; không sửa ngược lịch sử để khớp một kết quả mong muốn.

## Bài thực hành

Dùng bộ mẫu hư cấu mới, không cộng với `BM-08@v1`:

```text
Bộ mẫu BM-TAP@v1, ngữ cảnh LK-TAP-01
E = {T1, T2, T3, T4, T5, T6}

QSM@v1 = {T1, T2}
QSN@v1 = {T2, T4}
QSN@v2 = {T3, T4}; thay QSN@v1
QSP@v1 = {T5, Z9}
```

Tất cả phiên bản trên đều có đủ tham chiếu tới `BM-TAP@v1` và `LK-TAP-01`. `Z9` không thuộc bộ mẫu. Mỗi mã T hay Z chỉ là nhãn điểm không quy đổi.

Mỗi bài sau là một gói so sánh độc lập trên bộ mẫu trên, không cộng kết quả giữa các bài. Chỉ dùng những phiên bản mà từng đề chọn.

1. Ảnh chụp `BT-01` chọn M phiên bản 1 và N phiên bản 1. Liệt kê nhãn khớp, chồng lặp và chưa khớp; ghi nguồn của nhãn chồng lặp.
2. `BT-02` chọn M phiên bản 1 và N phiên bản 2. Lập ba tập nhãn khớp, chưa khớp, chồng lặp. Nhãn `T2` có biến mất khỏi tập khớp không? Vì sao?
3. `BT-03` chọn M phiên bản 1, N phiên bản 2 và P phiên bản 1, tức thêm P vào lựa chọn của `BT-02`. Lập kết quả khớp, chưa khớp và ngoài mẫu; viết một câu tóm tắt đúng đơn vị. Xử lý `Z9` thế nào? Có thể gọi nhãn chưa khớp là phần bảo hiểm còn nợ không?
4. Gói độc lập `BT-04` là bản sao lựa chọn M phiên bản 1, N phiên bản 2 của `BT-02`, nhưng riêng gói này chỉ cung cấp M phiên bản 1 và nội dung N phiên bản 1, không có nội dung N phiên bản 2. Có thể dùng kết quả phiên bản 1 mà giữ nguyên nhãn ảnh chụp không? Thiết kế phiếu báo thiếu gồm danh sách khai báo, nội dung thực có, kết luận và hai điều kiện để đánh giá lại; không lấy nội dung từ gói bài khác để che lỗi.

<details>
<summary>Tự đối chiếu bài tập</summary>

1. `BT-01`: khớp `{T1, T2, T4}`, ba nhãn; `T2` chồng lặp giữa `QSM@v1` và `QSN@v1`, nhưng chỉ đếm một nhãn vì cùng khóa bộ mẫu; chưa khớp `{T3, T5, T6}`.
2. `BT-02`: khớp `{T1, T2, T3, T4}`, bốn nhãn; chưa khớp `{T5, T6}`; không có nhãn chồng lặp giữa M phiên bản 1 và N phiên bản 2. `T2` vẫn được M phiên bản 1 quan sát, dù không còn trong N phiên bản 2.
3. `BT-03`: khớp `{T1, T2, T3, T4, T5}`, năm nhãn; chưa khớp `{T6}`; `Z9` ngoài mẫu và được ghi riêng. Không có kết luận công nợ, tiền hoặc trách nhiệm nào từ những điểm này. Câu tóm tắt mẫu: “`BT-03` có năm nhãn điểm không quy đổi khớp phân biệt; `T6` chưa khớp và `Z9` ngoài mẫu.”
4. Không. Đầu vào không đúng danh sách phiên bản đã khai báo nên ảnh chụp chưa đánh giá được đầy đủ. Chỉ có thể phân tích một ảnh chụp khác được khai báo trung thực, không âm thầm thay phiên bản. Phiếu `BT-04` ghi: khai báo `{QSM@v1, QSN@v2}`; thực có `{QSM@v1, QSN@v1}`; kết luận “chưa đủ đầu vào cho BT-04”, không công bố tập chưa khớp toàn ảnh chụp. Hai điều kiện đánh giá lại là có đúng nội dung `QSN@v2` và kiểm tra được tham chiếu bộ mẫu/ngữ cảnh cùng danh sách chọn một phiên bản mỗi chuỗi. Nếu chủ động phân tích N phiên bản 1, phải đặt ảnh chụp riêng với danh sách chọn tương ứng, không sửa lịch sử `BT-04`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lần xuất hiện của cùng nhãn không phải hai điểm khớp phân biệt?
2. Cần giữ những tham chiếu nào để tái hiện kết quả cũ sau một lần sửa quan sát?
3. “Chưa có quan sát phù hợp” khác “chưa đủ đầu vào” ở điều kiện nào?
4. Vì sao đủ tám nhãn của bộ mẫu vẫn không xác nhận việc thanh toán?
5. Nếu lịch hẹn bị đánh dấu trùng và kết quả có phiên bản mới, người xem tóm tắt có được tự gộp quan sát hoặc sửa tham chiếu ảnh chụp cũ không? Vì sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Độ bao phủ được định nghĩa theo tập nhãn phân biệt; số lần xuất hiện chỉ mô tả nguồn, không tạo thêm nhãn. Vì vậy phải giữ cả hai nguồn nhưng chỉ đếm nhãn một lần.
2. Cần giữ bộ mẫu kèm phiên bản, ngữ cảnh, danh sách phiên bản quan sát chính xác, quy tắc so sánh và kết quả ảnh chụp đã lưu. Nhờ đó người đọc dùng đúng đầu vào cũ, không lệ thuộc bản hiện tại.
3. Trường hợp đầu đã có đầy đủ đầu vào được khai báo; trường hợp sau thiếu hoặc xung đột đầu vào nên không thể kết luận toàn ảnh chụp. Dữ liệu thiếu không được thay bằng tập rỗng.
4. Các nhãn không quy đổi và các quan sát đều hư cấu. Độ bao phủ mẫu không mang bằng chứng về dòng tiền, quyền lợi, nghĩa vụ hay trách nhiệm thanh toán.
5. Không. Lịch hẹn, lượt khám và kết quả là các đối tượng riêng; thay đổi một tham chiếu không tự đổi khóa bộ mẫu. Người xem tóm tắt chỉ đọc kết quả trong phạm vi được giao; giữ ảnh chụp cũ và ghi nhận phiên bản ngữ cảnh mới ở một ảnh chụp riêng khi được công bố đủ dữ kiện.

</details>

## Checklist trước khi xuất bản

- [ ] Dữ liệu, mã và biên nhận đều hư cấu, không chứa hồ sơ hoặc giao dịch thật.
- [ ] Bộ mẫu và từng quan sát đều có mã, phiên bản và ngữ cảnh rõ ràng.
- [ ] Một ảnh chụp chỉ chọn một phiên bản trong mỗi chuỗi quan sát.
- [ ] Nhãn chồng lặp được giữ nguồn nhưng chỉ đếm một lần trong tập khớp.
- [ ] Nhãn ngoài bộ mẫu được tách khỏi độ bao phủ của mẫu.
- [ ] Thiếu đầu vào được phân biệt với nhãn chưa khớp trong đầu vào đầy đủ.
- [ ] Thay đổi phiên bản không ghi đè lịch sử hoặc tự đổi khóa đối tượng y tế.
- [ ] Số đếm luôn được gọi là nhãn điểm không quy đổi, không là tiền, nợ hay nghĩa vụ.
- [ ] Kết luận dừng ở việc so sánh quan sát; không có thao tác tài chính, hồ sơ thực tế hoặc hướng dẫn lâm sàng.

## Tài liệu tham khảo

Các nguồn chính thống sau chỉ hỗ trợ khái niệm phiên bản, nguồn gốc dữ liệu và dấu vết truy cập. Bộ mẫu, phép đếm nhãn và các quy ước ảnh chụp trong bài là mô hình học tập tự xây dựng, không phải biểu mẫu hay quy trình thanh toán theo FHIR.

1. [HL7 FHIR R4 — Resource: Metadata và Record Versions](https://hl7.org/fhir/R4/resource.html). Tra cứu định danh tài nguyên, `meta.versionId` và phân biệt phiên bản bản ghi với phiên bản nghiệp vụ. Đặc tả không bắt buộc mọi máy chủ giữ lịch sử; yêu cầu giữ ảnh chụp ở đây là quy ước của bài tập.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu quan hệ giữa dữ liệu đích, hoạt động tạo/sửa, nguồn và bên tham gia; phần Background and Context làm rõ tham chiếu có phiên bản khi cần nhận diện chính xác từng bản. Dùng để đọc hiểu việc giữ nguồn của nhãn, không xác nhận tính hợp lệ của biên nhận tài chính.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu mục đích nhật ký sự kiện bảo mật và ranh giới với Provenance; đối chiếu khác biệt giữa lịch sử nguồn gốc nội dung và dấu vết sử dụng/truy cập. Nhật ký không thay thế kết quả so sánh hoặc bằng chứng thanh toán.
