# Rút CSDL trước hạn và đối soát hoàn phí, trả chỗ, quyền vào lớp

> **Trọng tâm bài học:** Đối soát một quyết định rút CSDL đúng hạn bằng kết quả riêng ở đăng ký, học phí, chỗ học và quyền tham gia lớp. **Nguyên tắc cốt lõi:** Chỉ ghi hoàn tất từng phần khi có bằng chứng tương ứng, không biến quyền được hoàn tiền thành giao dịch đã chi hoặc xử lý lặp thành một lần trả chỗ và hoàn phí mới.

## Mục tiêu học tập

Trong nghiệp vụ quản lý đào tạo, một lần rút học phần không chỉ làm biến mất một dòng khỏi thời khóa biểu. Quyết định đó phải khớp ở hồ sơ đăng ký, học phí, sức chứa lớp và quyền tham gia học tập. Bài này thuộc mạch **Thực hành xuyên suốt** của module **BUSINESS_DOMAIN_EDUCATION**, tập trung vào điểm nối giữa học vụ, tài chính và tổ chức lớp.

Sau bài này, người học cần có thể:

- Xác định đúng lần đăng ký bị rút mà không xóa lịch sử học tập.
- Tính số tiền được hoàn theo chính sách áp dụng, phân biệt khoản phải hoàn với tiền đã chuyển.
- Đối soát việc trả đúng một chỗ và thu hồi đúng quyền học.
- Phát hiện trạng thái lệch giữa các bộ phận và xác định việc cần xử lý tiếp.
- Nêu tiêu chí nghiệm thu cho thao tác lặp, xử lý trễ và dữ liệu chưa đủ.

Không nhắc lại kỹ thuật BA cơ bản đã có trong BUSINESS_ANALYSIS. Trọng tâm là ý nghĩa nghiệp vụ của từng thay đổi trong chuỗi quản lý đào tạo.

> Mọi dữ kiện dưới đây là tình huống giả lập tại **Trường Minh Sơn**, chính sách **HV-2026.1**, kỳ **2026-1**, múi giờ **UTC+7**. Không coi quy tắc hoàn phí này là quy định chung của mọi cơ sở đào tạo.

## 2. Đề bài: một ca học vụ độc lập

### 2.1. Dữ kiện được sử dụng

Mã tình huống thực hành là **hoc-phan-csdl**. Trong bài này, chỉ xét nhánh **rút CSDL đúng hạn**:

| Nội dung | Dữ kiện |
|---|---|
| Cơ sở đào tạo | Trường Minh Sơn |
| Chính sách của ca | HV-2026.1 |
| Kỳ học | 2026-1 |
| Múi giờ dùng để diễn giải thời điểm | UTC+7 |
| Học phần | CSDL |
| Số tín chỉ tính học phí | 3 tín chỉ |
| Đơn giá của ca | 450.000đ/tín chỉ |
| Điều kiện đã được xác lập | Lần đăng ký được rút đúng hạn |
| Tỷ lệ hoàn phí | 100% |
| Kết quả tiền của ca cần đối soát | Hoàn 1.350.000đ |
| Hệ quả học vụ | Trả chỗ, thu hồi quyền học của lần đăng ký bị rút |

Đây là **ca học vụ riêng**, không nối tiếp các ca tranh suất cuối hoặc mời danh sách chờ. Không lấy số 39/40 của một ca khác làm số chỗ trước khi rút trong ca này. Cũng không tự gán sinh viên, thứ tự đăng ký hay người được mời tiếp theo khi đề chưa chỉ định.

Đề không cung cấp mã lần đăng ký cụ thể, mã chứng từ thu, chứng từ hoàn hoặc thời điểm chốt hạn bằng ngày giờ. Vì vậy:

- Dùng kết luận **đã rút đúng hạn** để giải ca, không tự đặt một hạn rút.
- Nêu những bằng chứng phải có khi vận hành thật, không bịa mã chứng từ hoặc kết luận tiền đã về tài khoản.
- Gọi đối tượng cần xử lý là **lần đăng ký CSDL đang xét**. Khi làm thật, phải thay bằng định danh duy nhất đã xác minh.
- Chỉ xét hệ quả của một lần đăng ký đang chiếm một chỗ được xác nhận. Nếu dữ liệu thực tế cho thấy nó chưa từng chiếm chỗ, phải dừng việc giảm số chỗ xác nhận để làm rõ, không áp dụng máy móc.

### 2.2. Không nhầm các đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong bài | Sai lầm cần tránh |
|---|---|---|
| Học phần | CSDL là đơn vị kiến thức, ở ca này có 3 tín chỉ | Xóa học phần khỏi danh mục khi một người rút |
| Lớp học phần | Một lớp cụ thể mở cho CSDL trong một kỳ | Thu hồi quyền ở mọi lớp CSDL thay vì lớp của lần đăng ký bị rút |
| Kỳ học | 2026-1 là phạm vi thời gian đào tạo | Dùng hạn rút của kỳ khác |
| Lần đăng ký | Quan hệ có lịch sử giữa sinh viên và lớp học phần | Xóa bản ghi rồi không còn dấu vết hoàn phí, trả chỗ |
| Lần thi | Một sự kiện đánh giá có quy định riêng | Tự ghi nhận rút học phần là trượt hoặc đã tiêu một lần thi |
| Chương trình theo khóa | Căn cứ kiểm tra yêu cầu tích lũy và điều kiện học khi cần | Coi hoàn tiền là đã được công nhận tín chỉ |

Nếu lớp liên quan được xác định là **CSDL-261-01**, mọi đối soát phải bám vào lớp đó và đúng lần đăng ký ở kỳ 2026-1. Không dùng mã học phần CSDL đơn lẻ làm khóa xác định giao dịch rút.

### 2.3. Yêu cầu người học thực hiện trước khi xem đáp án

1. Tính học phí của lần đăng ký, tỷ lệ hoàn và số tiền cần đối soát.
2. Lập bảng trước/sau cho bốn miền: đăng ký, học phí, chỗ học, quyền vào lớp.
3. Phân biệt các mốc: tiếp nhận yêu cầu, rút có hiệu lực, xác lập khoản hoàn, thực chi hoàn tiền.
4. Đề xuất bằng chứng cần thu thập để kết luận từng miền đã xử lý xong.
5. Nêu cách xử lý khi học vụ đã rút nhưng LMS còn cho vào lớp, hoặc tài chính chưa có chứng từ hoàn.
6. Viết ít nhất năm tiêu chí nghiệm thu, trong đó có thao tác gửi lại cùng yêu cầu.

