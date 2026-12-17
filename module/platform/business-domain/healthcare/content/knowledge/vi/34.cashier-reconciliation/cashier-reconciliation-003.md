# Đối chiếu khoản thu viện phí qua thẻ với bảng kê thanh toán theo lượt khám

> **Trọng tâm bài học:** Đối chiếu dữ kiện mô phỏng theo từng lượt khám, từng vai chịu điểm và đúng phiên bản bảng kê, thay vì chỉ nhìn tổng điểm. **Nguyên tắc cốt lõi:** Chỉ kết luận từ liên kết và bằng chứng do giảng viên xác nhận; quan sát lặp, nhãn mờ và một tổng giống nhau không đủ để tự sửa nguồn hoặc bỏ qua ngoại lệ.

## Mục tiêu học tập

- Xác định đúng lượt khám cần đối chiếu, không thay bằng mã hồ sơ người bệnh hay mã lịch hẹn.
- Truy vết quan hệ giữa lượt khám, chỉ định, dòng bảng kê mô phỏng và nhãn thông báo do giảng viên cấp.
- Phát hiện quan sát lặp, sai liên kết, thiếu bằng chứng và bất đồng phiên bản dù tổng điểm có vẻ giống nhau.
- Mô tả kết quả riêng cho từng lượt và từng vai chịu điểm, không tự bù chéo.
- Ghi nhận ngoại lệ, phân quyền xem xét và dấu vết sửa đổi mà không sửa mất bằng chứng gốc.

## 1. Phạm vi bài học và quy ước an toàn

Bài thuộc chương **Đối soát thu ngân**, trong nội dung phân tích vận hành cơ sở y tế. Trọng tâm là đọc một bảng kê theo **lượt khám**, đối chiếu bằng chứng được cấp trong bài tập và diễn đạt rõ trường hợp chưa đủ căn cứ kết luận. Những kiến thức BA nền tảng được giả định đã học ở BUSINESS_ANALYSIS.

> **Giới hạn của mô hình:** Tiêu đề giữ nguyên theo danh mục học phần. Trong toàn bộ bài này, “thẻ”, “khoản thu” và “bảng kê thanh toán” chỉ là nhãn của tình huống học tập. “Thẻ” là thẻ bài mô phỏng do giảng viên cấp, chỉ mang một nhãn thông báo không có nghĩa bên trong. Mọi lượng đều là **điểm học tập không chuyển đổi**, không có giá trị tiền, không đổi ra hàng hóa hay quyền lợi. Bài không dùng dữ liệu thẻ thật, ngân hàng hay cổng thanh toán; không hướng dẫn xử lý thanh toán, thu tiền, hạch toán hoặc đưa ra tư vấn tài chính, pháp lý, lâm sàng.

Kết luận “đã khớp” trong bài chỉ có nghĩa là **các dữ kiện của bài tập phù hợp với nhau tại phiên bản đang xét**. Nó không xác nhận bất cứ sự kiện tài chính thực tế nào và không cho phép thực hiện một hành động với tài sản hay dịch vụ ngoài lớp học.

## 2. Vì sao phải đối chiếu theo lượt khám?

Một hồ sơ người bệnh giả lập có thể có nhiều lịch hẹn và nhiều lượt khám. Một lịch hẹn cũng có thể chưa dẫn tới lượt khám nào. Khi đọc bảng kê chỉ theo tên hoặc mã hồ sơ, người học dễ gán một thông báo của lượt này sang lượt khác.

Các đối tượng cần phân biệt:

| Đối tượng | Ý nghĩa trong mô hình vận hành | Quan hệ cần giữ khi đối chiếu |
|---|---|---|
| Hồ sơ người bệnh giả lập | Định danh một chủ thể học tập, không chứa thông tin cá nhân thật | Một hồ sơ có thể liên quan nhiều lượt |
| Lịch hẹn giả lập | Dự kiến tiếp nhận tại một thời điểm trong bộ đề | Không chứng minh lượt đã được tạo hoặc dòng bảng kê đã tồn tại |
| Lượt khám giả lập | Đơn vị gom hoạt động vận hành cho một lần tiếp nhận trong bài tập | Là phạm vi chính của một kết luận đối chiếu |
| Chỉ định dịch vụ giả lập | Yêu cầu thực hiện hoạt động dịch vụ trong tình huống | Có thể tạo dòng bảng kê theo quy ước của bộ đề |
| Kết quả giả lập | Tài liệu đầu ra của hoạt động dịch vụ | Có thể có nhiều phiên bản; không phải bằng chứng về điểm trên bảng kê |
| Bảng kê mô phỏng | Danh sách dòng dịch vụ, điểm và phần của từng vai do giảng viên quy định | Phải xác định đúng lượt và phiên bản |
| Nhãn thông báo mô phỏng | Nhãn mờ do giảng viên cấp kèm dữ kiện đối chiếu | Không tự diễn giải ký tự để suy ra trạng thái hay điểm |

Ví dụ, hai lịch hẹn cùng tồn tại chưa chứng minh có hai lượt khám. Hai bản kết quả của một chỉ định cũng chưa chứng minh phải có hai dòng bảng kê. Người học phải đọc quan hệ được đề bài xác nhận thay vì đếm số tài liệu xuất hiện.

Để tra cứu ranh giới lịch hẹn và lượt khám, xem phần *Boundaries and Relationships* của [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html). Bài vận dụng sự phân biệt đối tượng này để đọc bộ đề, không yêu cầu triển khai phần mềm theo FHIR.

