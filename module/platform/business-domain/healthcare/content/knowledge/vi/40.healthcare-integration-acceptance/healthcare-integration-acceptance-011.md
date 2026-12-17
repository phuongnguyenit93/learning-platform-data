# Nghiệm thu số tiền người bệnh, bảo hiểm và bảo lãnh chịu sau đối soát

> **Trọng tâm bài học:** Phân biệt phép tính khớp trên phần đã biết với kết luận có đủ bằng chứng về danh tính, phạm vi và mối liên hệ. **Nguyên tắc cốt lõi:** Không dùng số bằng nhau để tự tạo quan sát hoặc nối hai lớp dữ kiện; chỉ nâng mức kết luận khi đề cho thêm căn cứ trực tiếp, và luôn ghi rõ giới hạn của lời xác nhận.

> **Phạm vi bắt buộc:** Tiêu đề trên được giữ theo tên bài của chương “Nghiệm thu liên thông”. Trong toàn bộ bài, các nhãn “người bệnh”, “bảo hiểm”, “bảo lãnh” chỉ là tên ba vai A, B, C trên **phiếu hành chính lớp học**. Mọi con số là **điểm thực hành không quy đổi**, không phải tiền, quyền lợi hay nghĩa vụ của bất kỳ bên nào ngoài lớp học. “Chịu” trong tên bài chỉ được hiểu là mức phân vai khai báo để tập so sánh với các quan sát điểm. Không dùng bài này để xác định khoản phải trả, điều kiện được hưởng hay thực hiện hành động thanh toán, hoàn trả.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách ba loại thông tin của LK7: mức phân vai khai báo, quan sát điểm và chuỗi mốc tổng tĩnh.
2. Tính đúng tổng khai báo 600.000 điểm, tổng các quan sát được nêu 450.000 điểm và hai biến thiên −300.000, −450.000 điểm mà không đổi nghĩa của chúng.
3. Phân biệt “khớp số trên các dòng đã biết” với “đủ căn cứ nghiệm thu”, đặc biệt khi chưa có quan sát của A, định danh nguồn gốc hoặc xác nhận độ đầy đủ.
4. Điền phiếu chứng minh hành chính, ghi rõ điều được xác nhận, điều chưa thể kết luận và bằng chứng còn thiếu.
5. So sánh ca LK7 cơ sở với nhánh dương tính có tờ bổ sung của giảng viên; xác nhận đúng phạm vi bước −450.000 và phân biệt phần còn lại A với quan sát A.

## 1. Bối cảnh và đầu ra

Trong phạm vi Phân tích nghiệp vụ cơ sở y tế (`BUSINESS_DOMAIN_HEALTHCARE`), bài này chỉ luyện cách đọc, kiểm tra và ghi kết luận trên giấy đối với bộ dữ kiện hành chính giả lập. Kiến thức phân tích nghiệp vụ nền tảng được học ở phần khác; ở đây không xây dựng quy trình nghiệp vụ thực tế hoặc hệ thống kỹ thuật.

Đầu ra là **một phiếu nhận xét lớp học có dấu vết lập luận**, không phải giấy xác nhận trách nhiệm thực tế của người bệnh, đơn vị bảo hiểm hay bên bảo lãnh.

## 2. Các lớp thông tin không được đánh đồng

### 2.1. Mức phân vai khai báo

Đây là con số đề bài đặt cạnh tên một vai để làm chuẩn so sánh. Ví dụ A được khai báo 150.000 điểm. Con số đó không chứng minh A đã có quan sát 150.000 điểm và không tạo ra nghĩa vụ ngoài bài tập.

### 2.2. Quan sát điểm

Đây là một ghi nhận điểm riêng biệt mà đề bài nói đã có. Phải giữ được sự khác biệt giữa **quan sát** và **dòng chép quan sát**: một quan sát có thể được chép hai lần trên giấy nhưng vẫn chỉ là một quan sát.

Không phải cứ hai dòng có số khác nhau thì chắc chắn là hai quan sát độc lập; cũng không phải hai dòng có số bằng nhau thì chắc chắn là bản chép trùng. Cần căn cứ vào dữ kiện về danh tính của quan sát. Riêng LK7, đề đã xác nhận hai quan sát B là hai quan sát riêng biệt.

### 2.3. Mốc tổng tĩnh

Đây là các giá trị tổng đã được cho sẵn để đọc và tính biến thiên giữa các mốc. Mốc tổng không tự cho biết thành phần theo vai hoặc lý do thay đổi. Một kết quả trừ bằng với con số của một vai chưa đủ để gán kết quả trừ cho vai đó.

### 2.4. Danh tính nguồn và độ đầy đủ

- **Danh tính nguồn:** có thể chỉ ra tài liệu gốc nào và quan sát nào đang được nói đến; phân biệt bản gốc, bản chép và hai quan sát độc lập.
- **Độ đầy đủ:** có căn cứ rằng tập được đọc đã bao phủ đúng phạm vi cần kết luận, thay vì chỉ là một phần trích ra.
- **Phạm vi kết luận:** giới hạn chính xác của lời xác nhận, chẳng hạn “hai quan sát B do đề nêu có tổng bằng mức khai báo B”, không phải “mọi thông tin của B đã được nghiệm thu”.

Bài tập có thể cho đủ dữ kiện để làm phép tính nhưng chưa đủ bằng chứng để ký kết luận nghiệm thu toàn phiếu. Khi đó, điền “chưa đủ căn cứ” là kết quả đúng, không phải lỗi phải bù bằng giả định.

## 3. Bộ dữ kiện LK7 cơ sở