Không cần vẽ lại toàn bộ quy trình tuyển sinh đến tốt nghiệp. Sản phẩm cần là một quyết định rút học phần có thể kiểm chứng xuyên các bộ phận.

---

## 3. Tự đối chiếu: quyết định rút dựa trên căn cứ nào?

### 3.1. Kiểm tra đúng phạm vi trước khi cho hiệu lực

Khi triển khai thực tế, hồ sơ quyết định cần nối được:

**Sinh viên → lần đăng ký → lớp học phần → học phần → kỳ học → cơ sở đào tạo → phiên bản chính sách.**

Tối thiểu phải xác minh:

- Người yêu cầu và thẩm quyền phê duyệt nếu quy trình có bước duyệt.
- Lần đăng ký còn hiệu lực, thuộc đúng sinh viên và đúng lớp.
- Mốc thời gian nào được chính sách dùng để xét hạn: thời điểm nộp hợp lệ hay thời điểm phê duyệt.
- Hạn rút, múi giờ và cách xử lý đúng tại biên được quy định ở phiên bản áp dụng.
- Đơn giá, số tín chỉ và tỷ lệ hoàn dành cho chính lần đăng ký đó.
- Tình trạng thu tiền, điều chỉnh, hoàn trước đó để tránh hoàn lặp.

Trong ca này, kết luận **đúng hạn** đã là dữ kiện. Không đổi kết luận chỉ vì tài chính xử lý sau hạn. Ngược lại, không mặc định thời điểm sinh viên nhấn nút trên thiết bị là thời điểm nộp hợp lệ.

Nếu bài toán mở rộng sang thời điểm đúng bằng hạn chót, phải đọc quy tắc bao gồm hay không bao gồm thời điểm biên. HV-2026.1 trong dữ kiện bài này chưa cho chi tiết đó, nên không suy ra câu trả lời cho một ca sát biên khác.

### 3.2. Tiếp nhận yêu cầu khác với rút có hiệu lực

Một yêu cầu mới gửi có thể còn chờ xác minh. Chưa có quyết định rút có hiệu lực thì không tự giảm số đăng ký xác nhận hoặc tắt quyền học.

Khi quyết định rút đã có hiệu lực:

- Lần đăng ký chuyển sang trạng thái rút có lưu thời điểm và căn cứ.
- Chỗ do lần đăng ký đó chiếm được giải phóng đúng một lần.
- Quyền tham gia lớp theo lần đăng ký đó phải được thu hồi.
- Nghĩa vụ tài chính và khoản hoàn được xác lập theo chính sách, sau đó theo dõi thực chi.

Các việc sau hiệu lực có thể được những bộ phận khác nhau xử lý. Bởi vậy, trạng thái tổng không nên chỉ là một chữ “xong” che mất việc chưa làm. Ví dụ hợp lệ: **đã rút; đã trả chỗ; đã thu hồi quyền; hoàn tiền đang đối soát**.

Không kéo dài quyền học chỉ vì tiền hoàn chưa được chuyển. Cũng không cần giữ chỗ của người đã rút để chờ kế toán chi tiền.

### Sơ đồ xử lý và điểm kiểm soát xuyên bộ phận

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và chọn đúng lần đăng ký"] --> B["Xác minh chính sách, thời hạn và căn cứ"]
    B --> C{"Đã có quyết định rút hợp lệ?"}
    C -->|Chưa| D["Giữ phần đang chờ, không tự trả chỗ hoặc tắt quyền"]
    D -->|Có căn cứ mới| B
    C -->|Có| E["Ghi rút có hiệu lực và giữ lịch sử"]
    E --> F["Ghi trả đúng chỗ đang chiếm, không đổi sức chứa"]
    E --> G["Thu hồi quyền phát sinh từ lần đăng ký đã rút"]
    E --> H["Điều chỉnh học phí và đối soát khoản hoàn"]
    H --> I{"Thu, hoàn trước và căn cứ chi đã khớp?"}
    I -->|Chưa| J["Giao tài chính làm rõ, không tạo khoản chi lặp"]
    J -->|Đã đối soát| H
    I -->|Đã khớp| K["Theo dõi lệnh chi và bằng chứng thành công"]
    F --> L["Đối chiếu học vụ, chỗ, quyền và tiền theo cùng hồ sơ"]
    G --> L
    K --> L
    L --> M{"Các phần phải xử lý đã có bằng chứng hoàn tất?"}
    M -->|Chưa| N["Giữ hồ sơ mở, nêu người xử lý và bằng chứng thiếu"]
    N -->|Có cập nhật| L
    M -->|Đã đủ| O["Đóng đối soát, giữ lịch sử và chống xử lý lại"]
```

Các nhánh sau quyết định có thể hoàn tất khác thời điểm. Sơ đồ không yêu cầu chờ tiền về rồi mới thu hồi quyền học, cũng không cho phép ghi “đã hoàn” chỉ vì nhánh học vụ đã xong.

## 4. Tự đối chiếu: tính và đối soát hoàn phí

### 4.1. Kết quả số học

```text
Học phí CSDL       = 3 tín chỉ × 450.000đ/tín chỉ
                    = 1.350.000đ

Mức hoàn đúng hạn  = 1.350.000đ × 100%
                    = 1.350.000đ

Phần học phí còn lại của lần đăng ký sau điều chỉnh
                    = 1.350.000đ − 1.350.000đ
                    = 0đ
