# Đánh giá mức độ nghiêm trọng, tần suất và phạm vi của vấn đề

> **Trọng tâm bài học:** Đánh giá một vấn đề bằng ba chiều riêng: hậu quả khi xảy ra, tần suất trên cơ hội phù hợp và phạm vi đối tượng duy nhất bị ảnh hưởng. **Nguyên tắc cốt lõi:** Luôn giữ rõ đơn vị, mẫu số, cửa sổ thời gian và độ chắc chắn của bằng chứng trước khi tổng hợp để ra quyết định; không để một điểm ưu tiên che khuất trường hợp hậu quả rất nặng.

## Mục tiêu học tập

- Phân biệt mức độ nghiêm trọng, tần suất, phạm vi và mức ưu tiên xử lý.
- Thiết lập định nghĩa sự kiện, cơ hội tiếp xúc và quy tắc loại trùng phù hợp với công việc người dùng.
- Tính tỷ lệ trên cơ hội, phạm vi trong tập tiếp xúc và mức tái diễn mà không trộn đơn vị.
- Phân tích phân khúc, hậu quả chưa xác minh và giới hạn suy rộng từ mẫu bằng chứng.
- Lập phiếu đánh giá vấn đề có quyết định đề xuất, nhánh ngoại lệ và kế hoạch đo sau thay đổi.

Một vấn đề được phản ánh nhiều chưa chắc là vấn đề quan trọng nhất. Ngược lại, một vấn đề ít xuất hiện vẫn có thể cần xử lý ngay nếu hậu quả khó khôi phục. Trong quản lý sản phẩm, đánh giá vấn đề cần trả lời riêng ba câu hỏi:

- **Nghiêm trọng đến đâu?** Người dùng mất gì hoặc không thể hoàn thành việc gì khi vấn đề xảy ra?
- **Xảy ra thường xuyên thế nào?** Vấn đề tái diễn bao nhiêu lần trong một khoảng thời gian hoặc trên một số cơ hội phát sinh cụ thể?
- **Ảnh hưởng rộng đến đâu?** Bao nhiêu người dùng, tài khoản hoặc tổ chức thực sự gặp vấn đề trong tập có liên quan?

Ba câu trả lời giúp nhóm xác định đúng vấn đề trước khi kiểm chứng giả thuyết, chọn cơ hội sản phẩm, ưu tiên tính năng và lập lộ trình. Chúng không tự chứng minh giải pháp nào sẽ hiệu quả. Việc ra mắt và điều chỉnh sau đó vẫn cần đo lại cả kết quả cho người dùng lẫn tác động kinh doanh.

## 1. Tách ba chiều đánh giá trước khi tổng hợp

Giả sử người dùng không lưu được một kế hoạch công việc. Ta có thể quan sát ba hiện tượng rất khác nhau:

| Hiện tượng | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Một tổ chức lớn bị mất bản kế hoạch cuối cùng | Có một trường hợp hậu quả nặng | Toàn bộ khách hàng đều gặp hoặc đều chịu hậu quả như vậy |
| Một tài khoản gửi 20 phản ánh trong tuần | Tài khoản đó phản ánh lặp lại | Có 20 tài khoản bị ảnh hưởng |
| 30% tổ chức đủ điều kiện từng gặp lỗi trong tháng | Vấn đề có phạm vi đáng kể trong tập đủ điều kiện | Lỗi xảy ra ở 30% mọi lần thao tác |

Không dùng số phiếu hỗ trợ làm đồng thời thước đo mức độ nghiêm trọng, tần suất và phạm vi. Mỗi chiều cần đơn vị, mẫu số và bằng chứng riêng.

### Trước tiên, chốt định nghĩa vấn đề

Một mô tả có thể đo được cần nêu:

1. **Đối tượng:** ai đang cố làm việc gì?
2. **Bối cảnh:** tại bước nào và trong điều kiện nào?
3. **Sự cố hoặc trở ngại:** điều gì quan sát được đã xảy ra?
4. **Hậu quả:** kết quả mong muốn bị ảnh hưởng thế nào?
5. **Đơn vị phân tích và cửa sổ thời gian:** đo theo người, tài khoản, tổ chức, phiên hay thao tác, trong giai đoạn nào?

Ví dụ: “Trong bốn tuần quan sát, một số tổ chức dùng tính năng lập kế hoạch cộng tác không nhận được xác nhận lưu ở lần gửi đầu tiên của phiên chỉnh sửa, khiến họ phải kiểm tra lại, nhập lại hoặc chậm hoàn tất kế hoạch.”

Đây là mô tả vấn đề, không phải kết luận nguyên nhân. Chưa đủ dữ liệu để khẳng định phải thay cơ sở dữ liệu, thêm tự động lưu hay thiết kế lại toàn bộ màn hình.

### Luồng đánh giá và điểm dừng kiểm chứng

```mermaid
flowchart TD
    A["Mô tả công việc và trở ngại"] --> B["Chốt đơn vị, thời gian và cơ hội tiếp xúc"]
    B --> C["Kiểm tra độ phủ và loại trùng dữ liệu"]
    C --> D{"Đủ dữ liệu cho chỉ số cần tính?"}
    D -->|Chưa đủ| E["Ghi khoảng trống và bổ sung bằng chứng"]
    E --> C
    D -->|Đủ| F["Đo hậu quả, tần suất và phạm vi riêng"]
    F --> G{"Có hậu quả cần ứng phó riêng?"}
    G -->|Có| H["Xác minh và chuyển người phụ trách phù hợp"]
    G -->|Không| I["Đối chiếu phân khúc, mục tiêu và độ chắc chắn"]
    H --> I
    I --> J["Đề xuất bước kiểm chứng hoặc xử lý"]
    J --> K["Giữ mốc ban đầu và đo lại sau thay đổi"]
```

Nhánh thiếu dữ liệu không đồng nghĩa được phép bỏ qua tín hiệu hậu quả rất nặng. Khi xuất hiện tín hiệu đó ở bất kỳ bước nào, cần xác minh và ứng phó riêng song song với việc hoàn thiện phép đo; không chờ đủ mọi chỉ số mới bảo vệ người dùng.

## 2. Mức độ nghiêm trọng: đánh giá hậu quả, không chỉ cảm xúc

Mức độ nghiêm trọng phản ánh thiệt hại hoặc trở ngại **khi một trường hợp xảy ra**. Có thể xem xét các chiều sau:

| Chiều hậu quả | Câu hỏi cần trả lời | Bằng chứng gợi ý |
|---|---|---|
| Khả năng hoàn thành công việc | Người dùng vẫn làm xong, phải đổi cách hay hoàn toàn bị chặn? | Quan sát thao tác, tỷ lệ hoàn tất, nhật ký sự cố |
| Thời gian và công sức | Mất thêm bao lâu, phải nhập lại hoặc nhờ ai? | Đo thời gian phục hồi, phỏng vấn theo sự kiện cụ thể |
| Khả năng khôi phục | Có lấy lại dữ liệu hoặc trạng thái cũ được không? | Kiểm tra phục hồi, hồ sơ xử lý hỗ trợ |
| Chi phí trực tiếp | Có phát sinh khoản chi, hoàn tiền hoặc công việc làm lại không? | Chứng từ hoặc số liệu đã được xác nhận |
| Niềm tin và quan hệ | Người dùng có ngừng sử dụng, tránh thao tác hay mất niềm tin vào kết quả không? | Hành vi sau sự cố, phản hồi có bối cảnh |
| Rủi ro đặc biệt | Có nguy cơ ảnh hưởng an toàn, quyền riêng tư hoặc nghĩa vụ bắt buộc không? | Xác minh với người phụ trách phù hợp |

Không phải mọi chiều đều cộng được thành tiền. Không quy cảm giác thất vọng thành doanh thu mất đi nếu chưa có bằng chứng nối hai việc đó.

### 2.1. Dùng thang phân loại có tiêu chí quan sát được

