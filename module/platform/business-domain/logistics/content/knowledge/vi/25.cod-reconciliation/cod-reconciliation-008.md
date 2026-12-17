# Xác định khoản được chuyển trả chủ hàng và khoản đang chờ xác minh

> **Trọng tâm bài học:** Xác định phần COD có thể đưa vào bảng kê chuyển trả bằng chuỗi chứng cứ từ phần hàng đã giao, khoản thực thu đến nguồn tiền được phân bổ cho đúng chủ hàng. **Nguyên tắc cốt lõi:** Chỉ sử dụng một lần mỗi phần tiền đã xác minh; phải tách tiền thực giữ chờ xác minh, tiền chưa nộp đủ, tiền chưa rõ chủ sở hữu và COD chưa phát sinh để không chuyển thừa hoặc che khuất chênh lệch.

## Mục tiêu học tập

- Phân biệt điều kiện phát sinh COD với điều kiện được chuyển trả chủ hàng theo chính sách đã duyệt.
- Truy vết từng dòng đối soát qua đơn hàng, kiện hàng, vận đơn, lần giao, bằng chứng thu và khoản nộp tiền.
- Tính số đủ điều kiện chuyển mới, số tiền thực giữ và số thiếu nộp mà không cộng trùng hoặc bù tiền chưa phân bổ.
- Thiết kế quy tắc xử lý giao một phần, quét trùng, sự kiện sai thứ tự và mất kết nối trong luồng đối soát.
- Viết tiêu chí nghiệm thu kiểm chứng được việc giữ chỗ, giải tỏa khoản chờ và bảo toàn lịch sử bảng kê đã chốt.

## 1. Bài toán: không lấy tổng “đã giao” làm số tiền được chuyển

Trong đối soát COD, câu hỏi “đang có bao nhiêu tiền?” khác với “được chuyển cho chủ hàng bao nhiêu?”. Một vận đơn có bằng chứng giao hàng chưa chắc đã có bằng chứng thu tiền. Một khoản tiền đã vào tài khoản đơn vị logistics chưa chắc đã xác định được chủ hàng. Ngay cả khi xác định được cả hai, khoản đó vẫn có thể đang bị giữ để giải quyết tranh chấp hoặc đã được đưa vào một lệnh chuyển trước.

Bài học này tập trung vào việc phân loại tiền để lập bảng kê chuyển trả chủ hàng, không hướng dẫn hạch toán kế toán hay thực hiện giao dịch ngân hàng. Mục tiêu là xác định được:

- Phần đủ điều kiện đưa vào bảng kê chuyển trả.
- Phần tiền thực có nhưng chưa đủ điều kiện, kèm lý do và người xử lý.
- Phần thiếu nguồn tiền hoặc thiếu chứng cứ, không được diễn đạt nhầm thành tiền đang giữ.
- Phần chưa phát sinh nghĩa vụ thu, chẳng hạn hàng còn chờ giao.

Một bảng kê tốt phải trả lời được cho từng khoản: **tiền của ai, phát sinh từ phần hàng nào, dựa trên chứng cứ nào, đang do ai giữ, vì sao được chuyển hoặc chưa được chuyển**.

> Các con số, mã và chính sách dưới đây là tình huống minh họa tự xây dựng. Chúng không đại diện cho một hãng vận chuyển hoặc hợp đồng thực tế. Khi phân tích hệ thống thật, BA phải xác nhận chính sách quyết toán với bộ phận vận hành, tài chính và người có thẩm quyền phê duyệt.

## 2. Xác định đúng đối tượng trước khi phân loại tiền

### 2.1. Không đánh đồng đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của khách với chủ hàng; có thể gồm nhiều phần hàng | Lấy toàn bộ giá trị đơn làm COD của một lần giao một phần |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Mỗi lần quét một kiện lại cộng toàn bộ COD của đơn |
| Vận đơn | Đơn vị quản lý vận chuyển và tham chiếu đối soát theo quy trình của doanh nghiệp | Giả định một vận đơn luôn tương ứng đúng một kiện hoặc một đơn |
| Lần giao | Một lần nhân viên thực hiện giao cho người nhận; có thể thành công, thất bại hoặc giao một phần | Cộng COD dự kiến ở mọi lần giao thử |
| Sự kiện thu tiền | Ghi nhận một lần thực sự thu tiền, có số tiền và phương thức | Xem trạng thái “giao thành công” là chứng từ thu tiền đầy đủ |
| Khoản nộp tiền | Tiền người thu nộp về, tiền ngân hàng ghi có hoặc khoản thu không tiền mặt được xác nhận | Gán tiền cho vận đơn chỉ vì có số tiền giống nhau |
| Dòng phân bổ đối soát | Liên kết một phần tiền và nghĩa vụ COD với chủ hàng, kỳ, chứng cứ và kết quả phân loại | Coi cả tệp bảng kê là một khối không thể truy vết từng dòng |

Ví dụ, đơn `DH-02` gồm hai kiện `K-02A` và `K-02B`, cùng được theo dõi bằng vận đơn `VD-02`. Thỏa thuận cho phép giao một phần: giao `K-02A` thì thu 600.000 đồng, giao `K-02B` thì thu thêm 400.000 đồng. Lần giao đầu chỉ giao được `K-02A`. COD đã phát sinh ở lần này là 600.000 đồng, không phải 1.000.000 đồng và cũng không phải mỗi kiện được quét đều phát sinh 1.000.000 đồng.

Nếu mô hình doanh nghiệp tách thành hai vận đơn, BA phải thể hiện cách phân bổ mới. Không giữ quan hệ một-một chỉ vì giao diện hiện tại có một cột “mã đơn”.

### 2.2. Hai chiều phân loại độc lập

Cần phân biệt **tình trạng nguồn tiền** với **tình trạng được chuyển trả**.

| Chiều theo dõi | Những câu hỏi phải trả lời |
|---|---|
| Nguồn tiền | Đã thu hay chưa? Đang ở người thu, điểm gom tiền hay đã về tài khoản được xác nhận? Có xác định được khoản tiền cụ thể không? |
| Điều kiện chuyển | Đã rõ chủ hàng và phần nghĩa vụ chưa? Chứng cứ có phù hợp không? Có tranh chấp, khoản khấu trừ hợp lệ hoặc lệnh chuyển trước không? |

Ví dụ: 350.000 đồng đã về tài khoản nhưng đang có tranh chấp là **tiền thực có, đang giữ chờ xác minh**. Ngược lại, thiếu 20.000 đồng so với chứng từ thu là **khoản thiếu cần truy thu/xác minh**, không phải 20.000 đồng doanh nghiệp đang có để giữ lại.

## 3. Chốt chính sách áp dụng trước khi tính số được chuyển

BA không tự đặt quy tắc tài chính để lấp chỗ trống trong yêu cầu. Cần có quyết định nghiệp vụ rõ ràng cho các câu hỏi sau:

1. Điều kiện được chuyển là đã có chứng từ thu, đã thu được tiền từ người nhận, hay tiền đã thực nhận tại đầu mối do doanh nghiệp quy định?
2. Có được chuyển phần đã xác minh khi một vận đơn còn thiếu tiền không, hay phải giữ cả vận đơn/cả bảng kê?
3. Có cho giao một phần, thu một phần không? Ai được duyệt và COD được phân bổ như thế nào?
4. Khấu trừ loại phí nào, có cần chủ hàng xác nhận và chứng từ nào? Phí được thu từ người nhận không mặc nhiên là COD của chủ hàng.
5. Khi nào giữ tiền do tranh chấp? Giữ đúng phần đang tranh chấp hay toàn bộ khoản liên quan?
6. Lịch chốt kỳ, thời điểm tính đến, thời hạn nộp tiền và người được mở lại kỳ là gì?
7. Nếu tiền được thu qua kênh không tiền mặt, lấy nguồn xác nhận nào và xử lý trạng thái đang chờ/đã hoàn ra sao?
8. Nếu chuyển trước khi thu đủ hoặc có bảo lãnh thanh toán, ai chịu trách nhiệm nguồn ứng và giới hạn nào được áp dụng?

