# Bài tập chuyển bảng quyền lợi thành ma trận quy tắc tính toán

> Một ô ghi “2 triệu/ngày” chưa cho biết cộng theo ngày nào, áp dụng trước hay sau đồng chi trả và có cùng trừ vào hạn mức với quyền lợi khác hay không. Mục tiêu của bài tập là biến bảng quyền lợi thành một ma trận có nguồn, điều kiện, đơn vị, thứ tự tính và kết quả đối chiếu, để hai người xử lý cùng hồ sơ đi đến cùng một quyết định có thể giải thích.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Tách bảng quyền lợi thành quy tắc nhận diện, kiểm tra điều kiện, giới hạn thành phần, tính tiền và ghi nhận sử dụng hạn mức.
- Chọn bộ tham số theo phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện, không theo ngày tiếp nhận hồ sơ mới nhất.
- Xác định khóa cộng dồn theo người, hợp đồng, quyền lợi, sự kiện và kỳ bảo hiểm; phân biệt sổ tiền với sổ ngày.
- Lập ma trận quy tắc nêu rõ đầu vào, kết quả, quan hệ phụ thuộc, nguồn và cách xử lý dữ kiện chưa đủ.
- Tính lại quyền lợi lũy kế khi có chứng từ bổ sung, đồng thời không cộng trùng chứng từ hoặc trừ lại khoản đã chi hai lần.
- Xây dựng tập dữ liệu đối chiếu cho trường hợp thông thường, cạnh tranh hạn mức, hồ sơ gửi lại và thanh toán thử lại.

Đây là bài thực hành phân tích nghiệp vụ bảo hiểm, không phải tư vấn lựa chọn sản phẩm hoặc giải quyết một hợp đồng thật. Toàn bộ tên người, mã hợp đồng, quyền lợi, điều khoản, số tiền và thứ tự phân bổ dưới đây là **giả định học tập**. Không có bộ dữ liệu ngoài bài cần tải thêm để làm bài.

## 1. Sản phẩm bàn giao cần có sau bài tập

Một bản sao bảng quyền lợi không phải ma trận tính toán. Người đọc cần biết hệ thống thực hiện phép tính nào, với dữ liệu nào và phải dừng ở đâu nếu thiếu căn cứ.

Bộ bàn giao tối thiểu gồm năm phần có thể đối chiếu với nhau:

| Phần | Câu hỏi phải trả lời | Dấu hiệu chưa đạt |
|---|---|---|
| Danh mục nguồn và phiên bản | Quy tắc nào áp dụng cho hợp đồng, người và ngày sự kiện? | Chỉ ghi đường dẫn đến bản sản phẩm mới nhất |
| Ma trận quyền lợi thành phần | Chi phí hoặc số ngày được nhận diện, phân nhóm và giới hạn ra sao? | Gom mọi dòng vào một giá trị “tổng yêu cầu” |
| Ma trận tổng hợp và kiểm soát | Trừ khấu trừ, nhân tỷ lệ, áp trần, phân bổ và thanh toán theo thứ tự nào? | Một công thức dài không chỉ ra trạng thái hay nguồn |
| Tập ca tính đối chiếu | Đầu vào cụ thể phải cho kết quả trung gian và cuối cùng nào? | Chỉ có ca đủ tiền, không có bổ sung hoặc hết hạn mức |
| Danh sách điểm cần xác nhận | Điều gì chưa được nguồn giải quyết và ai có thẩm quyền chốt? | Tự đặt mặc định để công thức luôn chạy được |

