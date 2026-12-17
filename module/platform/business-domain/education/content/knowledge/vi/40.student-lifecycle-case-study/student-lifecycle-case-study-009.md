# Tính học phí CSDL cho 3 tín chỉ với đơn giá giả định 450.000 đồng mỗi tín chỉ

> **Trọng tâm bài học:** Tính đúng khoản học phí từ tín chỉ và đơn giá, sau đó đối chiếu riêng quyền được điều chỉnh, tiền đã thu và tiền thực tế đã hoàn. **Nguyên tắc cốt lõi:** Rút đúng hạn phải khép kín nghĩa vụ tài chính, chỗ học và quyền học của đúng lần đăng ký, không dùng một trạng thái chung để suy ra mọi bước đều hoàn tất.

## Mục tiêu học tập

- Tính đúng học phí CSDL từ số tín chỉ và đơn giá được giao, trình bày đủ đơn vị.
- Phân biệt số tiền phải thu, số tiền đã nộp, mức được hoàn theo chính sách và tiền thực tế đã trả lại.
- Gắn khoản thu với đúng sinh viên, học phần, kỳ học và lần đăng ký.
- Kiểm chứng tác động của rút học phần lên công nợ, chỗ học và quyền học.
- Thiết kế tiêu chí chống điều chỉnh, trả chỗ hoặc hoàn tiền hai lần khi nhận yêu cầu và thông báo lặp.

## 1. Phạm vi tình huống

Trong hành trình sinh viên, kết quả đăng ký học phần không chỉ tạo quyền học mà còn là đầu vào cho việc xác định học phí. Bài này thực hành tính một khoản học phí, giải thích căn cứ tính và xử lý khoản đó khi sinh viên rút học phần đúng hạn.

Toàn bộ dữ liệu thuộc **Trường Minh Sơn, chính sách giả lập HV-2026.1, kỳ học 2026-1, múi giờ UTC+7**. Đây không phải quy định chung cho các cơ sở đào tạo. Khi áp dụng ở trường khác hoặc phiên bản khác, phải xác nhận lại đơn giá, phạm vi áp dụng, thời hạn rút và tỷ lệ hoàn.

Chỉ xét học phí của học phần CSDL. Không tự cộng lệ phí thi, phí phúc khảo, phí học liệu, miễn giảm, học bổng hoặc phụ thu vì tình huống không cung cấp các khoản này.

## 2. Hồ sơ tính phí: cần nhận diện đúng đối tượng

### 2.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa trong tình huống | Tác động đến tính phí |
|---|---|---|
| Học phần | CSDL, có khối lượng 3 tín chỉ | Là căn cứ về khối lượng học tập để tính khoản học phí này |
| Lớp học phần | CSDL-261-01, một lớp mở trong kỳ 2026-1 | Xác định nơi học và chỗ học; không có nghĩa là một học phần mới |
| Kỳ học | 2026-1 | Xác định kỳ phát sinh nghĩa vụ và phiên bản chính sách áp dụng |
| Lần đăng ký | Một lần sinh viên đăng ký học phần trong kỳ | Giúp phân biệt khoản phí hiện tại với lần đăng ký bị hủy hoặc lần học lại sau này |
| Lần thi | Một lần dự thi thuộc quá trình đánh giá | Không được lấy số lần thi nhân với học phí học phần khi chưa có quy định riêng |

SV0241 thuộc chương trình CT2024; SV0242 thuộc CT2025. Chương trình áp dụng theo khóa dùng để kiểm tra quyền đăng ký và cách ghi nhận kết quả học tập. Không suy ra hai sinh viên phải trả đơn giá khác nhau chỉ từ tên chương trình: bài này chỉ cung cấp một đơn giá giả định là 450.000 đồng/tín chỉ.

CSDL-261-01 có 40 chỗ, ban đầu có 39 lượt xác nhận trong các ca đăng ký. **Sĩ số không phải hệ số nhân trong khoản học phí của một sinh viên.** Không tính học phí cá nhân bằng 40 × 3 × 450.000 đồng.

### 2.2. Dữ liệu cần lưu để giải thích khoản thu

Một dòng học phí có thể được đối chiếu qua các thông tin sau:

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Người học | Mã sinh viên; chương trình áp dụng theo khóa |
| Đăng ký học | Học phần CSDL; lớp học phần; kỳ 2026-1; mã lần đăng ký thực tế |
| Căn cứ tính | 3 tín chỉ; 450.000 đồng/tín chỉ; số tiền tính được |
| Căn cứ chính sách | Trường Minh Sơn; HV-2026.1; phạm vi và thời điểm áp dụng |
| Thu tiền | Số tiền đã thu; giao dịch thu; thời điểm ghi nhận |
| Điều chỉnh | Sự kiện rút; kết quả kiểm tra đúng hạn; mức giảm hoặc hoàn được duyệt |
| Hoàn tiền | Số tiền phải hoàn; giao dịch trả tiền; trạng thái thực hiện |

Mã lần đăng ký và mã giao dịch phải lấy từ hồ sơ thực tế, không dùng mã sinh viên thay cho mọi lần đăng ký. Cùng một sinh viên có thể đăng ký CSDL ở nhiều kỳ; gộp tất cả vào một dòng không có kỳ và lần đăng ký sẽ làm mất căn cứ tính phí.