### Chính sách giả định dùng xuyên suốt ví dụ

- Đơn vị tính là VND, không có quy đổi ngoại tệ.
- Chỉ đưa vào số đủ điều kiện chuyển phần COD đã thực nhận tại tài khoản của đơn vị logistics, được phân bổ có chứng cứ đến đúng chủ hàng.
- Không ứng tiền bù thiếu. Tiền còn ở nhân viên giao nhận chưa được coi là đủ điều kiện chuyển trong tình huống này.
- Cho phép giải ngân một phần đã xác minh của vận đơn nếu phần đó xác định được độc lập; không chia theo tỷ lệ tùy ý từ một khoản nộp chưa rõ phân bổ.
- Chỉ khấu trừ phí khi có căn cứ hợp đồng và chứng từ đã xác nhận. Không lấy chênh lệch chưa rõ nguyên nhân để tự tạo phí.
- Tranh chấp được giữ theo đúng phạm vi đã được phê duyệt. Ví dụ có một khoản đang bị tranh chấp toàn bộ thì giữ toàn bộ khoản đó.
- Khoản đang được giữ chỗ trong bảng kê đã duyệt/lệnh chuyển chưa kết thúc không được đưa vào bảng kê khác.
- Bảng kê được chốt tại 18:00 ngày D. Sự kiện đến sau mốc này được ghi nhận vào luồng điều chỉnh hoặc kỳ tiếp theo theo quy trình được duyệt, không sửa âm thầm bảng kê đã chốt.

Nếu thay một trong các chính sách trên, số được chuyển có thể thay đổi dù dữ liệu giao hàng không thay đổi. Báo cáo vì vậy cần thể hiện phiên bản chính sách và mốc dữ liệu được dùng.

## 4. Bộ chứng cứ tối thiểu cho một khoản chuyển trả

### 4.1. Nối chuỗi hàng hóa với chuỗi tiền

```mermaid
flowchart TD
    A["Đơn hàng và quy tắc COD được duyệt"] --> B["Kiện, vận đơn, lần giao và bằng chứng giao hàng"]
    B --> C["Xác nhận thực thu, người thu và phương thức"]
    C --> D["Đối chiếu bảng kê nộp tiền và chứng từ ngân hàng"]
    D --> E{"Đủ căn cứ phân bổ nguồn tiền cho chủ hàng?"}
    E -->|Chưa| F["Mở hồ sơ xác minh, tách tiền thực có và phần thiếu"]
    E -->|Có| G["Kiểm tra tranh chấp, phí, lịch sử chuyển và giữ chỗ"]
    G --> H{"Còn phần đủ điều kiện chưa giữ chỗ?"}
    H -->|Không| L["Ghi đúng nhóm giữ, phí, giữ chỗ hoặc đã chuyển"]
    H -->|Có| I["Lập bảng kê và kiểm tra lại khi phê duyệt"]
    I --> J["Giữ chỗ duy nhất cho phần tiền được duyệt"]
    F --> K["Quyết định có chứng cứ và đúng thẩm quyền"]
    K --> D
```

Nhật ký quét mã cho biết hàng đã đi qua đâu và được bàn giao cho ai. Nó hỗ trợ kiểm tra trách nhiệm, nhưng một lần quét “giao thành công” không thay thế bằng chứng số tiền thực thu. Tương tự, bằng chứng giao hàng có chữ ký chỉ xác nhận những nội dung được ghi trên đó; không tự suy ra người nhận đã trả đủ COD nếu chứng từ không chứa xác nhận thu tiền phù hợp.

### 4.2. Dữ liệu cần giữ ở từng dòng phân bổ

| Nhóm | Trường nghiệp vụ cần có |
|---|---|
| Định danh | Chủ hàng, đơn hàng, vận đơn, kiện/phần hàng nếu cần, lần giao, mã sự kiện thu |
| COD | COD được duyệt cho phần giao, phiên bản điều chỉnh, số thực thu, phương thức và người thu |
| Hàng và bàn giao | Kết quả giao, bằng chứng giao phần nào, thời gian, người bàn giao/nhận và sự kiện sửa sai |
| Nguồn tiền | Mã khoản nộp/giao dịch, số thực nhận, ngày giá trị nếu có, số đã phân bổ cho dòng này |
| Quyết định | Số đủ điều kiện, số tiền thực giữ lại, thiếu tiền, lý do, hồ sơ tranh chấp/điều chỉnh |
| Quyết toán | Kỳ chốt, phiên bản bảng kê, phần đã giữ chỗ, đã chuyển, thất bại hoặc hoàn về |
| Trách nhiệm | Người/nhóm xử lý, hạn xử lý, người duyệt và chứng cứ cho quyết định |

Một khoản nộp tiền có thể bao phủ nhiều vận đơn, một vận đơn cũng có thể được nộp qua nhiều khoản. Cần quan hệ phân bổ với số tiền cụ thể, không chỉ một ô “đã đối soát”.

**Ví dụ:** khoản nộp `NT-10` là 1.100.000 đồng, có bảng kê được xác nhận phân bổ 500.000 đồng cho `VD-01` và 600.000 đồng cho phần đã giao của `VD-02`. Tổng phân bổ bằng 1.100.000 đồng. Nếu chỉ biết hai vận đơn có COD như trên nhưng không có căn cứ xác nhận khoản nộp bao phủ chúng, việc số tiền cộng vừa khớp không đủ để tự động kết luận.

## 5. Phân nhóm số dư và tránh cộng trùng

### 5.1. Các nhóm cần thể hiện riêng

| Nhóm | Ý nghĩa | Có vào bảng kê chuyển mới không? |
|---|---|---|
| Đủ điều kiện, chưa giữ chỗ | Tiền đã xác minh, đúng chủ hàng, không còn chặn chuyển và chưa được dùng ở nơi khác | Có thể đưa vào sau bước kiểm tra/phê duyệt |
| Đã giữ chỗ | Phần đủ điều kiện đã gắn vào bảng kê/lệnh chuyển đang xử lý | Không đưa thêm lần nữa |
| Tiền thực giữ chờ xác minh | Tiền đã có nhưng chứng cứ, phân bổ hoặc tranh chấp chưa được giải quyết | Chưa |
| Tiền chưa phân bổ được chủ sở hữu | Tiền đã về nhưng chưa nối được đến đúng chủ hàng/nghĩa vụ | Chưa, không tự gán cho chủ hàng gần đúng |
| Đã thu nhưng chưa về đủ | Có căn cứ đã thu, nhưng người thu/đầu mối chưa nộp đủ theo chính sách | Chưa trong ví dụ; theo dõi trách nhiệm nộp thiếu |
| COD chưa phát sinh | Hàng chưa giao, giao thất bại hoặc phần hàng chưa được thu theo thỏa thuận | Không; không phải tiền giữ chờ xác minh |
| Khấu trừ/hoàn được duyệt | Có căn cứ riêng để xử lý thay vì chuyển cho chủ hàng | Không chuyển phần đó theo bảng kê này |
| Đã chuyển thành công | Có kết quả chuyển đã được xác nhận, không chỉ có yêu cầu chuyển | Không đưa lại vào bảng kê mới |

Khoản “chưa về đủ” và khoản “tiền thực giữ chờ xác minh” có thể cùng liên quan đến một vận đơn nhưng là hai lượng khác nhau. Phải ghi rõ chúng đo cái gì trước khi cộng tổng.