Trong ca cơ sở ở các mục 3–6, chỉ dùng các dữ kiện sau. Nhánh dương tính ở mục 7 có điều kiện bổ sung riêng, không được đưa ngược về ca cơ sở. Tất cả đều là điểm thực hành không quy đổi.

### 3.1. Ba mốc tổng

| Mốc trình bày trong bài | Tổng điểm tĩnh được cho |
|---|---:|
| Mốc đầu | 900.000 |
| Mốc giữa | 600.000 |
| Mốc cuối | 150.000 |

Chuỗi đọc: **900.000 → 600.000 → 150.000**.

Các nhãn “đầu”, “giữa”, “cuối” chỉ xác định vị trí trong chuỗi tĩnh của đề, không mô tả thời điểm hoặc sự kiện nghiệp vụ thực tế.

### 3.2. Mức phân vai khai báo tại bảng 600.000 điểm

| Vai trong lớp | Nhãn danh nghĩa theo tên bài | Mức khai báo |
|---|---|---:|
| A | Người bệnh | 150.000 |
| B | Bảo hiểm | 350.000 |
| C | Bảo lãnh | 100.000 |
| **Tổng** | | **600.000** |

### 3.3. Các quan sát được đề nêu

| Ký hiệu dòng trong bài | Vai | Quan sát điểm | Dữ kiện phân biệt |
|---|---|---:|---|
| D1 | B | 200.000 | Quan sát thứ nhất của B |
| D2 | B | 150.000 | Quan sát thứ hai của B, riêng biệt với D1 |
| D3 | C | 100.000 | Quan sát của C được nêu |

D1–D3 chỉ là ký hiệu tham chiếu trên phiếu lớp học này, **không phải mã chứng từ gốc được đề cung cấp**. Đề không nêu quan sát của A, định danh tài liệu gốc hay xác nhận rằng danh sách đã bao phủ toàn bộ phạm vi cần nghiệm thu.

Một dữ kiện khác là **LK2 cũ có 100.000 điểm**. LK2 là ca riêng, không nhập vào LK7. Không bù trừ giữa các vai, giữa các mốc hoặc giữa hai ca.

## 4. Những phép tính được phép xác nhận

### 4.1. Kiểm tra tổng khai báo

```text
150.000 + 350.000 + 100.000 = 600.000 điểm
```

Kết luận hẹp: ba mức khai báo cộng đúng thành tổng tại bảng phân vai. Đây là kiểm tra tính cộng của bảng, chưa phải chứng minh các quan sát đã đủ hoặc đã khớp theo từng vai.

### 4.2. Cộng các quan sát được nêu

Vì đề khẳng định D1 và D2 riêng biệt, được cộng cả hai:

```text
B, trên hai quan sát đã nêu: 200.000 + 150.000 = 350.000 điểm
C, trên quan sát đã nêu:                       100.000 điểm
Tổng các quan sát được nêu: 350.000 + 100.000 = 450.000 điểm
```

Không viết “tổng toàn bộ quan sát LK7 là 450.000” vì đề chưa xác nhận độ đầy đủ. Cách viết đúng là “tổng các quan sát được nêu là 450.000”.

### 4.3. Tính biến thiên giữa các mốc

```text
Mốc đầu → mốc giữa: 600.000 − 900.000 = −300.000 điểm
Mốc giữa → mốc cuối: 150.000 − 600.000 = −450.000 điểm
```

Đây là hai biến thiên của chuỗi tĩnh. Chúng không phải hai quan sát mới để cộng vào D1–D3. Cũng không phải hướng dẫn thực hiện hành động làm thay đổi bất kỳ con số thực tế nào.

### 4.4. Đẳng thức số học không thay cho bằng chứng

Từ dữ kiện trên có thể tính:

```text
600.000 − 450.000 = 150.000 điểm
```

Nhưng **không** được suy ra:

- A đã được quan sát 150.000 điểm.
- A có quan sát bằng 0 vì không có dòng A.
- 150.000 ở mốc cuối chính là phần của A.
- Các quan sát D1–D3 chính là lời giải thích đầy đủ cho biến thiên −450.000.
- LK7 đã đủ điều kiện nghiệm thu toàn phiếu.

Các số bằng nhau không xác lập danh tính, quan hệ nguồn hoặc độ đầy đủ. Muốn nối hai lớp dữ kiện, phải có căn cứ trực tiếp về mối liên hệ đó; hiện bộ đề không cung cấp.

## 5. Cách đọc kết quả so sánh theo vai

Tách hai cột kết luận: **so sánh số trên dữ kiện đã cho** và **khả năng kết luận nghiệm thu hành chính**.

| Vai | Khai báo | Quan sát được nêu | So sánh số có thể xác nhận | Kết luận hành chính hiện tại |
|---|---:|---|---|---|
| A | 150.000 | Chưa được nêu | Chưa có cơ sở tính chênh theo vai; không thay bằng 0 | Chưa đủ căn cứ |
| B | 350.000 | Hai quan sát riêng: 200.000 và 150.000 | Tổng phần đã biết là 350.000, bằng mức khai báo | Chưa đủ căn cứ nghiệm thu toàn vai vì chưa có định danh nguồn gốc và xác nhận độ đầy đủ |
| C | 100.000 | Một quan sát 100.000 | Phần đã biết bằng mức khai báo | Chưa đủ căn cứ nghiệm thu toàn vai vì chưa có định danh nguồn gốc và xác nhận độ đầy đủ |

Không dùng phần bằng nhau của B hay C để che phần chưa biết của A. Cũng không dùng một tổng chung để bỏ qua việc một quan sát đã bị gán sai vai.

### Trình tự đọc một phiếu giấy