Dưới đây là **thang minh họa cho một sản phẩm công việc**, không phải chuẩn áp dụng cho mọi doanh nghiệp:

| Mức | Tiêu chí minh họa | Ví dụ |
|---|---|---|
| Nhẹ | Công việc vẫn hoàn tất; bất tiện nhỏ; không cần phục hồi đáng kể | Phải bấm lại một lần nhưng dữ liệu còn nguyên |
| Vừa | Có cách tiếp tục; cần làm lại hoặc hỗ trợ; kết quả cuối vẫn đạt | Nhập lại một phần nội dung đã chuẩn bị |
| Nặng | Công việc quan trọng bị chặn hoặc trễ cam kết; cách thay thế tốn kém | Không thể chốt kế hoạch đúng hạn dù đã thử cách dự phòng |
| Rất nặng | Hậu quả lớn, khó đảo ngược hoặc cần quy trình ứng phó riêng | Mất nội dung quan trọng không thể phục hồi |

Nhóm cần thống nhất “công việc quan trọng”, “trễ cam kết” và “khó khôi phục” trong bối cảnh sản phẩm. Một thao tác bị chậm trước hạn nộp có thể nghiêm trọng hơn cùng độ chậm trong một bản nháp chưa cần dùng.

Các mức là **nhãn có thứ tự**, không phải đại lượng có khoảng cách bằng nhau. Nếu gán các số 1–4 để tiện lưu trữ, không mặc nhiên kết luận mức 4 gây hại gấp đôi mức 2. Tránh tính “điểm nghiêm trọng trung bình” rồi xem nó như số giờ hoặc số tiền thiệt hại.

### 2.2. Giữ cả phân bố và các trường hợp đặc biệt

Báo cáo “phần lớn chỉ gặp bất tiện nhỏ” có thể đúng nhưng bỏ qua một nhóm nhỏ chịu hậu quả rất nặng. Nên trình bày:

- Số trường hợp hoặc số đối tượng ở từng mức.
- Cách gán mức: theo từng lần xảy ra, hay lấy hậu quả cao nhất của mỗi đối tượng trong kỳ.
- Các trường hợp cần điều tra hoặc xử lý riêng.
- Số trường hợp chưa đủ bằng chứng để phân loại.

Nếu dùng mức cao nhất của mỗi tổ chức, ghi rõ đây là **phân bố theo tổ chức**, không phải phân bố của tất cả lần xảy ra vấn đề.

Rủi ro về an toàn, quyền riêng tư hoặc hậu quả khó đảo ngược không nên bị che khuất bởi một điểm tổng hợp thấp. Chuyển chúng sang quy trình đánh giá và ứng phó phù hợp; không đợi điểm ưu tiên thông thường quyết định thay.

## 3. Tần suất: phân biệt số lần, tỷ lệ và nhịp tái diễn

Tần suất có thể được mô tả theo hai mẫu số khác nhau. Cả hai đều hữu ích nhưng không thay thế nhau.

### 3.1. Số lần trong một khoảng thời gian

```text
Số lần xảy ra trong kỳ = số sự kiện thỏa định nghĩa vấn đề trong kỳ

Số lần trung bình trên một đối tượng bị ảnh hưởng
= tổng số lần xảy ra / số đối tượng duy nhất đã gặp vấn đề
```

Ví dụ: 248 lần trong bốn tuần, liên quan đến 124 tổ chức, tương ứng trung bình 2 lần trên một tổ chức bị ảnh hưởng trong kỳ.

Trung bình 2 **không có nghĩa mỗi tổ chức gặp đúng 2 lần**. Một số có thể gặp 1 lần, một số gặp nhiều hơn. Muốn biết vấn đề có tập trung ở nhóm tái diễn hay không, cần xem thêm phân bố số lần, trung vị hoặc tỷ lệ tổ chức gặp từ lần thứ hai trở lên.

### 3.2. Tỷ lệ xảy ra trên cơ hội phát sinh

```text
Tỷ lệ xảy ra trên cơ hội
= số cơ hội có vấn đề / tổng số cơ hội hợp lệ được quan sát
```

Nếu một phiên chỉnh sửa có một lần gửi đầu tiên và trong 4.960 phiên có 248 phiên thất bại ở lần gửi đó, tỷ lệ là:

```text
248 / 4.960 = 5%
```

Chỉ số này cho biết vấn đề xuất hiện trong 5% cơ hội được định nghĩa. Nó không có nghĩa 5% tổ chức bị ảnh hưởng, cũng không tự cho biết bao nhiêu phiên cuối cùng không thể hoàn tất.

Mẫu số phải có khả năng phát sinh vấn đề. Không lấy toàn bộ lượt mở ứng dụng làm mẫu số cho lỗi lưu nếu nhiều lượt mở không có thao tác lưu.

### 3.3. Định nghĩa sự kiện để tránh đếm trùng

Một người bấm thử lại năm lần có thể tạo năm bản ghi lỗi kỹ thuật nhưng chỉ là một đợt mắc kẹt. Tùy câu hỏi, có thể cần hai chỉ số:

- **Lỗi kỹ thuật trên yêu cầu gửi:** giúp vận hành và tìm nguyên nhân.
- **Phiên công việc gặp trở ngại:** gần hơn với trải nghiệm người dùng.

Chọn một định nghĩa chính để đánh giá vấn đề và ghi rõ cách xử lý thử lại, tải lại trang, gửi trùng và phiên kéo dài. Không so sánh số liệu trước và sau khi đổi định nghĩa mà không điều chỉnh.

### 3.4. Đừng để tổng số lần đánh lừa

Số lần lỗi tăng từ 100 lên 150 có thể do số cơ hội sử dụng tăng gấp đôi. Khi đó tổng gánh nặng tăng nhưng tỷ lệ trên cơ hội giảm. Báo cáo cả số tuyệt đối và tỷ lệ khi cần hiểu hai mặt này.

Tương tự, số lần giảm sau một thay đổi chưa chắc là sản phẩm tốt hơn. Người dùng có thể đã bỏ tính năng hoặc chuyển sang làm ngoài sản phẩm. Cần đọc cùng số cơ hội, số người còn sử dụng và tỷ lệ hoàn tất công việc.

## 4. Phạm vi: bao nhiêu đối tượng thực sự bị ảnh hưởng?

Phạm vi đo số **đối tượng duy nhất**, không phải số lần sự cố hay số phản ánh.

```text
Phạm vi tương đối trong tập có tiếp xúc
= số đối tượng duy nhất gặp vấn đề
  / số đối tượng duy nhất có tiếp xúc với bối cảnh phát sinh vấn đề
```

“Có tiếp xúc” nghĩa là đã đi vào thao tác hoặc hoàn cảnh mà vấn đề có thể xảy ra. Chỉ có tài khoản hoặc đủ quyền dùng tính năng chưa chắc đã có tiếp xúc.

### 4.1. Chọn đơn vị phù hợp với quyết định

| Đơn vị | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Người dùng | Muốn hiểu trải nghiệm cá nhân | Một người có thể dùng nhiều tài khoản |
| Tài khoản | Hành vi và quyền được quản lý theo tài khoản | Một người có thể có nhiều tài khoản; có tài khoản dùng chung |
| Tổ chức | Quy trình công việc và mua hàng theo tổ chức | Một tổ chức có thể chứa rất nhiều người dùng |
| Thiết bị | Vấn đề liên quan cấu hình hoặc môi trường thiết bị | Một người có nhiều thiết bị; một thiết bị có thể dùng chung |

Không viết “124 người dùng” nếu dữ liệu thực tế là 124 tổ chức. Không tự quy đổi số tổ chức sang số người bằng quy mô trung bình khi chưa có dữ liệu phù hợp.

### 4.2. Có thể cần hai phạm vi với hai ý nghĩa khác nhau