### 5.2. Công thức ở phạm vi tiền đã xác nhận

Với một tập dòng đã xác định đúng chủ hàng, cùng kỳ chốt, đặt:

- `F`: tiền COD đã thực nhận và phân bổ xác nhận cho tập dòng.
- `H`: phần trong `F` đang bị giữ chờ xác minh.
- `K`: phần trong `F` dành cho phí khấu trừ/hoàn trả đã duyệt theo phạm vi đang xét.
- `P`: phần trong `F` đã chuyển thành công trước đó.
- `R`: phần trong `F` đã giữ chỗ cho bảng kê/lệnh chuyển đang xử lý khác, chưa nằm trong `P`.
- `E`: phần còn có thể đưa vào bảng kê chuyển mới.

```text
E = F − H − K − P − R
```

Công thức chỉ đúng khi các phần đã được tách **không chồng lấn**. Một khoản vừa tranh chấp vừa nằm trong đề nghị chuyển không được trừ hai lần. Quy trình phải giải quyết xung đột: dừng/thu hồi phần giữ chỗ chưa thực hiện nếu được phép, rồi mới phân loại sang giữ chờ xác minh.

`E < 0` là dấu hiệu dữ liệu, phạm vi hoặc phân bổ chưa nhất quán, không phải số âm hợp lệ để lặng lẽ ép về 0. Hệ thống cần chặn dòng và yêu cầu kiểm tra nguyên nhân. Nếu có khoản thu hồi sau khi đã chuyển, tạo nghĩa vụ thu hồi/điều chỉnh riêng theo chính sách, không sửa lịch sử chuyển thành công để làm công thức đẹp hơn.

Không lấy `COD dự kiến − tiền thực nhận` làm “tiền đang giữ”. Đó có thể là hàng chưa giao, tiền chưa thu, tiền chưa nộp hoặc chênh lệch chưa rõ bản chất.

## 6. Sản phẩm mẫu: lập số chuyển trả tại mốc chốt

### 6.1. Dữ kiện

Tại 18:00 ngày D, các khoản dưới đây chưa có phần đã chuyển hoặc đang giữ chỗ. Các số tiền được trình bày bằng **đồng**, không phải nghìn đồng.

| Mã dòng | Chủ hàng, hàng hóa và bằng chứng | COD đã có căn cứ xác nhận thực thu | Tiền đã về và tình trạng phân bổ |
|---|---|---:|---|
| L01 | Chủ hàng A, `VD-01`: giao đủ, bằng chứng giao và thu hợp lệ | 500.000 | 500.000, phân bổ đã xác nhận |
| L02 | Chủ hàng A, `DH-02/VD-02`: giao kiện A theo quyền giao một phần; kiện B chưa giao | 600.000 | 600.000 cho phần đã giao, phân bổ đã xác nhận |
| L03 | Chủ hàng A, `VD-03`: chứng từ thu hợp lệ 450.000; nhân viên mới nộp 430.000, liên kết nộp tiền riêng được xác nhận | 450.000 | 430.000 xác định độc lập thuộc vận đơn; thiếu 20.000 chưa nộp |
| L04 | Chủ hàng A, `VD-04`: một lần quét thành công sai đã được xác minh và sửa có dấu vết; giao thực tế thất bại, không thu | 0 | 0; COD dự kiến nếu giao là 300.000 |
| L05 | Chủ hàng B, `VD-05`: một lần thu 500.000; thiết bị gửi lặp cùng sự kiện sau mất kết nối | 500.000 | 500.000; một giao dịch nộp, không có lần thu thứ hai |
| L06 | Chủ hàng B, `VD-06`: đã giao, đã thu, nhưng hồ sơ tranh chấp đã được duyệt giữ toàn bộ khoản này | 350.000 | 350.000 đã xác nhận, bị giữ chờ quyết định |
| L07 | Chủ hàng B, `VD-07`: giao và thu hợp lệ; hợp đồng cho khấu trừ phí 30.000, chứng từ phí đã xác nhận | 240.000 | 240.000 đã phân bổ, gồm phần dành cho phí |
| L08 | Khoản ghi có `GC-08`: chưa đủ thông tin để xác định chủ hàng/vận đơn, không có bằng chứng nối khoản tiền này với L03 | Chưa xác định | 200.000 tiền thực nhận chưa phân bổ |

Ở L02, phần COD của kiện B là 400.000 đồng. Chủ hàng đã duyệt phân bổ 600.000/400.000 trước khi giao. Không có khoản hoàn tiền nào đang chờ ở các dòng khác. Ở L03, chính sách cho phép chuyển phần đã xác minh độc lập và không ứng bù 20.000 đồng thiếu.

### 6.2. Kết quả phân loại

| Dòng | Đủ điều kiện chuyển mới | Tiền thực giữ chờ xác minh | Tiền chưa phân bổ | Phí được duyệt | Đã thu nhưng chưa nộp đủ |
|---|---:|---:|---:|---:|---:|
| L01 | 500.000 | 0 | 0 | 0 | 0 |
| L02 | 600.000 | 0 | 0 | 0 | 0 |
| L03 | 430.000 | 0 | 0 | 0 | 20.000 |
| L04 | 0 | 0 | 0 | 0 | 0 |
| L05 | 500.000 | 0 | 0 | 0 | 0 |
| L06 | 0 | 350.000 | 0 | 0 | 0 |
| L07 | 210.000 | 0 | 0 | 30.000 | 0 |
| L08 | 0 | 0 | 200.000 | 0 | Chưa xác định |
| **Tổng xác định được** | **2.240.000** | **350.000** | **200.000** | **30.000** | **20.000** |

Cột cuối không được cộng vào tổng tiền thực nhận. Với L08, “chưa xác định” không có nghĩa là phát sinh thêm 200.000 đồng thiếu; đây chỉ là khoản tiền chưa biết nguồn nghĩa vụ.

**Đối chiếu tiền thực nhận trong tình huống:**

```text
Tiền thực nhận                         = 2.820.000
Đủ điều kiện chuyển                    = 2.240.000
Tiền thực giữ chờ xác minh              =   350.000
Tiền thực nhận chưa phân bổ             =   200.000
Phần dành cho phí đã duyệt              =    30.000

2.820.000 = 2.240.000 + 350.000 + 200.000 + 30.000
```

Các khoản đã gắn đúng chủ hàng có chứng cứ thực thu tổng cộng 2.640.000 đồng, trong khi tiền đã về có phân bổ cho các chủ hàng là 2.620.000 đồng. Chênh lệch 20.000 đồng là L03. Khoản 200.000 đồng của L08 không được dùng để bù chênh lệch này khi chưa có căn cứ.

**Theo chủ hàng:**

- Chủ hàng A: đủ điều kiện 1.530.000 đồng, thiếu nộp 20.000 đồng. Phần chưa giao của L02 là 400.000 đồng và COD dự kiến L04 là 300.000 đồng không vào số đã thu hoặc số tiền giữ.
- Chủ hàng B: đủ điều kiện 710.000 đồng, tiền giữ chờ xác minh 350.000 đồng, phí khấu trừ 30.000 đồng.
- Chưa xác định chủ hàng: 200.000 đồng được theo dõi riêng, không xuất hiện như khoản phải trả của A hoặc B.

Nếu hợp đồng yêu cầu giữ cả vận đơn khi thiếu nộp, L03 phải chuyển 430.000 đồng sang tiền thực giữ chờ xác minh, làm số đủ điều kiện toàn bộ ví dụ còn 1.810.000 đồng. Số thiếu nộp vẫn là 20.000 đồng. Đây là thay đổi do chính sách, không phải do phát hiện tiền bị mất thêm.