1. Khoanh mã ca và đơn vị: chỉ LK7, chỉ điểm không quy đổi.
2. Tách bảng khai báo, bảng quan sát và chuỗi mốc tổng; không nhập chúng thành một danh sách cộng chung.
3. Ghi căn cứ phân biệt quan sát với dòng chép. Ở đây D1 và D2 được xác định riêng biệt bởi chính dữ kiện đề.
4. Cộng phần được nêu, giữ đúng vai và ghi nhãn giới hạn “phần đã biết”.
5. Đặt câu hỏi về danh tính nguồn và độ đầy đủ trước khi viết kết luận nghiệm thu.
6. Ghi rõ điều chưa biết và giữ kết luận ở đúng mức có thể chứng minh. Không tự tạo số hoặc tự tạo bằng chứng để làm phiếu trông hoàn chỉnh.

Trình tự này là thao tác đọc và ghi nhận trên giấy trong lớp, không phải quy trình xử lý hồ sơ, nghĩa vụ hay giao dịch thực tế.

### Sơ đồ lập luận trên phiếu giấy

```mermaid
flowchart TD
    P["Đọc mã ca và phạm vi cần kết luận"] --> T["Tách khai báo, quan sát và mốc tổng"]
    T --> D["Kiểm tra danh tính và dòng chép lặp"]
    D --> C["Tính phần quan sát riêng biệt đã biết"]
    C --> E{"Có căn cứ nguồn, độ đầy đủ và liên kết cần thiết?"}
    E -->|Chưa đủ| U["Giữ phép tính đúng, ghi chưa đủ căn cứ"]
    E -->|Đủ cho phạm vi đã nêu| V["So sánh theo vai và theo bước được chỉ rõ"]
    V --> K["Ghi kết luận giới hạn, không tạo quan sát A"]
    U --> O["Hoàn tất phiếu lớp học với giới hạn bằng chứng"]
    K --> O
```

Sơ đồ mô tả cách đọc bằng chứng trên giấy, không mô tả hệ thống hay hoạt động thực tế. Ca cơ sở đi qua nhánh “Chưa đủ”; nhánh dương tính chỉ đi qua nhánh còn lại đối với phạm vi được tờ bổ sung xác nhận.

## 6. Sản phẩm mẫu: Phiếu chứng minh hành chính đã điền

Mẫu dưới đây là một **bài làm hoàn chỉnh trong điều kiện bằng chứng còn thiếu**. Một phiếu hoàn chỉnh có thể kết luận “chưa đủ căn cứ”; không cần kết luận đạt để được coi là làm xong bài tập.

### PHIẾU LK7 — Kiểm tra điểm phân vai trên giấy

| Trường | Nội dung đã điền |
|---|---|
| Mã ca | LK7 |
| Mục đích | So sánh mức phân vai khai báo với các quan sát điểm do đề nêu |
| Đơn vị | Điểm thực hành không quy đổi |
| Phạm vi | Bảng khai báo 600.000 điểm; D1, D2, D3; chuỗi tổng tĩnh của LK7 |
| Vai A/B/C | Nhãn danh nghĩa người bệnh/bảo hiểm/bảo lãnh trong bài tập |
| Nguồn đang có | Dữ kiện LK7 do đề bài cung cấp |
| Định danh tài liệu gốc | Chưa được cung cấp; D1–D3 không thay thế định danh nguồn gốc |
| Tính riêng biệt của D1 và D2 | Đề xác nhận là hai quan sát B riêng biệt |
| Xác nhận độ đầy đủ | Chưa được cung cấp |
| Dữ kiện loại khỏi phép tính | LK2 cũ 100.000 điểm; giữ riêng, không bù trừ |

**Bảng chứng minh:**

| Mục kiểm tra | Bằng chứng hoặc phép tính | Nhận xét đã điền |
|---|---|---|
| Tổng khai báo | 150.000 + 350.000 + 100.000 = 600.000 | Đúng phép cộng của bảng khai báo |
| Phần đã biết của B | D1 + D2 = 200.000 + 150.000 = 350.000 | Bằng mức B khai báo; không khẳng định đã bao phủ mọi quan sát B |
| Phần đã biết của C | D3 = 100.000 | Bằng mức C khai báo; không khẳng định đã bao phủ mọi quan sát C |
| Phần của A | Không có quan sát A được nêu | Chưa biết, không ghi 0, không tự điền 150.000 |
| Tổng các quan sát được nêu | 350.000 + 100.000 = 450.000 | Chỉ là tổng phần được nêu |
| Biến thiên mốc thứ nhất | 600.000 − 900.000 = −300.000 | Đúng số học; chưa có căn cứ giải thích thành phần |
| Biến thiên mốc thứ hai | 150.000 − 600.000 = −450.000 | Đúng số học; không đồng nhất với D1–D3 |
| Đẳng thức phụ | 600.000 − 450.000 = 150.000 | Không đủ để gán số này cho A hoặc giải thích mốc cuối |
| Bản chép trùng | Bộ gốc đang xét chỉ gồm D1, D2, D3 | Nếu xuất hiện bản chép lại một dòng, không tự tính thành quan sát mới |
| Độ đầy đủ và nguồn gốc | Đề chưa cung cấp xác nhận cần thiết | Chặn kết luận nghiệm thu toàn phiếu |

**Kết luận ghi trên phiếu:**

> Xác nhận các phép cộng và biến thiên nêu trên đúng với dữ kiện LK7. Phần quan sát đã biết của B và C bằng mức phân vai khai báo tương ứng. Chưa có quan sát của A được nêu; không xem sự vắng mặt đó là giá trị 0. Chưa có định danh tài liệu gốc và xác nhận độ đầy đủ, nên **chưa đủ căn cứ nghiệm thu hành chính toàn phiếu hoặc toàn từng vai**. Không gán 150.000 điểm mốc cuối cho A. LK2 được giữ riêng; không bù trừ.