## 3. Sản phẩm mẫu: tính và điều chỉnh học phí CSDL đầu-cuối

### 3.1. Dữ kiện được giao

**Mã tình huống: hoc-phan-csdl.**

Xét riêng khoản học phí CSDL của một sinh viên có lần đăng ký hợp lệ tại Trường Minh Sơn:

| Thuộc tính | Giá trị |
|---|---|
| Cơ sở đào tạo | Trường Minh Sơn |
| Phiên bản chính sách giả lập | HV-2026.1 |
| Kỳ học | 2026-1 |
| Múi giờ dùng khi kiểm tra thời điểm | UTC+7 |
| Học phần | CSDL |
| Số tín chỉ tính phí | 3 tín chỉ |
| Đơn giá giả định | 450.000 đồng/tín chỉ |
| Quy tắc rút trong ca học vụ này | Rút đúng hạn được hoàn 100%; trả chỗ và thu hồi quyền học |

Ca học vụ này là **ca riêng**. Không cộng số tiền của hai sinh viên hoặc cộng dồn kết quả các nhánh tranh chỗ, công nhận tiên quyết và trùng lịch. Mỗi ca đăng ký trong bộ tình huống bắt đầu lại với 39 chỗ đã xác nhận.

Đề không cung cấp khoản đã nộp, ngày chốt rút hay thời gian ngân hàng xử lý hoàn tiền. Không tự điền các dữ kiện đó. Điều kiện “rút đúng hạn” đã được cho là thỏa mãn; nếu kiểm tra hồ sơ thật, phải có mốc hạn và quy tắc xác định đúng hạn của phiên bản chính sách tương ứng.

### 3.2. Yêu cầu người học

1. Tính khoản học phí ban đầu và trình bày đủ đơn vị.
2. Tính mức được hoàn theo chính sách khi rút đúng hạn.
3. Xác định học phí còn phải chịu của học phần sau điều chỉnh hoàn 100%.
4. Giải thích khác nhau giữa trường hợp chưa nộp và đã nộp đủ học phí.
5. Mô tả thay đổi cần ghi nhận về chỗ học và quyền học.
6. Nêu cách tránh thu hoặc hoàn hai lần khi cùng một yêu cầu được gửi lại.

Trước khi xem phần tự đối chiếu, hãy lập một bảng gồm: căn cứ tính, học phí ban đầu, tỷ lệ hoàn, số tiền điều chỉnh, số tiền còn phải chịu, tình trạng thu tiền và tình trạng quyền học.

## 4. Lời giải mẫu: phép tính, diễn giải và đầu ra đối chiếu

### 4.1. Học phí ban đầu

Công thức của bài:

> Học phí học phần = Số tín chỉ tính phí × Đơn giá áp dụng cho mỗi tín chỉ.

Thay số:

```text
3 tín chỉ × 450.000 đồng/tín chỉ = 1.350.000 đồng
```

Kết quả là **1.350.000 đồng cho khoản học phí CSDL của một lần đăng ký trong ca đang xét**.

Hai đơn vị “tín chỉ” triệt tiêu trong phép nhân, kết quả còn lại là đồng. Viết “1.350.000 tín chỉ” hoặc “450.000 đồng cho cả học phần” đều sai ý nghĩa dữ liệu.

### 4.2. Rút đúng hạn, hoàn 100%

```text
Mức điều chỉnh theo quyền được hoàn
= Học phí ban đầu × Tỷ lệ hoàn
= 1.350.000 × 100%
= 1.350.000 đồng

Học phí còn phải chịu sau điều chỉnh
= 1.350.000 − 1.350.000
= 0 đồng
```

**Mức được hoàn theo chính sách là 1.350.000 đồng.** Con số này chưa tự chứng minh rằng trường đã thu đủ hoặc đã chuyển trả tiền cho sinh viên.

| Trạng thái thu tiền | Cách diễn giải sau khi rút đúng hạn |
|---|---|
| Chưa nộp khoản học phí này | Hủy hoặc giảm nghĩa vụ phải thu 1.350.000 đồng; không phát sinh việc chuyển trả số tiền chưa từng thu |
| Đã nộp đủ 1.350.000 đồng, chưa hoàn lần nào | Số tiền phải hoàn là 1.350.000 đồng; chỉ ghi “đã hoàn” khi giao dịch hoàn được xác nhận |
| Chỉ nộp một phần hoặc đã có điều chỉnh khác | Đối chiếu sổ thu và điều chỉnh trước đó để chia phần giảm phải thu và phần hoàn tiền; đề chưa đủ dữ liệu để chốt số tiền mặt phải trả |

Không cộng “giảm phải thu 1.350.000 đồng” với “hoàn tiền 1.350.000 đồng” thành quyền lợi 2.700.000 đồng. Đây là hai cách xử lý tùy tình trạng thanh toán, không phải hai ưu đãi độc lập.

### 4.3. Bảng kết quả tối thiểu