```

Kết quả phải giữ đúng đơn vị. **3 tín chỉ** là khối lượng học phần để tính học phí trong ca này, không phải ba khoản phí cố định; **100%** áp dụng cho 1.350.000đ của lần đăng ký đang xét.

Không cộng phí khác, khấu trừ, phạt hay chuyển sang dư nợ môn khác khi đề chưa có chính sách hoặc chấp thuận tương ứng. Không dùng đơn giá của kỳ khác chỉ vì việc chi hoàn diễn ra muộn hơn.

### 4.2. Ba câu hỏi tiền khác nhau

| Câu hỏi | Kết luận có thể đưa ra trong ca |
|---|---|
| Theo chính sách, phải hoàn bao nhiêu? | 1.350.000đ |
| Đã có căn cứ thu và các điều chỉnh liên quan chưa? | Phải kiểm tra chứng từ; đề không cung cấp mã hoặc trạng thái chứng từ |
| Đã thực chi thành công chưa? | Chưa thể kết luận từ đề; cần bằng chứng chi và kết quả đối soát |

**“Được hoàn 100%” không phải “đã nhận tiền”.** Một thông báo chấp nhận rút hoặc một lệnh hoàn được tạo chưa chứng minh thanh toán đã thành công.

Số phải hoàn 1.350.000đ là kết quả cho trước cần bảo toàn của ca. Khi đối chiếu vận hành, nếu không tìm thấy khoản thu đủ hoặc thấy đã có khoản hoàn liên quan, phải đưa hồ sơ vào diện làm rõ. Không tự sửa số tiền của ca và cũng không chi thêm để làm cho bảng trông khớp.

### 4.3. Không trừ tiền hai lần

Đối soát phải tách **nghĩa vụ học phí** khỏi **dòng tiền**:

| Góc nhìn | Biến động cần thể hiện | Khi nào được xác nhận |
|---|---|---|
| Nghĩa vụ học phí | Phát sinh 1.350.000đ, điều chỉnh giảm 1.350.000đ, còn 0đ cho lần đăng ký này | Khi quyết định và điều chỉnh hợp lệ đã được ghi nhận |
| Khoản phải hoàn | Xác lập 1.350.000đ theo ca, theo dõi phần còn phải xử lý | Khi có căn cứ chính sách và đã đối chiếu khoản thu liên quan |
| Dòng tiền | Thu và chi hoàn là các giao dịch riêng, nối về cùng lần đăng ký | Thu hoặc chi chỉ được coi là thành công khi có bằng chứng tương ứng |

Với hồ sơ đã chứng minh thu đủ 1.350.000đ, chưa từng hoàn và sau đó hoàn đủ thành công, dòng tiền ròng của riêng ca là:

```text
Đã thu 1.350.000đ − đã hoàn thành công 1.350.000đ = 0đ
```

Đây là phép kiểm tra khi **đã có đủ chứng từ**, không phải khẳng định ca đã thực chi. Không lấy “điều chỉnh giảm học phí” làm bằng chứng đã chuyển tiền, rồi lại tính thêm lần giảm đó vào dòng tiền. Cách ghi sổ kế toán chi tiết phải theo quy trình của Trường Minh Sơn; bài này chỉ yêu cầu các số nghiệp vụ đối chiếu được.

## 5. Tự đối chiếu: trả chỗ và quyền học

### 5.1. Trả một chỗ không đồng nghĩa luôn thấy số chỗ trống tăng một

Gọi **N** là số lần đăng ký xác nhận đang chiếm chỗ ngay trước quyết định rút, đã bao gồm lần đăng ký đang xét:

```text
Sau riêng tác động của việc rút:
Số chỗ xác nhận = N − 1
Sức chứa thiết kế của lớp = không đổi
```

Phải có bằng chứng lần đăng ký đã chiếm chỗ thì mới giảm một. Không giảm tiếp khi cùng quyết định được xử lý lại.

Số chỗ trống nhìn trên màn hình có thể không tăng nếu chỗ vừa được giải phóng đã được giữ để mời danh sách chờ hoặc được một đăng ký hợp lệ khác nhận. Vì vậy, cần đối chiếu **biến động do quyết định rút**, các giữ chỗ còn hiệu lực và những đăng ký mới, thay vì chỉ so hai con số tổng.

Ca này không cung cấp người chờ hay lượt mời. Không tự chuyển chỗ cho một sinh viên cụ thể, không nhập số liệu tranh suất cuối vào ca này. Nếu có quy trình danh sách chờ ở thực tế, việc mời và nhận chỗ phải theo chính sách riêng; rút học phần không tự xác nhận người tiếp theo.

### 5.2. Thu hồi đúng quyền tham gia lớp

Quyền phải thu hồi là quyền phát sinh từ **lần đăng ký đã rút**, chẳng hạn:

- Tham gia lớp và các buổi học của lớp đó với tư cách người đang học.
- Truy cập hoạt động dành riêng cho người đang đăng ký, nộp bài mới hoặc vào đánh giá theo lớp.
- Xuất hiện trong danh sách học viên còn hiệu lực để điểm danh, giao bài và tổ chức thi.

Không xóa tài khoản sinh viên. Không thu hồi quyền ở lớp khác hoặc một lần đăng ký CSDL khác còn hợp lệ. Nếu cùng tài nguyên được cấp quyền qua nhiều quan hệ, cần kiểm tra nguồn quyền còn hiệu lực thay vì tắt toàn bộ tài nguyên.

Lịch sử đăng ký, quyết định rút, chứng từ và nhật ký xử lý vẫn phải được lưu theo chính sách lưu trữ và phân quyền. Việc sinh viên còn xem được lịch sử hoặc chứng từ không đồng nghĩa họ còn quyền học. Ngược lại, chỉ ẩn lớp khỏi trang chủ nhưng vẫn cho mở đường dẫn nộp bài hoặc vào buổi học thì chưa chứng minh đã thu hồi quyền.

### 5.3. Không tạo hệ quả học vụ ngoài phạm vi

Rút đúng hạn trong ca này không phải kết quả thi:

- Không tự sinh điểm 0 hoặc kết luận trượt.
- Không tự tiêu một lần thi.
- Không tự tạo tín chỉ tích lũy từ số tiền đã thu hoặc số tiền đã hoàn.
- Không xóa kết quả hợp lệ của lần học khác.
- Nếu cần đăng ký lại, đó là lần đăng ký mới và phải kiểm tra chương trình theo khóa, tiên quyết, lịch, chỗ và chính sách áp dụng tại lần nộp mới.

Nếu dữ liệu thật đã có lần thi hoặc điểm, phải kiểm tra chính sách xử lý kết quả tương ứng trước khi thay đổi chúng. Đề không cho một lần thi như vậy nên không tự thêm nghiệp vụ hủy điểm. Quy định thi bù, thi lại hay phúc khảo không được dùng thay quy định rút học phần.

## 6. Sản phẩm mẫu: hồ sơ đối soát rút đúng hạn đầu-cuối

### 6.1. Bảng kết quả kỳ vọng

| Miền | Trước khi rút có hiệu lực | Sau khi xử lý đúng | Bằng chứng cần có |
|---|---|---|---|
| Đăng ký | Lần đăng ký xác nhận, còn hiệu lực | Đã rút; giữ lịch sử và căn cứ đúng hạn | Định danh lần đăng ký, quyết định, thời điểm hiệu lực, HV-2026.1 |
| Học phí | Khoản học phí CSDL cần đối chiếu | Điều chỉnh về 0đ cho lần đăng ký; khoản hoàn 1.350.000đ được theo dõi riêng | Căn cứ tính tiền, khoản thu, điều chỉnh, hồ sơ hoàn |
| Chỗ học | Lần đăng ký đang chiếm một chỗ | Giải phóng đúng một chỗ, không đổi sức chứa | Lịch sử chiếm/trả chỗ và biến động khác có liên quan |
| Quyền học | Có quyền qua lần đăng ký này | Không còn quyền tham gia qua quan hệ đã rút | Kết quả thu hồi ở hệ thống học và kiểm tra quyền thực tế |
| Chi hoàn | Chưa đủ dữ liệu để khẳng định | Chỉ đánh dấu đã hoàn khi thực chi được xác nhận | Mã giao dịch/chứng từ hoàn và kết quả đối soát |

Bảng này không phải yêu cầu thêm một bộ phận mới. Dòng chi hoàn được tách ra để không đánh đồng quyết định giảm phí với việc tiền đã chuyển.

### 6.2. Thông tin tối thiểu của một bản đối soát

Một bản đối soát đủ dùng cần liên kết được:

- Trường Minh Sơn, kỳ 2026-1, phiên bản HV-2026.1.
- Sinh viên, học phần, lớp học phần và định danh lần đăng ký.
- Yêu cầu rút, quyết định có hiệu lực và căn cứ xác nhận đúng hạn.
- Số tiền 1.350.000đ, phép tính, khoản thu và các điều chỉnh/hoàn có liên quan.
- Sự kiện trả chỗ của đúng lớp.
- Kết quả thu hồi quyền ở nơi tổ chức học và đánh giá.
- Trạng thái chưa xong, bộ phận chịu trách nhiệm và bằng chứng còn thiếu.

Không dùng riêng họ tên sinh viên, tên môn hoặc số tiền làm dấu nối giữa các hồ sơ. Một sinh viên có thể học lại CSDL; hai lần học có thể cùng số tiền nhưng không cùng lần đăng ký.

### 6.3. Phiếu đầu ra hoàn chỉnh và điều kiện đóng hồ sơ

Phiếu học tập **RT-CS-DH-01** tổng hợp đúng nhánh học vụ riêng của hoc-phan-csdl; đây là mã phiếu minh họa, không phải mã quyết định, lần đăng ký hoặc chứng từ thật. Đầu vào chỉ khẳng định rút đúng hạn, 3 tín chỉ và giá 450.000đ/tín chỉ. Không lấy SV0241, SV0242, số 39/40 hoặc giờ 10:00 của ca A để bổ sung vào hồ sơ này.

| Thành phần RT-CS-DH-01 | Đầu ra được phép ghi từ dữ kiện |
|---|---|
| Phạm vi | Trường Minh Sơn; HV-2026.1; kỳ 2026-1; UTC+7; CSDL, 3 tín chỉ |
| Đối tượng phải xác minh khi vận hành | Đúng người học, lần đăng ký và lớp thực tế; đề chưa cung cấp định danh để kết luận đã xử lý trên hệ thống |
| Kết quả chính sách và phép tính | Rút đúng hạn; học phí 3 × 450.000 = 1.350.000đ; hoàn 100% = 1.350.000đ |
| Nghĩa vụ học phí sau điều chỉnh hợp lệ | Còn 0đ của riêng lần đăng ký; không chuyển số tiền này thành tín chỉ hay điểm |
| Khoản hoàn phải theo dõi | 1.350.000đ; chứng từ thu, hoàn trước và kết quả thực chi còn cần đối soát |
| Tác động chỗ kỳ vọng | Giải phóng đúng một chỗ đã được lần đăng ký này chiếm; không đổi sức chứa; không tự xác nhận người chờ |
| Tác động quyền kỳ vọng | Thu hồi quyền tham gia qua quan hệ đã rút; giữ quyền từ quan hệ còn hợp lệ khác và quyền xem lịch sử được phép |
| Kết luận tại mức dữ kiện đề | Xác định được kết quả nghiệp vụ cần đạt; chưa có chứng cứ để báo đã trả tiền hoặc toàn hồ sơ đã hoàn tất |
| Phần cần bàn giao | Học vụ xác minh hiệu lực và định danh; tài chính đối soát thu/hoàn; bộ phận tổ chức lớp kiểm chứng trả chỗ và quyền, mỗi phần có người xử lý theo phân công |
| Điều kiện chống lặp | Mọi cập nhật cùng dẫn về đúng quyết định/lần đăng ký; nhận lại thông báo không sinh thêm khoản hoàn hoặc lần trả chỗ |

**Diễn tiến đầu-cuối có điều kiện.** Chuyên viên tiếp nhận hồ sơ, xác minh định danh và căn cứ đúng hạn rồi theo dõi các nhánh ở sơ đồ. Nếu thực tế đã chứng minh thu đủ 1.350.000đ, chưa có khoản hoàn trước và điều chỉnh giảm hợp lệ, tài chính mới tiến hành bước chi được phân quyền; chỉ sau bằng chứng chi đủ thành công mới ghi còn phải hoàn 0đ và dòng tiền ròng 0đ. Nếu đồng thời học vụ đã xác nhận rút, chỗ đã trả một lần và quyền học đã được kiểm chứng thu hồi thì phiếu có thể chuyển sang hoàn tất. Đây là **nhánh giả định đủ chứng cứ để giải thích cách kết thúc**, không khẳng định những chứng từ đó đã xuất hiện trong đề.

Ba lựa chọn thiết kế cần bảo vệ:

1. **Tách kết quả chính sách, nghĩa vụ và giao dịch tiền.** Cùng số 1.350.000đ nhưng ba ý nghĩa khác nhau; tách riêng mới phát hiện được tiền chờ chi mà không giữ lại chỗ hoặc báo sai sinh viên đã nhận.
2. **Dùng đúng lần đăng ký và nguồn quyền.** Một người có thể có lần học khác hoặc quyền hợp lệ khác; nối theo quan hệ giúp thu hồi đúng phạm vi, không xóa học phần, tài khoản hoặc lịch sử.
3. **Giữ trạng thái và bằng chứng theo từng phần.** “Đã gửi yêu cầu” khác “đã có tác động”; bản đối soát chỉ đóng khi phần phải hoàn tất đã được chứng minh và xử lý lặp không phát sinh tác động lần hai.

**Nhánh ngoại lệ.** Nếu chi hoàn thành công nhưng cập nhật nội bộ bị chậm, gắn lại bằng chứng của giao dịch có thật, không chi thêm 1.350.000đ. Nếu LMS vẫn cho tham gia lớp, giữ hồ sơ quyền chưa hoàn tất và giao xử lý dù tài chính đã xong. Nếu không xác minh được lần đăng ký từng chiếm chỗ hoặc thiếu chứng từ thu, chuyển đúng phần sang làm rõ, không tự giảm thêm một chỗ hoặc giả lập giao dịch; không lấy trường hợp thiếu chứng cứ để thay dữ kiện số tiền của đề.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đóng hồ sơ khi đã rút nhưng người học vẫn ở danh sách lớp đang học | Chỉ nhìn trạng thái học vụ, bỏ sót đồng bộ; người đã rút vẫn được điểm danh hoặc giao bài | Kiểm tra đúng lần đăng ký, thu hồi quyền còn sót và kiểm chứng danh sách thực tế trước đóng phần quyền |
| Khôi phục chỗ hoặc giữ quyền chỉ vì khoản hoàn đang chờ chi | Nhầm tiến độ tài chính với hiệu lực rút, làm người đã rút tiếp tục chiếm chỗ hoặc tham gia | Giữ kết quả rút và chỗ đã trả; theo dõi riêng khoản hoàn đang chờ, không đảo học vụ để làm nhãn “xong” đồng loạt |
| Báo “đã hoàn tiền” khi mới tạo lệnh | Lệnh chỉ chứng minh yêu cầu chi; có thể sinh thông báo sai hoặc chi trùng khi kết quả chưa rõ | Giữ chờ xác minh, đối chiếu kết quả giao dịch trước khi thử lại và chỉ ghi thành công khi có bằng chứng |
| Tạo khoản chi mới vì hoàn đã thành công nhưng hồ sơ vẫn chờ | Cập nhật trạng thái chậm bị hiểu thành chưa trả tiền, dẫn tới hoàn hai lần | Tra giao dịch hiện hữu theo cùng khoản hoàn, gắn bằng chứng và sửa trạng thái; không tạo lần chi thứ hai |
| Coi điều chỉnh giảm học phí là chứng từ thu hoặc chứng từ chi | Lẫn nghĩa vụ với dòng tiền, có thể chi không có căn cứ hoặc trừ tiền hai lần | Giữ riêng bảng nghĩa vụ, khoản phải hoàn và giao dịch; thiếu chứng từ thì làm rõ, không giả lập |
| Giảm thêm một chỗ khi nhận lại cùng yêu cầu rút | Thiếu đối soát định danh quyết định và tác động đã ghi, tạo chỗ trống ảo | Nhận diện cùng quyết định/lần đăng ký, trả kết quả cũ; chỉ một lần trả chỗ và một nghĩa vụ hoàn |
| Cho bản tin cấp quyền cũ thắng trạng thái đã rút | Dùng thứ tự nhận thông báo thay hiệu lực nghiệp vụ, vô tình mở lại hoạt động lớp | Đối chiếu trạng thái và phiên bản hiệu lực của đúng quan hệ; giữ kết quả thu hồi, lưu bản tin cũ để giải trình |
| Đổi bản ghi đã rút trở lại đang học khi người học đăng ký mới | Xóa ranh giới hai lần đăng ký, làm mất căn cứ phí và né kiểm tra điều kiện lần mới | Giữ lịch sử cũ; xét lần đăng ký mới theo chương trình, tiên quyết, lịch, chỗ và chính sách tại thời điểm mới |

Đơn vị chịu trách nhiệm phải rõ: học vụ xác nhận quyết định, tài chính đối soát và xử lý khoản hoàn, bộ phận tổ chức lớp/quản trị học tập xử lý danh sách và quyền học. Tên chức danh cụ thể theo tổ chức của Trường Minh Sơn, không cần mặc định cả ba việc do một người thực hiện.

Nếu thu hồi tự động lỗi, cần ghi nhận việc chưa hoàn tất và xử lý theo quy trình vận hành được phép. Không đóng hồ sơ chỉ vì đã gửi yêu cầu sang hệ thống học tập.

## 8. Tiêu chí nghiệm thu và bộ kiểm tra

### 8.1. Các kiểm tra chính

| Mã | Tình huống | Kết quả cần kiểm chứng |
|---|---|---|
| RT-01 | Quyết định rút đúng hạn hợp lệ | Đúng lần đăng ký chuyển sang đã rút, có căn cứ và thời điểm |
| RT-02 | Tính hoàn theo dữ kiện | 3 × 450.000đ × 100% = 1.350.000đ; không thêm khoản khấu trừ |
| RT-03 | Lần đăng ký đang chiếm một chỗ | Tác động của quyết định là giải phóng đúng một chỗ; sức chứa không đổi |
| RT-04 | Cùng quyết định được xử lý hai lần | Chỉ một lần trả chỗ, một nghĩa vụ hoàn; không nhân đôi tiền |
| RT-05 | Học vụ xong, chi hoàn chưa xác nhận | Hiển thị rõ phần tài chính đang chờ; không báo đã nhận tiền |
| RT-06 | Lớp đã bị ẩn nhưng đường dẫn hoạt động còn mở | Chưa đạt; cần kiểm tra và thu hồi quyền tham gia còn hiệu lực |
| RT-07 | Sinh viên có lớp khác hoặc lần đăng ký khác | Các quan hệ hợp lệ khác không bị thay đổi |
| RT-08 | Đã có chứng từ hoàn thành công | Gắn đúng khoản hoàn và chốt trạng thái; không tạo giao dịch mới khi đối soát lại |
| RT-09 | Không tìm thấy chứng từ thu tương ứng | Chặn kết luận thực chi hoàn tất, chuyển làm rõ; không bịa dữ liệu |
| RT-10 | Chỗ trả ra được giữ hoặc nhận hợp lệ ngay sau đó | Đối soát được các biến động; không kết luận thất bại chỉ vì chỗ trống vẫn bằng cũ |
| RT-11 | Bản tin quyền học cũ đến muộn | Lần đăng ký đã rút vẫn không có quyền tham gia học |
| RT-12 | Đối chiếu lịch sử học tập | Còn lịch sử rút; không tự sinh điểm trượt, lần thi hoặc tín chỉ tích lũy |

Các biến thể trên là kiểm tra độc lập của cùng quy tắc, không cộng dồn thành nhiều lần rút hoặc nhiều lần hoàn cho một người.

### 8.2. Kiểm tra biên cần tách khỏi kết luận của ca

Để mở rộng bộ kiểm tra, người học có thể đề xuất yêu cầu vào đúng hạn chót, sau hạn chót hoặc yêu cầu đang chờ duyệt. Tuy nhiên, kết quả của chúng cần quy định thời điểm xét và cách bao gồm biên từ chính sách.

Không gán tỷ lệ hoàn 100% cho biến thể sau hạn chỉ vì ca chính được hoàn 100%. Nếu chưa có dữ kiện chính sách, ghi **cần làm rõ**, không tự chọn 0%, 50% hoặc mức phạt.

### 8.3. Khi nào được nói hoàn tất?

Nên phân biệt:

- **Hoàn tất học vụ:** quyết định rút có hiệu lực; trả chỗ và thu hồi quyền được kiểm chứng.
- **Hoàn tất tài chính:** điều chỉnh học phí, đối chiếu thu và hoàn, xác nhận thực chi đã khớp.
- **Hoàn tất toàn hồ sơ:** các phần phải xử lý đều xong, không còn chênh lệch chưa có người chịu trách nhiệm.

Với đề bài hiện có, có thể kết luận số tiền phải hoàn là **1.350.000đ** và mô tả chính xác hệ quả cần đạt. Chưa thể kết luận một khoản chuyển tiền thực tế đã thành công vì chưa có chứng từ.

## Bài thực hành

Bốn bài sau độc lập, không nối tiếp ca A/B/C. Các nhãn BT1–BT4 chỉ phân biệt bộ kiểm thử, không phải định danh người học hay chứng từ có thật. Mỗi bài dùng Trường Minh Sơn, kỳ 2026-1, HV-2026.1; dữ kiện vận hành bổ sung được nêu riêng và không làm thay đổi phần chưa biết của ca chính.

### Bài 1. Tính đúng phần phải hoàn mà không báo đã trả tiền

BT1: lần đăng ký CSDL đang chiếm một chỗ, đã được xác nhận rút đúng hạn. Học phần 3 tín chỉ, đơn giá 450.000đ/tín chỉ, hoàn 100%. Hệ thống học vụ đã ghi quyết định có hiệu lực và tài chính đã ghi điều chỉnh giảm học phí hợp lệ; đề không cung cấp chứng từ thu, hoàn trước hoặc kết quả chi. Không có dữ kiện về người trong danh sách chờ.

Yêu cầu: xuất học phí gốc, khoản giảm, học phí còn lại và khoản hoàn theo chính sách; nêu chính xác điều đã biết về chỗ và quyền, việc chưa thể kết luận về dòng tiền và ba bằng chứng cần bổ sung trước khi báo hoàn tất toàn hồ sơ. Không tự lấy 39/40 hay giờ rút 10:00.

### Bài 2. Nhận lại kết quả hoàn thành công

BT2: ca độc lập có cùng số tiền hoàn theo chính sách 1.350.000đ. Tài chính đã đối chiếu chứng từ thu đủ, không có hoàn trước; ngân hàng xác nhận giao dịch hoàn của đúng khoản đã thành công đủ 1.350.000đ. Hồ sơ nội bộ vẫn ghi chờ do cập nhật bị gián đoạn. Bản tin xác nhận đó đến hai lần; cả hai cùng định danh giao dịch và quyết định. Chỗ đã trả đúng một lần, thu hồi quyền đã được kiểm chứng.

Yêu cầu: lập kết quả tiền ròng, số còn phải hoàn, hành động cho mỗi lần nhận bản tin và trạng thái toàn hồ sơ có thể kết luận khi chứng cứ đã khớp. Viết một tiêu chí Given–When–Then ngăn chi lại và một tiêu chí ngăn trả thêm chỗ. Không thực hiện giao dịch thật.

### Bài 3. Đúng quyền của lần đăng ký đã rút

BT3: ca độc lập có một lần đăng ký CSDL đã rút đúng hạn và một quan hệ học khác vẫn hợp lệ. Một tài nguyên chung có thể được truy cập qua cả hai quan hệ. Danh sách lớp đã bỏ lần đăng ký CSDL nhưng đường nộp bài riêng của lớp CSDL vẫn cho nộp mới; bản tin cấp quyền cũ của lần đăng ký đã rút vừa đến muộn. Quyền xem lịch sử và chứng từ được cơ sở cho phép giữ lại. Hoàn tiền còn đang đối soát.

Yêu cầu: phân loại bốn khả năng: nộp bài CSDL mới, truy cập tài nguyên chung qua quan hệ còn hợp lệ, xem lịch sử, và nhận bản tin quyền cũ. Chỉ ra kết luận kiểm chứng quyền học, điều phải sửa và điều không được xóa hoặc khôi phục. Tách việc hoàn phí chưa xong khỏi quyết định thu hồi quyền.

### Bài 4. Thiết kế đối soát khi bốn bộ phận cập nhật khác nhịp

BT4: ca độc lập có quyết định rút CSDL đúng hạn đã được xác minh, khoản phải hoàn 1.350.000đ và bằng chứng lần đăng ký chiếm đúng một chỗ. Học vụ báo rút thành công; trả chỗ thành công, sức chứa không đổi; yêu cầu thu hồi quyền mới được nơi nhận tiếp nhận, chưa có kết quả kiểm chứng; lệnh hoàn mới được tạo, chưa xác định đã chi hay chưa. Cùng thông báo rút được gửi lại. Chưa có thông tin về người chờ và không có sự kiện đăng ký mới.

Yêu cầu: thiết kế phiếu đối soát theo từng miền gồm trạng thái, bằng chứng còn thiếu, đơn vị xử lý và điều kiện đóng; viết ít nhất bốn tiêu chí Given–When–Then phủ nhánh bình thường, hai tác động lặp và dữ liệu tài chính chưa rõ. Nêu bước cần làm nếu một yêu cầu khác rơi đúng hạn chót nhưng chính sách chưa nói có bao gồm thời điểm biên; không tự gán mức hoàn cho yêu cầu khác đó.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** học phí gốc = 3 × 450.000 = 1.350.000đ; giảm 1.350.000đ nên nghĩa vụ còn 0đ; quyền được hoàn theo chính sách là 1.350.000đ. Việc có quyết định rút không chứng minh đã trả chỗ hoặc đã thu hồi quyền, nên ghi hai tác động cần kiểm chứng, không tự ghi cả hai đã xong. Chưa được kết luận có thu đủ, đã chi hay tiền ròng bằng 0. Ba nhóm chứng cứ cần bổ sung là: thu và hoàn trước gắn đúng lần đăng ký; tác động trả đúng một chỗ và các biến động liên quan nếu có; kết quả thu hồi quyền cùng bằng chứng thực chi/đối soát khi đóng các phần tương ứng. Không tạo người chờ hoặc lấy số chỗ từ ca khác.
2. **Bài 2:** tiền ròng riêng ca = 1.350.000 − 1.350.000 = 0đ; số còn phải hoàn là 0đ. Lần nhận thứ nhất khớp giao dịch đã thành công với khoản hoàn, sửa trạng thái nội bộ và giữ dấu vết; lần thứ hai nhận diện cùng giao dịch, không thêm tác động. Với các phần khác đã kiểm chứng và không còn chênh lệch, có thể chốt hoàn tất. **Given** khoản hoàn đã có giao dịch thành công đủ số tiền, **When** xác nhận cùng giao dịch đến lại, **Then** tổng đã chi vẫn 1.350.000đ và không sinh lệnh chi mới. **Given** cùng quyết định đã trả một chỗ, **When** nhận lại thông báo, **Then** tác động vẫn một lần trả chỗ, không giảm tiếp số xác nhận.
3. **Bài 3:** nộp bài CSDL mới phải bị từ chối qua quan hệ đã rút; hiện vẫn nộp được nên phần quyền **chưa hoàn tất**. Tài nguyên chung vẫn có thể được dùng qua quan hệ khác nếu đúng phân quyền; xem lịch sử được giữ theo chính sách. Bản tin cũ không khôi phục quyền của quan hệ đã rút vì cần so hiệu lực và phiên bản nghiệp vụ, không chỉ thứ tự đến. Giao bộ phận quản trị lớp xử lý đường nộp bài còn sót và kiểm tra lại bằng tài khoản đúng phạm vi. Không xóa tài khoản, quan hệ hợp lệ khác, kết quả lịch sử hay chứng từ. Tiền đang đối soát không phải lý do kéo dài quyền nộp bài.
4. **Bài 4:** phiếu ghi học vụ đã rút có căn cứ; chỗ đã trả một lần; quyền chờ kiểm chứng do mới có xác nhận tiếp nhận; tiền chờ xác minh vì lệnh chưa chứng minh thực chi. Học vụ giữ định danh quyết định, bộ phận tổ chức lớp cung cấp bằng chứng kiểm tra quyền, tài chính đối chiếu kết quả giao dịch trước thử lại. Không đóng toàn hồ sơ chỉ vì hai phần đầu xong. Bốn tiêu chí mẫu:
   - **Given** quyết định rút đã được xác minh, **When** xử lý lần đầu, **Then** đúng lần đăng ký chuyển đã rút, chỉ trả chỗ nó đã chiếm và yêu cầu thu hồi đúng quan hệ.
   - **Given** tác động trả chỗ đã ghi, **When** nhận lại thông báo rút cùng quyết định, **Then** không trả thêm chỗ và không tự nhận người chờ.
   - **Given** lệnh hoàn có kết quả chưa rõ, **When** nhận lại yêu cầu, **Then** chưa sinh lệnh chi thứ hai, giữ đối soát đúng khoản đến khi có kết luận giao dịch.
   - **Given** nơi nhận mới tiếp nhận thu hồi quyền, **When** rà soát hồ sơ, **Then** phần quyền còn mở; chỉ xác nhận xong sau kiểm tra thực tế quyền tham gia không còn, trong khi quyền khác hợp lệ được giữ.
   
   Đối với yêu cầu khác đúng hạn chót, cần làm rõ mốc thời gian hợp lệ và cách bao gồm biên của phiên bản chính sách trước khi ra quyết định. Không biến thiếu quy tắc thành rút đúng hạn, quá hạn, hoàn 100% hoặc không hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao học phí còn 0đ sau điều chỉnh chưa chứng minh sinh viên đã nhận lại tiền?
2. Vì sao không được lấy số chỗ 39/40 của ca A để tính số chỗ sau rút ở ca học vụ riêng?
3. Còn xem được lịch sử lớp có luôn nghĩa là thu hồi quyền học thất bại không? Cần kiểm tra gì?
4. Nếu chỗ đã trả nhưng số chỗ trống hiển thị không tăng, cần bằng chứng nào trước khi kết luận sai?
5. Vì sao thông báo lặp và một lần đăng ký mới phải được xử lý khác nhau?
6. Khi có quyết định đúng hạn nhưng chưa xác minh được chứng từ thu, phần nào được kết luận và phần nào phải để mở?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Điều chỉnh thay đổi nghĩa vụ phải nộp; chi hoàn là dòng tiền có chứng từ và kết quả riêng. Phải khớp thu, hoàn trước và thực chi thành công để xác nhận tiền đã trả, không lấy số dư nghĩa vụ làm chứng cứ.
2. Các ca độc lập và dữ kiện học vụ không cho số xác nhận cụ thể. Chỉ chứng minh lần đăng ký đang chiếm một chỗ thì tác động rút là trả một chỗ; thêm 39/40 sẽ tạo đầu vào không có trong nhánh này.
3. Không. Quyền xem lịch sử hoặc chứng từ có thể được giữ theo chính sách, khác quyền nộp bài mới, tham gia buổi học và đánh giá. Cần kiểm tra đúng hoạt động đang học và nguồn quyền, không chỉ việc lớp có hiện trên trang chủ.
4. Cần dấu vết trả chỗ của đúng lần đăng ký cùng việc giữ hoặc nhận chỗ hợp lệ khác, nếu thực tế có phát sinh. Một số tổng không đổi có thể che hai biến động bù nhau; không tự gán một người chờ khi dữ kiện chưa có.
5. Thông báo lặp cùng quyết định không tạo nghiệp vụ rút mới. Lần đăng ký mới là quan hệ mới phải kiểm tra điều kiện, lịch, chỗ và chính sách tại lần nộp mới; sửa bản cũ sẽ làm mất lịch sử và nhầm khoản phí.
6. Kết quả chính sách vẫn xác định hoàn 1.350.000đ và hệ quả rút đúng hạn cần đạt. Phần chứng cứ thu, khoản hoàn liên quan và thực chi phải mở để đối soát; trạng thái học vụ/chỗ/quyền chỉ được chốt riêng khi có bằng chứng tương ứng, không giả lập chứng từ để khép toàn hồ sơ.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Giữ đúng Trường Minh Sơn, kỳ 2026-1, HV-2026.1 và UTC+7 cho nhánh học vụ riêng.
- [ ] Không nhập sinh viên, thứ tự 501/502, số 39/40 hoặc mốc 10:00 từ ca A/B/C vào hồ sơ không có dữ kiện đó.
- [ ] Xác minh đúng người học, lần đăng ký, lớp và quyết định; không dùng tên môn hoặc số tiền làm định danh duy nhất.
- [ ] Giữ phép tính 3 × 450.000đ × 100% = 1.350.000đ và nghĩa vụ còn 0đ sau điều chỉnh hợp lệ.
- [ ] Phân biệt số phải hoàn, điều chỉnh học phí, chứng từ thu và kết quả thực chi; thiếu chứng cứ không được báo đã trả tiền.
- [ ] Trả đúng một chỗ đã chiếm, không đổi sức chứa, không tạo người chờ hoặc lần trả chỗ lặp.
- [ ] Kiểm chứng mất quyền tham gia qua quan hệ đã rút, không chỉ ẩn lớp trên một màn hình.
- [ ] Giữ quyền từ quan hệ hợp lệ khác, quyền xem lịch sử được phép và tài khoản người học.
- [ ] Thông báo lặp hoặc bản tin quyền cũ không gây thêm khoản chi, thêm chỗ hoặc khôi phục quyền sai.
- [ ] Lần đăng ký lại được xử lý độc lập, không sửa mất bản đăng ký đã rút hay tự sinh điểm/lần thi/tín chỉ.
- [ ] Mỗi phần chưa xong có người xử lý, bằng chứng còn thiếu và điều kiện đóng kiểm chứng được.
- [ ] Hồ sơ chỉ đóng toàn bộ khi các phần phải xử lý đã có kết quả đối soát, lịch sử vẫn truy được và dữ liệu chia sẻ đúng nhiệm vụ.

## 9. Mẫu kết luận ngắn cho người học

```text
Ca: hoc-phan-csdl / rút CSDL đúng hạn
Cơ sở: Trường Minh Sơn
Kỳ: 2026-1; múi giờ: UTC+7
Chính sách: HV-2026.1