**Các chỗ cần làm rõ trong bộ đề trước khi nâng mức kết luận:**

- Căn cứ về quan sát của A hoặc lời xác nhận rõ ràng về tình trạng quan sát của A trong phạm vi đang xét.
- Căn cứ nhận diện tài liệu gốc và liên hệ của từng quan sát với ca, vai đang kiểm tra.
- Xác nhận phạm vi tập quan sát đã đầy đủ hay mới là một phần trích.
- Nếu muốn giải thích chuỗi mốc bằng các quan sát, căn cứ trực tiếp cho mối liên hệ giữa hai lớp thông tin ấy.

Đây là danh sách ô bằng chứng còn thiếu trên phiếu, không phải yêu cầu thu thập dữ liệu cá nhân hoặc mở hồ sơ thực tế. Không điền tên người ký, chữ ký hoặc mã nguồn tưởng tượng vào các ô còn thiếu.

### Vì sao thiết kế phiếu theo cách này?

1. **Tách phép tính và kết luận:** Cột bằng chứng giữ các đẳng thức đúng, còn cột nhận xét ngăn việc nâng một phép cộng thành xác nhận toàn bộ. Nhờ đó, thiếu chứng cứ không làm mất những kết quả số học vẫn kiểm tra được.
2. **Giữ trạng thái chưa biết:** Ô A ghi “chưa được nêu” thay vì một con số. Phiếu không gán nhầm ý nghĩa cho ô trống, kể cả khi phép trừ cho kết quả trùng mức khai báo A.
3. **Gắn lời xác nhận với phạm vi:** D1–D3 được ghi là phần đề đã nêu, không phải toàn bộ tập. Thông tin LK2 và hai biến thiên không trở thành quan sát mới; bản chép không làm tăng số bằng chứng.
4. **Tách nhánh có chứng cứ bổ sung:** Tờ giảng viên ở mục 7 chỉ có hiệu lực trong nhánh giả định đó. Kết quả dương tính không sửa kết luận “chưa đủ căn cứ” của ca cơ sở.

### Tiêu chí chấp nhận bài làm cơ sở đã điền

| Mã | Cho trước | Khi kiểm tra trên giấy | Kết quả mong đợi và kết quả phiếu mẫu |
|---|---|---|---|
| CS1 | Bảng A/B/C là 150.000/350.000/100.000 | Cộng ba mức khai báo | 600.000; phiếu mẫu đúng phép cộng, không coi đây là tổng quan sát |
| CS2 | D1 và D2 riêng biệt; D3 thuộc C | Cộng các quan sát được nêu | B 350.000, C 100.000, cộng 450.000; phiếu mẫu giữ nhãn “được nêu” |
| CS3 | Chưa nêu quan sát A, nguồn gốc và độ đầy đủ | Đọc kết luận nghiệm thu | “Chưa đủ căn cứ” toàn phiếu và toàn từng vai; phiếu mẫu không điền A bằng 0 hoặc 150.000 |
| CS4 | Chưa có liên kết quan sát với các mốc | So sánh 450.000 với biến thiên −450.000 | Chỉ xác nhận trùng độ lớn, chưa xác nhận quan hệ; phiếu mẫu giữ đúng giới hạn |
| CS5 | Bản phụ chép lại đúng D2, không thêm quan sát | Xét ngoại lệ bản chép | Tổng riêng biệt vẫn 450.000; ghi bản chép, không nâng kết luận; đây là đầu ra ngoại lệ phải dùng |

“Bài làm cơ sở đạt tiêu chí” nghĩa là người học lập luận đúng, **không** có nghĩa “LK7 đã đủ căn cứ nghiệm thu”. Tiêu chí CS3 được đáp ứng chính bằng việc giữ kết luận chưa đủ căn cứ.

## 7. Ngoại lệ dương tính riêng: Giảng viên cung cấp đủ phạm vi và liên kết

### 7.1. Điều kiện mới chỉ có trong nhánh này

**Đây là một nhánh giả định độc lập để đối chiếu với ca cơ sở, không phải diễn giải thêm từ phép tính.** Trong nhánh này, giảng viên cung cấp một tờ đề bổ sung riêng. Tên gọi “Tờ bổ sung dương tính LK7” dưới đây là nhãn lớp học cho tờ đó, không phải mã tài liệu thực tế. Nội dung giảng viên cho thêm được quy định trọn vẹn như sau:

| Nội dung tờ bổ sung | Xác nhận được cho trong nhánh dương tính |
|---|---|
| Ca và đơn vị | Chỉ LK7, điểm thực hành không quy đổi; LK2 không thuộc phạm vi |
| Phạm vi đầy đủ | Chỉ tập quan sát giải thích bước mốc giữa 600.000 → mốc cuối 150.000; ba quan sát nêu bên dưới là toàn bộ tập trong phạm vi hẹp này |
| Nguồn và danh tính | Tờ đề bổ sung của giảng viên trực tiếp xác nhận quan sát B thứ nhất 200.000, B thứ hai 150.000 và C 100.000 là ba quan sát riêng biệt; chúng tương ứng đúng D1, D2, D3 của phiếu lớp học |
| Liên kết với bước | Cả D1, D2 của B và D3 của C cùng mô tả phần giảm của bước −450.000; không gắn chúng với bước −300.000 |
| Phần còn lại | Giảng viên chỉ rõ 150.000 ở mốc cuối là phần còn lại mang nhãn A trong nhánh này; nó bằng mức A khai báo 150.000, **không phải một quan sát A** |
| Giới hạn | Tờ bổ sung không cung cấp quan sát A, không xác nhận đầy đủ cho toàn bộ LK7 và không giải thích thành phần của bước −300.000; bản chép chính xác không tạo chứng cứ mới |