| Chỉ tiêu | Kết quả |
|---|---:|
| Khối lượng tính phí | 3 tín chỉ |
| Đơn giá | 450.000 đồng/tín chỉ |
| Học phí ban đầu | 1.350.000 đồng |
| Tỷ lệ hoàn khi rút đúng hạn | 100% |
| Mức điều chỉnh theo chính sách | 1.350.000 đồng |
| Học phí còn phải chịu sau điều chỉnh | 0 đồng |
| Tiền thực tế đã hoàn | Chưa xác định từ dữ kiện đề |

Nếu bổ sung bằng chứng rằng sinh viên đã nộp đủ và chưa được hoàn lần nào, khoản phải hoàn sẽ là **1.350.000 đồng**. Vẫn cần phân biệt trạng thái “chờ hoàn” với “đã hoàn”.

### 4.4. Phiếu đầu ra của ca học vụ riêng

Chuyên viên xác định đúng một lần đăng ký hợp lệ, kiểm tra căn cứ 3 tín chỉ và đơn giá rồi lập khoản học phí. Khi tiếp nhận việc rút đã được xác định đúng hạn, người xử lý ghi kết quả điều chỉnh, phối hợp trả chỗ và thu hồi quyền học; tài chính đối soát sổ thu trước khi tạo phần cần trả tiền. Phiếu MS-HP-CSDL-01 dưới đây là **mẫu kết quả phân tích**, không phải mã đăng ký hay chứng từ thu/hoàn thực tế.

| Thành phần phiếu MS-HP-CSDL-01 | Kết quả bàn giao và căn cứ |
|---|---|
| Phạm vi | Trường Minh Sơn; HV-2026.1; kỳ 2026-1; CSDL; một lần đăng ký hợp lệ của sinh viên đang xét |
| Định danh cần đối chiếu | Lấy mã sinh viên và mã lần đăng ký từ hồ sơ thật; đề chưa cấp các mã này cho ca học vụ riêng, không tự đồng nhất với lượt 501 hoặc 502 |
| Khoản ban đầu | 3 tín chỉ × 450.000 đồng/tín chỉ = 1.350.000 đồng |
| Căn cứ thay đổi | Rút đúng hạn theo dữ kiện của ca; hồ sơ thật phải giữ bằng chứng xác định đúng hạn và người có thẩm quyền xử lý |
| Điều chỉnh nghĩa vụ | Giảm tổng nghĩa vụ của khoản CSDL 1.350.000 đồng; học phí còn phải chịu sau điều chỉnh là 0 |
| Kết quả học vụ | Lần đăng ký đã rút; trả đúng một chỗ và thu hồi quyền học tương ứng; không tự tính tổng sĩ số từ các ca khác |
| Số đã thu và đã hoàn | Chưa xác định từ đầu vào; yêu cầu đối chiếu sổ thu, giao dịch trước đó và kết quả trả tiền |
| Hành động tài chính tiếp | Nếu chưa thu thì kết thúc bằng giảm phải thu, không tạo lệnh trả; nếu đã thu đủ và chưa hoàn thì phải hoàn 1.350.000 đồng; trường hợp khác phải đối soát trước chốt tiền phải trả |
| Trạng thái có thể thông báo | Đã chấp nhận rút và điều chỉnh học phí; chưa có căn cứ để nói người học đã nhận tiền |
| Dấu vết và đầu việc còn mở | Giữ khoản ban đầu, điều chỉnh, bằng chứng rút và phiên bản HV-2026.1; giao tài chính xác minh thu/hoàn, đồng thời đối chiếu kết quả học vụ và chỗ học của cùng lần đăng ký |

Phiếu đã có kết quả tính và hướng xử lý đầy đủ theo những gì đề cho. Phần tiền thực tế chưa biết là một đầu việc có trách nhiệm xử lý, không được tự điền 0 hoặc “đã hoàn” để làm phiếu trông hoàn tất. Chỉ đóng phần hoàn tiền sau khi có kết quả đối soát; không giữ quyền học cũ trong lúc đợi ngân hàng.

**Ba lựa chọn thiết kế và lý do:**

1. **Tách nghĩa vụ sau điều chỉnh khỏi tiền phải chuyển trả.** Cùng kết quả học phí còn chịu bằng 0 nhưng người chưa nộp không được trả tiền chưa thu; người đã nộp đủ có quyền nhận lại khoản đã thu hợp lệ. Cách tách này ngăn ghi thành hai lợi ích 1.350.000 + 1.350.000.
2. **Gắn mọi thay đổi với lần đăng ký và giao dịch nguồn.** Một sinh viên có thể học nhiều kỳ; khóa chỉ theo mã sinh viên sẽ làm điều chỉnh nhầm kỳ hoặc hoàn hai lần khi yêu cầu gửi lại. Cần truy tới khoản thu gốc, việc rút và các lần xử lý liên quan.
3. **Theo dõi riêng ba kết quả học vụ, chỗ học và tài chính.** Hoàn tiền chưa xong không làm việc rút đã được duyệt mất hiệu lực. Ba trạng thái riêng cho phép phát hiện đúng phần lỗi mà không trả thêm chỗ hoặc khôi phục sai quyền học.