### 6.3. Sản phẩm bàn giao từ dữ liệu đến quyết định

Đầu ra hoàn chỉnh ở phạm vi bài học là **bộ số liệu đề nghị chuyển và danh sách khoản chưa chuyển có căn cứ**, chưa phải xác nhận đã trả tiền. Với dữ liệu tại 18:00 ngày D, người đối soát bàn giao bảng phân loại chi tiết ở mục 6.2 cùng phần tổng hợp sau:

| Phạm vi | Đề nghị đưa vào bảng kê mới | Khoản chưa chuyển và hành động tiếp theo |
|---|---:|---|
| Chủ hàng A | 1.530.000 đồng từ L01, L02 và phần xác minh của L03 | Theo dõi riêng 20.000 đồng thiếu nộp ở L03, giao đầu mối quản lý người thu xác minh; không giữ lại thêm 20.000 đồng không thực có |
| Chủ hàng B | 710.000 đồng từ L05 và phần còn lại của L07 | Giữ 350.000 đồng tại L06 theo hồ sơ tranh chấp; tách 30.000 đồng phí đã duyệt ở L07 |
| Chưa xác định chủ hàng | 0 đồng | Mở hồ sơ phân bổ 200.000 đồng GC-08; nhóm đối soát yêu cầu đầu mối nộp tiền cung cấp bảng kê/chứng cứ liên kết, chưa gán cho A hoặc B |

Mỗi hồ sơ chờ ghi mã dòng, số tiền, căn cứ hiện có, chứng cứ còn thiếu, nhóm chịu trách nhiệm và hạn theo SLA được duyệt. Khi chính sách chưa quy định SLA, phải yêu cầu chốt thời hạn trước khi vận hành; không tự ghi một ngày trả tiền chưa được cam kết. Bảng kê cho A và B được tách quyền xem, còn GC-08 chỉ nằm trong hàng chờ nội bộ.

Trước phê duyệt, kiểm tra lại phiên bản dữ liệu, các khoản chặn và phần giữ chỗ. Nếu không có thay đổi, có thể đề nghị giữ chỗ đúng 2.240.000 đồng, gắn từng dòng/phần tiền với bảng kê tương ứng. Sau giữ chỗ, 2.240.000 đồng chuyển sang nhóm đã giữ chỗ, không còn là số khả dụng cho một bảng kê mới; tổng tiền thực nhận vẫn 2.820.000 đồng. Chỉ luồng có kết quả chuyển được xác nhận mới ghi nhận đã chuyển thành công.

### 6.4. Phân tích lựa chọn thiết kế và nghiệm thu

1. **Phân bổ đến phần hàng và khoản tiền cụ thể:** L02 dùng phân bổ 600.000/400.000 đã được duyệt, còn L03 chỉ cho chuyển phần 430.000 có chứng cứ độc lập. Cách này phản ánh đúng giao một phần và không chia đều khoản nộp chỉ để làm khớp tổng.
2. **Tách số dư tiền khỏi trách nhiệm thu/nộp:** 20.000 đồng L03 là số chưa nộp, không nằm trong nguồn tiền 2.820.000 đồng. Nhờ vậy, báo cáo cho người xử lý nêu đúng trách nhiệm mà không làm tăng tiền giữ hoặc tiền có thể chuyển.
3. **Giữ chỗ trước khi xác nhận đã chuyển:** Cùng một phần tiền chỉ được một bảng kê chiếm dụng. Khi mất phản hồi chuyển, giữ nguyên ràng buộc và tra cứu kết quả thay vì tạo yêu cầu mới gây chuyển lặp.
4. **Lưu ảnh chụp và quyết định điều chỉnh:** L05 gửi lặp không làm tăng tiền; L06 được giải tỏa sau mốc chốt phải có quyết định và liên kết kỳ sau. Thiết kế này cho phép tái hiện số người duyệt đã thấy, thay vì ghi đè lịch sử.

| Given — Điều kiện ban đầu | When — Sự kiện | Then — Kết quả phải quan sát được |
|---|---|---|
| L02 chỉ giao kiện A, phân bổ được duyệt 600.000/400.000 và đã nhận đủ tiền của kiện A | Lập bảng phân loại tại mốc chốt | Đủ điều kiện 600.000; phần 400.000 chưa phát sinh thu; không đưa 1.000.000 vào bảng kê |
| L05 đã có khoản thực thu và nguồn tiền 500.000 được xác nhận | Nhận lại cùng định danh sự kiện sau mất kết nối | Vẫn một khoản thu 500.000; có dấu vết gửi lặp, tổng đề nghị vẫn 2.240.000 |
| GC-08 có 200.000 đồng nhưng chưa có căn cứ chủ sở hữu; L03 thiếu nộp 20.000 đồng | Chạy đối soát | Không phân bổ GC-08 để bù L03; hai hồ sơ được theo dõi riêng đúng số tiền |
| Bảng kê đã giữ chỗ 500.000 đồng của L01 | Một người khác chọn cùng phần tiền cho bảng kê mới | Không giữ chỗ lần hai; hiển thị bảng kê đang chiếm dụng và không khẳng định tiền đã chuyển |

## 7. Quy trình quyết định cho từng khoản

### Bước 1. Chốt phạm vi và ảnh chụp dữ liệu

Chọn chủ hàng, kỳ, đồng tiền và mốc chốt. Ghi cả thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận dữ liệu. Xác định quy tắc xử lý sự kiện gửi muộn. Không trộn giao dịch ghi có sau mốc chốt vào kỳ trước chỉ vì chứng từ được tạo từ hôm trước.

Kết quả bước này là một tập dữ liệu có phiên bản, để người duyệt có thể tái hiện số liệu mình đã duyệt.

### Bước 2. Xác định phần giao thực sự được phép thu

Đọc kết quả từng lần giao và bằng chứng phần hàng đã giao. Đối chiếu COD được duyệt cho phần đó, kể cả điều chỉnh trước giao. Với giao một phần chưa có quy tắc phân bổ, tạm chặn khoản liên quan để xác minh, không tự chia tiền theo số kiện hay khối lượng.

### Bước 3. Xác nhận số thực thu và loại bỏ gửi lặp

Dùng định danh sự kiện thu và chứng từ, không cộng theo số dòng log. Kiểm tra các lần giao lại có thực sự thu tiền lần nữa hay chỉ gửi lại trạng thái. Khi nghi có thu trùng thật, mở hồ sơ riêng để xác minh khoản cần hoàn; không tự xóa một trong hai lần thu chỉ vì số tiền giống nhau.

### Bước 4. Đối chiếu nguồn tiền và phân bổ

Kiểm tra khoản nộp/giao dịch đã xác nhận, số tiền còn được phân bổ, chủ thể nộp và liên kết bảng kê. Bảo đảm một phần của khoản tiền không được phân bổ hai lần. Tiền ghi có không rõ nội dung được đưa vào hàng chờ xác minh với người xử lý, không ép khớp theo số tiền gần đúng.

### Bước 5. Áp dụng các khoản chặn và khấu trừ hợp lệ

Kiểm tra tranh chấp, hoàn tiền, khoản giữ theo hợp đồng, phí đã được duyệt và lịch sử chuyển. Mỗi khoản giảm số được chuyển phải có số tiền cụ thể, mã lý do, căn cứ và thẩm quyền. “Nhân viên chưa giải trình” không đủ rõ nếu không chỉ ra khoản nào, chứng từ nào đang thiếu và ai phải xử lý.

### Bước 6. Lập và duyệt bảng kê