Căn cứ nối D1–D3 với bước giảm và nối mốc cuối với nhãn phần còn lại A là **lời xác nhận trực tiếp trong tờ bổ sung**, không phải sự bằng nhau của các số. Ô quan sát A vẫn là “chưa được nêu”; không chuyển sự vắng mặt thành số 0.

### 7.2. Phiếu đầu ra dương tính đã điền đầy đủ

| Trường | Nội dung đã điền |
|---|---|
| Mã phiếu | LK7 — nhánh dương tính lớp học, tách khỏi phiếu cơ sở |
| Đơn vị | Điểm thực hành không quy đổi |
| Nguồn căn cứ | Bộ dữ kiện LK7 cùng Tờ bổ sung dương tính LK7 của giảng viên, với toàn bộ xác nhận ở mục 7.1 |
| Phạm vi được xét đạt | So sánh bằng chứng của ba quan sát B/C cho bước 600.000 → 150.000 và kiểm tra phần còn lại A được chỉ rõ |
| Danh tính và độ đầy đủ | D1, D2, D3 là ba quan sát riêng biệt; tập này đầy đủ chỉ cho bước đang xét theo tờ bổ sung |
| Mốc và biến thiên | 900.000 → 600.000 → 150.000; lần lượt −300.000 và −450.000 |
| Tổng khai báo tại mốc giữa | A 150.000 + B 350.000 + C 100.000 = 600.000 |
| Quan sát B gắn với bước | D1 200.000 + D2 150.000 = 350.000, bằng mức B khai báo |
| Quan sát C gắn với bước | D3 100.000, bằng mức C khai báo |
| Kiểm tra bước giảm | 350.000 + 100.000 = 450.000 là độ lớn phần giảm; 150.000 − 600.000 = −450.000 là biến thiên có dấu. Liên kết đã được giảng viên xác nhận |
| Phần còn lại A | 600.000 − 450.000 = 150.000; giảng viên gắn phần còn lại này với A, bằng mức A khai báo; không gọi nó là quan sát A |
| Ô quan sát A | Chưa được nêu; không thay bằng 0 hoặc bằng phần còn lại |
| Ngoài phạm vi | Giải thích bước −300.000; tập quan sát toàn bộ LK7; mọi quan sát A; LK2 cũ 100.000 |
| Kết luận phiếu | **ĐẠT đối chiếu bằng chứng trong phạm vi bước 600.000 → 150.000 đã nêu**; không xác nhận toàn LK7 hay quan sát A |

**Câu kết luận để ghi nguyên trên phiếu:**

> Với tờ bổ sung của giảng viên, hai quan sát B 200.000 và 150.000 cùng quan sát C 100.000 là tập riêng biệt, đầy đủ cho bước giảm đang xét và được liên kết trực tiếp với bước −450.000. Tổng B 350.000 và C 100.000 khớp các mức khai báo tương ứng; tổng 450.000 giải thích độ lớn phần giảm theo căn cứ đã cho. Phần còn lại A là 150.000 theo xác nhận riêng, bằng mức A khai báo, nhưng không phải quan sát A; chưa được nêu không có nghĩa là 0. Đạt đối chiếu bằng chứng cho phạm vi này, không suy rộng sang bước −300.000 hoặc toàn bộ LK7. LK2 được giữ riêng.

### 7.3. Tiêu chí chấp nhận và xử lý ngoại lệ đã điền

Các hàng dưới là các biến thể độc lập của nhánh dương tính, không cộng dồn thay đổi giữa các hàng.

| Mã | Cho trước / điều kiện | Khi đọc phiếu | Đầu ra phải ghi |
|---|---|---|---|
| DT1 | Đủ toàn bộ xác nhận mục 7.1 và đúng D1–D3 | Đối chiếu theo vai rồi theo bước | **Đạt trong phạm vi hẹp**: B 350.000, C 100.000, độ lớn giảm 450.000, phần còn lại A 150.000; A không có quan sát được nêu |
| DT2 | Đủ mục 7.1, kèm một bản chép lại chính xác D1 | Đếm quan sát và bằng chứng | Vẫn chỉ ba quan sát; tổng 450.000; bản chép không tạo bằng chứng mới và không mở rộng phạm vi kết luận DT1 |
| DT3 | Giữ số nhưng bỏ câu xác nhận D1–D3 liên kết với bước | Xét quan hệ giữa tổng và biến thiên | **Chưa đủ căn cứ về liên kết bước**; chỉ xác nhận phần số học; không lấy 450.000 trùng độ lớn để bù bằng chứng thiếu |
| DT4 | Giữ liên kết nhưng bỏ xác nhận tập đầy đủ cho bước | Xét độ đầy đủ | **Chưa đủ căn cứ kết luận toàn bước**; ghi 450.000 là phần được nêu, không khẳng định đã giải thích trọn bước |
| DT5 | Tờ phụ gán D3 sang B trái tờ giảng viên | Kiểm tra nhãn vai trước tổng | **Không đạt bản chép theo vai**: B bị ghi 450.000, C chưa có dòng; sửa nhãn D3 về C theo nguồn giảng viên rồi đọc lại, không dùng tổng chung để che sai nhãn |
| DT6 | Có tờ bổ sung đầy đủ nhưng bài làm ghi “quan sát A = 150.000” | Đọc ý nghĩa ô A | **Không đạt cách diễn đạt**; ghi lại “phần còn lại A = 150.000; quan sát A chưa được nêu”, rồi mới chấp nhận bài làm đã sửa trong phạm vi hẹp |