```mermaid
flowchart LR
    HS["Hồ sơ giả lập"] --> LH["Lịch hẹn giả lập"]
    HS --> LK["Lượt khám giả lập"]
    LH -. Quan hệ theo bộ đề .-> LK
    LK --> CD["Chỉ định giả lập"]
    CD --> KQ["Kết quả có phiên bản"]
    LK --> BK["Bảng kê mô phỏng có phiên bản"]
    CD -. Nguồn dòng đã được xác nhận .-> BK
    NT["Nhãn thông báo do giảng viên cấp"] -. Liên kết do bộ đề cung cấp .-> BK
```

Mũi tên trong sơ đồ là quan hệ dữ liệu của bài tập, không phải luồng xử lý thanh toán. Không suy ra quy tắc tạo khoản phải thu từ sơ đồ này.

## 3. Ba lớp đối chiếu không được gộp làm một

### 3.1. Đúng đối tượng

Trước khi so điểm, phải biết cả hai phía đang nói về cùng lượt khám và cùng phạm vi của bảng kê. Cùng tên hồ sơ không đủ. Cùng tổng điểm cũng không đủ.

Cần trả lời:

1. Mã lượt trên dòng bảng kê là gì?
2. Thông báo được giảng viên gắn với lượt nào?
3. Vai chịu điểm là vai nào?
4. Có liên kết đang chờ xác minh, chẳng hạn sau khi phát hiện hai hồ sơ trùng, hay không?

Nếu một liên kết chưa được xác nhận, người học ghi “chờ làm rõ liên kết”. Không tự chọn lượt gần nhất, lượt có tổng giống nhất hoặc lượt có tên tương tự.

### 3.2. Đúng bằng chứng

Một nhãn có thể xuất hiện ở nhiều chỗ vì cùng tài liệu được quan sát nhiều lần. Số lần xuất hiện không nhất thiết là số bằng chứng độc lập.

Trong bộ đề, giảng viên quy định rõ:

- Nhãn nào thuộc tập dữ liệu được cấp.
- Mỗi nhãn được gắn với lượt, vai và số điểm nào.
- Hai lần nhìn thấy cùng nhãn có phải là hai quan sát của một bằng chứng hay không.
- Bằng chứng nào được dùng ở phiên bản đang xét.

Người học không lấy hình dạng nhãn làm căn cứ. Chẳng hạn `NQ7X` không mang ý nghĩa “đã hoàn thành”, “bị hủy” hoặc một số điểm bất kỳ. Nhãn chỉ dùng để trỏ tới dữ kiện giảng viên đã cấp.

### 3.3. Đúng phiên bản và phân bổ

Bảng kê ban đầu và bảng kê đã sửa có thể khác nhau. Một thông báo phù hợp với bản trước chưa đủ cho phép kết luận về bản sau.

Trong từng phiên bản, phải xem cả tổng điểm và phần được phân cho từng vai. Ví dụ hai cấu hình đều có 14 điểm:

- Cấu hình thứ nhất: vai A 8 điểm, vai B 6 điểm.
- Cấu hình thứ hai: vai A 6 điểm, vai B 8 điểm.

Tổng giống nhau nhưng phân bổ khác nhau. Đây là bất đồng dữ liệu trong bài tập, không phải hai phương án tương đương. Người học giữ nguyên bất đồng để giảng viên xác nhận, không tự chọn cách chia có vẻ hợp lý hơn.

## 4. Hồ sơ đối chiếu học tập cần có gì?

Hồ sơ đối chiếu là phiếu giải thích kết luận, không phải chứng từ hay sổ sách tài chính. Có thể trình bày bằng bảng đơn giản:

| Thành phần | Nội dung cần ghi | Điều không được suy diễn |
|---|---|---|
| Phạm vi | Mã lượt giả lập và phiên bản bảng kê | Không lấy mã hồ sơ thay mã lượt |
| Dòng nguồn | Mã chỉ định và dòng bảng kê giả lập tương ứng | Không coi bản kết quả mới là dịch vụ mới |
| Phần của từng vai | Điểm của vai A, vai B theo dữ kiện đã cấp | Không tự tính quyền lợi hay nghĩa vụ ngoài đề |
| Bằng chứng | Nhãn do giảng viên cấp và dữ kiện đi kèm | Không giải mã nhãn hoặc xem nhãn là số thẻ |
| Quan sát | Những lần cùng bằng chứng được nhìn thấy | Không cộng lặp chỉ vì có nhiều bản hiển thị |
| Kết luận | Đã khớp học tập, thiếu bằng chứng, bất đồng hoặc chờ làm rõ | Không ghi trạng thái tài chính thực tế |
| Dấu vết | Bản cũ, bản mới, lý do thay đổi, người xác nhận trong vai trò học tập | Không ghi đè để bản cũ biến mất |

Vai A trong bài đại diện cho người bệnh giả lập; vai B đại diện cho bên bảo trợ giả lập. Phần điểm của mỗi vai chỉ là một dữ kiện giảng viên gán để kiểm tra tính nhất quán. Nó không phải mức viện phí, quyền lợi bảo hiểm hoặc hướng dẫn chia chi phí thực tế.

## 5. Sản phẩm mẫu: hai lượt có tổng đúng nhưng liên kết sai

### 5.1. Bộ dữ liệu giả lập do giảng viên cấp