**Nhánh ngoại lệ cần xử lý:** Nếu chưa có bằng chứng thu tiền, giữ đầu việc đối soát và không tạo số tiền mặt phải trả từ riêng tỷ lệ 100%. Nếu đã có lệnh hoàn nhưng kết quả chưa rõ, tra cứu hoặc đối soát lệnh đó, không tạo lệnh thứ hai chỉ vì thông báo đến chậm. Nếu nhận lại cùng yêu cầu rút sau khi đã trả một chỗ, trả kết quả xử lý hiện hữu; không điều chỉnh thêm học phí hoặc tăng chỗ trống lần nữa. Cả ba nhánh đều giữ căn cứ khoản gốc và lịch sử, không sửa số tiền để che bước chưa hoàn tất.

## 5. Rút học phần phải khép kín cả học vụ lẫn tài chính

Sơ đồ thể hiện đường xử lý khoản học phí của một lần đăng ký. “Đúng hạn” vẫn phải có căn cứ của chính sách áp dụng; nhánh chưa đủ chứng cứ không tự trở thành quyền hoàn tiền.

```mermaid
flowchart TD
    A["Chọn đúng lần đăng ký, kỳ và chính sách"] --> B["Tính khoản CSDL 3 x 450.000 đồng"]
    B --> C["Tiếp nhận yêu cầu rút"]
    C --> D{"Đủ căn cứ rút đúng hạn?"}
    D -->|Chưa đủ| E["Chờ xác minh và giữ lý do"]
    E -->|Đã có căn cứ| D
    D -->|Đủ| F["Ghi rút, trả một chỗ và thu hồi quyền học"]
    F --> G["Điều chỉnh nghĩa vụ còn chịu về 0"]
    G --> H["Đối soát sổ thu và lịch sử hoàn"]
    H --> I{"Số cần trả tiền đã được xác định?"}
    I -->|Chưa rõ| J["Xác minh giao dịch, không tự tạo lệnh mới"]
    J --> H
    I -->|Đã rõ| K{"Có tiền cần hoàn?"}
    K -->|Không| L["Kết thúc phần giảm phải thu"]
    K -->|Có| M["Thực hiện hoặc đối soát lệnh hoàn hiện hữu"]
    M --> N["Chỉ ghi đã hoàn khi có xác nhận"]
    L --> O["Đối chiếu ba kết quả và lưu dấu vết"]
    N --> O
```


Theo ca giả lập HV-2026.1 này, rút đúng hạn đồng thời có ba kết quả cần theo dõi:

1. **Đăng ký và quyền học:** ghi nhận lần đăng ký đã rút, thu hồi quyền học của lần đăng ký đó. Không xóa lịch sử đăng ký hoặc toàn bộ hồ sơ học phần của sinh viên.
2. **Chỗ học:** trả chỗ đang được lần đăng ký xác nhận chiếm giữ. Chỉ hoàn trả một chỗ cho cùng một lần rút.
3. **Tài chính:** điều chỉnh khoản học phí theo mức 100%, đối chiếu tiền đã thu rồi thực hiện hoàn tiền nếu có số tiền cần trả lại.

Một bản ghi “đã rút” không thay thế chứng từ điều chỉnh học phí; một giao dịch “đã hoàn” cũng không chứng minh quyền học đã được thu hồi.

### Ví dụ đối chiếu sau xử lý

| Điểm kiểm tra | Dấu hiệu hoàn tất đúng |
|---|---|
| Lần đăng ký | Đã rút, còn giữ được dấu vết trước và sau xử lý |
| Quyền học | Không còn quyền học từ lần đăng ký đã rút |
| Sức chứa lớp | Chỗ đã trả được ghi nhận đúng một lần |
| Khoản phí | Có căn cứ HV-2026.1 và điều chỉnh 1.350.000 đồng |
| Thu, hoàn | Khớp số tiền đã thu; không hoàn vượt phần cần trả |
| Chứng từ | Truy ra được lần đăng ký, yêu cầu rút và giao dịch liên quan |

Trong nhánh tranh chỗ, lượt 501 của SV0241 nhận chỗ cuối rồi rút lúc 10:00; hệ thống có thể mời người chờ đầu theo quy tắc giữ 30 phút. Đây là tác động về **phân bổ chỗ**, không phải căn cứ để kết luận SV0241 đã được hoàn tiền hay SV0242 đã phát sinh khoản phí.

Tương tự, SV0242 chỉ có thể nhận lời mời trước 10:30 nếu còn đủ điều kiện. Việc đang chờ hoặc được mời không đồng nghĩa đã xác nhận học. **Thời điểm phát sinh khoản phải thu cho từng trạng thái phải được trường quy định rõ**; không tự áp dụng một quy tắc thu cho tất cả trạng thái chỉ vì chúng cùng xuất hiện trong luồng đăng ký.

Nếu xử lý tài chính chậm hơn xử lý học vụ, phải thể hiện được trạng thái “đã rút, chờ hoàn” và số tiền còn phải hoàn. Không duy trì quyền học chỉ vì giao dịch ngân hàng chưa hoàn tất trong ca đã được duyệt rút và thu hồi quyền.

## 6. Các ranh giới dễ gây tính sai

### 6.1. Chuyển lớp học phần không phải tự động nhân đôi học phí

CSDL-261-01 và một lớp CSDL khác là các lớp học phần, không mặc nhiên là hai học phần cần thanh toán riêng. Nếu chuyển lớp, cần xác định đó là chuyển của cùng lần đăng ký hay hủy lần cũ và tạo lần mới theo quy định trường.