Không ghi một kết luận “đạt” chung cho cả hai phiếu: **ca cơ sở chưa đủ căn cứ; nhánh có tờ bổ sung đạt trong phạm vi được chỉ rõ**. Đây là phép đối chiếu bằng chứng lớp học, không xác lập quyền lợi, nghĩa vụ hoặc hành động ngoài lớp học.

## 8. Ngoại lệ và cách ghi nhận trên phiếu cơ sở

### 8.1. Một dòng B bị chép lặp

Giả sử bản giấy phụ chép lại D1 = 200.000 điểm. Dòng chép lại không phải quan sát B thứ ba.

- Giữ D1 một lần trong phép cộng các quan sát đã được xác định riêng biệt.
- Ghi chú “bản chép lại D1; không tăng số quan sát”.
- Nếu chưa biết dòng mới là bản chép hay quan sát độc lập, ghi “chưa phân biệt được danh tính”; không tự cộng và cũng không tự loại rồi kết luận đạt.

Không áp dụng cách “xóa mọi số trùng nhau”: hai quan sát độc lập vẫn có thể có cùng giá trị. Căn cứ là danh tính quan sát, không phải vẻ giống nhau của con số.

### 8.2. A không có dòng quan sát

Ghi: “Chưa được nêu quan sát A”. Không ghi “A = 0”, “A đã khớp 150.000” hoặc tự lấy phần chênh của tổng để lấp ô.

Một ô trống trên giấy có thể do phần trích chưa đầy đủ; bộ đề hiện tại không cho phép chọn một nguyên nhân cụ thể. Muốn kết luận, cần dữ kiện chứ không cần một phép trừ mới.

### 8.3. Tổng đúng nhưng dòng gán sai vai

Nếu một bản chép gán D3 từ C sang B, tổng D1–D3 vẫn là 450.000 điểm. Tuy nhiên, so sánh theo vai đã thay đổi và không còn phản ánh dữ kiện gốc của đề.

Ghi lỗi “sai nhãn vai ở bản chép”, không dùng tổng 450.000 để kết luận bản chép đúng. Bài này nghiệm thu lập luận theo từng vai, không chỉ kiểm tra một tổng cộng.

### 8.4. Có người đưa thêm LK2 cũ 100.000 điểm

Không cộng 100.000 của LK2 vào các quan sát LK7 để thành 550.000. Cũng không dùng LK2 để bù vào ô A hoặc kéo một con số về mức mong muốn. Ghi “ngoài mã ca LK7” và giữ dữ kiện riêng.

### 8.5. Định danh nguồn hoặc độ đầy đủ không rõ

Một tờ giấy ghi “đã đủ” nhưng không xác định đủ cho ca nào, tập nào, vai nào không lấp được ô thiếu bằng chứng. Tương tự, nhãn D1 tự đặt trên bài làm không tự tạo danh tính tài liệu gốc.

Giữ lại các phép tính có thể kiểm chứng, nhưng dừng ở “chưa đủ căn cứ” cho phần kết luận bị ảnh hưởng. Không nâng “khớp số phần đã biết” thành “đã nghiệm thu” chỉ vì không tìm thấy dòng sai.

## Lỗi thường gặp và cách sửa

Các kết luận “chưa đủ” dưới đây áp dụng cho ca cơ sở; tờ bổ sung chỉ thay đổi những kết luận có căn cứ mới trong nhánh dương tính riêng.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả trên phiếu | Cách sửa cụ thể |
|---|---|---|
| “B + C = 450.000 nên A chắc chắn là 150.000 quan sát” | Lấy tổng khai báo trừ phần được nêu không tạo ra quan sát A; ô quan sát sẽ chứa một dữ kiện bịa từ phép trừ | Ghi “A chưa được nêu; chênh số học không thay bằng chứng”; ở nhánh dương tính ghi 150.000 vào ô phần còn lại, không vào ô quan sát |
| “Không có A nghĩa là A bằng 0” | Nhầm dữ liệu vắng mặt với một giá trị đã được xác nhận; tạo ra chênh theo vai không có căn cứ | Ghi “Chưa biết quan sát của A”, không tính chênh quan sát A với mức khai báo |
| “B khớp 350.000 nên đủ nguồn và đủ toàn bộ” | Số bằng nhau không xác nhận nguồn hay độ đầy đủ; kết luận sẽ vượt phạm vi của hai dòng đã biết | Ghi “B khớp trên hai quan sát đã biết; kết luận nghiệm thu còn bị chặn”; chỉ xét lại đúng phạm vi được tờ bổ sung xác nhận |
| “Mốc cuối 150.000 trùng mức A nên đó là A” | Trùng giá trị không chứng minh cùng đối tượng; việc gắn nhãn phần còn lại trở thành suy đoán | Ở ca cơ sở ghi “Mốc cuối chưa được gán thành phần theo vai”; ở nhánh dương tính dẫn câu giảng viên gắn phần còn lại với A |
| “Dòng D1 chép hai lần là hai quan sát” | Nhầm số dòng giấy với số quan sát; làm tăng tổng và tạo cảm giác có thêm bằng chứng | Đối chiếu danh tính, chỉ đếm một quan sát D1, chú thích dòng còn lại là bản chép; tổng vẫn 450.000 |
| “LK2 giúp làm LK7 gần khớp hơn” | Trộn hai ca độc lập; tổng bị tăng sai thành 550.000 và mất ranh giới mã ca | Giữ LK2 riêng, không bù trừ; ghi 100.000 của LK2 ngoài bảng tính LK7 |
| “Tổng đúng thì gán nhãn vai thế nào cũng được” | Bỏ qua yêu cầu so sánh từng vai; D3 gán sang B vẫn giữ tổng nhưng sai B/C | Kiểm tra đồng thời mã ca, vai và số điểm; trả D3 về C theo đề, rồi tính lại B 350.000 và C 100.000 |