Bộ đề dùng hồ sơ `HS-BAI-01` và hai lượt `LK-BAI-01`, `LK-BAI-02`. Các mã đối tượng chỉ tồn tại trong lớp học. Hai lượt không được gộp chỉ vì thuộc cùng một hồ sơ.

Bảng kê đang xét đều là phiên bản `v1`:

| Lượt | Dòng bảng kê | Chỉ định giả lập | Tổng điểm không chuyển đổi | Vai A | Vai B |
|---|---|---|---:|---:|---:|
| LK-BAI-01 | D-01 | CD-01 | 9 | 5 | 4 |
| LK-BAI-01 | D-02 | CD-02 | 5 | 3 | 2 |
| LK-BAI-02 | D-03 | CD-03 | 11 | 3 | 8 |

Từ đúng những dữ kiện này:

- `LK-BAI-01`: 14 điểm, gồm vai A 8 và vai B 6.
- `LK-BAI-02`: 11 điểm, gồm vai A 3 và vai B 8.
- Tổng của hai lượt là 25 điểm, gồm vai A 11 và vai B 14. Tổng này chỉ để kiểm tra bài làm, không thay thế kết luận theo từng lượt.

Giảng viên cấp các nhãn thông báo mờ sau. Điểm và liên kết được ghi riêng trong bảng, không được suy ra từ ký tự của nhãn:

| Nhãn được cấp | Lượt được giảng viên xác nhận | Vai | Điểm không chuyển đổi | Phiên bản áp dụng |
|---|---|---|---:|---|
| NQ7X | LK-BAI-01 | A | 8 | v1 |
| N8KF | LK-BAI-01 | B | 6 | v1 |
| NZ4M | LK-BAI-02 | A | 3 | v1 |
| NP6R | LK-BAI-02 | B | 8 | v1 |

Để luyện phát hiện lỗi, phiếu quan sát mà người học nhận lại có năm dòng:

| Quan sát | Nhãn nhìn thấy | Lượt đang được ghi trên phiếu quan sát |
|---|---|---|
| QS-01 | NQ7X | LK-BAI-02 |
| QS-02 | N8KF | LK-BAI-01 |
| QS-03 | NZ4M | LK-BAI-02 |
| QS-04 | NP6R | LK-BAI-02 |
| QS-05 | N8KF | LK-BAI-01 |

Giảng viên xác nhận `QS-02` và `QS-05` là **hai lần quan sát cùng một bằng chứng N8KF**, không phải hai bằng chứng độc lập. `QS-01` có nhãn đúng trong bộ đề nhưng lượt trên phiếu quan sát khác với liên kết được cấp.

### 5.2. Phân tích khi chưa sửa phiếu quan sát

Với `LK-BAI-01`, nhãn `N8KF` chỉ được xét một lần nên có bằng chứng cho 6 điểm của vai B. Dòng `QS-01` chưa thể được dùng như một quan sát đúng cho vai A của lượt này vì nó đang ghi sai lượt. Kết luận phù hợp là **chờ làm rõ liên kết**, không kết luận “vai A chưa thực hiện nghĩa vụ”.

Với `LK-BAI-02`, hai nhãn `NZ4M` và `NP6R` phù hợp với tổng 11 điểm và cách chia A 3, B 8 của bộ đề. Nhưng phiếu còn chứa `NQ7X` bị gán sai. Người học ghi **bất đồng liên kết cần xử lý**, không bỏ qua dòng sai chỉ vì đã tìm thấy một tập con có tổng đẹp.

Nếu cộng cả năm quan sát như năm bằng chứng độc lập, tổng sẽ thành 31 điểm. Nếu chỉ bỏ quan sát lặp, tổng còn 25 điểm. Tuy vậy, tổng 25 điểm vẫn che giấu việc `NQ7X` đang nằm sai lượt. Bài học chính là: **tổng điểm phù hợp chưa chứng minh liên kết theo lượt phù hợp**.

### 5.3. Làm rõ bằng phiếu sửa có dấu vết

Trong tình huống này, chỉ giảng viên hoặc vai được giảng viên chỉ định mới xác nhận việc sửa phiếu quan sát. Người học lập ghi chú:

| Mục | Nội dung |
|---|---|
| Quan sát cần làm rõ | QS-01 |
| Giá trị đang có | LK-BAI-02 |
| Căn cứ đối chiếu | Bảng nhãn được cấp ghi NQ7X thuộc LK-BAI-01, vai A, 8 điểm, v1 |
| Đề nghị | Xác nhận liên kết đúng; giữ nguyên bản quan sát cũ |
| Kết quả trong bài tập | Giảng viên xác nhận phiếu sửa chuyển liên kết quan sát sang LK-BAI-01 |
| Phạm vi thay đổi | Chỉ liên kết của quan sát; không đổi điểm, vai hay dòng bảng kê |

Sau khi có xác nhận và phiếu sửa, người học có thể ghi:

| Lượt | Điểm bảng kê v1 | Bằng chứng khác nhau theo nhãn | Kết quả học tập |
|---|---|---|---|
| LK-BAI-01 | A 8, B 6; tổng 14 | NQ7X và N8KF | Đã khớp ở v1 sau khi làm rõ QS-01; QS-05 chỉ là quan sát lặp |
| LK-BAI-02 | A 3, B 8; tổng 11 | NZ4M và NP6R | Đã khớp ở v1 sau khi loại liên kết sai theo phiếu sửa đã được xác nhận |