Phải đối chiếu khoản phí cũ trước khi lập khoản mới. Bài này không cung cấp biểu phí chuyển lớp hoặc đơn giá khác cho lớp 02, nên không tính thêm các khoản đó.

### 6.2. Học lại khác thi lại, thi bù và phúc khảo

- **Học lại:** có thể tạo một lần đăng ký học mới. Có thu học phí mới hay không và mức nào phải căn cứ chính sách áp dụng cho lần đó.
- **Thi lại:** thuộc xử lý kết quả đánh giá, không tự động bằng một lần học lại 3 tín chỉ.
- **Thi bù sau hoãn được duyệt:** không được đồng nhất với thi lại hoặc tự suy ra thêm 1.350.000 đồng học phí.
- **Phúc khảo:** nếu điểm 4,8 được điều chỉnh thành 5,2 và ngưỡng đạt là 5,0 trong ca giả lập, cần cập nhật kết quả đạt và quyền học lại. Không tự động lập hoặc hoàn khoản phí học lại khi chưa có lần đăng ký và căn cứ chính sách liên quan.

Các tình huống này giúp kiểm tra đúng đối tượng tính phí. Chúng không bổ sung một biểu phí thi hoặc phúc khảo vào bài hiện tại.

### 6.3. Công nhận tín chỉ không phải chứng từ đã đóng học phí

Việc SV0242 được duyệt HP101 tương đương theo CT2025 phục vụ kiểm tra tiên quyết của CSDL. Nó không chứng minh đã trả học phí CSDL và không làm thay đổi phép tính 3 × 450.000 đồng trong ca này.

Tương tự, tín chỉ được chuyển đổi khi xét nhóm tự chọn thuộc hồ sơ hoàn thành chương trình. Không lấy số tín chỉ tích lũy hoặc số tín chỉ còn thiếu của nhóm tự chọn thay cho 3 tín chỉ tính phí CSDL.

### 6.4. Không áp dụng giá hiện tại ngược vào khoản cũ một cách âm thầm

Khoản học phí phải giữ được số tín chỉ, đơn giá và chính sách đã dùng. Nếu sau này có HV-2026.2 hoặc đơn giá mới, không tự sửa lịch sử của khoản thuộc HV-2026.1. Việc điều chỉnh hồi tố, nếu có, cần căn cứ và dấu vết riêng.

## 7. Kiểm chứng kết quả và tiêu chí nghiệm thu

| Tình huống kiểm tra | Kết quả mong đợi |
|---|---|
| Tính CSDL 3 tín chỉ, đơn giá 450.000 đồng/tín chỉ | Học phí ban đầu 1.350.000 đồng |
| Rút đúng hạn theo ca HV-2026.1 | Mức điều chỉnh 1.350.000 đồng; học phí còn phải chịu bằng 0 |
| Chưa thu tiền rồi rút đúng hạn | Không chuyển hoàn tiền chưa thu; điều chỉnh nghĩa vụ phải thu |
| Đã thu đủ, chưa hoàn rồi rút đúng hạn | Khoản phải hoàn 1.350.000 đồng; trả chỗ và thu hồi quyền học |
| Cùng yêu cầu rút được gửi lại | Không điều chỉnh thêm 1.350.000 đồng, không hoàn lần hai, không tăng chỗ trống lần hai |
| Thông báo giao dịch hoàn thành đến lặp | Chỉ ghi nhận một giao dịch hoàn; đối chiếu mã giao dịch và yêu cầu gốc |
| Chỉ có bằng chứng “chờ hoàn” | Không báo sinh viên đã nhận tiền |
| Hệ thống lưu đơn giá mới nhưng khoản gốc thuộc HV-2026.1 | Vẫn giải thích được khoản gốc từ căn cứ đã áp dụng; không âm thầm tính lại |
| Một lần thi bù được tạo | Không tự sinh thêm khoản học phí học phần 1.350.000 đồng |