Tạo bảng kê từ phần đủ điều kiện chưa giữ chỗ. Khi bảng kê được xác nhận giữ chỗ, phần tiền đó không còn khả dụng cho bảng kê khác. Nếu hồ sơ thay đổi giữa lúc lập và duyệt, đánh dấu bảng kê cần tính lại/duyệt lại theo phạm vi ảnh hưởng.

### Bước 7. Ghi nhận kết quả chuyển và phần còn lại

Tách rõ “đã lập bảng kê”, “đã duyệt”, “đã gửi yêu cầu chuyển” và “đã chuyển thành công”. Chỉ khi có kết quả xác nhận mới giảm số chờ thanh toán tương ứng. Trạng thái chưa rõ do mất kết nối phải đi vào kiểm tra kết quả, không lập ngay một yêu cầu chuyển mới.

Nếu xác nhận chuyển thất bại, giải phóng phần giữ chỗ theo quy trình được duyệt. Nếu đã chuyển rồi tiền hoàn về, ghi sự kiện hoàn về và mở lại phần có thể xử lý đúng số tiền, không giả định lệnh ban đầu chưa từng tồn tại.

## 8. Quy tắc trạng thái và tiêu chí nghiệm thu quan trọng

Các trạng thái dưới đây thuộc **dòng đối soát**, không thay thế trạng thái vận chuyển. Một kiện có thể đã giao thành công trong khi tiền của nó vẫn chờ xác minh.

| Tình huống | Quy tắc nghiệp vụ | Tiêu chí nghiệm thu quan sát được |
|---|---|---|
| Giao đủ và thu đủ | Chỉ chuyển sang đủ điều kiện khi chuỗi giao, thu, nguồn tiền và chủ hàng đều xác nhận | POD hợp lệ nhưng chưa có nguồn tiền theo chính sách thì số đủ điều kiện vẫn bằng 0; lý do hiển thị rõ |
| Giao một phần | Chỉ tính COD của phần giao được cho phép và có phân bổ được duyệt | Đơn 1.000.000 giao phần 600.000: chỉ 600.000 có thể đủ điều kiện; 400.000 còn lại là chưa phát sinh thu, không phải tiền giữ |
| Quét trùng | Gửi lặp cùng sự kiện không tạo nghĩa vụ hoặc khoản thu mới | Gửi lại cùng mã sự kiện thu 500.000 hai lần: một khoản thu, một liên kết nguồn tiền, không tăng số được chuyển |
| Hai lần thu cùng số tiền | Không dùng riêng số tiền/thời điểm gần nhau để kết luận trùng | Hai chứng từ thu độc lập đều được giữ để kiểm tra; nếu nghi thu thừa thì khoản liên quan bị chặn và có hồ sơ xử lý |
| Cập nhật sai thứ tự | Trạng thái đến sau không tự động thắng chứng cứ đã được xác nhận | Log “đang giao” đến muộn sau POD không xóa khoản thu; log “giao thành công” sai đã bị đính chính không tự mở lại số được chuyển |
| Thiết bị mất kết nối | Chưa có dữ liệu không đồng nghĩa chưa thu; nhưng cũng không suy đoán đã thu để chuyển | Trước khi đồng bộ: hiển thị thiếu chứng cứ; sau đồng bộ: nối đúng lần giao và không cộng lặp; nếu quá mốc chốt thì tạo điều chỉnh theo chính sách |
| Nộp thiếu tiền | Tách phần đã về với phần còn phải nộp, áp dụng đúng chính sách chuyển một phần | Thu 450.000, nộp xác minh 430.000: hiển thị thiếu 20.000; chỉ cho chuyển 430.000 nếu chính sách cho phép và phân bổ độc lập |
| Nộp thừa/chưa rõ nguồn | Không tự coi phần thừa là doanh thu hay COD của người có số thiếu gần nhất | Khoản ghi có 200.000 chưa rõ nguồn vẫn ở hàng chờ phân bổ, không được bù L03 |
| Có tranh chấp | Giữ đúng số tiền và phạm vi được phê duyệt, có căn cứ | Giữ toàn bộ 350.000 của L06: dòng không được vào bảng kê; các dòng độc lập của chủ hàng B không tự bị giữ theo |
| Thay đổi khi đã giữ chỗ | Không cho cùng một phần tiền vừa khả dụng vừa nằm trong bảng kê đang xử lý | Hai nhân viên lập bảng kê đồng thời cho cùng 500.000: chỉ một bảng kê giữ chỗ thành công |
| Mất kết nối khi gửi lệnh | Trạng thái chưa rõ không được xem là thất bại chắc chắn | Chưa nhận phản hồi: phần tiền tiếp tục bị khóa, có việc xác minh kết quả, không tạo thanh toán lặp |
| Khoản hoàn sau khi đã chuyển | Ghi nghĩa vụ điều chỉnh/thu hồi riêng có liên kết lịch sử | Bảng kê cũ và chứng từ chuyển vẫn xem được; số điều chỉnh không được ghi ngược thành tiền chưa từng chuyển |

### 8.1. Quy tắc cho sự kiện đến sai thứ tự

Không nên thiết kế bằng một quy tắc duy nhất như “lấy dòng có thời gian mới nhất”. Đồng hồ thiết bị có thể lệch; sự kiện có thể đến muộn; một bản đính chính đã phê duyệt có thẩm quyền khác một lần quét thông thường.

BA cần chỉ rõ:

- Mỗi sự kiện thuộc lần giao nào và phiên bản nghiệp vụ nào.
- Sự kiện nào xác nhận, sự kiện nào thay thế/đính chính sự kiện trước.
- Người nào có quyền phê duyệt việc đổi kết quả giao hoặc số thu.
- Phần tiền nào bị ảnh hưởng, có đang ở bảng kê đã duyệt hay không.

Ví dụ, sự kiện `giao thất bại` của lần giao 1 đến sau sự kiện `giao thành công, thu tiền` của lần giao 2. Không đổi vận đơn về thất bại hoặc hủy số thực thu của lần 2 chỉ vì thứ tự nhận dữ liệu. Ngược lại, một quyết định đính chính đúng thẩm quyền phải được kiểm tra tác động đến khoản tiền đang chờ chuyển.

### 8.2. Kiểm tra lại ở thời điểm phê duyệt

Một dòng đủ điều kiện lúc 17:30 có thể có tranh chấp mới lúc 17:50. Nếu bảng kê chỉ kiểm tra lúc chọn dòng mà không kiểm tra lúc duyệt/giữ chỗ, khoản bị chặn vẫn có thể đi vào lệnh chuyển.

Tiêu chí nghiệm thu cần nêu: khi hồ sơ tranh chấp hợp lệ phát sinh trước lúc bảng kê được giữ chỗ, hệ thống phải nhận diện dòng liên quan và không chốt chuyển dòng đó. Khi tiền đã ở lệnh xử lý không thể hủy, chuyển sang luồng xử lý ngoại lệ, thông báo đúng người, không giả vờ đã thu hồi được tiền.

## 9. Tổ chức hàng chờ xác minh để tiền không bị treo vô hạn

“Chờ xác minh” không phải trạng thái kết thúc. Mỗi hồ sơ cần có:

1. **Đối tượng cụ thể:** dòng COD, khoản nộp hoặc phần tiền nào bị ảnh hưởng.
2. **Số tiền:** tiền thực giữ, tiền chưa về và tiền chưa phân bổ phải ghi riêng.
3. **Mã lý do:** thiếu bằng chứng thu, thiếu nguồn tiền, chưa phân bổ, tranh chấp giao một phần, nghi thu lặp, sai điều chỉnh COD hoặc lý do khác đã được định nghĩa.
4. **Chứng cứ còn thiếu và bên cung cấp:** nhân viên giao nhận, thủ quỹ, điều phối, chủ hàng hoặc bộ phận xử lý thanh toán.
5. **Người chịu trách nhiệm và hạn xử lý:** bắt đầu tính từ mốc nào; quá hạn chuyển cấp nào.
6. **Quyết định kết thúc:** cho chuyển, khấu trừ/hoàn được duyệt, chuyển sang nghĩa vụ nộp thiếu hoặc xác nhận không phát sinh thu.
7. **Dấu vết phê duyệt:** ai quyết định, lúc nào, căn cứ nào và ảnh hưởng đến kỳ nào.