Trong bối cảnh Hoa Kỳ, CMS sử dụng tài liệu tóm tắt quyền lợi cùng thuật ngữ thống nhất và các ví dụ bảo hiểm để giúp người đọc hiểu phạm vi. Ta có thể học cách trình bày dữ kiện và kiểm tra bằng ca minh họa, nhưng không lấy các yêu cầu tại Hoa Kỳ làm quy định áp dụng cho mọi sản phẩm ở Việt Nam. [Nguồn: CMS, Summary of Benefits & Coverage](https://www.cms.gov/marketplace/health-plans-issuers/summary-benefits-coverage).

### 1.1. Một hàng quy tắc phải diễn đạt được điều gì?

Ví dụ “khấu trừ 1 triệu” cần được viết lại thành phát biểu có điều kiện:

> Đối với quyền lợi MED của sự kiện E đã đủ điều kiện, trừ 1 triệu đúng một lần khỏi tổng chi phí hợp lệ của cùng sự kiện, sau khi áp các giới hạn thành phần; không trừ thêm chỉ vì có một đợt bổ sung chứng từ.

Phát biểu này xác định quyền lợi, sự kiện, cơ sở, thứ tự và đơn vị lặp. Nó vẫn cần nguồn giả định hoặc điều khoản thực tế để được chốt, không được coi là thông lệ mặc định.

Một hàng ma trận không nhất thiết tương ứng một câu trong tài liệu. Một câu có thể tạo nhiều quy tắc; ngược lại, một quy tắc có thể phải nối bảng quyền lợi với định nghĩa, giấy chứng nhận, xác nhận sửa đổi và lịch sử xử lý.

### 1.2. Chưa đủ căn cứ khác với không được hưởng

Cần phân biệt ít nhất ba kết quả:

- **Chưa thể tính:** chưa xác định được phiên bản, sự kiện, chứng từ hoặc dữ liệu dùng hạn mức.
- **Đã tính được quyền lợi theo quy tắc:** có kết quả xét trước hoặc sau kiểm tra giới hạn, nhưng chưa nhất thiết đã phê duyệt hoặc thanh toán.
- **Đã có kết luận hoặc giao dịch:** quyết định được duyệt, thông báo, phân bổ và thanh toán có trạng thái riêng.

Bài tập chỉ coi hồ sơ “đủ điều kiện” khi đề bài nói rõ các kiểm tra phạm vi và bằng chứng đã xong. Với hợp đồng thật, ma trận tính tiền không thay thế bước thẩm định trách nhiệm.

## 2. Đề bài: bộ tài liệu và bảng quyền lợi giả định

### 2.1. Vai trò và hai phiên bản

Hợp đồng `HD-M12` có các bên sau:

| Vai trò | Người và dữ kiện đã xác minh |
|---|---|
| Bên mua bảo hiểm | Minh, có thể nộp hồ sơ theo phạm vi giao dịch được chấp thuận trong bài |
| Người được bảo hiểm | Lan, định danh `INS-LAN` |
| Người được chỉ định cho quyền lợi tử vong | Thu; quyền lợi tử vong không phát sinh trong tình huống MED/HOSP này |
| Người nhận khoản MED và HOSP | Lan, tài khoản đã được xác minh; không có ủy quyền nhận thay trong nhánh chính |

Minh nộp giấy tờ không làm Minh trở thành người được bảo hiểm hoặc người nhận khoản chi. Thu được chỉ định cho quyền lợi khác không làm Thu nhận mọi khoản tiền của hợp đồng.

Năm bảo hiểm `Y2027` kéo dài từ 01/01/2027 đến hết 31/12/2027. Bộ hồ sơ đã xác minh gồm:

| Nguồn | Nội dung giả định có hiệu lực |
|---|---|
| `D01` – Giấy chứng nhận | Lan tham gia cả MED và HOSP trong Y2027; người nhận theo bảng vai trò trên |
| `D02-V1` – Bảng quyền lợi và giải thích kèm theo | Áp dụng cho sự kiện từ 01/01/2027 đến hết 30/06/2027 |
| `D03-E1` – Xác nhận sửa đổi | V2 chỉ áp dụng cho sự kiện từ 01/07/2027; không hồi tố sự kiện trước ngày này |
| `D04` – Quy tắc hồ sơ | Bổ sung cùng sự kiện phải tính lại lũy kế; chứng từ đã sử dụng không được tính thêm |
| `D05` – Quy tắc vận hành đã chốt | Kiểm tra và cấp giữ chỗ theo đúng khóa dùng chung; chuyển giữ chỗ thành đã chi không ghi tăng sử dụng lần thứ hai |

Tất cả sự kiện trong bài đã được nhận diện; việc xác định cùng hay khác sự kiện đã có bằng chứng, không dựa riêng vào việc khách hàng nộp cùng một ngày.

### 2.2. Bảng quyền lợi V1 phải chuyển thành ma trận

Mọi số tiền trong bảng và các phép tính tiếp theo tính bằng **triệu đồng**, trừ khi ghi rõ là số ngày. “Tỷ lệ doanh nghiệp trả” luôn chỉ phần của doanh nghiệp bảo hiểm, không phải phần Lan tự chịu.

| Mã dòng | Nội dung V1 đã được xác nhận | Phạm vi và giải thích bắt buộc |
|---|---|---|
| `V1-01` | MED: tiền phòng tối đa 2/ngày | Theo từng ngày đủ điều kiện; tối đa 5 ngày cho cùng sự kiện; tiền thực tế thấp hơn thì lấy tiền thực tế |
| `V1-02` | MED: chi phí phẫu thuật tối đa 18/sự kiện | Tổng chứng từ hợp lệ của nhóm phẫu thuật trong cùng sự kiện, không phải 18 cho mỗi hóa đơn |
| `V1-03` | MED: xét nghiệm tối đa 5/sự kiện | Tổng chứng từ hợp lệ của nhóm xét nghiệm trong cùng sự kiện |
| `V1-04` | MED: khấu trừ 1/sự kiện | Áp sau ba giới hạn thành phần, trước tỷ lệ; trừ một lần trên tổng của sự kiện |
| `V1-05` | MED: doanh nghiệp trả 80% | Nhân với phần còn lại sau khấu trừ; không áp riêng khấu trừ lên từng dòng chi phí |
| `V1-06` | MED: trần doanh nghiệp trả 30/sự kiện | Áp sau tỷ lệ; cộng mọi lần xét của cùng sự kiện |
| `V1-07` | MED: tối đa 100/người/năm bảo hiểm | Ba nhóm tiền phòng, phẫu thuật, xét nghiệm cùng dùng một sổ tiền MED của Lan |
| `V1-08` | HOSP: trợ cấp cố định 0,5/ngày | Không dựa vào chi phí hóa đơn; không khấu trừ, không đồng chi trả; tối đa 5 ngày/sự kiện và 10 ngày/người/năm |
| `V1-09` | MED và HOSP được cùng xét | Trong bài, được hưởng cả hai nếu mỗi quyền lợi đều đủ điều kiện; HOSP không trừ vào sổ tiền MED |

Bảng V2 thay một số tham số: phòng 3/ngày, phẫu thuật 25/sự kiện, xét nghiệm 8/sự kiện, tỷ lệ doanh nghiệp trả 90%, trần MED 50/sự kiện, MED 160/người/năm; HOSP 0,7/ngày và 15 ngày/người/năm. Các điều kiện khác giữ nguyên.

**V2 được nêu để kiểm tra chọn phiên bản, không phải cho phép người học chọn mức có lợi hơn.** D03-E1 đã quy định không hồi tố. Các phép tính chính bên dưới phải dùng V1.

Đề bài không cho phép tạo sổ hạn mức mới chỉ vì hợp đồng có V2. Nếu có sự kiện V2, vẫn phải tra cùng kỳ và cơ chế dùng chung tương ứng đã được xác nhận, không nạp lại toàn bộ số tiền như một hợp đồng mới. Bài này không yêu cầu tính thêm một sự kiện V2 chưa được cung cấp dữ liệu.

### 2.3. Hồ sơ lần đầu

Sự kiện `E-0620` của Lan xảy ra ngày **20/06/2027**. Hồ sơ `HS-A` được nhận đủ để xét ngày **10/08/2027**. Ngày tiếp nhận sau 01/07 không thay ngày xảy ra sự kiện.

Các dữ kiện đã được xác minh:

- Ba ngày nằm viện đủ điều kiện là 20, 21, 22/06/2027; không có ngày trùng.
- Tiền phòng thực tế là 2,4 mỗi ngày trong cả ba ngày.
- Hóa đơn phẫu thuật có tổng chi phí thuộc phạm vi trước giới hạn là 20.
- Hóa đơn xét nghiệm có tổng chi phí thuộc phạm vi trước giới hạn là 6.
- Không có nhóm chi phí khác được yêu cầu; không có hóa đơn ngoài phạm vi trong nhánh này.
- MED và HOSP của Lan đều có hiệu lực tại ngày sự kiện, không còn vấn đề loại trừ hoặc chứng cứ đang chờ kết luận trong nhánh chính.
- Những khoản khấu trừ, tỷ lệ và giới hạn trong bảng là các ràng buộc duy nhất của giả định này.

Ảnh chụp sổ tại thời điểm cấp cho HS-A, **chưa bao gồm HS-A**, là:

| Sổ | Đã chi/đã sử dụng cho sự kiện khác | Giữ chỗ đang có cho hồ sơ khác | Giới hạn V1 liên quan |
|---|---:|---:|---:|
| MED – tiền | 60 | 10 | 100/người/Y2027 |
| HOSP – ngày | 6 ngày | 1 ngày | 10 ngày/người/Y2027 |

Các khoản giữ chỗ này đã có căn cứ và còn hiệu lực theo D05. Không cộng chúng vào “đã chi”; nhưng phải trừ khi xác định khả dụng để tránh cấp cùng phần hạn mức cho hai hồ sơ. Thứ tự cấp trong ví dụ đã được chốt theo quy trình giả định, không phải một quy tắc pháp lý phổ quát.

### 2.4. Hồ sơ bổ sung và các nhánh độc lập

Sau khi kết quả lần đầu đã được phê duyệt và thanh toán đúng một lần cho Lan, HS-A nhận bổ sung:

| Dữ kiện mới đã xác minh | Giá trị |
|---|---:|
| Ngày nằm viện đủ điều kiện mới, cùng sự kiện | 23/06/2027, không trùng ba ngày cũ |
| Tiền phòng ngày mới | 2,4 |
| Chi phí phẫu thuật mới, không trùng | 3 |
| Chi phí xét nghiệm mới, không trùng | 4 |

Trong **nhánh chính**, không có hồ sơ khác cấp thêm hoặc giải phóng giữ chỗ giữa hai lần xét; 60 tiền MED đã chi, 10 tiền MED giữ chỗ, 6 ngày HOSP đã dùng và 1 ngày HOSP giữ chỗ của các hồ sơ khác vẫn giữ nguyên.

Ba nhánh sau không được cộng dồn vào nhánh chính hoặc vào nhau:

1. **Gửi lại:** toàn bộ đợt bổ sung chỉ là bản gửi lại những chứng từ đã xét ở lần bổ sung, không có dữ kiện mới.
2. **Cạnh tranh:** ngay sau lần chi đầu của HS-A, hồ sơ khác HS-B có nhu cầu MED đủ điều kiện trước giới hạn chung là 10 và được cấp trước khoản bổ sung của HS-A; quy trình đã chốt cho phép giữ phần khả dụng và ghi phần chưa được cấp riêng.
3. **Thanh toán thử lại:** lệnh trả tiền bổ sung đã thành công nhưng phản hồi bị mất; gửi lại cùng mã lệnh, cùng người nhận và cùng số tiền. Không giả định thất bại chỉ vì màn hình chưa nhận được phản hồi.

## 3. Cách chuyển bảng quyền lợi thành ma trận

### 3.1. Xác định đơn vị nghiệp vụ trước công thức

Mỗi dòng phải ghi rõ **đơn vị đếm** và **khóa cộng dồn**:

| Đối tượng | Khóa mẫu trong bài | Điều không được làm |
|---|---|---|
| Dòng tiền phòng | Hợp đồng + Lan + sự kiện + ngày đủ điều kiện | Lấy tổng hóa đơn chia bình quân rồi coi mọi ngày đều như nhau |
| Tổng phẫu thuật | Hợp đồng + Lan + sự kiện + nhóm phẫu thuật | Cho mỗi hóa đơn một trần 18 riêng |
| Tổng xét nghiệm | Hợp đồng + Lan + sự kiện + nhóm xét nghiệm | Đợt bổ sung được cấp thêm trần 5 mới |
| Khấu trừ MED | Hợp đồng + Lan + sự kiện + MED | Trừ lại 1 cho mỗi lần nộp giấy |
| Hạn mức tiền MED | Hợp đồng + Lan + Y2027 + nhóm MED | Tách tiền phòng và phẫu thuật thành hai sổ 100 |
| Hạn mức ngày HOSP | Hợp đồng + Lan + Y2027 + HOSP | Cộng tiền trợ cấp vào sổ tiền MED hoặc coi ngày giữ chỗ là ngày đã trả |

Mã hồ sơ chỉ phục vụ vận hành; nó không tự định nghĩa sự kiện hay tạo quyền lợi mới. Hai hồ sơ khác mã vẫn có thể dùng chung một sự kiện hoặc một hạn mức năm.

### 3.2. Viết thứ tự tính như một chuỗi phụ thuộc

Thứ tự MED đã được D02-V1 chốt:

```text
Nhận diện nguồn và sự kiện
→ xác minh dữ kiện, loại bỏ phần trùng
→ áp giới hạn từng nhóm chi phí
→ cộng chi phí hợp lệ của sự kiện
→ trừ khấu trừ một lần
→ nhân tỷ lệ doanh nghiệp trả
→ áp trần tiền trả theo sự kiện
→ đối chiếu hạn mức năm và phân bổ đã có
→ xác định tổng quyền lợi và phần tăng thêm
→ phê duyệt, thông báo, thanh toán và đối soát
```

Không được thay bằng “nhân 80% tổng hóa đơn rồi trừ 1”. Hai biểu thức không cho cùng kết quả. NAIC giải thích khấu trừ và đồng chi trả là những thành phần khác nhau; bài này sử dụng một thứ tự cụ thể do đề bài giả định, không suy rộng mô tả của NAIC thành cách tính cho mọi hợp đồng. [Nguồn: Understand Your Health Plan’s Deductible](https://content.naic.org/article/consumer-insight-understand-your-health-plans-deductible).

Với HOSP, luồng khác: xác minh tập ngày đủ điều kiện, áp giới hạn ngày theo sự kiện và năm, sau đó nhân đơn giá. Không tái sử dụng chuỗi MED chỉ vì cả hai cùng liên quan nằm viện.

```mermaid
flowchart TD
    A["Nhận hồ sơ và nhận diện sự kiện"] --> B["Chọn đúng phiên bản V1"]
    B --> C["Kiểm tra điều kiện và dữ kiện trùng"]
    C --> D["MED: giới hạn từng nhóm chi phí"]
    C --> E["HOSP: xác minh tập ngày đủ điều kiện"]
    D --> F["Trừ khấu trừ rồi nhân tỷ lệ"]
    F --> G["Áp trần sự kiện và sổ tiền năm"]
    E --> H["Áp trần ngày sự kiện và sổ ngày năm"]
    G --> I["Xác định quyền lợi lũy kế và phần tăng"]
    H --> I
    I --> J["Phê duyệt và phân bổ nhất quán"]
    J --> K["Thanh toán có kiểm soát lặp"]
    K --> L["Đối soát và lưu căn cứ"]
```

### 3.3. Ma trận không chỉ là bảng số

Một quy tắc cần có: mã, nguồn, điều kiện áp dụng, đầu vào, kết quả, khóa, thứ tự, ngoại lệ và bằng chứng. Không cần đưa mọi cột vào một bảng quá rộng; có thể chia thành bảng tính và bảng điều phối, miễn mã quy tắc nối được hai phần.

Các ký hiệu `E`, `D`, `S`, `P` trong ma trận dưới đây là nhãn kết quả trung gian do nhóm phân tích đặt. Chúng không phải tên trường bắt buộc trong một hệ thống thương mại.

## 4. Bài thực hành

Bốn bài tạo bốn đầu ra riêng trên bộ dữ kiện chung ở mục 2. Mỗi bài bắt đầu từ ảnh chụp và nhánh được nêu trong đề của chính bài đó; không cộng trạng thái đã thử ở bài khác vào sổ. Hãy ghi kết quả của mình trước khi mở phần gợi ý ở mục 5.

### Bài 1: Lập hai ma trận quy tắc

Từ D01–D05 và bảng V1, lập:

1. Ma trận thành phần cho tiền phòng, phẫu thuật, xét nghiệm và HOSP.
2. Ma trận tổng hợp MED cùng quy tắc phiên bản, bổ sung, dùng hạn mức và thanh toán.

Với mỗi hàng, ghi nguồn, đầu vào, công thức hoặc kết quả, khóa cộng dồn và xử lý khi chưa đủ dữ kiện. Chỉ rõ hàng nào tạo **số tiền**, hàng nào tạo **số ngày**, hàng nào chỉ đưa ra **quyết định có/không/chưa xác định**.

Giải thích vì sao không được ghi duy nhất một hàng `chi_tra = min(tong_hoa_don, 100)`.

### Bài 2: Tính và lưu kết quả lần đầu

Dùng HS-A và ảnh chụp sổ ở mục 2.3:

- Chọn phiên bản và ghi căn cứ, ngày sự kiện, năm bảo hiểm, người được bảo hiểm, người nhận.
- Tính từng nhóm MED, tổng sau giới hạn thành phần, sau khấu trừ, sau tỷ lệ và sau các trần.
- Tính HOSP theo số ngày, không theo tổng hóa đơn.
- Lập bảng thay đổi sổ khi phê duyệt rồi thanh toán; phân biệt giữ chỗ với đã chi.
- Xác định số khả dụng còn lại sau thanh toán đúng một lần, giữ nguyên các khoản của hồ sơ khác.

### Bài 3: Xét bổ sung và nhận diện gửi lại

Dùng đợt bổ sung mục 2.4 trong nhánh chính. Đầu vào của bài độc lập này là lần đầu đã trả đúng một lần MED 22,4 và HOSP 1,5 cho HS-A; các hồ sơ khác vẫn giữ số sử dụng và giữ chỗ ở mục 2.3:

- Tính lại lũy kế từng thành phần MED; chỉ ra dòng tăng và dòng không tăng dù có chứng từ mới.
- Tính tổng quyền lợi MED mới và số chi bổ sung sau khi đối chiếu lần đầu.
- Tính HOSP và giải thích vì sao số ngày đã xác minh tăng nhưng số trợ cấp được duyệt có thể không tăng.
- Ghi kết quả nếu đúng đợt bổ sung này được gửi lại lần nữa mà không có dữ kiện mới.

Không thay số dư của hồ sơ khác; không dùng V2; không trừ khấu trừ mới cho đợt bổ sung.

### Bài 4: Viết ba ca đối chiếu cho các nhánh lỗi

Mỗi ca có dữ kiện cho trước, hành động và kết quả mong đợi, gồm cả sổ và thanh toán:

1. Nhánh cạnh tranh HS-B trong mục 2.4: bắt đầu độc lập ngay sau lần chi đầu HS-A, chưa chi bổ sung. MED đã chi 82,4, đang giữ chỗ cho hồ sơ khác 10, giới hạn 100 nên khả dụng 7,6. HS-B có nhu cầu 10 và được cấp trước phần bổ sung HS-A. Tính phần giữ được của HS-B, phần chưa cấp của HS-B và khoản bổ sung HS-A còn cấp được.
2. Nhánh gửi lại: cùng hóa đơn cũ được chụp lại thành tập tin khác tên. Nêu dữ liệu phải đối chiếu và điều không được tự động cộng thêm.
3. Nhánh thanh toán thử lại: cùng lệnh bổ sung đã thành công, cùng mã và nội dung được gửi lại. Nêu kết quả giao dịch và mức sử dụng hạn mức; nếu cùng mã nhưng đổi số tiền, phải xử lý khác thế nào?

Không giả định có cơ chế vay, mượn hoặc tự chuyển phần chưa cấp sang kỳ mới. Bài không cung cấp căn cứ cho các thao tác đó.

## 5. Gợi ý đối chiếu và sản phẩm mẫu hoàn chỉnh

<details>
<summary>Mở gợi ý bài 1: ma trận quy tắc có thể bàn giao</summary>

### 5.1. Ma trận thành phần

| Mã | Nguồn | Đầu vào đã kiểm chứng | Công thức hoặc đầu ra | Khóa và đơn vị |
|---|---|---|---|---|
| `R01-VERSION` | D01, D02-V1, D03-E1 | Hợp đồng, Lan, ngày sự kiện, phạm vi sửa đổi | E-0620 chọn V1; ngày nhận 10/08 không đổi kết quả | Hợp đồng + người + quyền lợi + ngày sự kiện; kết quả là bộ nguồn |
| `R02-ROOM` | V1-01 | Tập ngày đủ điều kiện, tiền thực tế từng ngày, không trùng | Tổng `min(tiền thực tế ngày, 2)` trên tối đa 5 ngày sự kiện | Lan + sự kiện + ngày; kết quả tiền |
| `R03-SURG` | V1-02, D04 | Tổng chi phí phẫu thuật hợp lệ duy nhất trong sự kiện | `min(tổng phẫu thuật, 18)` | Lan + sự kiện + nhóm phẫu thuật; tiền |
| `R04-LAB` | V1-03, D04 | Tổng chi phí xét nghiệm hợp lệ duy nhất trong sự kiện | `min(tổng xét nghiệm, 5)` | Lan + sự kiện + nhóm xét nghiệm; tiền |
| `R05-HOSP-DAY` | V1-08 | Tập ngày đủ điều kiện, số ngày khác đã dùng và đang giữ | Tổng ngày được cấp không vượt số ngày hợp lệ, 5/sự kiện và phần còn của 10/người/năm | Lan + sự kiện và Lan + Y2027 + HOSP; ngày |
| `R06-HOSP-PAY` | V1-08, D01 | Số ngày được cấp, đơn giá và người nhận | `số ngày được cấp × 0,5`, người nhận Lan | HOSP của sự kiện; tiền, nhưng sử dụng sổ ngày riêng |

Nếu số ngày hợp lệ vượt 5, cần quy tắc chọn ngày và căn cứ liên quan. Đề bài chỉ có 3 rồi 4 ngày nên không phát sinh tranh chấp chọn ngày. Không tự tạo cách ưu tiên ngày có hóa đơn cao nhất khi tài liệu không nói vậy.

Nếu thiếu chứng từ xác minh ngày, đánh dấu phần ngày đó chưa đủ căn cứ; không đếm ngày theo số lần nộp hồ sơ. Một chứng từ có thể hỗ trợ hai kiểm tra khác nhau: ngày nằm viện cho HOSP và chi phí phòng cho MED. Điều này không đồng nghĩa được tính hai lần cùng hóa đơn trong MED.

### 5.2. Ma trận tổng hợp và điều phối

| Mã | Nguồn | Điều kiện/đầu vào | Kết quả và thứ tự | Kiểm soát cần lưu |
|---|---|---|---|---|
| `R07-MED-BASE` | V1-01 đến V1-03 | R02, R03, R04 đã đủ căn cứ | `E = phòng + phẫu thuật + xét nghiệm` | Kết quả từng nhóm, tập chứng từ và ngày đã sử dụng |
| `R08-DEDUCT` | V1-04 | E của cùng sự kiện | `D = max(E − 1, 0)` | Khấu trừ theo sự kiện, không theo lượt nhận |
| `R09-SHARE` | V1-05 | D | `S = D × 0,8` | Ghi rõ 0,8 là phần doanh nghiệp trả |
| `R10-EVENT` | V1-06 | S | `P = min(S, 30)` | Tổng trách nhiệm trước sổ năm của cùng sự kiện |
| `R11-YEAR` | V1-07, D05 | P, giới hạn năm, sử dụng và giữ chỗ của hồ sơ khác | Tổng cấp cho HS-A không vượt P và phần năm dành được cho cả HS-A | Loại khoản của chính HS-A khỏi “sử dụng khác” khi tính trần tổng |
| `R12-SUPP` | D04 | Kết quả lũy kế mới, quyết định và khoản đã chi của HS-A | Chỉ cấp và chi phần tăng có căn cứ; không nạp lại khấu trừ hoặc trần | Quan hệ với hồ sơ gốc, kết quả cũ/mới và lý do chênh lệch |
| `R13-RESERVE` | D05 | Khóa chung, thứ tự cấp đã chốt, số khả dụng cập nhật | Kiểm tra và ghi cấp giữ chỗ nhất quán, không cấp trùng số dư | Người duyệt, mốc, số cấp, số chưa cấp, phiên bản sổ |
| `R14-PAY` | D01, D05 | Quyết định được duyệt, người nhận hợp lệ, lệnh giao dịch | Trả Lan; chuyển phần giữ chỗ thành đã chi, không tăng tổng sử dụng hai lần | Mã lệnh, nội dung, trạng thái xác nhận và đối soát |

Các hàng kiểm tra nguồn, nhận diện gửi lại và xác minh người nhận tạo quyết định điều phối; chúng không tạo thêm tiền. Các hàng R05 tạo số ngày; R06 chuyển số ngày đã cấp thành tiền trợ cấp. R07–R12 tạo tiền MED theo từng tầng.

Một hàng `min(tổng hóa đơn, 100)` bỏ qua trần phòng theo ngày, trần phẫu thuật và xét nghiệm theo sự kiện, khấu trừ, tỷ lệ, trần sự kiện, sử dụng của hồ sơ khác, quyền lợi HOSP và người nhận. Nó không đủ thể hiện bài toán dù cho kết quả tình cờ đúng ở một hồ sơ nhỏ.

Nếu một bảng thực tế ghi tỷ lệ mà không nói phần của ai, chưa được tự chọn 80% hay 20%. Nếu không rõ trần áp trước hay sau tỷ lệ, phải ghi vấn đề cần chốt trước khi công thức được nghiệm thu. Ma trận cần biểu diễn được trạng thái chưa xác định, không ép mọi hàng về số 0.

</details>

<details>
<summary>Mở gợi ý bài 2: lần xét đầu và thay đổi sổ</summary>

### 5.3. Chọn bộ nguồn

E-0620 xảy ra 20/06/2027, trước ngày hiệu lực V2. Chọn D02-V1 và phạm vi D03-E1 không hồi tố; năm bảo hiểm Y2027, người được bảo hiểm Lan và người nhận MED/HOSP cũng là Lan. Minh là bên mua/người nộp; Thu không nhận các khoản này.

Bộ dữ liệu quyết định phải lưu các mốc và mã trên. Nếu chỉ lưu nhãn sản phẩm hiện tại, sau này tải cấu hình V2 sẽ không giải thích lại được kết quả tháng 6.

### 5.4. Tính MED từng tầng

| Tầng | Phép tính | Kết quả |
|---|---|---:|
| Phòng | `3 × min(2,4; 2)` | 6 |
| Phẫu thuật | `min(20; 18)` | 18 |
| Xét nghiệm | `min(6; 5)` | 5 |
| E: tổng sau giới hạn thành phần | `6 + 18 + 5` | 29 |
| D: sau khấu trừ | `max(29 − 1; 0)` | 28 |
| S: sau tỷ lệ | `28 × 0,8` | 22,4 |
| P: sau trần sự kiện | `min(22,4; 30)` | 22,4 |
| Khả dụng năm trước HS-A | `100 − 60 − 10` | 30 |
| Tổng MED cấp cho HS-A | `min(22,4; 30)` | 22,4 |

Chi phí hóa đơn lần đầu là `3 × 2,4 + 20 + 6 = 33,2`, không phải cơ sở đem nhân ngay với 80%. Phần không được MED trả trong ca giả định là `33,2 − 22,4 = 10,8`; có thể đối chiếu thành 4,2 vượt các giới hạn thành phần, 1 khấu trừ và 5,6 là 20% của 28. Không gọi toàn bộ 10,8 là “đồng chi trả 20%”.

HOSP là quyền lợi độc lập được cùng xét trong đề bài. Không lấy khoản trợ cấp này để sửa công thức MED hoặc khẳng định khách hàng được bồi hoàn vượt chi phí theo một nguyên tắc áp dụng chung.

### 5.5. Tính HOSP bằng sổ ngày

```text
Ngày đủ điều kiện của sự kiện = 3
Trần ngày theo sự kiện = 5
Ngày năm khả dụng trước HS-A = 10 − 6 − 1 = 3
Ngày cấp cho HS-A = min(3, 5, 3) = 3
HOSP được duyệt = 3 × 0,5 = 1,5
```

Hai kết quả ban đầu là **MED 22,4** và **HOSP 1,5**, tổng lệnh trả của hai quyền lợi nếu thanh toán gộp đúng căn cứ là 23,9. Gộp lệnh không có nghĩa gộp hai sổ giới hạn.

### 5.6. Giữ chỗ, thanh toán và số dư

| Thời điểm | MED đã chi | MED đang giữ chỗ | MED khả dụng | HOSP ngày đã dùng | HOSP ngày giữ chỗ | HOSP ngày khả dụng |
|---|---:|---:|---:|---:|---:|---:|
| Trước HS-A | 60 | 10 | 30 | 6 | 1 | 3 |
| Đã cấp cho HS-A, chưa trả | 60 | 32,4 = 10 + 22,4 | 7,6 | 6 | 4 = 1 + 3 | 0 |
| Đã trả HS-A thành công | 82,4 = 60 + 22,4 | 10 | 7,6 | 9 = 6 + 3 | 1 | 0 |

Dòng thanh toán là chuyển loại sử dụng, không cộng thêm 22,4 vào đã chi mà vẫn giữ nguyên 22,4 của HS-A trong giữ chỗ. HOSP cũng chuyển 3 ngày đã cấp từ giữ chỗ sang đã dùng; không ghi thêm 3 ngày một lần nữa khi nhận thông báo ngân hàng.

Nếu giao dịch chưa được xác nhận, không tự chuyển sang đã chi chỉ vì đã gửi lệnh. Cần giữ trạng thái phù hợp và đối soát để biết kết quả thực tế trước khi tạo tác động mới.

</details>

<details>
<summary>Mở gợi ý bài 3: bổ sung, giới hạn lũy kế và bản gửi lại</summary>

### 5.7. Chi phí mới không luôn làm tăng quyền lợi cùng mức

Ngày phòng thứ tư đủ điều kiện nên tăng phần phòng từ 6 lên 8. Tổng phẫu thuật tăng từ 20 lên 23 nhưng vẫn bị chặn ở 18. Tổng xét nghiệm tăng từ 6 lên 10 nhưng vẫn bị chặn ở 5.

| Tầng | Lần đầu | Sau bổ sung lũy kế |
|---|---:|---:|
| Phòng sau giới hạn | 6 | `4 × min(2,4; 2) = 8` |
| Phẫu thuật sau giới hạn | 18 | `min(20 + 3; 18) = 18` |
| Xét nghiệm sau giới hạn | 5 | `min(6 + 4; 5) = 5` |
| E | 29 | 31 |
| Sau khấu trừ một lần | 28 | 30 |
| Sau tỷ lệ 80% | 22,4 | 24 |
| Sau trần sự kiện | 22,4 | 24 |

Để tính **trần dành cho tổng HS-A**, sử dụng khác vẫn là 60 đã chi và 10 giữ chỗ. Phần của chính HS-A đã chi 22,4 không được trừ hai lần:

```text
Phần năm dành được cho toàn bộ HS-A = 100 − 60 − 10 = 30
Tổng MED HS-A sau bổ sung = min(24, 30) = 24
MED HS-A đã chi = 22,4
Chi bổ sung = max(24 − 22,4, 0) = 1,6
```

Có thể kiểm chứng bằng góc nhìn **cấp phần tăng**: phần khả dụng hiện tại là 7,6; nhu cầu tăng theo công thức là 1,6; `min(1,6; 7,6) = 1,6`. Hai cách nhìn phải cho cùng kết quả khi dùng cùng một ảnh chụp sổ và không có giữ chỗ riêng khác của HS-A.

Không được lấy số khả dụng hiện tại 7,6 làm trần **tổng** HS-A rồi trừ 22,4 đã chi, vì cách đó trừ khoản của chính hồ sơ hai lần. Cũng không cộng trực tiếp mọi chi phí mới rồi cho quyền lợi tăng theo 80% của tổng mới; hai trần thành phần đã đạt vẫn phải được giữ.

Sau khi khoản 1,6 được trả đúng một lần, MED đã chi là `60 + 24 = 84`, giữ chỗ khác là 10, khả dụng còn **6**.

### 5.8. HOSP tăng ngày chứng minh, không tăng ngày được cấp

Số ngày đủ điều kiện mới là 4, nhỏ hơn trần 5/sự kiện. Tuy nhiên, trước khi tính phần của HS-A, các sự kiện khác đã dùng 6 và giữ 1 ngày, chỉ dành được `10 − 6 − 1 = 3` ngày cho toàn bộ HS-A.

```text
Tổng ngày HS-A được cấp sau bổ sung = min(4, 5, 3) = 3
Tổng HOSP HS-A = 3 × 0,5 = 1,5
HOSP đã chi = 1,5
Chi bổ sung HOSP = 0
```

Không trừ 3 ngày của HS-A khỏi trần tổng rồi lại giảm HS-A xuống 0 ngày. Kết quả lũy kế cũ vẫn tồn tại. Sổ ngày sau bổ sung vẫn là 9 ngày đã dùng, 1 ngày giữ chỗ và 0 ngày khả dụng.

Kết quả quyết định cần ghi rõ: đã xác minh **4 ngày** của sự kiện, nhưng chỉ **3 ngày được cấp trong năm** theo ảnh chụp sổ và quy tắc giả định. Một số 0 ở trường “chi thêm” không diễn đạt đủ lý do.

### 5.9. Đợt bổ sung được gửi lại

Nếu không có chứng từ hoặc ngày đủ điều kiện mới:

- Tập chi phí lũy kế và tập ngày duy nhất không đổi.
- Tổng quyền lợi HS-A vẫn MED 24 và HOSP 1,5 trong nhánh chính.
- Khoản chi mới là 0 cho cả hai, không trừ thêm khấu trừ và không giữ chỗ mới.
- Lưu liên kết lần nhận mới với hồ sơ đã xử lý và bằng chứng vì sao được nhận diện là gửi lại.

Tên tập tin khác không chứng minh hóa đơn mới. Ngược lại, tên giống nhau cũng không đủ để kết luận trùng. Cần đối chiếu người, hợp đồng, sự kiện, số hóa đơn, bên phát hành, dòng chi phí, ngày liên quan và dấu vết đã sử dụng. Một khác biệt chưa giải thích được phải được xác minh trước khi cộng vào cơ sở tính.

</details>

<details>
<summary>Mở gợi ý bài 4: ca đối chiếu cạnh tranh, gửi lại và thử thanh toán</summary>

### 5.10. Nhánh HS-B được cấp trước

Bắt đầu lại tại thời điểm sau lần chi đầu HS-A, **chưa trả 1,6 bổ sung**. MED đã chi 82,4, giữ chỗ khác có sẵn 10, khả dụng 7,6.

| Bước | Dữ kiện và hành động | Kết quả mong đợi |
|---|---|---|
| Cấp HS-B | Nhu cầu trước giới hạn chung 10; HS-B được cấp trước | Giữ chỗ thêm 7,6; phần chưa được cấp của HS-B là 2,4 |
| Sổ sau cấp HS-B | Các khoản cũ không đổi | Đã chi 82,4; giữ chỗ `10 + 7,6 = 17,6`; khả dụng 0 |
| Xét bổ sung HS-A | Công thức sự kiện vẫn cho MED lũy kế 24 | Nhu cầu tăng 1,6 nhưng phần tăng có thể cấp tại thời điểm này là 0 |
| Bảo toàn kết quả cũ | HS-A đã được chi 22,4 | Không tạo khoản âm hoặc xóa khoản 22,4 vì hồ sơ khác vừa được cấp |

Kết quả phải tách **nhu cầu theo tính toán**, **tổng đã cấp**, **phần còn chưa được cấp** và **số đã trả**. Không viết rằng chi phí mới tự trở thành ngoài phạm vi; vấn đề trong nhánh này là cạnh tranh phần hạn mức chung theo quy tắc phân bổ giả định đã cho.

Nếu đề bài thay đổi thứ tự để bổ sung HS-A được cấp 1,6 trước, khả dụng còn 6 cho HS-B: HS-B được giữ 6 và còn 4 chưa cấp. Đây là nhánh thay thế để thử tính nhất quán, không cộng nó vào nhánh HS-B được cấp trước.

Hai tiến trình cùng nhìn thấy 7,6 không được cùng cấp đủ phần đó. Bước đối chiếu ảnh chụp sổ và ghi cấp cần bảo đảm không tạo tổng sử dụng vượt giới hạn. Chi tiết khóa hoặc giao dịch cơ sở dữ liệu thuộc thiết kế triển khai; yêu cầu nghiệp vụ ở đây là chỉ phần hạn mức thực sự được cấp một lần mới làm căn cứ cho bước tiếp.

### 5.11. Nhánh ảnh chụp lại hóa đơn

Cho trước hóa đơn đã được dùng trong HS-A, khi khách hàng nộp bản chụp khác tên nhưng nội dung nghiệp vụ vẫn là cùng chứng từ và dòng chi phí, kết quả phải liên kết bản nhận lại, không cộng thêm tiền phòng/phẫu thuật/xét nghiệm, không tạo giữ chỗ mới và không trả thêm.

Nếu bản chụp lại chứa một điều chỉnh được xác nhận là hợp lệ, không được xử lý bằng cách cộng cả số cũ và số điều chỉnh như hai hóa đơn độc lập. Phải xác minh quan hệ thay thế/điều chỉnh, tính lại lũy kế và lưu dấu vết thay đổi. Đề bài chính không có điều chỉnh giảm nên không tự tạo một khoản thu hồi.

### 5.12. Nhánh lệnh thanh toán thử lại

Trong nhánh chính sau bổ sung, lệnh `PAY-A-MED-02` trả thêm 1,6 cho Lan đã thành công. Gửi lại cùng mã và cùng nội dung phải tra kết quả đã có, không tạo lần chuyển tiền hoặc sử dụng hạn mức mới. MED đã chi vẫn 84, không phải 85,6; MED khả dụng vẫn 6.

Nếu cùng mã mà đổi số tiền hoặc người nhận, không được coi là lần thử lại tương đương. Phải báo xung đột hoặc chuyển xử lý có kiểm soát theo quy tắc giao dịch; không âm thầm thực hiện nội dung mới dưới danh tính lệnh cũ.

AWS Builders’ Library trình bày cách định danh yêu cầu của bên gọi và kiểm tra ý định khi thực hiện lại thao tác. Bài tập mượn nguyên tắc kiểm soát tác động lặp này cho giao dịch, không coi mã thanh toán là bằng chứng duy nhất để nhận diện một hồ sơ bảo hiểm trùng. [Nguồn: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

</details>

<details>
<summary>Mở bộ tiêu chí nghiệm thu đầu-cuối của sản phẩm mẫu</summary>

### 5.13. Từ ma trận đến bộ kết quả nghiệm thu

Các tiêu chí sau là đầu ra kiểm thử của bộ quy tắc giả định D01–D05, không phải điều khoản bảo hiểm bổ sung. Đơn vị tiền là triệu đồng. Mỗi dòng dùng đúng ảnh chụp và nhánh trong cột “Cho trước”; đặc biệt không nối nhánh cạnh tranh vào nhánh chính sau bổ sung.

| Mã | Cho trước | Khi | Thì: kết quả và bằng chứng đạt |
|---|---|---|---|
| AC01 — Chọn nguồn | E-0620 xảy ra 20/06/2027, nhận hồ sơ 10/08; D03-E1 chỉ áp V2 từ 01/07 và không hồi tố | Chọn bộ quy tắc cho HS-A | Dùng V1; lưu ngày sự kiện, quyền lợi, Y2027 và D02-V1/D03-E1. Không lấy tham số V2 chỉ vì xử lý vào tháng 8. |
| AC02 — Thiếu căn cứ | Chưa xác minh được một ngày nằm viện hoặc phiên bản áp dụng | Chạy hàng ma trận phụ thuộc dữ kiện đó | Đánh dấu phần kết quả liên quan chưa xác định và lưu yêu cầu xác minh; không tự thay bằng 0, tự từ chối toàn bộ hoặc chọn bản mới nhất. |
| AC03 — Vai trò | Minh nộp hồ sơ, Lan được bảo hiểm và là người nhận MED/HOSP đã xác minh, Thu chỉ được chỉ định cho quyền lợi tử vong | Chuẩn bị quyết định và lệnh trả MED/HOSP | Gắn Lan với quyền lợi và khoản nhận; không chuyển người nhận sang Minh hoặc Thu chỉ từ vai trò của họ. |
| AC04 — Hai cơ chế lần đầu | Đúng ảnh chụp trước HS-A: MED đã chi 60, giữ 10; HOSP dùng 6 ngày, giữ 1; chi phí và ba ngày ở mục 2.3 | Tính theo R02–R11 | MED có các tầng 6 + 18 + 5 = 29, trừ 1 còn 28, nhân 80% được 22,4; HOSP cấp 3 ngày và 1,5 tiền. Lưu riêng sổ tiền và sổ ngày. |
| AC05 — Chuyển trạng thái | MED đã cấp giữ chỗ 22,4 và HOSP giữ 3 ngày cho HS-A, chưa trả | Thanh toán đúng một lần được xác nhận | MED đã chi thành 82,4 và giữ chỗ còn 10; HOSP đã dùng 9 ngày, giữ 1. Không đồng thời giữ nguyên phân bổ của HS-A và ghi thêm sử dụng lần thứ hai. |
| AC06 — Bổ sung nhánh chính | HS-A lần đầu đã trả MED 22,4/HOSP 1,5; có dữ kiện mới mục 2.4, không có hồ sơ khác thay đổi sổ | Tính lại lũy kế | MED thành 24, chỉ chi thêm 1,6; HOSP xác minh 4 ngày nhưng chỉ cấp tổng 3 ngày, chi thêm 0. Sau trả bổ sung, MED đã chi 84, giữ 10, khả dụng 6; sổ HOSP không đổi. |
| AC07 — Gửi lại chứng từ | Đợt bổ sung nhánh chính đã xét; nhận bản chụp khác tên của chính chứng từ đã dùng | Xác minh quan hệ nghiệp vụ và xử lý nhận lại | Liên kết với hồ sơ gốc, lưu bằng chứng nhận diện trùng; tổng MED vẫn 24, HOSP 1,5, không tạo khoản tăng hay giữ chỗ mới. Không chỉ so tên tập tin. |
| AC08 — Cạnh tranh độc lập | Bắt đầu sau lần trả đầu: MED đã chi 82,4, giữ 10, khả dụng 7,6; HS-B nhu cầu 10 được cấp trước bổ sung HS-A | Cấp cho HS-B rồi xét khoản tăng HS-A | HS-B giữ 7,6 và còn 2,4 chưa cấp; tổng giữ chỗ 17,6, khả dụng 0. Nhu cầu tăng HS-A vẫn 1,6 nhưng hiện chưa cấp được; bảo toàn 22,4 đã trả, không chuyển thành khoản âm hoặc kết luận ngoài phạm vi. |
| AC09 — Thử lại tương đương | Trong nhánh chính, PAY-A-MED-02 đã trả thành công 1,6 cho Lan nhưng phản hồi bị mất | Nhận lại cùng mã, người nhận và số tiền | Trả lại kết quả giao dịch đã có, không chuyển thêm; MED đã chi vẫn 84, giữ 10, khả dụng 6. Có dấu vết đối soát liên kết đúng quyết định. |
| AC10 — Xung đột lệnh | PAY-A-MED-02 đã có nội dung được xác nhận | Nhận lại cùng mã nhưng đổi số tiền hoặc người nhận | Báo xung đột hoặc chuyển kiểm soát theo R14, không coi là thử lại tương đương và không âm thầm trả nội dung mới. Giữ kết quả giao dịch gốc để truy nguyên. |

Bộ nghiệm thu hoàn chỉnh phải cho phép nối mỗi dòng AC với mã quy tắc, dữ kiện nguồn, kết quả trung gian và biến động sổ. Chỉ kiểm tra tổng tiền cuối cùng sẽ không phát hiện được trường hợp MED đúng nhưng HOSP bị trừ nhầm vào sổ tiền, hoặc tiền đã trả bị ghi sử dụng hai lần.

</details>

## 6. Những điểm phân tích cần rút ra từ sản phẩm mẫu

### 6.1. Một sự kiện có nhiều phép tổng hợp khác nhau

MED tổng hợp chi phí theo nhóm rồi theo sự kiện, sau đó đối chiếu sổ tiền năm. HOSP tổng hợp ngày duy nhất theo sự kiện rồi đối chiếu sổ ngày năm. Cùng một giấy xác nhận nằm viện có thể góp vào hai bước nhưng không làm hai cơ chế trở thành một.

Đây là lý do ma trận cần vừa có **khóa** vừa có **đơn vị**. Một số “còn 3” vô nghĩa nếu không biết đó là 3 triệu, 3 ngày, 3 lần hay 3 triệu dành riêng cho hồ sơ nào.

### 6.2. Phiên bản quyết định tham số, lịch sử quyết định số khả dụng

Chọn V1 giúp lấy đúng 2/ngày, 18/sự kiện, 80% và các trần. Nhưng V1 không cho biết đã chi 60 hoặc đang giữ 10. Ngược lại, một sổ chính xác không sửa được việc dùng sai V2 cho sự kiện tháng 6.

Do đó cần lưu căn cứ của cả **tham số điều khoản** và **ảnh chụp sử dụng**. Chỉ lưu số kết quả cuối khiến việc tái hiện quyết định sau bổ sung hoặc khiếu nại trở nên khó khăn.

### 6.3. Tổng quyền lợi, phần tăng và thanh toán là ba đại lượng

Ở nhánh chính sau bổ sung, MED lũy kế là 24, phần tăng là 1,6 và tổng MED đã trả sau khi lệnh bổ sung thành công cũng là 24. Chúng chỉ bằng nhau ở những cặp so sánh phù hợp, không được dùng cùng một trường chung mang tên “số tiền”.

Nếu mới phê duyệt bổ sung nhưng chưa thanh toán, tổng đã trả vẫn là 22,4. Quy trình không được tạo lại phần tăng 1,6 mỗi lần người dùng mở màn hình hoặc ngân hàng gửi thông báo.

### 6.4. Ma trận phải chỉ ra nơi cần con người xác nhận

Ví dụ này đã chốt điều kiện, khấu trừ, tỷ lệ, trần và thứ tự giữ chỗ. Tài liệu thật có thể chưa giải thích đủ. Khi thiếu cách xác định sự kiện, phạm vi ngày, thứ tự áp trần hoặc căn cứ người nhận, đầu ra đúng của phân tích là một vấn đề cần xác nhận kèm tác động, không phải một công thức tự điền.

Không tự dùng bản V2, bù phần chưa được cấp từ sổ ngày sang tiền, hoặc trả Minh vì Minh nộp hồ sơ. Những thay đổi đó đều làm khác cam kết hoặc luồng nghĩa vụ đang xét.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong ma trận |
|---|---|---|
| Dùng ngày tiếp nhận để lấy bản mới nhất | Sự kiện E-0620 bị áp V2 sai phạm vi | Gắn chọn phiên bản với ngày sự kiện và điều kiện chuyển tiếp D03-E1 |
| Mỗi hóa đơn phẫu thuật có một trần 18 | Chứng từ bổ sung tạo thêm hạn mức giả | Tổng hợp theo Lan + sự kiện + nhóm trước khi áp trần |
| Trừ 1 ở từng dòng chi phí | Tăng khấu trừ trái đề bài | Ghi R08 phụ thuộc E tổng sự kiện, không phụ thuộc từng hóa đơn |
| Hiểu “80%” là Lan chịu 80% | Đảo phần doanh nghiệp và khách hàng | Lưu tên phía chịu tỷ lệ, cơ sở tính và ví dụ đối chiếu |
| Áp đồng chi trả lên tổng hóa đơn trước mọi giới hạn | Tính khác thứ tự đã chốt | Lưu kết quả trung gian và quan hệ phụ thuộc từng tầng |
| Coi số ngày HOSP là tổng ngày giữa hai mốc nhập/xuất viện chưa kiểm tra | Đếm ngày không đủ điều kiện hoặc đếm lại ngày cũ | Xác minh tập ngày duy nhất theo quy tắc sản phẩm trước khi đếm |
| Mỗi nhóm MED có sổ năm 100 riêng | Tổng chi có thể vượt giới hạn chung | Dùng chung khóa nhóm MED của người và kỳ, tách nhóm chi phí khỏi sổ năm |
| HOSP trừ vào sổ tiền MED | Làm mất hoặc cấp sai quyền lợi độc lập | Duy trì đơn vị ngày HOSP và sổ tiền MED riêng, chỉ cộng tiền khi cần trình bày tổng trả |
| Lấy 7,6 khả dụng làm trần tổng rồi trừ 22,4 | Khoản đã chi HS-A bị khấu trừ hai lần | Chọn rõ góc nhìn tổng hồ sơ hay phần tăng; đối chiếu chúng bằng cùng ảnh chụp |
| Thấy chứng từ mới thì cộng toàn bộ vào quyền lợi | Bỏ qua trần thành phần đã đạt | Tính lại lũy kế từng nhóm, sau đó so chênh lệch quyền lợi |
| Chuyển giữ chỗ sang đã chi nhưng vẫn giữ khoản cũ | Sử dụng hạn mức bị ghi hai lần | Mô tả chuyển trạng thái có đối soát, không tạo một lần tiêu dùng thứ hai |
| Minh nộp hoặc Thu được chỉ định nên trả cho họ | Người nhận sai quyền lợi hoặc sai phạm vi | Ma trận gắn người nhận với quyền lợi và hồ sơ đã xác minh, không với người nộp |
| Dùng tên tập tin để chống trùng | Bản chụp lại vẫn được trả thêm hoặc dữ liệu mới bị loại sai | Đối chiếu dấu vết nghiệp vụ, chứng từ và quan hệ điều chỉnh |
| Gửi lại lệnh khi phản hồi chậm bằng mã mới | Có nguy cơ trả hai lần cho cùng quyết định | Tra và đối soát kết quả, kiểm soát danh tính lệnh và nội dung trước khi thử lại |

## 8. Câu hỏi tự kiểm tra

1. Vì sao một hàng bảng quyền lợi có thể sinh nhiều hàng trong ma trận quy tắc? Cho ví dụ từ V1-01.
2. Hồ sơ nhận vào tháng 8 phải dùng V1 hay V2 cho E-0620? Dữ kiện nào quyết định, ngoài việc biết ngày nhận?
3. Khi bổ sung, vì sao tổng phẫu thuật tăng 3 nhưng thành phần phẫu thuật hợp lệ vẫn không tăng?
4. Sau lần đầu, 7,6 MED khả dụng có phải trần của toàn bộ HS-A không? Nêu hai cách tính khoản tăng mà không trừ hai lần.
5. Bốn ngày đã xác minh nhưng HOSP chỉ trả theo ba ngày là mâu thuẫn không? Cần lưu các con số nào để giải thích?
6. Nhận diện hồ sơ/chứng từ gửi lại và kiểm soát lệnh thanh toán thử lại giống và khác nhau ở điểm nào?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. V1-01 có kiểm tra ngày đủ điều kiện, giới hạn 2 cho từng ngày, giới hạn 5 ngày theo sự kiện và tổng hợp tiền phòng. Chúng dùng dữ liệu và đơn vị khác nhau nên cần tách để kiểm tra được; không nhất thiết mỗi câu văn chỉ có một công thức.
2. Dùng V1 vì E-0620 xảy ra 20/06 và D03-E1 chỉ cho V2 với sự kiện từ 01/07, không hồi tố. Còn phải xác minh Lan, quyền lợi, thời hạn và phạm vi sửa đổi. Ngày nhận 10/08 chỉ là mốc vận hành trong bài này.
3. Tổng chứng từ phẫu thuật tăng từ 20 lên 23, nhưng V1-02 áp trần 18 cho toàn bộ cùng sự kiện. Kết quả của `min(tổng, 18)` vẫn là 18; chứng từ không trùng chưa đủ để bảo đảm quyền lợi tăng.
4. Không. Góc nhìn tổng: phần dành được cho cả HS-A là `100 − 60 − 10 = 30`, tổng mới `min(24,30)=24`, trừ 22,4 đã trả để còn 1,6. Góc nhìn phần tăng: nhu cầu tăng `24 − 22,4 = 1,6`, đối chiếu khả dụng hiện tại 7,6, cấp 1,6. Không lấy 7,6 làm trần tổng rồi lại trừ 22,4.
5. Không trong giả định đã cho. Cần lưu 4 ngày hợp lệ của sự kiện, trần 5 ngày/sự kiện, sử dụng khác 6, giữ chỗ khác 1, phần năm dành được 3, tổng 3 ngày đã cấp và 1,5 đã trả. Một trường “số ngày” không đủ phân biệt bằng chứng với phân bổ.
6. Cả hai đều tránh tác động lặp, nhưng chứng từ cần đối chiếu sự kiện, người, hóa đơn, dòng chi phí, quan hệ thay thế và lịch sử đã dùng. Lệnh thanh toán cần danh tính giao dịch, quyết định nguồn, người nhận, số tiền, nội dung và kết quả đối soát. Cùng hóa đơn có thể hỗ trợ hai quyền lợi hợp lệ; cùng mã lệnh mà nội dung đổi không phải lần thử lại tương đương.

</details>

## 9. Checklist nghiệm thu ma trận tính toán

- [ ] Từng quy tắc có mã và truy nguyên được nguồn, phiên bản, điều khoản hoặc dòng bảng đã xác nhận.
- [ ] Đã phân biệt ngày sự kiện, hiệu lực sửa đổi, ngày tiếp nhận, ngày bổ sung và ngày thanh toán.
- [ ] Người được bảo hiểm và người nhận được xác định cho đúng quyền lợi; không suy từ người nộp hồ sơ.
- [ ] Mỗi giới hạn có đơn vị, phạm vi cộng dồn và kỳ áp dụng rõ ràng.
- [ ] Đã tách giới hạn thành phần khỏi trần sự kiện và hạn mức dùng chung theo năm.
- [ ] Thứ tự giới hạn, khấu trừ và tỷ lệ được chốt, có ví dụ phân biệt các thứ tự dễ nhầm.
- [ ] Tỷ lệ ghi rõ phần của doanh nghiệp hay khách hàng và cơ sở được nhân.
- [ ] Sổ tiền MED và sổ ngày HOSP không bị gộp chỉ vì cùng sự kiện.
- [ ] Kết quả trung gian, tổng quyền lợi, phần tăng, đã cấp và đã trả có ý nghĩa riêng.
- [ ] Khi bổ sung, khoản của chính hồ sơ không bị trừ khỏi khả dụng rồi trừ lại lần nữa.
- [ ] Chứng từ gửi lại và chứng từ điều chỉnh có cơ chế xác minh, không chỉ so tên tập tin.
- [ ] Hai hồ sơ cạnh tranh không được cùng cấp một phần số dư; thứ tự và căn cứ cấp được ghi nhận.
- [ ] Chuyển giữ chỗ thành đã chi không làm tăng tổng sử dụng hai lần.
- [ ] Lệnh thanh toán thử lại có kiểm soát danh tính, nội dung và kết quả đã xác nhận.
- [ ] Tập ca có kết quả trung gian, kết quả cuối và biến động sổ, kể cả khi chi bổ sung bằng 0.
- [ ] Điểm chưa đủ căn cứ được ghi nhận và giao xác nhận, không bị che bằng mặc định hoặc kết luận ngoài phạm vi.

## 10. Ghi nhớ

Một ma trận tốt không chỉ tính ra số tiền; nó cho biết vì sao được dùng công thức đó, dữ liệu nào đã được xác minh và quyết định nào còn phụ thuộc người có thẩm quyền. Bắt đầu từ đơn vị và nguồn, tách từng tầng, rồi mới nối thành luồng tính.

Trong bài mẫu, cùng một đợt bổ sung làm MED tăng 1,6 nhưng HOSP không tăng, vì hai cơ chế chạm các giới hạn khác nhau. Chính những ca như vậy giúp phát hiện ma trận thiếu đơn vị, sai khóa dùng chung hoặc lẫn tổng với phần tăng trước khi quy tắc được cấu hình vào hệ thống.

## Tài liệu tham khảo

Các nguồn sau đã được mở kiểm chứng ngày 17/12/2026. Nguồn CMS/NAIC thuộc bối cảnh Hoa Kỳ; chúng hỗ trợ cách đọc tài liệu và thuật ngữ, không xác lập điều khoản hay pháp luật Việt Nam cho bài toán giả định. Các mức tiền, tỷ lệ, thời điểm và mã D01–D05 do bài học tự đặt.

1. [CMS – Summary of Benefits & Coverage & Uniform Glossary](https://www.cms.gov/marketplace/health-plans-issuers/summary-benefits-coverage): tham khảo cách kết hợp tóm tắt quyền lợi, thuật ngữ và ví dụ minh họa để người đọc đối chiếu phạm vi.
2. [NAIC – Understand Your Health Plan’s Deductible](https://content.naic.org/article/consumer-insight-understand-your-health-plans-deductible): phân biệt khấu trừ, đồng chi trả và nhu cầu đọc điều kiện của kế hoạch cụ thể; không dùng làm thứ tự tính mặc định cho mọi hợp đồng.
3. [Amazon Builders’ Library – Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham khảo kiểm soát danh tính yêu cầu, tác động lặp và trường hợp cùng mã nhưng khác ý định trong giao dịch kỹ thuật.