## Bài thực hành

Giải bằng giấy trước khi mở phần tự đối chiếu. Không dùng dữ kiện thực tế, không quy đổi điểm. **Bài 1–4 chỉ dùng LK7 cơ sở, không dùng tờ bổ sung ở mục 7; bài 5 dùng nhánh dương tính theo đầu vào riêng.**

### Bài 1 — Điền kết luận đúng mức

Từ bộ LK7, điền bốn ô:

1. Tổng mức phân vai khai báo.
2. Tổng hai quan sát B được nêu.
3. Ô quan sát A nên ghi gì?
4. Có được kết luận nghiệm thu toàn phiếu không? Nêu hai thiếu hụt bằng chứng ngoài ô A.

### Bài 2 — Dòng chép lặp

Một tờ bài làm liệt kê B 200.000; B 150.000; C 100.000; sau đó chép lại B 150.000 từ chính D2. Người viết cộng thành 600.000 và ghi “đã đủ toàn bộ LK7”. Hãy chỉ ra:

- Tổng đúng của các quan sát riêng biệt được đề nêu.
- Sai lầm trong cách đạt tổng 600.000.
- Kết luận còn bị chặn sau khi bỏ dòng chép lặp.

### Bài 3 — Hai số 150.000

Một bạn nói: “Mốc cuối là 150.000, A cũng 150.000, vậy đã chứng minh xong phần A”. Viết lại nhận xét của bạn bằng tối đa ba câu sao cho không vượt quá bằng chứng.

### Bài 4 — Tách ca và tách lớp dữ kiện

Tính hai biến thiên của chuỗi LK7. Sau đó giải thích vì sao không cộng LK2 100.000 vào D1–D3 và vì sao không dùng các biến thiên như những quan sát bổ sung.

### Bài 5 — Tổng hợp nhánh dương tính và phạm vi kết luận

Giảng viên cung cấp toàn bộ tờ bổ sung ở mục 7.1, gồm xác nhận ba quan sát D1–D3 đầy đủ cho bước 600.000 → 150.000, liên kết cả ba với phần giảm và chỉ rõ A là phần còn lại. Một tờ phụ chép lại chính xác D1; LK2 cũ vẫn có 100.000 điểm. Hãy điền bảng sáu dòng: tổng B, tổng C, độ lớn phần giảm, phần còn lại A, ô quan sát A, kết luận có giới hạn. Sau đó xét một biến thể độc lập: tờ giảng viên không còn câu xác nhận liên kết với bước; viết lại kết luận tương ứng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Đáp án bài 1</summary>

1. 600.000 điểm.
2. 350.000 điểm từ hai quan sát B riêng biệt 200.000 và 150.000.
3. “Chưa được nêu quan sát A”; không điền 0 hoặc tự suy ra 150.000.
4. Chưa đủ căn cứ nghiệm thu toàn phiếu. Ngoài A, còn thiếu định danh tài liệu gốc và xác nhận độ đầy đủ của tập quan sát trong phạm vi cần kết luận. D1–D3 chỉ là ký hiệu trên bài làm.

</details>

<details>
<summary>Đáp án bài 2</summary>

Tổng các quan sát riêng biệt được nêu vẫn là 450.000 điểm. Dòng chép lại D2 không phải quan sát mới nên không được cộng thêm 150.000. Tổng 600.000 của bài làm sai do đếm hai lần một quan sát, dù tình cờ bằng tổng khai báo. Sau khi sửa phép đếm, vẫn chưa có quan sát A được nêu, định danh nguồn gốc và xác nhận độ đầy đủ; chưa được kết luận nghiệm thu toàn phiếu.

</details>

<details>
<summary>Đáp án bài 3</summary>

Mốc cuối và mức khai báo A đều là 150.000 điểm, nhưng đó là hai dữ kiện ở hai lớp thông tin khác nhau. Bộ đề chưa nêu quan sát A hoặc bằng chứng gán mốc cuối cho A. Vì vậy chưa thể kết luận phần A đã được chứng minh.

</details>

<details>
<summary>Đáp án bài 4</summary>

Hai biến thiên lần lượt là −300.000 và −450.000 điểm. LK2 là ca riêng nên 100.000 điểm của LK2 không thuộc tổng các quan sát được nêu của LK7. Biến thiên là kết quả so sánh hai mốc tĩnh, không phải một quan sát mới, và đề chưa cho căn cứ nối biến thiên với danh sách D1–D3.

</details>

<details>
<summary>Đáp án bài 5</summary>

| Dòng cần điền | Đáp án và lý do |
|---|---|
| Tổng B | 350.000 điểm; D1 và D2 riêng biệt, bản chép D1 không tạo quan sát mới |
| Tổng C | 100.000 điểm từ D3; LK2 không tham gia |
| Độ lớn phần giảm | 450.000 điểm; biến thiên có dấu là −450.000, được tờ bổ sung liên kết trực tiếp với D1–D3 |
| Phần còn lại A | 150.000 điểm; giảng viên đã chỉ rõ nhãn phần còn lại nên có căn cứ ngoài phép trừ |
| Ô quan sát A | Chưa được nêu; phần còn lại không phải quan sát và vắng mặt không phải 0 |
| Kết luận | Đạt đối chiếu bằng chứng cho bước 600.000 → 150.000, không mở rộng sang bước −300.000, toàn LK7 hoặc quan sát A |

Ở biến thể bỏ xác nhận liên kết, kết luận về bước chuyển thành “chưa đủ căn cứ về liên kết bước”. Tổng các quan sát vẫn 450.000, nhưng số bằng độ lớn biến thiên không tự chứng minh chúng giải thích bước; không mượn xác nhận từ phiên bản đề đầy đủ.

</details>