**Ví dụ xử lý L06:** sau khi xác minh, người có thẩm quyền duyệt trả lại người nhận 100.000 đồng và cho chuyển chủ hàng 250.000 đồng. Khi quyết định có đủ hiệu lực theo quy trình, giải tỏa trạng thái giữ 350.000 đồng, phân bổ 100.000 đồng sang khoản hoàn được duyệt và 250.000 đồng sang phần đủ điều kiện mới. Không tăng số chuyển thêm cả 350.000 đồng rồi lại tạo hoàn 100.000 đồng độc lập trên cùng nguồn tiền.

Nếu quyết định phát sinh sau lúc chốt ngày D, lưu nó dưới điều chỉnh hoặc kỳ tiếp theo theo chính sách đã nêu. Bảng kê ngày D vẫn giữ được ảnh chụp và liên kết đến quyết định mới.

## 10. Thông tin trên bảng kê cho chủ hàng và màn hình nội bộ

### Bảng kê chuyển trả cho từng chủ hàng

Chủ hàng cần thấy ít nhất: kỳ, số bảng kê/phiên bản, vận đơn/phần hàng, COD thực thu đã xác nhận, tiền đã đối soát, phí khấu trừ hợp lệ, số được chuyển, số còn chờ và lý do gắn với từng khoản. Tổng phải khớp các dòng chi tiết và không trộn đồng tiền.

Nếu cần hiện khoản thiếu nộp, phải ghi “đã thu, chưa nộp đủ” thay vì dùng chung nhãn “giữ lại”. Thời điểm dự kiến xử lý chỉ hiển thị khi có căn cứ, không tự hứa ngày trả tiền cho hồ sơ chưa xác minh.

### Màn hình vận hành nội bộ

Cần bổ sung chuỗi bàn giao, nhân viên/người giữ tiền, bảng kê nộp, mã giao dịch, số dư chưa phân bổ, mã chứng cứ, lịch sử đính chính và người phụ trách hồ sơ. Người làm đối soát phải mở được từ tổng tiền xuống các nguồn cấu thành và đi ngược từ một khoản nộp đến các dòng đã sử dụng khoản đó.

Không đưa vào bảng kê của chủ hàng A dữ liệu chi tiết của chủ hàng B hoặc khoản chưa xác định chủ sở hữu. Với người dùng bên ngoài, chỉ hiển thị thông tin trong phạm vi được phép; dữ liệu nội bộ cần thiết để điều tra không mặc nhiên là dữ liệu chia sẻ cho mọi chủ hàng.

### Các tổng kiểm soát tối thiểu

- Tổng phân bổ của một khoản nộp không vượt phần thực nhận có thể dùng.
- Tổng số đủ điều kiện, giữ tiền, khấu trừ/hoàn, đã chuyển và giữ chỗ khớp phần tiền đã xác nhận trong cùng phạm vi.
- Tổng theo chủ hàng khớp các dòng của chủ hàng đó, không lấy tiền chưa phân bổ để bù.
- Mọi khoản chờ đều có lý do và người xử lý; mọi phần được giải tỏa đều có quyết định.
- Một định danh dòng/phần tiền không xuất hiện trong hai bảng kê còn hiệu lực với cùng giá trị đã giữ chỗ.
- Khoản chuyển chưa rõ kết quả không được giải phóng chỉ vì yêu cầu bị quá thời gian chờ phản hồi.

Các kiểm soát này phục vụ đối soát và kiểm toán hợp lệ. Không sửa log, tạo chứng từ giả, đổi thời điểm hoặc tách khoản để che khuất chênh lệch. Sai sót phải được xử lý bằng đính chính và chứng cứ có dấu vết.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy tổng COD của mọi vận đơn “đã giao” để lập số chuyển | Nhầm kết quả giao với chứng cứ thu và nguồn tiền; có thể chuyển cả khoản chưa thu hoặc chưa nộp | Sai: POD có là chuyển đủ. Đúng: kiểm tra phần giao được phép thu, chứng từ thu và tiền thực nhận đã phân bổ theo chính sách |
| Ghi khoản thiếu 20.000 là tiền đang giữ, rồi dùng tiền ghi có chưa rõ nguồn để bù | Trộn trách nhiệm nộp với nguồn tiền và chủ sở hữu; báo cáo có vẻ cân nhưng mất khả năng truy trách nhiệm | Tách 430.000 tiền đã về, 20.000 thiếu nộp và GC-08 200.000 chưa phân bổ; chỉ liên kết khi có căn cứ được xác nhận |
| Cộng tiền theo số dòng quét hoặc loại trùng chỉ vì cùng số tiền | Thiết bị gửi lặp làm tăng giả khoản thu, còn hai lần thu thật có thể bị xóa nhầm | Dùng mã sự kiện thu, lần giao và chứng từ; gửi lại cùng sự kiện không cộng mới, hai chứng từ khác nhau phải được giữ để xác minh |
| Dùng sự kiện nhận sau cùng để ghi đè kết quả đã xác nhận | Sự kiện đến muộn có thể thuộc lần giao trước; khoản đã thu bị hủy sai hoặc khoản giao thất bại lại được mở chuyển | Kiểm tra định danh lần giao, quan hệ đính chính và thẩm quyền; không lấy riêng thứ tự nhận làm quyết định |
| Tự chia COD đều theo số kiện khi giao một phần | Thiếu quy tắc phân bổ được duyệt; có thể thu sai từ người nhận hoặc trả sai cho chủ hàng | Chặn phần chưa rõ, xin xác nhận phân bổ; ví dụ hai kiện được duyệt 600.000/400.000 thì không chia thành 500.000/500.000 |
| Cho cùng 500.000 xuất hiện ở hai bảng kê vì chưa thấy xác nhận đã chuyển | Bỏ qua giữ chỗ; thao tác đồng thời hoặc mất phản hồi gây chuyển lặp | Kiểm tra và giữ chỗ duy nhất trước duyệt; khi chưa rõ kết quả phải xác minh yêu cầu hiện có, chỉ giải phóng khi có căn cứ |
| Gộp mọi khoản chưa chuyển dưới nhãn “đang giữ”, không có người xử lý | Không phân biệt tiền thật, tiền thiếu và COD chưa phát sinh; hồ sơ treo không ai chịu trách nhiệm | Dùng các nhóm riêng; mỗi khoản chờ có mã lý do, số tiền, chứng cứ thiếu, người xử lý và hạn theo SLA |

## Bài thực hành

Các bài độc lập, không cộng dồn thay đổi. Đơn vị là đồng Việt Nam. Chỉ chuyển tiền đã thực nhận và được phân bổ xác nhận; không ứng bù. Phí chỉ được trừ khi đã duyệt. Mỗi bài yêu cầu nêu căn cứ, không chỉ đưa tổng số.

### Bài 1. Phân loại cơ bản

Chủ hàng C có ba vận đơn chưa chuyển và chưa giữ chỗ: X1 giao đủ, chứng từ thu và tiền đã về được xác nhận 320.000; X2 giao đủ, chứng từ thu 180.000 nhưng tiền vẫn ở nhân viên; X3 chưa giao, COD dự kiến 250.000. Không có phí hoặc tranh chấp.