- **Trong tập đã tiếp xúc:** giúp đánh giá rủi ro với người thực sự đi qua luồng công việc.
- **Trong toàn bộ tập hoạt động:** giúp thấy độ phủ hiện tại của vấn đề ở cấp sản phẩm.

Nếu 124 trong 620 tổ chức tiếp xúc gặp vấn đề, còn toàn sản phẩm có 1.000 tổ chức hoạt động:

```text
Phạm vi trong tập tiếp xúc = 124 / 620 = 20%
Phạm vi trong tập hoạt động = 124 / 1.000 = 12,4%
```

Cả hai đều đúng khi được gắn nhãn. 380 tổ chức chưa tiếp xúc không nên bị gọi là “đã sử dụng và không gặp lỗi”.

Số đã quan sát cũng không đồng nghĩa toàn bộ phạm vi có thể bị ảnh hưởng trong tương lai. Nếu tính năng được mở rộng hoặc một phân khúc mới bắt đầu sử dụng, cần kiểm chứng thêm thay vì nhân tỷ lệ hiện tại cho mọi người dùng tiềm năng.

## 5. Sản phẩm mẫu: phiếu đánh giá vấn đề lưu kế hoạch cộng tác

Toàn bộ dữ kiện dưới đây là **giả định để học**, không phải số liệu của một sản phẩm thực tế.

### 5.1. Dữ liệu và quy ước

Nhóm sản phẩm quan sát bốn tuần liên tiếp:

- 1.000 tổ chức hoạt động theo định nghĩa đã thống nhất từ đầu kỳ.
- Trong đó 620 tổ chức có ít nhất một phiên chỉnh sửa kế hoạch cộng tác.
- Có 4.960 phiên chỉnh sửa đủ dữ liệu. Mỗi phiên có một lần gửi lưu đầu tiên được tính là một cơ hội.
- 248 phiên gặp thất bại ở lần gửi đầu tiên, thuộc 124 tổ chức duy nhất. Các lần thử lại trong cùng phiên không được tính thêm vào chỉ số này.
- Bảng mức độ hậu quả bên dưới dùng **mức cao nhất đã xác minh của mỗi tổ chức bị ảnh hưởng trong kỳ**. Trong tình huống học tập này, cả 124 tổ chức đều đã được phân loại.

| Mức hậu quả cao nhất trong kỳ | Số tổ chức |
|---|---:|
| Nhẹ | 24 |
| Vừa | 60 |
| Nặng | 36 |
| Rất nặng | 4 |
| **Tổng** | **124** |

Phân khúc được chia theo quy tắc sử dụng đã xác định từ trước, không dựa trên việc có gặp lỗi hay không. Hai nhóm không chồng lặp:

| Phân khúc | Tổ chức đã tiếp xúc | Tổ chức gặp vấn đề | Phiên hợp lệ | Phiên thất bại lần đầu |
|---|---:|---:|---:|---:|
| Cường độ sử dụng cao | 200 | 60 | 3.600 | 180 |
| Sử dụng thông thường | 420 | 64 | 1.360 | 68 |
| **Tổng** | **620** | **124** | **4.960** | **248** |

### 5.2. Đọc ba chiều riêng biệt

**Mức độ nghiêm trọng:** có 40 tổ chức có hậu quả cao nhất ở mức nặng hoặc rất nặng, bằng khoảng 32,3% trong 124 tổ chức bị ảnh hưởng. Không được diễn giải thành “32,3% của 248 lần thất bại là nặng” vì bảng đang đếm tổ chức.

**Tần suất theo cơ hội:** 248/4.960 = 5% phiên thất bại ở lần gửi đầu tiên. Ở cả hai phân khúc, tỷ lệ này cũng là 5%:

```text
Nhóm cường độ cao: 180 / 3.600 = 5%
Nhóm thông thường: 68 / 1.360 = 5%
```

**Phạm vi trong tập tiếp xúc:** 124/620 = 20% tổ chức. Khi tách nhóm:

```text
Nhóm cường độ cao: 60 / 200 = 30%
Nhóm thông thường: 64 / 420 ≈ 15,2%
```

Hai nhóm có cùng tỷ lệ thất bại trên phiên nhưng khác tỷ lệ tổ chức từng gặp vấn đề. Nhóm cường độ cao có nhiều cơ hội sử dụng hơn trên mỗi tổ chức, nên mỗi tổ chức có nhiều dịp tiếp xúc với vấn đề hơn. Dữ liệu phù hợp với cách giải thích này nhưng chưa chứng minh các phiên độc lập hoặc loại trừ mọi khác biệt khác giữa hai nhóm.

### 5.3. Tại sao không nhân ba số vừa tìm được?

Không nên lấy “124 tổ chức × 2 lần/tổ chức × 20% phạm vi”. Hai thừa số đầu đã cho ra 248 lần. Nhân thêm 20% sẽ tính lại yếu tố phạm vi và làm sai đơn vị của câu trả lời.

Nếu cần một ước tính gánh nặng theo thời gian, có thể dùng:

```text
Gánh nặng thời gian ước tính
= số lần phù hợp × thời gian khắc phục trung bình cho một lần
```

Ví dụ mở rộng: nếu khảo sát 40 phiên thất bại cho thời gian khắc phục trung bình là 12 phút, ngoại suy cho 248 phiên sẽ được:

```text
248 × 12 = 2.976 phút = 49,6 giờ trong bốn tuần
```

Đây là **ước tính**, không phải 49,6 giờ đã đo đủ. Cần biết 40 phiên được chọn thế nào, có đại diện cho các mức hậu quả hay không và liệu có phiên chưa thể khôi phục hay không. Không gán thời gian 0 cho phiên chưa có câu trả lời. Thời gian khắc phục cũng không bao quát được mất dữ liệu, trễ cam kết hoặc mất niềm tin.

### 5.4. Một kết luận có thể dùng trong thảo luận sản phẩm

> Trong bốn tuần, thất bại ở lần lưu đầu tiên xuất hiện ở 248/4.960 phiên chỉnh sửa đủ dữ liệu, tương đương 5%. Có 124/620 tổ chức đã tiếp xúc bị ảnh hưởng, tương đương 20%; mức cao nhất được xác minh là nặng hoặc rất nặng ở 40 tổ chức. Nhóm sử dụng cường độ cao có tỷ lệ tổ chức gặp vấn đề cao hơn, dù tỷ lệ thất bại trên phiên giống nhau. Cần xử lý riêng các hậu quả rất nặng và kiểm chứng nguyên nhân trước khi cam kết một giải pháp trên lộ trình.

Đoạn kết luận giữ được đơn vị, thời gian, mẫu số, phân khúc và giới hạn suy luận. Nó không biến một vấn đề đã đo thành một giải pháp đã được chứng minh.

### 5.5. Sản phẩm đầu ra hoàn chỉnh: phiếu PF-004

Phiếu dưới đây là đầu ra đề xuất cho tình huống học tập, dùng các dữ kiện ở mục 5.1. Vai trò và nhịp rà soát là thiết kế minh họa, chưa phải cam kết của một nhóm thực tế.