“Loại liên kết sai” ở đây nghĩa là bản kết luận không sử dụng liên kết đã được xác nhận là sai. Bản quan sát gốc và phiếu sửa vẫn được giữ để người rà soát hiểu lịch sử. Không có thao tác thanh toán, thu tiền hay điều chuyển giá trị nào trong tình huống này.

### 5.4. Tiêu chí chấp nhận bài làm

Một lời giải đạt yêu cầu phải thể hiện đồng thời:

1. `QS-02` và `QS-05` cùng trỏ tới `N8KF`, nên không tạo thêm 6 điểm.
2. `NQ7X` không được gán cho `LK-BAI-02` chỉ vì phiếu quan sát đang ghi như vậy.
3. Trước xác nhận sửa, cả vấn đề liên kết và trạng thái chờ làm rõ đều được nêu rõ.
4. Sau xác nhận sửa, từng lượt và từng vai đều khớp với bảng kê `v1`.
5. Bản cũ, lý do sửa và xác nhận của giảng viên vẫn tra lại được.
6. Không suy ra kết luận về giao dịch, tài chính hay nghĩa vụ thực tế từ điểm học tập.

### 5.5. Ba quyết định thiết kế cần giải thích

| Quyết định trong sản phẩm mẫu | Vì sao chọn | Cách kiểm chứng trên bộ đề |
|---|---|---|
| Lập kết luận riêng theo cặp lượt và phiên bản, bên trong tách vai A/B | Hai lượt cùng hồ sơ vẫn có phạm vi riêng; tổng 25 điểm không chỉ ra chỗ gán sai | Phiếu kết luận phải giữ hai dòng LK-BAI-01/v1 và LK-BAI-02/v1 cùng phân bổ từng vai |
| Giữ phiếu quan sát riêng với bảng nhãn được cấp | Một bằng chứng có thể được nhìn thấy hai lần; lỗi ghi lượt ở quan sát không được thay đổi liên kết nguồn | N8KF vẫn có hai quan sát QS-02/QS-05 nhưng chỉ được xét một lần theo xác nhận; NQ7X vẫn trỏ tới nguồn đã cấp |
| Thêm phiếu sửa được xác nhận và bản kết luận thay thế, không sửa đè | Người rà soát cần thấy nguyên nhân chuyển từ “chờ làm rõ” sang “đã khớp học tập” | Tra được QS-01 cũ, liên kết mới, căn cứ, vai xác nhận và kết luận trước/sau; nếu chưa có xác nhận thì giữ ngoại lệ mở |

Như vậy, đầu ra hoàn chỉnh của ca gồm **phiếu nêu bất đồng trước sửa**, **phiếu sửa ở mục 5.3** và **bảng kết luận riêng cho hai lượt sau sửa**. Nhánh ngoại lệ không được làm biến mất bằng cách chọn một tập con có tổng phù hợp. Nếu xác nhận sửa chưa được cấp, đầu ra dừng tại phiếu bất đồng, không tự tạo bản kết luận “đã khớp”.

## 6. Những nhánh thay đổi thường làm mất ngữ cảnh

### 6.1. Đặt trùng lịch

Nếu `HS-BAI-01` có hai lịch hẹn gần giống nhau, chưa thể gộp hai lượt hoặc bỏ một bảng kê. Người học chỉ ghi nhận mối nghi ngờ và kiểm tra liên kết do đề cấp. Việc xác nhận lịch hẹn trùng và việc xác nhận các lượt có cùng nguồn là hai câu hỏi riêng.

Điểm cần giữ: thông báo gắn với lượt nào thì được xem xét trong phạm vi lượt đó, trừ khi có một bản xác nhận sửa quan hệ trong bộ đề.

### 6.2. Gộp hồ sơ trùng

Giả sử giảng viên bổ sung rằng hai hồ sơ giả lập là bản trùng và đã có người trong vai kiểm duyệt chấp thuận gộp. Hồ sơ tổng hợp phải còn truy được mã hồ sơ trước gộp và các lượt gốc. Việc gộp hồ sơ không tự gộp nhãn, không cộng lại điểm và không đổi phân bổ vai.

Nếu mới chỉ có đề xuất gộp, người học giữ trạng thái chờ duyệt. Không dựa vào tên giống nhau để tự sửa liên kết. Đây là kiểm tra tính liên tục của dữ liệu sau một quyết định được xác nhận, không phải hướng dẫn xử lý danh tính thật.

### 6.3. Dòng dịch vụ bị hủy trong một bản mới

Bộ đề có thể dùng nhãn “hủy dịch vụ đã thu tiền” để đặt vấn đề nghiệp vụ. Trong bài học an toàn này, nhánh đó chỉ được mô phỏng bằng việc giảng viên cấp một **phiên bản bảng kê mới với điểm học tập mới**. Không có hướng dẫn hoàn tiền hoặc thực hiện bất cứ nghĩa vụ tài chính nào.

Ví dụ giảng viên cấp `v2` và xác nhận dòng D-02 không còn thuộc phạm vi xét điểm. Khi đó `LK-BAI-01` trong `v2` còn 9 điểm, gồm A 5 và B 4. Hai nhãn đang cấp cho `v1` vẫn gắn với A 8, B 6 của `v1`. Không được dùng chúng để tuyên bố `v2` đã khớp, cũng không tự sửa điểm của nhãn.