**Yêu cầu:** Lập bảng ba dòng thể hiện số đủ điều kiện chuyển, đã thu chưa nộp, COD chưa phát sinh và tiền thực giữ chờ xác minh. Giải thích vì sao không dùng tổng COD dự kiến làm số chuyển.

### Bài 2. Đổi phạm vi giữ khi thiếu nộp

Một kỳ có tiền thực nhận 2.820.000, gồm đủ điều kiện chuyển 2.240.000, tiền thực giữ chờ xác minh 350.000, tiền chưa phân bổ 200.000 và phí đã duyệt 30.000. Trong số đủ điều kiện có 430.000 của một vận đơn đã thu 450.000 nhưng mới nộp 430.000; phần thiếu 20.000 được theo dõi ngoài tổng tiền thực nhận. Không có khoản đã giữ chỗ hoặc đã chuyển.

Doanh nghiệp đổi sang chính sách giữ toàn bộ tiền thực có của một vận đơn nếu vận đơn còn thiếu nộp.

**Yêu cầu:** Tính lại số đủ điều kiện, tiền thực giữ và thiếu nộp. Viết phép kiểm tra bảo toàn 2.820.000 và chỉ ra khoản không được đưa vào phép cộng này.

### Bài 3. Gửi lặp và sự kiện sai thứ tự sau mất kết nối

Vận đơn Y có lần giao 1 thất bại. Lần giao 2 đã giao đủ, có POD và chứng từ thu 500.000 hợp lệ; tiền đã về và được phân bổ 500.000. Khoản này đã nằm trong bảng kê chốt. Sau mốc chốt, thiết bị gửi thêm bản sao cùng mã sự kiện thu của lần 2 và sự kiện thất bại của lần 1. Không có quyết định đính chính hoặc chứng cứ phủ nhận lần giao 2.

**Yêu cầu:** Xác định có cộng thêm tiền hoặc hủy khoản thu không; liệt kê chứng cứ cần kiểm tra và cách giữ lịch sử bảng kê khi xử lý dữ liệu gửi muộn. Viết một tiêu chí Given–When–Then cho trường hợp này.

### Bài 4. Giữ chỗ và kết quả chuyển chưa rõ

Một chủ hàng có số đủ điều kiện trước giữ chỗ 2.240.000. Bảng kê khác đã giữ chỗ hợp lệ 500.000 trong số đó; chưa có kết quả chuyển và không có khoản chặn khác. Yêu cầu chuyển của bảng kê này sau đó bị mất phản hồi.

**Yêu cầu:** Tính số còn có thể đưa vào bảng kê mới. Phân biệt số đã giữ chỗ với đã chuyển; mô tả xử lý khi mất phản hồi và điều kiện giải phóng để không chuyển lặp.

### Bài 5. Thiết kế giải tỏa có kiểm soát

Chủ hàng D có một khoản thực nhận 700.000 đã phân bổ, đang giữ toàn bộ do tranh chấp; chưa giữ chỗ và chưa chuyển. Trước lúc lập bảng kê, có quyết định đúng thẩm quyền giải quyết toàn bộ tranh chấp: hoàn người nhận 120.000, phí khấu trừ đã duyệt 30.000 và chuyển phần còn lại cho chủ hàng. Không có khoản điều chỉnh khác. Bảng kê ban đầu chưa tồn tại, nên không cần mở lại kỳ đã chốt.

**Yêu cầu:** Lập kết quả phân bổ cuối cùng, nêu tối thiểu năm trường cần lưu để truy vết và viết hai tiêu chí nghiệm thu: một cho giải tỏa hợp lệ, một cho thao tác giải tỏa gửi lại. Không thực hiện hay mô tả thao tác chuyển ngân hàng thực tế.

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.** Bảng phân loại:

| Dòng | Đủ điều kiện | Đã thu chưa nộp | COD chưa phát sinh | Tiền thực giữ chờ xác minh |
|---|---:|---:|---:|---:|
| X1 | 320.000 | 0 | 0 | 0 |
| X2 | 0 | 180.000 | 0 | 0 |
| X3 | 0 | 0 | 250.000 | 0 |

Tổng đủ điều kiện là 320.000 vì chỉ X1 có nguồn tiền về và được xác nhận theo chính sách. X2 là trách nhiệm nộp của người thu, còn X3 chưa phát sinh thu. Không có tiền thực nhận nào đang bị giữ chờ xác minh trong dữ kiện; không cộng 180.000 và 250.000 vào tiền giữ.

**Bài 2.** Chuyển 430.000 từ đủ điều kiện sang tiền thực giữ: đủ điều kiện mới 1.810.000, tiền thực giữ 780.000. Tiền chưa phân bổ vẫn 200.000, phí 30.000, thiếu nộp vẫn 20.000. Kiểm tra: 2.820.000 = 1.810.000 + 780.000 + 200.000 + 30.000. Không đưa 20.000 chưa nộp vào phép cộng tiền thực nhận, vì chính sách thay đổi chỉ phân loại lại 430.000 đã có, không tạo thêm nguồn tiền.

**Bài 3.** Không cộng thêm 500.000 do gửi lặp và không hủy khoản thực thu vì sự kiện thất bại thuộc lần giao 1. Kiểm tra mã sự kiện, định danh lần giao, POD, chứng từ thu, nguồn tiền và quan hệ đính chính nếu có. Giữ dấu vết các bản tin đến muộn; không sửa âm thầm ảnh chụp bảng kê đã chốt. Nếu xác minh chỉ là bản sao và sự kiện cũ, số tiền không thay đổi nên không tạo điều chỉnh tiền. Nếu sau này có quyết định thay đổi thực chất, đi theo quy trình điều chỉnh/kỳ sau.

Tiêu chí mẫu: **Given** lần 2 có khoản thu xác nhận 500.000 và bảng kê đã chốt; **When** nhận bản sao cùng sự kiện thu và thất bại của lần 1; **Then** giữ một khoản thu 500.000, không ghi đè kết quả lần 2, lưu dấu vết nhận muộn để truy vết. Căn cứ là định danh và chứng cứ của từng lần giao, không phải thứ tự nhận.

**Bài 4.** Khả dụng cho bảng kê mới là 2.240.000 − 500.000 = 1.740.000. 500.000 nằm ở nhóm đã giữ chỗ, chưa được ghi là đã chuyển thành công. Khi mất phản hồi, giữ phần chiếm dụng và tra cứu kết quả yêu cầu hiện có theo mã tham chiếu; không tạo chuyển mới. Chỉ giải phóng khi có xác nhận đáng tin cậy rằng yêu cầu thất bại/đã hủy và không còn khả năng thực hiện, cùng phê duyệt theo quy trình. Nếu đã chuyển, ghi kết quả thành công thay vì mở lại số khả dụng; như vậy một khoản không bị sử dụng hai lần.

**Bài 5.** Giải tỏa 700.000 sang ba nhóm không chồng lấn: hoàn được duyệt 120.000; phí được duyệt 30.000; đủ điều kiện chuyển mới 550.000. Tiền thực giữ do tranh chấp còn 0; kiểm tra 700.000 = 120.000 + 30.000 + 550.000. Các khoản hoàn và phí chưa có nghĩa đã thực hiện chi trả; vẫn theo dõi theo trạng thái xử lý của chúng.

Có thể lưu: mã dòng và chủ hàng; mã khoản tiền/phân bổ nguồn; mã hồ sơ tranh chấp; mã và phiên bản quyết định; số tiền từng nhánh; người duyệt và thời điểm; liên kết bảng kê/giữ chỗ nếu phát sinh. Đây là dấu vết để chứng minh giải tỏa đúng phạm vi.