| Trường | Nội dung đã điền |
|---|---|
| Vấn đề và công việc | Tổ chức chỉnh sửa kế hoạch cộng tác không nhận được xác nhận lưu ở lần gửi đầu tiên, phải kiểm tra lại, làm lại hoặc chậm chốt kế hoạch. Chưa khẳng định nguyên nhân là chỉnh sửa đồng thời. |
| Phạm vi quan sát | Bốn tuần; 1.000 tổ chức hoạt động, trong đó 620 tổ chức có phiên chỉnh sửa; 4.960 phiên đủ dữ liệu. Không suy rộng sang 380 tổ chức chưa tiếp xúc. |
| Hợp đồng đo | Mỗi phiên có một cơ hội là lần gửi lưu đầu tiên; thử lại trong cùng phiên không tạo thêm cơ hội. Loại trùng bằng mã phiên và mã tổ chức trong cùng kỳ. |
| Tần suất và tái diễn | 248/4.960 = 5% phiên thất bại lần đầu; 248/124 = 2 lần/tổ chức bị ảnh hưởng trong kỳ, chưa biết phân bố tái diễn. |
| Phạm vi đối tượng | 124/620 = 20% tổ chức tiếp xúc; 124/1.000 = 12,4% tổ chức hoạt động. Không gọi các tỷ lệ này là tỷ lệ trên phiên. |
| Hậu quả | Theo mức cao nhất mỗi tổ chức: 24 nhẹ, 60 vừa, 36 nặng, 4 rất nặng; không có tổ chức chưa phân loại trong dữ kiện này. Có 40/124 ≈ 32,3% tổ chức bị ảnh hưởng ở mức nặng trở lên. |
| Phân khúc | Cường độ cao: 5% phiên và 30% tổ chức; thông thường: 5% phiên và khoảng 15,2% tổ chức. Khác biệt về tiếp xúc là lời giải thích cần kiểm chứng, không phải kết luận nhân quả. |
| Bằng chứng và giới hạn | Nhật ký cho biết số phiên và tổ chức; bằng chứng hậu quả cần liên kết đúng tổ chức. Ước tính 49,6 giờ dựa vào mẫu 40 phiên, không phải số giờ đã đo trên toàn bộ 248 phiên. |
| Quyết định đề xuất | Tách 4 tổ chức có hậu quả rất nặng sang xác minh và hỗ trợ phục hồi riêng; tiếp tục kiểm chứng trở ngại lưu và phân khúc cường độ cao. Chưa cam kết xây tự động lưu hay thay hạ tầng. |
| Chủ trì và bước kế tiếp | PM quản lý phiếu; người phân tích kiểm tra mã phiên, độ phủ ghi nhận và phân bố tái diễn; hỗ trợ cùng kỹ thuật xác minh khả năng phục hồi. Rà soát lại trong phiên làm việc kế tiếp sau khi các kết quả xác minh được tập hợp. |
| Điều kiện xem xét lại | Mở lại đánh giá khi phát hiện mất dữ liệu chưa ghi nhận, nhóm nền tảng bị bỏ sót hoặc thay đổi định nghĩa phiên. Không ghép số trước và sau đổi định nghĩa thành một chuỗi tương đương. |
| Đo sau thay đổi | Giữ cửa sổ bốn tuần và quy tắc lần gửi đầu tiên; báo cáo tỷ lệ lỗi, phạm vi, hậu quả rất nặng, hoàn tất lưu cuối cùng và độ trễ theo phân khúc. Không coi tỷ lệ lỗi giảm là đủ nếu hậu quả rất nặng hoặc khả năng hoàn tất chưa cải thiện. |

**Quy tắc nghiệm thu phiếu theo Given–When–Then:**

| Mã | Given — Dữ kiện | When — Tình huống đánh giá | Then — Kết quả phải có |
|---|---|---|---|
| AC1 | Một phiên gửi lưu đầu tiên thất bại rồi thử lại nhiều lần | Tổng hợp tần suất chính | Phiên được tính một cơ hội có vấn đề; số yêu cầu thử lại chỉ đi vào chỉ số kỹ thuật riêng. |
| AC2 | Một tổ chức có nhiều phiên thất bại trong kỳ | Tổng hợp phạm vi | Đếm tổ chức một lần trong tử số phạm vi, nhưng giữ các phiên để tính tần suất và phân bố tái diễn. |
| AC3 | Bốn tổ chức có hậu quả rất nặng đã xác minh | Thảo luận ưu tiên chung | Có nhánh xác minh/phục hồi riêng và người phụ trách; không dùng tỷ lệ trung bình 5% để trì hoãn nhánh này. |
| AC4 | Một phân khúc mới chưa có phiên hợp lệ | Báo cáo theo phân khúc | Ghi tỷ lệ trên cơ hội là chưa tính được vì mẫu số bằng 0, không ghi 0% và không suy rộng tỷ lệ của nhóm khác. |

### 5.6. Vì sao thiết kế phiếu như vậy và xử lý ngoại lệ

1. **Tách phiên khỏi tổ chức** để một khách hàng dùng nhiều không bị biến thành nhiều khách hàng bị ảnh hưởng. Vì vậy cả 5% trên phiên và 20% trên tổ chức đều có vị trí riêng.
2. **Giữ phân bố hậu quả và nhánh rất nặng** để tổng số lớn không che mất các trường hợp cần phục hồi; thang mức là thứ bậc, không dùng tích điểm để thay quyết định.
3. **Gắn nguồn và mức chắc chắn với phát biểu** để 49,6 giờ không bị trình bày như quan sát đầy đủ, và giả thuyết chỉnh sửa đồng thời không bị biến thành nguyên nhân đã chứng minh.
4. **Giữ hợp đồng đo trước và sau thay đổi** để nhóm phân biệt việc sửa được trải nghiệm với việc người dùng ngừng sử dụng hoặc hệ thống ghi nhận ít hơn.

**Ngoại lệ về mất nội dung:** nếu một phiên không có bản ghi lỗi nhưng tổ chức cung cấp bằng chứng mất nội dung không thể phục hồi, không loại bỏ phản ánh chỉ vì nó nằm ngoài định nghĩa “thất bại lần gửi đầu tiên”. Ghi một trường hợp hậu quả riêng, giữ nguyên tử số 248 của chỉ số cũ cho đến khi đối chiếu xong; người phân tích và kỹ thuật kiểm tra lỗ hổng ghi nhận, hỗ trợ xác minh phục hồi. Nếu cần mở rộng định nghĩa vấn đề, tạo phiên bản phép đo mới và nêu ranh giới so sánh, không âm thầm sửa lịch sử.

## 6. Thu thập bằng chứng và nói rõ mức chắc chắn

Không có một nguồn dữ liệu nào trả lời tốt mọi câu hỏi.

| Nguồn | Hữu ích nhất cho | Giới hạn thường gặp |
|---|---|---|
| Nhật ký sự kiện, số liệu vận hành | Số cơ hội, tỷ lệ xuất hiện, phân khúc | Có thể bỏ sót lỗi âm thầm hoặc ghi nhiều sự kiện cho một lần mắc kẹt |
| Phiếu hỗ trợ | Hậu quả cụ thể, cách khắc phục, ngôn ngữ của người dùng | Chỉ phản ánh người đã tìm đến hỗ trợ; có bản ghi trùng |
| Phỏng vấn theo sự kiện gần đây | Bối cảnh, mức quan trọng của công việc, cách thay thế | Khó suy rộng tỷ lệ từ một mẫu nhỏ có chủ đích |
| Quan sát sử dụng | Trở ngại không được người dùng tự nhận ra hoặc báo cáo | Bối cảnh quan sát có thể khác sử dụng thường ngày |
| Khảo sát | So sánh trải nghiệm trong một tập được lấy mẫu rõ ràng | Người phản hồi có thể khác người không phản hồi |

Ví dụ, “8 trong 10 người phỏng vấn gặp vấn đề” chỉ mô tả mẫu phỏng vấn. Nếu 10 người đều được tuyển vì đã gửi phiếu hỗ trợ, con số 80% không phải ước lượng cho toàn bộ người dùng.

### 6.1. Kiểm tra chất lượng dữ liệu trước khi chốt số

1. Sự kiện có đúng là vấn đề với người dùng, hay chỉ là cảnh báo kỹ thuật đã tự phục hồi?
2. Có mã định danh để loại trùng đối tượng và phiên không?
3. Mẫu số có cùng thời gian, phân khúc và điều kiện với tử số không?
4. Có bỏ sót nền tảng, phiên bản hoặc nhóm người dùng nào không?
5. Có trường hợp không quan sát được hậu quả thay vì hậu quả bằng không không?
6. Việc phát hành tính năng, thay đổi ghi nhận hoặc chiến dịch thu hút người dùng có làm thay đổi tập đo không?