Để tránh xử lý lặp, mỗi yêu cầu rút và giao dịch điều chỉnh phải truy được về đúng lần đăng ký. Khi nhận lại cùng yêu cầu, hệ thống cần trả trạng thái đã xử lý hoặc đang xử lý thay vì tạo một khoản điều chỉnh mới. Việc đối chiếu này phải bao phủ cả khoản phí, tiền hoàn, sức chứa lớp và quyền học.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhân 40 chỗ với học phí của một người | Trộn sức chứa lớp với khối lượng của lần đăng ký; khoản thu bị phóng đại | Tính đúng 3 × 450.000 cho một lần đăng ký; đối chiếu chỗ học ở bảng riêng |
| Thấy “hoàn 100%” là tạo ngay lệnh trả 1.350.000 | Chưa biết đã thu hay chưa; có thể trả tiền chưa từng thu | Đối soát số đã thu, điều chỉnh và hoàn trước đó; tách giảm phải thu khỏi chuyển trả tiền |
| Cộng giảm nghĩa vụ và hoàn tiền thành 2.700.000 quyền lợi | Hai cách xử lý cùng khoản bị hiểu như hai ưu đãi | Giữ khoản gốc 1.350.000, nghĩa vụ sau điều chỉnh 0 và số hoàn thực tế trong các trường khác nhau |
| Yêu cầu rút gửi lại làm trả thêm chỗ hoặc hoàn lần nữa | Không nhận diện cùng lần đăng ký và xử lý đã có | Truy về yêu cầu gốc, khoản và lệnh liên quan; trả trạng thái hiện hữu, không tạo tác động nghiệp vụ lần hai |
| Ghi “đã hoàn” ngay khi gửi yêu cầu cho ngân hàng | Bước gửi thành công chưa chứng minh chuyển trả đã hoàn tất | Giữ “chờ hoàn” hoặc “chờ đối soát”; chỉ ghi đã hoàn khi có xác nhận gắn đúng giao dịch |
| Chỉ điều chỉnh phí mà bỏ sót thu hồi quyền học | Công nợ đã đúng nhưng quyền học hoặc sức chứa vẫn sai | Đối chiếu đồng thời lần đăng ký đã rút, một chỗ đã trả và quyền học bị thu hồi; mở riêng đầu việc lỗi |
| Dùng phí mới, số lần thi hoặc phúc khảo để tính lại khoản CSDL cũ | Lẫn loại nghiệp vụ hoặc phiên bản chính sách; sinh khoản thu không có căn cứ | Giữ 3 tín chỉ, 450.000 đồng và HV-2026.1 của khoản gốc; thay đổi khác chỉ xử lý khi có chính sách, đối tượng và thẩm quyền rõ |

## Bài thực hành

Các bài độc lập, cùng dùng CSDL 3 tín chỉ, 450.000 đồng/tín chỉ và quy tắc rút đúng hạn hoàn 100% của HV-2026.1. Phần xác nhận thu/hoàn trong từng bài là giả định bổ sung riêng cho bài đó, không xác nhận SV0241 hoặc SV0242 trong ca A/B/C đã nộp tiền. Không cộng số tiền hay kết quả giữa các bài.

### Bài 1. Lập phiếu khi số tiền đã nộp chưa được cung cấp

Một sinh viên có lần đăng ký CSDL hợp lệ, đã được xác định rút đúng hạn; chưa có dữ kiện về số tiền đã nộp hay giao dịch hoàn. Hãy lập phiếu trả lời đủ sáu yêu cầu: khoản ban đầu và đơn vị; mức điều chỉnh theo chính sách; học phí còn chịu; cách xử lý nếu chưa nộp hoặc đã nộp đủ; thay đổi chỗ/quyền học; cách tránh tác động hai lần khi yêu cầu rút gửi lại. Chỉ rõ trường nào có thể chốt và trường nào cần xác minh tiếp, không tự đặt ngày ngân hàng trả tiền.

### Bài 2. Chưa thu tiền nhưng giao diện đề nghị chuyển hoàn

Ở hồ sơ kiểm thử độc lập T02, sổ thu đã xác nhận chưa thu khoản học phí CSDL nào và không có điều chỉnh trước. Việc rút đúng hạn đã được duyệt; một màn hình tự đề nghị “hoàn tiền 1.350.000 đồng”. Hãy lập ba số: phải thu trước rút, nghĩa vụ còn chịu sau rút, tiền cần chuyển trả; nêu quyết định đối với đề nghị trên và hai dấu hiệu cần kiểm về quyền học/chỗ học.

### Bài 3. Tiền đã thu đủ nhưng thông báo hoàn đến lặp

Hồ sơ độc lập T03 đã thu đủ 1.350.000 đồng, chưa có hoàn trước khi rút đúng hạn. Một lệnh hoàn H03 đã được tiếp nhận nhưng chưa xác nhận kết quả; cùng yêu cầu rút được gửi lại, rồi hai thông báo đều xác nhận **cùng giao dịch H03 hoàn đủ**. Hãy lập bảng kết quả ở ba mốc: khi chưa biết kết quả H03, khi nhận xác nhận đầu, khi nhận xác nhận lặp. Mỗi hàng nêu học phí còn chịu, tổng tiền đã hoàn có căn cứ, tiền còn phải hoàn và hành động; nếu số tiền chưa xác nhận thì ghi đúng tính chất chưa biết.

### Bài 4. Thiết kế đối chiếu hai lần đăng ký mà không sửa lịch sử

Bộ kiểm thử độc lập T04 có hai lần đăng ký khác nhau R04-A và R04-B của cùng một sinh viên, đều CSDL kỳ 2026-1, đều dùng 3 tín chỉ và 450.000 đồng/tín chỉ. Đây chỉ là hai nhãn kiểm thử để kiểm tra định danh, không xác lập quy tắc cho phép người học đăng ký trùng trong hệ thống thật. Chỉ R04-A có việc rút đúng hạn được duyệt; sổ thu xác nhận khoản R04-A đã nộp đủ, chưa hoàn. Khoản R04-B chưa có sự kiện điều chỉnh hoặc bằng chứng thanh toán. Trong lúc xử lý, danh mục đơn giá có bản mới nhưng không có quyết định điều chỉnh hồi tố.