Kết quả cần ghi: “Bảng kê v2 đã thay đổi phạm vi; bộ bằng chứng hiện có được cấp cho v1; chờ giảng viên cung cấp căn cứ áp dụng cho v2.” Người học không tự tính cách xử lý chênh lệch ngoài việc mô tả dữ kiện khác nhau.

### 6.4. Kết quả được điều chỉnh

Nếu tài liệu kết quả của `CD-01` có bản `kq-v2`, lịch sử phải cho thấy bản nào thay bản nào. Việc có bản kết quả mới không tự tạo nhãn thông báo mới, không tự đổi điểm và không chứng minh có thêm lượt khám.

Chỉ khi giảng viên cấp một thay đổi riêng cho bảng kê thì bài đối chiếu mới xét thay đổi đó theo phiên bản được chỉ định. Nội dung kết quả là ký hiệu học tập, không có thông tin chẩn đoán hay điều trị.

## 7. Quyền truy cập và trách nhiệm trong bài tập

Người học chỉ cần thông tin đủ để kiểm tra liên kết và điểm. Không cần xem nội dung kết quả dịch vụ, thông tin sức khỏe, dữ liệu định danh thật hay bất cứ chi tiết thanh toán thật nào.

| Vai trò mô phỏng | Được xem | Được làm trong bài tập | Không được làm |
|---|---|---|---|
| Người lập phiếu | Mã lượt, bảng kê giả lập, bảng nhãn được cấp | Ghi kết quả so sánh và ngoại lệ | Tự sửa nguồn hoặc tự xác nhận ngoại lệ của mình |
| Người rà soát | Phạm vi được giao và dấu vết của phiếu | Kiểm tra lập luận, yêu cầu làm rõ | Mở thêm dữ liệu không phục vụ bài tập |
| Giảng viên hoặc vai xác nhận được chỉ định | Bộ dữ kiện chuẩn của tình huống | Xác nhận sửa liên kết, cấp phiên bản hoặc nhãn mới | Biến điểm học tập thành giá trị thực |
| Người học khác | Tình huống đã được phân công | Thực hành trên bản mô phỏng được cấp | Xem toàn bộ bài làm hay dữ liệu ngoài phạm vi được giao |

Vai A và vai B là đối tượng phân bổ điểm, không mặc nhiên là người có quyền sửa phiếu. Quyền xem, quyền lập ghi chú và quyền xác nhận là ba việc khác nhau. Một người nhìn thấy được nhãn không đồng nghĩa với việc họ được sửa quan hệ của nhãn.

Dấu vết tối thiểu gồm: phạm vi lượt, phiên bản bảng kê, nhãn đã dùng, vấn đề phát hiện, giá trị trước và sau nếu có sửa, lý do, vai xác nhận và bản kết luận thay thế. Trình tự các bản cần đủ rõ để truy lại; không cần mô phỏng hạ tầng nhật ký hay cơ chế thanh toán.

Có thể tra [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) để phân biệt nguồn gốc tạo hoặc sửa một phiên bản với [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html), tài liệu mô tả dấu vết sự kiện phục vụ kiểm tra an toàn truy cập. Trong bài này, người học chỉ diễn đạt yêu cầu nguồn gốc và quyền xem trên phiếu mô phỏng, không truy cập hay thiết lập nhật ký của bất kỳ hệ thống thật nào.

## 8. Cách diễn đạt kết luận để không vượt bằng chứng

| Nên ghi | Không nên ghi | Lý do |
|---|---|---|
| “Đã khớp học tập cho LK-BAI-01, v1, A 8 và B 6, sau xác nhận sửa QS-01.” | “Lượt này đã thanh toán xong.” | Bài chỉ xác nhận dữ kiện mô phỏng ở một phiên bản |
| “Có hai quan sát của cùng nhãn N8KF theo xác nhận của giảng viên.” | “Có hai khoản vì thấy hai dòng.” | Đếm quan sát không phải đếm bằng chứng khác nhau |
| “Chờ làm rõ liên kết NQ7X trên QS-01.” | “Tự chuyển sang lượt có tổng còn thiếu.” | Tổng điểm không thay thế nguồn xác nhận |
| “v2 chưa có bộ bằng chứng phù hợp được cấp.” | “Dùng nguyên trạng thái v1 cho v2.” | Kết luận phải gắn với đúng phiên bản |
| “A 8, B 6 theo bộ đề.” | “Hai bên có nghĩa vụ thực tế tương ứng.” | Phần chia chỉ là điểm không chuyển đổi trong bài tập |