## Câu hỏi tự kiểm tra

Trước khi nộp phiếu, tự trả lời:

1. Tôi có phân biệt được mức khai báo, quan sát và mốc tổng không?
2. Tôi đang xác nhận phép tính trên phần được nêu hay đang khẳng định toàn bộ tập đã đầy đủ?
3. Tôi có coi ô trống là số 0 hoặc lấy một phép trừ để tạo ra quan sát không?
4. Tôi có biến dòng chép lặp thành quan sát mới, hoặc trộn LK2 vào LK7 không?
5. Kết luận của tôi đã chỉ rõ điều chưa biết về nguồn gốc và độ đầy đủ chưa?
6. Tại sao nhánh có tờ bổ sung có thể đạt trong phạm vi bước đang xét mà không làm ca cơ sở tự động đạt?

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. Mức khai báo là chuẩn so sánh trên đề; quan sát là ghi nhận riêng biệt được đề xác nhận; mốc tổng là giá trị tĩnh để tính biến thiên. Đánh đồng ba lớp sẽ tạo ra quan sát không hề được cung cấp.
2. Ca cơ sở chỉ xác nhận phần được nêu. Độ đầy đủ cần căn cứ riêng cho đúng phạm vi; tổng đúng không bảo đảm mọi dòng cần thiết đều đã có.
3. Không. Ô trống thể hiện chưa được nêu; phép trừ chỉ tạo kết quả tính. Ngay cả ở nhánh dương tính, A 150.000 vẫn là phần còn lại có căn cứ gắn nhãn, không trở thành quan sát A hay số 0.
4. Không. Bản chép giữ cùng danh tính nên không thêm quan sát; LK2 là ca khác nên không nằm trong tập đang xét. Cùng giá trị số cũng không đủ để kết luận hai quan sát là bản chép.
5. Phải ghi rõ điều chưa biết và mức kết luận bị chặn. Ở ca cơ sở, nguồn gốc và độ đầy đủ còn thiếu nên không khẳng định nghiệm thu toàn phiếu hoặc toàn vai, dù B và C khớp phần đã biết.
6. Tờ bổ sung cung cấp căn cứ mới về danh tính, độ đầy đủ và liên kết đúng bước, chỉ có hiệu lực trong nhánh đó. Ca cơ sở không có tờ này; bước −300.000 và quan sát A vẫn không được chứng minh bởi kết luận dương tính.

</details>

## Checklist nghiệm thu

- [ ] Giữ đúng mã LK7 và đơn vị điểm không quy đổi.
- [ ] Tổng khai báo là 600.000; tổng các quan sát được nêu là 450.000.
- [ ] Giữ hai quan sát B riêng biệt, không đếm dòng chép lặp.
- [ ] Hai biến thiên là −300.000 và −450.000.
- [ ] Không gán mốc cuối 150.000 cho A bằng suy đoán.
- [ ] Không coi quan sát A vắng mặt là 0; không bù trừ, không trộn LK2.
- [ ] Phiếu ghi rõ chặn kết luận khi thiếu nguồn gốc hoặc xác nhận độ đầy đủ.
- [ ] Không diễn giải điểm thành tiền, quyền lợi, nghĩa vụ hoặc hành động thực tế.
- [ ] Nếu dùng nhánh dương tính, đính rõ phạm vi và từng xác nhận trong tờ bổ sung; không đưa chúng vào ca cơ sở.
- [ ] Phân biệt −450.000 có dấu với 450.000 độ lớn; không gọi phần còn lại A 150.000 là quan sát A.

## Ghi nhớ

Điểm cốt lõi của bài không phải làm cho mọi con số trông như đã khớp. Đó là biết **đúng phép tính nào, đúng phạm vi nào và đủ bằng chứng tới đâu**. Với LK7 cơ sở, có thể xác nhận tổng khai báo, tổng phần quan sát đã nêu và hai biến thiên. Chưa thể biến các kết quả ấy thành kết luận nghiệm thu toàn phiếu khi thiếu quan sát A được nêu, định danh nguồn gốc và xác nhận độ đầy đủ.

Nguồn dữ kiện của bài là tình huống LK7 do đề bài cung cấp. Những nhãn giấy và câu kết luận trong bài chỉ phục vụ thực hành hành chính, không xác lập nội dung ngoài lớp học.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây giúp tra cứu khái niệm phục vụ cách lập phiếu. LK7 và tờ bổ sung dương tính là dữ kiện lớp học riêng của bài, không phải dữ liệu hay quy tắc được các nguồn này xác nhận. Việc dùng các khái niệm để thiết kế phiếu giấy là cách vận dụng trong bài học, không phải một quy định ngành hoặc hướng dẫn triển khai kỹ thuật.

1. [GOV.UK — The Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework). Tra mục “Data quality dimensions” để phân biệt tính đầy đủ, tính duy nhất và tính nhất quán; dùng làm nền cho các cột kiểm tra phạm vi, bản chép lặp và nhãn vai trên phiếu.
2. [W3C — PROV-Overview](https://www.w3.org/TR/prov-overview/). Tra khái niệm nguồn gốc dữ liệu và căn cứ đánh giá độ tin cậy; bài chỉ vận dụng ý niệm cần biết nguồn và quan hệ, không triển khai mô hình hoặc trao đổi dữ liệu.
3. [ISTQB — Certified Tester Acceptance Testing](https://istqb.org/certifications/certified-tester-acceptance-testing/). Tra các phần “Writing Acceptance Criteria” và “Designing Acceptance Tests” trong đề cương liên kết từ trang chính thức; dùng để tách điều kiện cho trước, cách đối chiếu và kết quả mong đợi của bài làm giấy, không áp dụng quy trình hệ thống thực tế.