- **Given** khoản 700.000 vẫn giữ, quyết định đã có hiệu lực và chưa được áp dụng; **When** xác nhận phân loại theo quyết định; **Then** chỉ còn 550.000 khả dụng, 120.000 dành cho hoàn và 30.000 dành cho phí; tổng không đổi và lưu căn cứ phê duyệt.
- **Given** quyết định đó đã được áp dụng đủ; **When** nhận lại cùng mã/phiên bản quyết định; **Then** không tăng thêm 550.000 hoặc tạo thêm khoản hoàn/phí; trả kết quả đã áp dụng và giữ dấu vết gửi lặp. Nếu dữ liệu cùng mã nhưng khác số tiền, chặn để kiểm tra thay vì xử lý như bản sao hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. POD hợp lệ có đủ để kết luận toàn bộ COD được chuyển cho chủ hàng không? Vì sao?
2. Khác biệt giữa “tiền thực giữ chờ xác minh” và “đã thu nhưng chưa nộp” là gì?
3. Vì sao hai khoản thu bằng nhau không đủ để kết luận một khoản là trùng?
4. Điều gì xảy ra nếu một phần tiền vừa được tính vào H vừa được tính vào R trong công thức E?
5. Vì sao thời điểm nhận dữ liệu không thể là căn cứ duy nhất để chọn trạng thái cuối của vận đơn?
6. Khi nào khoản tiền chưa phân bổ có thể trở thành phần đủ điều kiện chuyển cho một chủ hàng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Không.** POD xác nhận phần giao theo nội dung của chứng cứ, chưa mặc nhiên chứng minh số tiền thực thu và nguồn tiền đã về. Phải nối được các bằng chứng đó với đúng chủ hàng, rồi kiểm tra các khoản chặn và lịch sử sử dụng tiền theo chính sách.
2. **Tiền thực giữ là nguồn đã có nhưng chưa đủ điều kiện giải tỏa; đã thu chưa nộp là phần còn ở người thu/đầu mối theo dõi.** Trộn chúng sẽ làm tăng giả tiền đơn vị đang giữ và làm sai trách nhiệm xử lý.
3. **Hai lần thu thật vẫn có thể cùng số tiền.** Phải đối chiếu định danh sự kiện, lần giao và chứng từ; chỉ gửi lại cùng sự kiện mới không tạo khoản thu mới. Nếu nghi thu thừa thật thì mở hồ sơ xác minh, không xóa chứng cứ.
4. **Cùng một phần nguồn bị trừ hai lần, khiến số khả dụng sai hoặc âm.** Cần giải quyết xung đột giữ chỗ/tranh chấp theo thẩm quyền và tách các nhóm không chồng lấn trước khi tính, không tự ép E về 0.
5. **Sự kiện gửi muộn có thể thuộc lần giao cũ hoặc không có thẩm quyền đính chính kết quả mới.** Cần kiểm tra lần giao, thời điểm nghiệp vụ, chứng cứ và quan hệ thay thế/đính chính để bảo toàn khoản thu hợp lệ.
6. **Khi có căn cứ liên kết nguồn tiền đến đúng nghĩa vụ và chủ hàng, phân bổ được xác nhận, đồng thời vượt qua các điều kiện chuyển còn lại.** Chỉ khớp số tiền hoặc nhận một ghi chú chưa được xác minh là chưa đủ; phần mới đủ điều kiện còn phải chưa được chuyển hay giữ chỗ ở nơi khác.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng đủ điều kiện truy vết được đến chủ hàng, phần hàng, vận đơn, lần giao và khoản thực thu cụ thể.
- [ ] Quy tắc COD cho giao một phần có phiên bản được duyệt; phần chưa giao không vào tiền đã thu hoặc tiền giữ.
- [ ] Nguồn tiền thực nhận và bảng phân bổ được xác nhận; tổng phân bổ không vượt phần nguồn có thể sử dụng.
- [ ] Tiền thực giữ, tiền chưa phân bổ, thiếu nộp và COD chưa phát sinh được tách rõ; không bù chéo chủ hàng hoặc nguồn chưa rõ.
- [ ] Mỗi khoản giữ hoặc khấu trừ có phạm vi, số tiền, lý do, căn cứ và thẩm quyền; không trừ chồng lấn trong công thức.
- [ ] Gửi lặp cùng sự kiện không làm tăng khoản thu; hai chứng từ khác nhau cùng số tiền không bị xóa nhầm.
- [ ] Kiểm thử sự kiện thất bại của lần giao trước đến muộn: không hủy khoản thu đã xác nhận của lần giao sau.
- [ ] Trước và sau đồng bộ khi mất kết nối có kết quả phân loại đúng; dữ liệu muộn không ghi đè âm thầm bảng kê đã chốt.
- [ ] Kiểm tra lại khoản chặn lúc duyệt và chỉ một bảng kê giữ chỗ thành công cho cùng phần tiền khi thao tác đồng thời.
- [ ] Yêu cầu chuyển chưa rõ kết quả vẫn được khóa và có người xác minh; chỉ ghi thành công hoặc giải phóng khi có căn cứ đúng quy trình.
- [ ] Mỗi hồ sơ chờ có người xử lý, chứng cứ còn thiếu và hạn theo SLA; quyết định giải tỏa có dấu vết và không được áp dụng lặp.
- [ ] Tổng các nhóm tiền khớp nguồn trong cùng phạm vi/kỳ; bảng kê từng chủ hàng không lộ dữ liệu chủ hàng khác hoặc nguồn chưa rõ chủ sở hữu.

## 11. Kết luận

Số được chuyển trả chủ hàng không xuất phát từ một trạng thái “giao thành công” hay một tổng tiền ngân hàng đơn lẻ. Nó là phần tiền đã xác minh trong đúng chuỗi **phần hàng được giao → khoản thực thu → nguồn tiền → chủ hàng → quyết định đối soát**, sau khi loại đúng các phần giữ, khấu trừ, đã chuyển và đang giữ chỗ.

Điểm quan trọng nhất khi phân tích yêu cầu là tách bốn thứ: **tiền đã có nhưng đang giữ, tiền đã thu nhưng chưa về, tiền chưa rõ chủ sở hữu và COD chưa phát sinh**. Tách đúng các nhóm này mới cho phép bảng kê chính xác, người vận hành xử lý đúng trách nhiệm và tiêu chí nghiệm thu kiểm tra được cả giao một phần, quét trùng, dữ liệu đến muộn, mất kết nối và lệch tiền.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện truy xuất hàng hóa, định danh, thời điểm và đính chính để thiết kế chuỗi chứng cứ quét mã/bàn giao; không dùng một sự kiện hàng hóa thay chứng từ xác nhận thanh toán.
- [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra cứu từ vựng chuẩn cho bước nghiệp vụ và tình trạng đối tượng trong chuỗi cung ứng, phục vụ phân biệt sự kiện vận chuyển với trạng thái đối soát COD nội bộ.
- [BIS — Committee on Payments and Market Infrastructures (CPMI)](https://www.bis.org/cpmi/): Tra cứu tài liệu thuật ngữ thanh toán, bù trừ và quyết toán của CPMI, đặc biệt sự khác nhau giữa yêu cầu thanh toán và kết quả quyết toán khi đặc tả giữ chỗ, chờ xác nhận và đã chuyển.

Các chuẩn trên hỗ trợ mô hình chứng cứ và thuật ngữ, không tự quyết định tiền COD nào được trả. Điều kiện giải ngân một phần, phí, phạm vi giữ tiền và mốc chốt phải lấy từ hợp đồng và quy trình COD đã được doanh nghiệp phê duyệt; các con số trong bài chỉ phục vụ thực hành.