Với phạm vi cần thiết để hiểu vấn đề, ưu tiên dữ liệu tổng hợp và chỉ truy cập thông tin cá nhân khi thật sự cần và được phép. Không cần đưa danh tính khách hàng vào bảng ưu tiên để chứng minh rằng vấn đề tồn tại.

### 6.2. Tách quan sát, ước tính và giả thuyết

Một bảng bằng chứng ngắn có thể ghi:

| Phát biểu | Loại | Cần lưu ý |
|---|---|---|
| Có 248 phiên ghi nhận thất bại lần đầu | Quan sát trong dữ liệu hiện có | Chưa bao gồm các trường hợp không được ghi nhận |
| Gánh nặng khắc phục khoảng 49,6 giờ | Ước tính từ mẫu thời gian | Phụ thuộc tính đại diện của mẫu 40 phiên |
| Lỗi có thể liên quan chỉnh sửa đồng thời | Giả thuyết nguyên nhân | Cần đối chiếu hoặc thử nghiệm riêng |

Ngay cả khi quan sát toàn bộ nhật ký trong bốn tuần, vẫn còn bất định khi dự báo tuần sau hoặc suy rộng sang nhóm chưa dùng tính năng. Với mẫu khảo sát hay mẫu quan sát, nên trình bày cỡ mẫu và cách chọn mẫu; chỉ dùng khoảng tin cậy khi phương pháp lấy mẫu và giả định tính toán phù hợp.

## 7. Từ đánh giá vấn đề đến quyết định ưu tiên

Đánh giá vấn đề là đầu vào cho ưu tiên, không phải thuật toán tự quyết định lộ trình.

Một trình tự thảo luận thực dụng:

1. **Tách trường hợp cần ứng phó riêng.** Xác minh và chuyển các hậu quả rất nặng cho người phụ trách thích hợp.
2. **So sánh trong cùng hệ quy chiếu.** Thống nhất đơn vị, thời gian, phạm vi sản phẩm và thang hậu quả trước khi so hai vấn đề.
3. **Xem phân khúc và mục tiêu.** Một vấn đề hẹp nhưng chặn công việc cốt lõi của phân khúc mục tiêu có thể đáng tập trung hơn một bất tiện rộng nhưng nhẹ.
4. **Đặt mức chắc chắn cạnh tác động.** Vấn đề có vẻ lớn nhưng dữ liệu yếu có thể cần một vòng nghiên cứu ngắn trước khi đầu tư lớn.
5. **Tách tầm quan trọng của vấn đề khỏi tính khả thi của giải pháp.** Chỉ đánh giá công sức, rủi ro triển khai và khả năng giảm vấn đề sau khi có phương án cụ thể.

### Không dùng tích điểm như một sự thật khách quan

Một công thức kiểu “nghiêm trọng × tần suất × phạm vi” dễ gây ba lỗi:

- Nhân nhãn thứ bậc như thể đó là số đo tuyến tính.
- Tính trùng quy mô: tổng số sự cố có thể đã chứa số đối tượng và tần suất.
- Che giấu trường hợp rất nặng trong một điểm trung bình hoặc một điểm tích thấp.

Nếu tổ chức vẫn dùng bảng điểm để hỗ trợ trao đổi, cần công khai định nghĩa, đơn vị, cách chuẩn hóa, giả định và độ nhạy của thứ hạng. Khi đổi trọng số nhẹ mà thứ hạng đảo chiều, quyết định chưa vững; không nên trình bày điểm số như đáp án chắc chắn.

Một lựa chọn tốt có thể là **thu thập thêm đúng dữ liệu còn thiếu**, không nhất thiết là lập tức xây tính năng. Ví dụ, xác minh các phiên thất bại có thật sự gây mất nội dung sẽ có giá trị hơn việc thêm một màn hình báo lỗi chỉ vì đó là phương án dễ hình dung.

## 8. Biến đánh giá ban đầu thành kế hoạch đo sau thay đổi

Trước khi thử nghiệm hoặc phát hành một giải pháp, giữ lại mốc ban đầu và cách tính. Với ví dụ lưu kế hoạch, có thể theo dõi:

- **Chỉ số vấn đề:** tỷ lệ phiên thất bại ở lần lưu đầu tiên.
- **Chỉ số phạm vi:** tỷ lệ tổ chức đã tiếp xúc gặp ít nhất một lần trong cửa sổ quan sát.
- **Chỉ số hậu quả:** số tổ chức có hậu quả nặng hoặc rất nặng và thời gian khắc phục ở mẫu có phương pháp nhất quán.
- **Chỉ số kết quả:** tỷ lệ phiên cuối cùng hoàn tất lưu và tỷ lệ công việc được hoàn thành đúng hạn nếu đo được đáng tin cậy.
- **Chỉ số bảo vệ:** độ trễ lưu, dữ liệu không khớp hoặc gánh nặng hỗ trợ, tùy rủi ro của thay đổi.

Không kết luận giải pháp hiệu quả chỉ vì tỷ lệ lỗi giảm khi số phiên sử dụng cũng sụt mạnh. So sánh trên cửa sổ tương đương, kiểm tra cơ cấu phân khúc và phân biệt thay đổi do sản phẩm với thay đổi do lượng sử dụng hoặc cách ghi nhận.

Việc theo dõi ba chiều sau ra mắt cũng có thể làm thay đổi ưu tiên: tỷ lệ trên phiên giảm nhưng hậu quả rất nặng chưa giảm thì vấn đề cốt lõi vẫn chưa được xử lý hết.

## 9. Mẫu ghi nhận để dùng trong công việc

```text
Vấn đề:
Công việc người dùng đang cố hoàn thành:
Đối tượng và phân khúc:
Khoảng thời gian quan sát:

Định nghĩa một lần xảy ra:
Đơn vị phân tích:
Điều kiện được tính là đã tiếp xúc:
Quy tắc loại trùng và xử lý thử lại:

Mức nghiêm trọng:
- Thang hậu quả và cách phân loại:
- Phân bố theo mức; số trường hợp chưa xác minh:
- Trường hợp cần xử lý riêng:

Tần suất:
- Tổng số lần / khoảng thời gian:
- Số cơ hội có vấn đề / tổng cơ hội hợp lệ:
- Mức tái diễn trên đối tượng; phân bố nếu có:

Phạm vi:
- Số đối tượng duy nhất bị ảnh hưởng:
- Số đối tượng đã tiếp xúc:
- Tỷ lệ trong tập tiếp xúc và trong tập hoạt động, nếu cần:
- Khác biệt giữa các phân khúc:

Bằng chứng và giới hạn:
- Nguồn, độ bao phủ, cách chọn mẫu:
- Điều đã quan sát / điều ước tính / điều mới là giả thuyết:
- Khoảng trống có thể làm đổi quyết định:

Quyết định đề xuất và lý do:
Bước kiểm chứng tiếp theo:
Người phụ trách và điều kiện xem xét lại:
```