Không dùng các trạng thái mơ hồ như “ổn”, “đã xong” hoặc “chắc khớp”. Người đọc cần biết chính xác đã so cái gì, còn vướng gì và dựa trên phiên bản nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả trong bài làm | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra tổng toàn bộ bảng: thấy 25 điểm là ghi “đã khớp” | Gộp các lượt làm mất vị trí của bằng chứng; NQ7X vẫn có thể ở sai lượt | Bổ sung kết luận theo từng lượt, từng vai và phiên bản; ghi riêng bất đồng liên kết dù tổng toàn bộ phù hợp |
| Cộng nhãn lặp: tính N8KF hai lần từ QS-02 và QS-05 | Nhầm số quan sát với số bằng chứng khác nhau, tạo thêm 6 điểm không có căn cứ | Tách danh sách quan sát khỏi tập bằng chứng; ghi xác nhận hai quan sát cùng nguồn và chỉ xét N8KF một lần |
| Suy nghĩa từ nhãn: đoán NQ7X là một trạng thái hoặc một số điểm | Nhãn mờ không mã hóa thông tin để tự đoán; kết luận không còn dựa trên bộ đề | Quay lại bảng dữ kiện được cấp để đọc lượt, vai, điểm, phiên bản; thiếu dòng nguồn thì ghi chờ làm rõ |
| Tự bù chéo: dùng bằng chứng của lượt khác để lấp phần đang thiếu | Chọn theo tổng còn thiếu thay vì theo nguồn xác nhận; che giấu sai liên kết | Giữ nguyên từng phạm vi; ghi ngoại lệ cho lượt thiếu căn cứ và chờ xác nhận, không tự chuyển bằng chứng |
| Sửa đè liên kết gốc trên QS-01 | Bản quan sát cũ biến mất nên người rà soát không biết vì sao kết luận đổi | Giữ phiếu gốc, thêm phiếu sửa có giá trị trước/sau, căn cứ và vai xác nhận; bản kết luận mới dẫn tới phiếu sửa |
| Mang kết luận v1 sang v2 khi phạm vi bảng kê đã thay đổi | Bỏ qua phạm vi áp dụng của bộ nhãn; dữ kiện v1 không chứng minh v2 phù hợp | Ghi rõ phiên bản đang xét; giữ nhận xét v1 trong phạm vi cũ và để v2 ở trạng thái chờ nếu chưa có căn cứ phù hợp |
| Mở nội dung kết quả của các lượt không được giao để “kiểm tra kỹ” | Đồng nhất quyền thấy mã liên kết với quyền đọc toàn bộ hồ sơ; vượt phạm vi bài tập | Chỉ xem mã quan hệ, phiên bản và dữ kiện đã cấp; nếu thiếu thì nêu đúng dữ kiện cần làm rõ, không tự mở rộng quyền xem |
| Đưa điểm học tập về tiền thật hoặc quyền lợi thực | Nhầm quy ước lớp học với giá trị sử dụng ngoài lớp; suy luận vượt căn cứ | Bỏ mọi phép quy đổi; ghi rõ đơn vị là điểm học tập không chuyển đổi và kết luận chỉ có hiệu lực với bộ đề |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với sản phẩm mẫu. Mọi lượng vẫn là điểm học tập không chuyển đổi; nhãn chỉ có liên kết được nêu trong đầu vào từng bài.

### Bài A: Tổng đúng, sai vai

Giảng viên cấp một lượt giả lập có bảng kê `v1` tổng 12 điểm, gồm A 7 và B 5. Bộ bằng chứng được cấp cho lượt đó lại ghi A 5 và B 7, tổng cũng 12. Không có phiếu sửa hoặc giải thích bổ sung.

Hãy viết một kết luận không quá ba câu, nêu rõ phần đã phù hợp, phần bất đồng và điều cần chờ xác nhận. Không tự sửa cách chia điểm.

### Bài B: Phiên bản mới và bằng chứng cũ

Bảng kê `v1` của một lượt có 10 điểm. Giảng viên cấp `v2` còn 8 điểm và ghi rõ bộ nhãn hiện có chỉ áp dụng cho `v1`. Không có nhãn mới được cấp.

Hãy cho biết người học có thể kết luận gì về `v1`, vì sao chưa thể kết luận `v2` đã khớp và phải ghi mối liên hệ giữa hai bản như thế nào. Không đề xuất cách xử lý tài chính.

### Bài C: Kiểm tra phạm vi truy cập

Một người rà soát được giao kiểm tra một lượt và được cấp đủ bảng kê, mã chỉ định, phiên bản cùng nhãn mô phỏng. Họ muốn xem toàn bộ nội dung kết quả của mọi lượt thuộc hồ sơ để “chắc hơn”.

Hãy chỉ ra thông tin nào đã đủ cho nhiệm vụ này và vì sao yêu cầu mở rộng không phù hợp với phạm vi bài tập.

### Bài D: Thiết kế phiếu tổng hợp có giới hạn truy cập

Giảng viên cấp tình huống độc lập sau:

| Hồ sơ giả lập | Lịch hẹn | Lượt đã được xác nhận | Chỉ định | Bảng kê đang xét | Vai A | Vai B | Tổng điểm |
|---|---|---|---|---|---:|---:|---:|
| HS-D1 | LH-D1 | LK-D1 | CD-D1 | v1 | 4 | 2 | 6 |
| HS-D2 | LH-D2 | LK-D2 | CD-D2 | v1 | 1 | 3 | 4 |

Nhãn mờ được giảng viên cấp kèm liên kết và điểm: `KT4P` thuộc LK-D1/A/4/v1; `HZ8C` thuộc LK-D1/B/2/v1; `XR3N` thuộc LK-D2/A/1/v1; `VF6L` thuộc LK-D2/B/3/v1. Phiếu có một quan sát đúng lượt cho mỗi nhãn, riêng HZ8C xuất hiện thêm một lần; giảng viên xác nhận đó là hai quan sát của cùng một bằng chứng. Không có bất đồng khác về nhãn hoặc điểm.