Lần đăng ký: Đề chưa cung cấp; phải xác minh định danh trước xử lý thực tế.
Lớp học phần: Phải đối chiếu từ đúng lần đăng ký; không tự lấy lớp của ca khác.

Số tiền theo ca:
- Học phí: 3 × 450.000đ = 1.350.000đ.
- Hoàn 100%: 1.350.000đ.
- Phần học phí còn lại sau điều chỉnh: 0đ.

Kết quả cần đạt:
- Rút có hiệu lực, lưu lịch sử.
- Trả đúng một chỗ của lần đăng ký đang chiếm chỗ.
- Thu hồi quyền tham gia qua lần đăng ký đã rút.
- Không ảnh hưởng lớp hoặc lần học khác.
- Không tự phát sinh điểm, lần thi hay tín chỉ.

Thực chi hoàn tiền:
- Chỉ xác nhận hoàn tất khi có chứng từ và đối soát thành công.
- Nếu thiếu bằng chứng, ghi rõ phần đang chờ và bộ phận xử lý.
```

Điểm mấu chốt của ca không phải thao tác “xóa khỏi lớp”, mà là chứng minh **một quyết định rút duy nhất** đã tạo đúng hệ quả ở học vụ, tiền, chỗ và quyền học, không thiếu và không lặp.

## Tài liệu tham khảo

HV-2026.1 và tỷ lệ hoàn 100% trong bài là quy tắc giả lập đã được giao. Khi áp dụng thực tế, cần kiểm tra văn bản còn hiệu lực, phạm vi chuyển tiếp, quy chế của cơ sở và chính sách của đúng kỳ/lần đăng ký; không lấy nguồn tham khảo thay bằng chứng giao dịch hoặc tự suy mức hoàn cho ca khác.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đào tạo và căn cứ quy chế của cơ sở để phân biệt thay đổi đăng ký học với kết quả học phần, lần thi và tín chỉ; không suy một thủ tục rút thành điểm trượt. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Chính phủ, Nghị định 238/2025/NĐ-CP về chính sách học phí, miễn, giảm, hỗ trợ học phí, hỗ trợ chi phí học tập và giá dịch vụ trong lĩnh vực giáo dục, đào tạo.** Tra phạm vi các khoản thu và chính sách liên quan để xác minh căn cứ tài chính; không coi nhan đề văn bản là bằng chứng mọi trường phải hoàn 100% khi rút. [Bản đăng Công báo chính thức](https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2025-nd-cp-46152.htm).
3. **1EdTech, OneRoster Version 1.2.** Tra mô hình trao đổi người học, lớp và quan hệ đăng ký giữa SIS và LMS để xác định đúng đối tượng cần đồng bộ, không nhầm trao đổi danh sách với hoàn phí. Chuẩn chủ yếu phục vụ K-12; việc tham khảo mô hình không chứng minh Trường Minh Sơn triển khai chuẩn hoặc thay quy chế đại học Việt Nam. [Tài liệu chính thức OneRoster 1.2](https://www.imsglobal.org/spec/oneroster/v1p2).