Mẫu này không đòi hỏi phải có đủ mọi số mới được hành động. Nó giúp nhóm biết mình đang quyết định từ bằng chứng nào và cần thận trọng ở chỗ nào.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm 20 phiếu hỗ trợ thành 20 người bị ảnh hưởng | Một người có thể gửi nhiều phiếu; phạm vi bị thổi phồng và nhóm có tiếng nói lớn chi phối ưu tiên. | Loại trùng bằng đơn vị đã chọn. Sai: “20 phiếu = 20 tổ chức”. Đúng: “20 phiếu thuộc 7 tổ chức duy nhất”, rồi tìm mẫu số tổ chức đã tiếp xúc. |
| Lấy lượt mở ứng dụng làm mẫu số lỗi lưu | Nhiều lượt mở không có cơ hội lưu, làm tỷ lệ có vẻ nhỏ hơn thực tế. | Định nghĩa cơ hội từ thao tác liên quan. Sai: 248 lỗi/chung mọi lượt mở. Đúng trong case: 248 phiên thất bại lần đầu/4.960 phiên có lần gửi đầu tiên hợp lệ. |
| Gọi 6 tổ chức nặng là 6 lần lỗi nặng | Bảng phân loại dùng mức cao nhất theo tổ chức, không lưu hậu quả của từng phiên. | Gắn nhãn đơn vị ngay ở tiêu đề bảng; muốn đếm lần nặng phải bổ sung phân loại theo phiên. Không lấy số tổ chức chia cho số phiên để tạo “tỷ lệ lần nặng”. |
| Nhân điểm nghiêm trọng với tổng sự cố rồi nhân thêm phạm vi | Nhãn thứ bậc bị xem như đại lượng tuyến tính; tổng sự cố có thể đã chứa phạm vi, gây tính trùng. | Báo cáo ba chiều riêng cùng độ chắc chắn. Nếu cần gánh nặng thời gian, dùng số lần phù hợp × thời gian khắc phục từ mẫu có phương pháp, kèm giới hạn. |
| Ghi 0% cho nhóm chưa có ai thử tính năng | Mẫu số bằng 0 không tạo ra một tỷ lệ quan sát được; người đọc nhầm chưa tiếp xúc thành trải nghiệm tốt. | Ghi “chưa tính được — 0 cơ hội hợp lệ”; tách số đủ điều kiện và số đã tiếp xúc, chỉ tính khi có mẫu số phù hợp. |
| Suy rộng từ người đã báo lỗi sang toàn bộ khách hàng | Mẫu được chọn có chủ đích theo việc đã gặp vấn đề nên không ước lượng được phạm vi chung. | Ghi rõ cách tuyển, dùng phỏng vấn để tìm hậu quả và bối cảnh; đo phạm vi bằng tập ghi nhận đủ độ phủ hoặc thiết kế lấy mẫu phù hợp. |
| Chốt thành công khi số lỗi giảm, bỏ qua mức sử dụng và hậu quả | Lượng sử dụng có thể giảm, ghi nhận có thể hỏng; một số tổ chức vẫn chịu mất dữ liệu dù tổng lỗi thấp. | Đối chiếu cả số cơ hội, tỷ lệ, phân khúc, hoàn tất cuối cùng và các trường hợp rất nặng theo cùng cửa sổ. Xác minh thay đổi ghi nhận trước khi quy cải thiện cho giải pháp. |

## Bài thực hành

Các bài dưới đây độc lập và tăng dần độ khó; mọi dữ kiện đều là giả định học tập. Không dùng số của bài này để bổ sung vào bài khác.

### Bài 1. Tính và diễn giải bộ chỉ số cơ bản

Một sản phẩm xuất báo cáo có dữ liệu giả định trong hai tuần như sau:

- 800 tài khoản hoạt động; 300 tài khoản đã thử xuất ít nhất một báo cáo.
- 1.200 lần xuất hợp lệ, trong đó 96 lần thất bại. Các lần thử lại đã được loại khỏi chỉ số chính theo quy tắc thống nhất.
- Có 60 tài khoản duy nhất gặp ít nhất một lần thất bại.
- Theo hậu quả cao nhất của mỗi tài khoản trong kỳ: 30 nhẹ, 24 vừa, 6 nặng. Không có trường hợp rất nặng trong tập đã phân loại này.
- Tám người tham gia phỏng vấn đều được tuyển từ các tài khoản đã báo lỗi; cả tám cho biết từng gặp thất bại.

Hãy tự trả lời trước khi xem phần đối chiếu:

1. Tính tỷ lệ thất bại trên cơ hội và phạm vi trong tập đã tiếp xúc.
2. Tính phạm vi trong tập hoạt động và số lần trung bình trên một tài khoản bị ảnh hưởng.
3. Có thể kết luận 6/96 lần thất bại là nặng không? Vì sao?
4. Vì sao không thể dùng kết quả phỏng vấn để nói mọi tài khoản đều gặp lỗi?
5. Viết một đoạn kết luận tối đa bốn câu, có giới hạn bằng chứng và một bước kiểm chứng tiếp theo.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

1. Tỷ lệ trên cơ hội: 96/1.200 = **8%**. Phạm vi trong tập đã tiếp xúc: 60/300 = **20%**. Hai tỷ lệ dùng hai đơn vị khác nhau: lần xuất và tài khoản duy nhất.
2. Phạm vi trong tập hoạt động: 60/800 = **7,5%**. Số lần trung bình trên tài khoản bị ảnh hưởng: 96/60 = **1,6 lần trong hai tuần**. Chưa biết phân bố nên không nói tài khoản nào cũng gặp 1,6 lần.
3. Không kết luận 6/96 lần là nặng. Sáu tài khoản có hậu quả cao nhất ở mức nặng, bằng **10% tài khoản bị ảnh hưởng**. Không biết số lần thất bại nặng vì mức hậu quả không được cung cấp cho từng lần.
4. Mẫu phỏng vấn được chọn từ người đã báo lỗi nên có thiên lệch tuyển chọn; nó giúp hiểu bối cảnh và hậu quả, không ước lượng được tỷ lệ trong toàn bộ tập tài khoản.
5. Đoạn kết luận mẫu bên dưới giữ các đơn vị và nêu một bước kiểm chứng, thay vì biến tỷ lệ quan sát thành kết luận nguyên nhân.

Một đoạn kết luận mẫu:

> Trong hai tuần, 96/1.200 lần xuất báo cáo thất bại, tương đương 8% cơ hội hợp lệ; 60/300 tài khoản đã tiếp xúc gặp vấn đề, tương đương 20%. Sáu tài khoản có hậu quả cao nhất ở mức nặng, nhưng chưa có phân bố mức độ theo từng lần thất bại. Phỏng vấn người đã báo lỗi giúp hiểu hậu quả chứ không chứng minh phạm vi toàn sản phẩm. Bước tiếp theo là xác minh loại báo cáo và bối cảnh của sáu tài khoản chịu hậu quả nặng, đồng thời kiểm tra độ bao phủ của dữ liệu ghi nhận.

</details>

### Bài 2. Loại trùng thử lại và xử lý mẫu số bằng 0

Trong một ngày, có bốn tổ chức A, B, C, D đủ điều kiện dùng luồng lưu. Bảng sau liệt kê toàn bộ năm phiên có lần gửi lưu đầu tiên hợp lệ; kết quả thử lại thuộc cùng phiên. Tổ chức D chưa có phiên lưu nào.

| Phiên | Tổ chức | Lần gửi đầu tiên | Thử lại sau đó |
|---|---|---|---|
| S1 | A | Thất bại | Một lần, thành công |
| S2 | A | Thành công | Không thử lại |
| S3 | B | Thất bại | Một lần, thất bại |
| S4 | C | Thành công | Không thử lại |
| S5 | C | Thành công | Không thử lại |

**Yêu cầu đầu ra:** Viết quy tắc đếm cho chỉ số trải nghiệm “phiên thất bại lần đầu”; tính tỷ lệ chỉ số này, phạm vi tổ chức đã tiếp xúc và tỷ lệ thất bại kỹ thuật trên mọi yêu cầu gửi. Viết riêng cách báo cáo nhóm chỉ gồm D, giải thích vì sao không được gộp hai tỷ lệ thất bại thành một.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