HS-D1 và HS-D2 đang được **đề xuất** gộp, chưa được vai xác nhận chấp thuận. Kết quả của CD-D1 có bản `kq-v2` thay `kq-v1`, nhưng giảng viên ghi rõ bảng kê vẫn là v1 và không có thay đổi điểm. Người lập phiếu được xem dữ kiện trong đề; người rà soát chỉ xem phiếu và dấu vết của hai lượt được giao; chỉ giảng viên được xác nhận thay đổi nguồn.

Hãy nộp: (1) bảng kết luận riêng cho hai lượt và phần của mỗi vai; (2) ghi chú xử lý quan sát lặp, đề xuất gộp và bản kết quả mới; (3) bảng quyền xem/lập/xác nhận cho ba vai trò vừa nêu; (4) ba tiêu chí chấp nhận dạng *Cho trước – Khi – Thì*, kiểm tra việc không cộng lặp, không tự gộp và không tự đổi bảng kê theo kết quả. Không thiết kế thao tác với hệ thống thật.

<details>
<summary>Đáp án gợi ý cho Bài A–D</summary>

- **Bài A:** Tổng 12 điểm phù hợp nhưng phân bổ theo vai bất đồng: bảng kê A 7/B 5, bằng chứng A 5/B 7. Ghi trạng thái bất đồng phân bổ; chờ giảng viên xác nhận dữ kiện đúng. Không được kết luận đã khớp chỉ từ tổng.
- **Bài B:** Chỉ được nhận xét về `v1` trong phạm vi dữ kiện đã cấp; riêng việc biết tổng 10 chưa đủ kết luận đã khớp nếu chưa kiểm tra liên kết và từng vai. `v2` cần được ghi là phiên bản thay thế với phạm vi 8 điểm và chưa có bộ bằng chứng áp dụng. Giữ liên kết lịch sử giữa hai bản, không sao chép kết luận `v1` sang `v2`.
- **Bài C:** Mã lượt, quan hệ tới chỉ định, bảng kê có phiên bản và nhãn được cấp đã phục vụ kiểm tra đối chiếu. Nội dung kết quả của các lượt khác không giúp xác minh điểm hay liên kết đang xét và vượt phạm vi được giao. Người rà soát chỉ nêu một thiếu hụt dữ kiện cụ thể nếu thực sự có, thay vì mở rộng quyền xem theo thói quen.
- **Bài D:** Bảng kết luận phải tách hai lượt như dưới đây. Hai quan sát HZ8C chỉ được xét một lần vì giảng viên đã xác nhận cùng bằng chứng. Đề xuất gộp vẫn chờ duyệt nên không đổi mã hồ sơ hoặc phạm vi lượt; bản kết quả mới giữ quan hệ thay thế nhưng không đổi bảng kê theo dữ kiện đã cấp.

| Lượt và bảng kê | Bằng chứng khác nhau | Phần từng vai | Kết luận học tập |
|---|---|---|---|
| LK-D1/v1 | KT4P, HZ8C | A 4, B 2; tổng 6 | Đã khớp trong bộ đề; ghi chú hai quan sát HZ8C cùng một nguồn |
| LK-D2/v1 | XR3N, VF6L | A 1, B 3; tổng 4 | Đã khớp trong bộ đề; không gộp với LK-D1 |

| Vai trò | Xem | Lập / rà soát | Xác nhận thay đổi nguồn |
|---|---|---|---|
| Người lập phiếu | Dữ kiện được cấp của hai lượt | Lập phiếu, nêu ngoại lệ | Không |
| Người rà soát | Phiếu và dấu vết của hai lượt được giao | Rà soát lập luận, yêu cầu làm rõ | Không |
| Giảng viên | Bộ dữ kiện chuẩn của bài tập | Cấp dữ kiện và phản hồi làm rõ | Có, trong phạm vi tình huống |

Ba tiêu chí chấp nhận gợi ý:

1. **Cho trước** hai quan sát HZ8C được xác nhận cùng nguồn, **khi** lập kết luận LK-D1/v1, **thì** phần B vẫn là 2 và tổng vẫn là 6, đồng thời giữ dấu vết cả hai quan sát. Không xóa quan sát để làm mất lịch sử.
2. **Cho trước** đề xuất gộp HS-D1/HS-D2 chưa được duyệt, **khi** lập phiếu, **thì** giữ nguyên hai hồ sơ và hai lượt, ghi đề xuất ở trạng thái chờ; không biến nghi ngờ thành liên kết đã xác nhận.
3. **Cho trước** kq-v2 thay kq-v1 nhưng bảng kê v1 không đổi theo bộ đề, **khi** rà soát CD-D1, **thì** ghi quan hệ thay thế của kết quả và giữ nguyên phạm vi điểm của v1. Phiên bản kết quả không thay thế xác nhận thay đổi bảng kê.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dùng mã hồ sơ người bệnh làm phạm vi duy nhất có thể che mất sai liên kết theo lượt khám?
2. Chỉ nhìn thấy hai chuỗi nhãn giống nhau đã đủ để tự kết luận đó là một bằng chứng được quan sát hai lần chưa?
3. Khi một nguồn chưa được làm rõ, vì sao “chờ làm rõ liên kết” chính xác hơn kết luận một vai chưa thực hiện nghĩa vụ?
4. Bản kết quả được điều chỉnh và bản bảng kê được điều chỉnh khác nhau ở điểm nào khi xác định phạm vi đối chiếu?
5. Có phiếu sửa được xác nhận rồi thì có được bỏ bản quan sát gốc khỏi dấu vết bài làm không? Vì sao?
6. Cụm “đã khớp học tập” có cho phép suy ra trạng thái thanh toán hoặc quyền lợi ngoài lớp học không?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. Một hồ sơ có thể có nhiều lượt với dữ kiện khác nhau. Gộp theo hồ sơ dễ làm tổng bù nhau và giấu việc một nhãn bị gán sang lượt khác; cần giữ mã lượt cùng phiên bản đang xét.
2. Chưa đủ. Phải dựa vào quy ước và xác nhận quan hệ bằng chứng do giảng viên cấp; nếu chưa rõ thì ghi ngoại lệ, không tự coi hai quan sát là độc lập hoặc cùng nguồn chỉ từ hình dạng nhãn.
3. Thiếu hoặc sai liên kết chỉ chứng minh dữ kiện chưa đủ để kết luận trong bài. Gán thành nghĩa vụ chưa thực hiện sẽ đưa ra một khẳng định không có căn cứ, hơn nữa điểm học tập không biểu diễn nghĩa vụ thực tế.
4. Kết quả là đầu ra của hoạt động dịch vụ có lịch sử riêng; bảng kê là phạm vi dòng và phân bổ điểm đang xét. Đổi phiên bản kết quả không tự đổi bảng kê; chỉ dùng thay đổi bảng kê do giảng viên xác nhận và bằng chứng đúng phiên bản đó.
5. Không. Bản gốc cùng phiếu sửa giải thích giá trị trước/sau, lý do và ai xác nhận; bỏ bản gốc làm người rà soát không truy lại được vì sao kết luận thay đổi.
6. Không. Cụm này chỉ nói dữ kiện lớp học phù hợp ở lượt, vai và phiên bản đã nêu; không xác nhận giao dịch, tài sản, dịch vụ hay quyền lợi thực nào.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi mỗi kết luận ghi rõ mã lượt và phiên bản bảng kê, không dùng mã hồ sơ hoặc lịch hẹn để thay thế.
- [ ] Dòng bảng kê truy được tới chỉ định trong bộ đề; kết quả mới không bị tính thành một dòng dịch vụ mới.
- [ ] Mỗi nhãn được đối chiếu với liên kết, vai, điểm và phiên bản giảng viên cấp; không suy nghĩa từ ký tự nhãn.
- [ ] Danh sách quan sát được phân biệt với bằng chứng; mọi quyết định xét một lần hoặc độc lập có căn cứ trong bộ đề.
- [ ] Tổng điểm và phần A/B đều được kiểm tra riêng cho từng lượt; không bù chéo giữa lượt hoặc vai.
- [ ] Sai liên kết, thiếu căn cứ và bất đồng được ghi rõ; chưa có xác nhận thì không kết luận “đã khớp học tập”.
- [ ] Khi đổi phiên bản bảng kê, phạm vi dữ kiện áp dụng được kiểm tra lại, không sao chép kết luận bản trước.
- [ ] Đề xuất gộp hồ sơ chưa được duyệt không làm đổi liên kết; trường hợp đã duyệt vẫn tra được hồ sơ và lượt gốc.
- [ ] Quyền xem, lập phiếu và xác nhận được tách; bài làm không yêu cầu mở nội dung kết quả hoặc dữ liệu ngoài phạm vi.
- [ ] Phiếu sửa giữ bản gốc, giá trị trước/sau, căn cứ và vai xác nhận, đồng thời liên kết tới bản kết luận thay thế.
- [ ] Mọi lượng và nhãn vẫn thuộc lớp học; không có dữ liệu thật, phép quy đổi điểm, hướng dẫn thanh toán hay diễn giải tài chính hoặc lâm sàng.

## 9. Tóm tắt

Đối chiếu trong bài tập phải bảo toàn bốn ranh giới: **lượt khám**, **vai chịu điểm**, **bằng chứng khác nhau** và **phiên bản áp dụng**. Một tổng điểm giống nhau không thay thế được bốn ranh giới ấy. Khi nguồn chưa rõ hoặc còn bất đồng, kết quả đúng là mô tả ngoại lệ có căn cứ và chờ xác nhận, không tự làm cho dữ liệu trông khớp.

Mọi kết luận trong bài chỉ áp dụng cho dữ liệu giả lập, nhãn mờ do giảng viên cấp và điểm học tập không chuyển đổi. Không sử dụng chúng làm hướng dẫn thanh toán, hạch toán, tài chính, pháp lý, chẩn đoán hoặc điều trị trong thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu ranh giới đối tượng và dấu vết dữ liệu trong y tế, không quy định cách chia điểm hay nhãn của bộ đề. Không cần kết nối, triển khai chuẩn hoặc thao tác trên hệ thống thật để làm bài.

1. [HL7 FHIR R4 — Encounter, mục Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): Tra sự phân biệt lượt khám với lịch hẹn, giúp giữ đúng đơn vị đối chiếu thay vì gom theo hồ sơ hoặc lịch dự kiến.
2. [HL7 FHIR R4 — Provenance, mục Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra thông tin nguồn gốc tạo/sửa tài liệu và liên kết tới phiên bản, làm cơ sở diễn đạt yêu cầu giữ bản gốc cùng căn cứ sửa trong phiếu học tập.
3. [HL7 FHIR R4 — AuditEvent, mục Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra mục đích của dấu vết sự kiện và giới hạn tiếp cận bản ghi kiểm tra; tham khảo để tách quyền rà soát với quyền đọc dữ liệu ngoài phạm vi.