Yêu cầu: thiết kế ít nhất bốn tiêu chí Given–When–Then phủ tính phí đúng, cô lập tác động giữa hai lần đăng ký, yêu cầu rút lặp và bảo toàn căn cứ giá cũ. Nêu bộ bằng chứng cần giữ để hoàn tất R04-A; không suy R04-B đã trả hoặc đã rút.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Khoản ban đầu 3 tín chỉ × 450.000 đồng/tín chỉ = 1.350.000 đồng; mức điều chỉnh theo chính sách 1.350.000; học phí còn chịu 0. Chưa nộp thì giảm phải thu và không chuyển trả; đã nộp đủ, chưa hoàn lần nào thì phải hoàn 1.350.000, còn trạng thái đã hoàn cần xác nhận giao dịch. Trả đúng một chỗ và thu hồi quyền học của lần đăng ký đã rút, giữ lịch sử. Định danh yêu cầu/lần đăng ký/khoản/lệnh hoàn để nhận lại cùng yêu cầu không làm điều chỉnh, hoàn hoặc trả chỗ lần nữa. Chưa thể chốt số đã thu, đã hoàn, tiền mặt còn phải trả hay ngày trả tiền từ đầu vào ban đầu.
2. **Bài 2:** Phải thu trước rút 1.350.000, còn chịu sau rút 0, tiền cần chuyển trả 0 vì đã xác nhận chưa thu. Từ chối việc tạo lệnh hoàn từ riêng tỷ lệ 100%, ghi điều chỉnh giảm nghĩa vụ và căn cứ rút. Kiểm quyền học từ lần đăng ký của T02 đã bị thu hồi và đúng một chỗ đã trả; cả hai dấu hiệu phải gắn với lần rút đang xét, không chỉ với mã người học.
3. **Bài 3:**

   | Mốc | Học phí còn chịu | Tiền đã hoàn có căn cứ | Tiền còn phải hoàn | Hành động |
   |---|---:|---|---|---|
   | H03 được tiếp nhận, kết quả chưa rõ | 0 | Chưa xác nhận; không suy đã hoàn hoặc thất bại | Nghĩa vụ hoàn 1.350.000 chưa được chứng minh đã tất toán; cần đối soát số thực còn lại | Tra cứu H03, không tạo lệnh mới hoặc trả thêm chỗ khi yêu cầu rút lặp |
   | Xác nhận đầu: H03 hoàn đủ | 0 | 1.350.000 | 0 | Ghi nhận đúng giao dịch H03 và đối chiếu kết quả |
   | Xác nhận lặp cùng H03 | 0 | Vẫn 1.350.000 | Vẫn 0 | Lưu dấu vết thông báo lặp, không cộng thành 2.700.000 hoặc gửi lệnh khác |

   Giữ riêng nghĩa vụ đã được điều chỉnh và kết quả giao dịch; thông báo đến muộn không phải căn cứ để trả lại lần hai.
4. **Bài 4:** Bốn tiêu chí mẫu:
   - **Given** khoản R04-A dùng 3 tín chỉ và 450.000 đồng/tín chỉ, **When** tính khoản ban đầu, **Then** lưu 1.350.000 đồng và phiên bản HV-2026.1 cùng các căn cứ, không lấy sức chứa lớp làm hệ số.
   - **Given** chỉ R04-A có rút hợp lệ, **When** xử lý điều chỉnh, **Then** R04-A còn chịu 0 và phải hoàn 1.350.000 theo sổ thu đã cho; khoản R04-B giữ nguyên nghĩa vụ ban đầu 1.350.000, không gắn trạng thái đã trả, đã rút hay hoàn tiền từ R04-A.
   - **Given** R04-A đã được xử lý và có lệnh hoàn liên kết, **When** nhận lại cùng yêu cầu, **Then** trả trạng thái hiện hữu, không thêm điều chỉnh, không tăng thêm chỗ trống, không thêm lệnh hoàn; kết quả hoàn vẫn phải đối soát lệnh gốc.
   - **Given** danh mục có giá mới nhưng khoản thuộc HV-2026.1 và chưa có căn cứ hồi tố, **When** đọc lại hoặc tiếp tục hoàn R04-A, **Then** vẫn giải thích được khoản gốc từ 3 × 450.000, không sửa lịch sử thành đơn giá mới.

   Bộ bằng chứng gồm định danh lần đăng ký và khoản, căn cứ giá/chính sách, sổ thu, việc rút đúng hạn, điều chỉnh, kết quả trả chỗ/thu hồi quyền và lệnh cùng xác nhận hoàn. Nếu hoàn chưa có xác nhận thì phần tài chính còn mở, không đánh dấu toàn bộ đã xong chỉ vì học phí còn chịu bằng 0.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số chỗ tối đa 40 không xuất hiện trong phép tính học phí cá nhân?
2. “Được hoàn 100%” khác gì với “đã nhận lại tiền”?
3. Khi chưa thu tiền, vì sao không tạo một lệnh trả 1.350.000 đồng?
4. Sau rút, nếu học phí đã được điều chỉnh nhưng sinh viên vẫn còn quyền học từ lần đăng ký đó, quy trình còn thiếu gì?
5. Vì sao không dùng số lần thi làm hệ số nhân học phí CSDL?
6. Vì sao đơn giá mới không được âm thầm thay căn cứ của khoản học phí thuộc HV-2026.1?