- Mỗi mã phiên tạo đúng một cơ hội; chỉ đọc kết quả lần đầu cho chỉ số trải nghiệm. S1 và S3 có vấn đề nên tỷ lệ là **2/5 = 40%**, dù S1 thử lại thành công.
- A và B bị ảnh hưởng trong ba tổ chức đã tiếp xúc A, B, C: **2/3 ≈ 66,7%**. Nếu cần tỷ lệ trong bốn tổ chức đủ điều kiện thì ghi riêng **2/4 = 50%**, không gọi đó là tỷ lệ trong tập đã tiếp xúc.
- Có bảy yêu cầu gửi, gồm năm lần đầu và hai lần thử lại; ba yêu cầu thất bại là lần đầu S1, lần đầu S3 và thử lại S3. Tỷ lệ kỹ thuật là **3/7 ≈ 42,9%**. Nó dùng đơn vị yêu cầu gửi nên không thay thế 40% trên phiên.
- Nhóm chỉ gồm D có **0 cơ hội**, tỷ lệ trên cơ hội và phạm vi trong tập tiếp xúc **chưa tính được**, không phải 0%. Có thể ghi D chưa tiếp xúc; chưa có cơ sở mô tả trải nghiệm của D là không gặp lỗi.

</details>

### Bài 3. Đánh giá hậu quả khi còn dữ liệu chưa xác minh

Một luồng nhập đơn hàng có 100 tài khoản tiếp xúc trong một tuần, tạo 500 phiên hợp lệ; 20 phiên thất bại lần đầu thuộc 10 tài khoản duy nhất. Hậu quả cao nhất đã xác minh của tám tài khoản: ba nhẹ, bốn vừa, một nặng; hai tài khoản còn lại chưa đủ bằng chứng. Một trong hai tài khoản chưa xác minh phản ánh mất dữ liệu quan trọng, hiện chưa biết có phục hồi được hay không.

**Yêu cầu đầu ra:** Lập bảng tóm tắt tần suất, phạm vi và phân bố hậu quả; viết một câu xử lý phần chưa biết mà không gán nó bằng 0. Đề xuất hai việc kế tiếp, gồm một việc bảo vệ người dùng và một việc nâng độ chắc chắn của phép đo; không chọn sẵn một giải pháp sản phẩm.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

| Chiều | Báo cáo phù hợp |
|---|---|
| Tần suất | 20/500 = **4% phiên** thất bại lần đầu trong tuần; trung bình 20/10 = 2 phiên thất bại/tài khoản bị ảnh hưởng, không hàm ý mọi tài khoản đều đúng hai lần. |
| Phạm vi | 10/100 = **10% tài khoản đã tiếp xúc** gặp vấn đề. |
| Hậu quả | Trong 10 tài khoản bị ảnh hưởng: 3 nhẹ, 4 vừa, 1 nặng đã xác minh, **2 chưa phân loại**; chưa xác minh trường hợp rất nặng trong tám tài khoản đã phân loại. |

Không viết “không có hậu quả rất nặng trong toàn bộ 10 tài khoản”: hai trường hợp chưa xác minh vẫn có thể làm đổi đánh giá. Một tài khoản nặng chiếm 1/10 tổng tài khoản bị ảnh hưởng; nếu dùng 1/8 = 12,5%, phải ghi rõ mẫu số chỉ gồm tài khoản đã phân loại, không phải toàn bộ tập bị ảnh hưởng.

Hai việc kế tiếp: (1) chuyển phản ánh mất dữ liệu cho người phụ trách hỗ trợ/kỹ thuật để xác minh khả năng phục hồi và hạn chế tổn thất theo quy trình; (2) đối chiếu phiên của hai tài khoản chưa rõ hậu quả và kiểm tra độ phủ nhật ký, cập nhật phân loại sau xác minh. Không chờ có điểm trung bình hoặc đủ mọi câu trả lời mới xử lý tín hiệu hậu quả nghiêm trọng.

</details>

### Bài 4. Thiết kế kết luận và kế hoạch đo sau thay đổi

Hai cửa sổ hai tuần trước và sau một thay đổi dùng cùng định nghĩa phiên và lần gửi đầu tiên. Các phân khúc không chồng lặp trong mỗi cửa sổ; dữ liệu giả định như sau:

| Kỳ | Phân khúc | Tổ chức tiếp xúc | Tổ chức gặp vấn đề | Phiên hợp lệ | Phiên thất bại lần đầu |
|---|---|---:|---:|---:|---:|
| Trước | Cường độ cao | 200 | 60 | 3.000 | 150 |
| Trước | Thông thường | 300 | 30 | 1.000 | 50 |
| Sau | Cường độ cao | 100 | 20 | 1.500 | 60 |
| Sau | Thông thường | 400 | 28 | 1.000 | 40 |

Theo quy tắc hoàn tất cuối phiên nhất quán, kỳ trước có 3.900 phiên hoàn tất lưu, kỳ sau có 2.400. Mỗi kỳ có năm tổ chức có hậu quả cao nhất ở mức rất nặng đã xác minh; chưa biết có phải cùng các tổ chức hay không. Đây là so sánh quan sát trước–sau, không có nhóm đối chứng.

**Yêu cầu đầu ra:** Lập bảng tổng và bảng theo phân khúc cho tỷ lệ thất bại, phạm vi và tỷ lệ hoàn tất; ghi rõ chỉ số nào chưa đủ dữ kiện để tính. Viết kết luận tối đa bốn câu, đánh giá lời khẳng định “lỗi giảm một nửa nên đã giải quyết vấn đề”. Đề xuất ba kiểm tra tiếp theo, người phụ trách theo vai trò và điều kiện để chấp nhận kết luận cải thiện.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Chỉ số tổng | Trước | Sau | Diễn giải |
|---|---:|---:|---|
| Phiên thất bại lần đầu | 200 | 100 | Giảm 50% số tuyệt đối, trong khi số phiên giảm từ 4.000 xuống 2.500. |
| Tỷ lệ thất bại | 200/4.000 = 5% | 100/2.500 = 4% | Giảm 1 điểm phần trăm, tương đương 20% tương đối; không phải giảm một nửa tỷ lệ. |
| Phạm vi trong tập tiếp xúc | 90/500 = 18% | 48/500 = 9,6% | Phạm vi quan sát giảm, nhưng cơ cấu sử dụng và phân khúc đã thay đổi. |
| Hoàn tất cuối phiên | 3.900/4.000 = 97,5% | 2.400/2.500 = 96% | Giảm 1,5 điểm phần trăm, trái chiều với tỷ lệ thất bại lần đầu. |
| Tổ chức có hậu quả rất nặng | 5 | 5 | Chưa thấy giảm số trường hợp quan sát theo cùng đơn vị. Không kết luận đây là năm tổ chức cũ. |

| Phân khúc | Tỷ lệ thất bại trước → sau | Phạm vi trước → sau | Tỷ lệ hoàn tất theo phân khúc |
|---|---|---|---|
| Cường độ cao | 150/3.000 = 5% → 60/1.500 = 4% | 60/200 = 30% → 20/100 = 20% | Chưa có dữ kiện để tính |
| Thông thường | 50/1.000 = 5% → 40/1.000 = 4% | 30/300 = 10% → 28/400 = 7% | Chưa có dữ kiện để tính |

Kết luận mẫu: “Số phiên thất bại giảm từ 200 xuống 100, nhưng tỷ lệ chỉ giảm từ 5% xuống 4% trong bối cảnh số phiên sử dụng giảm. Cả hai phân khúc có tỷ lệ thất bại và phạm vi quan sát thấp hơn, song tỷ lệ hoàn tất tổng giảm từ 97,5% xuống 96% và số tổ chức chịu hậu quả rất nặng vẫn là năm mỗi kỳ. Chưa đủ bằng chứng nói thay đổi đã giải quyết vấn đề hoặc gây ra các khác biệt vì thiếu đối chứng và cơ cấu tiếp xúc đã đổi. Cần kiểm tra hoàn tất, hậu quả rất nặng và độ phủ đo trước khi chấp nhận kết luận cải thiện.”

Ba kiểm tra đề xuất:

1. **Người phân tích:** đối chiếu độ phủ ghi nhận, định nghĩa hoạt động và phân khúc, bổ sung hoàn tất theo phân khúc. Chỉ so sánh khi tử số và mẫu số có cùng quy tắc và không mất dữ liệu theo kỳ.
2. **Hỗ trợ cùng kỹ thuật:** xác minh năm trường hợp rất nặng của mỗi kỳ, việc phục hồi và nhóm nguyên nhân. Không nghiệm thu là “đã giải quyết” nếu hậu quả rất nặng liên quan vấn đề vẫn tồn tại mà chưa có nhánh xử lý.
3. **PM cùng nghiên cứu:** tìm lý do giảm tiếp xúc, đặt giả thuyết kiểm chứng bằng thiết kế có đối chứng hoặc cách so sánh phù hợp nếu khả thi. Thống nhất trước ngưỡng cải thiện và chỉ số bảo vệ, rồi đo trên cửa sổ tương đương; không đặt ngưỡng sau khi đã nhìn kết quả để hợp thức hóa thành công.

Không tự tính hoàn tất theo phân khúc từ tổng vì thiếu cách phân bổ 3.900 và 2.400 phiên. Để báo cáo một kết luận hẹp như “tỷ lệ thất bại lần đầu quan sát giảm”, cần phép đo hợp lệ; để nói “trải nghiệm đã tốt hơn” còn cần chỉ số hoàn tất và hậu quả không đi ngược mục tiêu đã thống nhất.

</details>

## Câu hỏi tự kiểm tra

1. Mức độ nghiêm trọng của một trường hợp khác mức ưu tiên xử lý vấn đề như thế nào?
2. Vì sao mã mức độ 4 không có nghĩa hậu quả gấp đôi mã mức độ 2?
3. Trung bình hai lần trên mỗi đối tượng bị ảnh hưởng còn che giấu thông tin nào về sự tái diễn?
4. Tại sao hai phân khúc có cùng tỷ lệ lỗi trên phiên vẫn có thể có phạm vi tổ chức khác nhau?
5. Thời gian khắc phục trung bình từ một mẫu hỗ trợ có thể bỏ sót những loại gánh nặng nào?
6. Khi thay đổi cách ghi nhận phiên, nhóm cần làm gì để biểu đồ trước–sau không tạo cảm giác cải thiện giả?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Nghiêm trọng** mô tả hậu quả khi xảy ra; **ưu tiên** là quyết định còn xét phạm vi, tần suất, mục tiêu, độ chắc chắn và khả năng ứng phó. Trường hợp hậu quả rất nặng vẫn cần nhánh riêng, không đợi tổng điểm chung.
2. Mã 1–4 biểu diễn **thứ tự phân loại**, không chứng minh khoảng cách giữa các mức bằng nhau. Muốn nói gấp đôi cần một đại lượng đo có đơn vị thích hợp, không chỉ mã nhãn.
3. Trung bình không cho biết số đối tượng gặp một lần hay nhiều lần, nhóm bị tập trung sự cố và mức phân tán. Cần thêm phân bố, trung vị hoặc tỷ lệ gặp lại để chọn cách xử lý phù hợp.
4. Một tổ chức có nhiều phiên hơn có nhiều cơ hội gặp ít nhất một lần, nên cùng tỷ lệ trên phiên không bắt buộc cùng phạm vi tổ chức. Đây là khả năng giải thích cần đối chiếu dữ liệu, không mặc định các phiên độc lập hay hai nhóm giống nhau về mọi mặt.
5. Mẫu có thể bỏ sót người không liên hệ hỗ trợ, phiên chưa phục hồi, mất dữ liệu, trễ công việc hoặc mất niềm tin. Không gán thời gian bằng 0 cho trường hợp chưa có phản hồi và không xem thời gian khắc phục là toàn bộ mức nghiêm trọng.
6. Lưu phiên bản định nghĩa, đánh dấu ranh giới đổi phép đo và kiểm tra độ phủ. Nếu có thể, tính lại hai kỳ theo cùng định nghĩa; nếu không, báo cáo tách chuỗi và nêu hạn chế thay vì nối thành một xu hướng tương đương.

</details>

## Checklist nghiệm thu

- [ ] Mô tả vấn đề nêu công việc, đối tượng, bối cảnh và hậu quả; chưa gắn một giải pháp hoặc nguyên nhân chưa chứng minh vào định nghĩa.
- [ ] Đơn vị phiên, yêu cầu gửi, tài khoản hoặc tổ chức được ghi rõ ở từng chỉ số và bảng.
- [ ] Cửa sổ thời gian, điều kiện tiếp xúc và phạm vi dữ liệu của tử số khớp với mẫu số.
- [ ] Quy tắc loại trùng và thử lại đủ cụ thể để hai người tính ra cùng kết quả từ một tập dữ liệu.
- [ ] Mức nghiêm trọng có tiêu chí quan sát được, phân bố theo mức và số trường hợp chưa xác minh.
- [ ] Tín hiệu mất dữ liệu hoặc hậu quả rất nặng có người phụ trách và nhánh xác minh/ứng phó riêng.
- [ ] Tần suất có số lần và cơ hội hợp lệ; phạm vi dùng đối tượng duy nhất, không dùng số phiếu phản ánh thay thế.
- [ ] Phân khúc chưa tiếp xúc hoặc có mẫu số bằng 0 được ghi là chưa tính được, không ghi 0% trải nghiệm lỗi.
- [ ] Quan sát, ước tính và giả thuyết được tách nhãn; mẫu nhỏ có cách chọn mẫu và giới hạn suy rộng.
- [ ] Kết luận ưu tiên nêu bước kiểm chứng, điều kiện xem xét lại và không nhân trùng quy mô vào điểm tổng hợp.
- [ ] Kế hoạch sau thay đổi giữ định nghĩa đo nhất quán, có hoàn tất cuối cùng, chỉ số bảo vệ và phân tích cơ cấu sử dụng.
- [ ] Phiếu báo cáo chỉ chứa dữ liệu cần thiết, ưu tiên tổng hợp và không làm lộ danh tính khách hàng không cần thiết.

## Kết luận

Đánh giá vấn đề tốt không bắt đầu bằng một điểm ưu tiên duy nhất. Nó bắt đầu bằng ba phép nhìn riêng: **hậu quả khi xảy ra, nhịp xuất hiện trên cơ hội phù hợp và số đối tượng thực sự bị ảnh hưởng**. Giữ rõ đơn vị, mẫu số, thời gian, phân khúc và mức chắc chắn sẽ giúp nhóm chọn đúng vấn đề để kiểm chứng, tránh xây giải pháp cho một tín hiệu bị hiểu sai và đo được liệu sản phẩm có thật sự cải thiện sau ra mắt hay không.

## Tài liệu tham khảo

1. [Nielsen Norman Group — Severity Ratings for Usability Problems](https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/): Tra cứu cách đánh giá vấn đề sử dụng theo tần suất, tác động và tính tái diễn. Nguồn dùng “severity” cho đánh giá tổng hợp; bài học này tách hậu quả, tần suất và phạm vi để tránh trộn đơn vị trước khi ưu tiên.
2. [GOV.UK Service Manual — How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service): Tra cứu cách gắn chỉ số với mục tiêu, kết hợp nguồn bằng chứng, phân tích phân khúc và giữ mốc ban đầu khi đo cải thiện.
3. [GOV.UK Service Manual — Measuring completion rate](https://www.gov.uk/service-manual/measuring-success/measuring-completion-rate): Tra cứu tử số, mẫu số và ranh giới bắt đầu/kết thúc giao dịch; dùng để phân biệt một lần gửi thất bại với công việc cuối cùng không hoàn tất.
4. [NIST/SEMATECH e-Handbook — Does the proportion of defectives meet requirements?](https://www.itl.nist.gov/div898/handbook/prc/section2/prc24.htm): Tra cứu suy luận về tỷ lệ và các điều kiện lấy mẫu, cỡ mẫu trước khi kết luận thay đổi. Không áp dụng máy móc mô hình tỷ lệ theo mẫu độc lập cho nhiều phiên cùng một tổ chức hoặc một mẫu hỗ trợ có chủ đích.