Một câu trả lời đạt yêu cầu phải kết nối được **căn cứ thu đúng, phép tính đúng, trạng thái thanh toán đúng và kết quả học vụ đúng**. Chỉ đưa ra số 1.350.000 đồng mà không giải thích đó là khoản phải thu, mức được hoàn hay tiền đã hoàn thì chưa đủ.

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Sức chứa mô tả số chỗ có thể phân bổ; học phí cá nhân dùng số tín chỉ của đúng lần đăng ký. Đưa 40 vào phép nhân sẽ biến khoản của một người thành tổng giả định của cả lớp mà đề không yêu cầu.
2. Tỷ lệ 100% xác định quyền điều chỉnh theo chính sách; “đã nhận lại tiền” cần bằng chứng thực hiện giao dịch. Chưa biết tình trạng thu tiền thì chưa thể suy ra tiền mặt phải trả từ tỷ lệ đó.
3. Không có tiền đã thu để trả lại. Cần giảm hoặc hủy nghĩa vụ phải thu của khoản đúng phạm vi, không tạo dòng tiền chi chỉ để thể hiện quyền được hoàn.
4. Thiếu kết quả thu hồi quyền học của lần đăng ký đã rút; còn phải kiểm chỗ đã trả đúng một lần. Điều chỉnh tài chính không tự là bằng chứng hoàn tất học vụ.
5. Lần thi không phải lần đăng ký học mới. Thi bù, thi lại và phúc khảo cần căn cứ riêng; ca chỉ giao học phí theo 3 tín chỉ CSDL, không có biểu phí theo số lần thi.
6. Khoản cũ phải tái dựng được từ giá và chính sách đã áp dụng. Giá mới chưa phải quyết định hồi tố; nếu có điều chỉnh hợp lệ thì lập dấu vết riêng thay vì sửa mất căn cứ của khoản gốc.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định đúng Trường Minh Sơn, HV-2026.1, kỳ 2026-1 và phạm vi khoản CSDL đang xét.
- [ ] Khoản phí truy được về sinh viên và lần đăng ký cụ thể, không chỉ mã học phần hoặc mã người học.
- [ ] Phép tính ghi đủ 3 tín chỉ, 450.000 đồng/tín chỉ và kết quả 1.350.000 đồng.
- [ ] Rút đúng hạn có căn cứ; không tự bổ sung ngày hạn hoặc thời gian ngân hàng xử lý chưa được giao.
- [ ] Mức điều chỉnh 1.350.000 và học phí còn chịu 0 được tách khỏi số tiền thực tế trả lại.
- [ ] Sổ thu, điều chỉnh và hoàn trước đó được đối soát trước khi chốt tiền cần chuyển trả.
- [ ] Ca chưa thu không tạo lệnh trả; ca thu đủ, chưa hoàn có nghĩa vụ hoàn đúng 1.350.000.
- [ ] Chỉ ghi đã hoàn khi có xác nhận giao dịch đúng khoản; kết quả chưa rõ phải được giữ để đối soát.
- [ ] Cùng yêu cầu hoặc thông báo lặp không làm thu, điều chỉnh, hoàn hay trả chỗ lần hai.
- [ ] Đăng ký đã rút, một chỗ đã trả và quyền học bị thu hồi đều có kết quả riêng để kiểm tra.
- [ ] Ca tranh chỗ, công nhận tiên quyết và trùng lịch không bị dùng làm bằng chứng đã đóng học phí.
- [ ] Khoản gốc giữ được giá và phiên bản chính sách; không tự thêm phí thi, phúc khảo hoặc sửa hồi tố.

## Tài liệu tham khảo

Các nguồn dùng để tra cứu căn cứ và mô hình truy vết, không xác lập đơn giá 450.000 đồng hay quyền hoàn 100% của Minh Sơn thành quy định pháp luật. Khi áp dụng thật, kiểm tra văn bản sửa đổi/thay thế, điều khoản chuyển tiếp và quy chế tài chính, học vụ của đúng cơ sở tại thời điểm liên quan.

1. **Chính phủ, Nghị định 238/2025/NĐ-CP về chính sách học phí và các chính sách miễn, giảm, hỗ trợ trong giáo dục, đào tạo.** Tra khung khoản thu và chính sách hỗ trợ để phân biệt căn cứ thu có thẩm quyền với đơn giá giả định trong bài; không suy từ tên văn bản ra một tỷ lệ hoàn chung cho mọi trường. [Bản đăng Công báo chính thức](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2025-nd-cp-46152.htm).
2. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đào tạo và trách nhiệm cụ thể hóa quy định của cơ sở để đối chiếu rút đăng ký, kết quả học tập và hồ sơ cần giữ; tỷ lệ hoàn và mốc rút trong bài vẫn là giả định HV-2026.1. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra nguồn gốc dữ liệu, hoạt động xử lý, chủ thể chịu trách nhiệm và quan hệ phiên bản để thiết kế đường đối chiếu khoản gốc, điều chỉnh và hoàn tiền; đây là mô hình tham khảo truy vết, không thay quy định kế toán hay học phí. [Tài liệu W3C chính thức](https://www.w3.org/TR/prov-overview/).

