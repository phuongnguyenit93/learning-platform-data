# Phân biệt Unique, Any, First và Priority trong xử lý luật khớp

Một bảng có hai luật cùng phù hợp với đầu vào. Người viết nghĩ rằng hệ thống sẽ lấy dòng trên; người nghiệp vụ nghĩ rằng kết quả quan trọng hơn sẽ được chọn; người kiểm thử lại cho rằng chồng lấn là lỗi. Ba cách hiểu có thể dẫn tới ba kết quả khác nhau dù không thay bất kỳ điều kiện nào trong bảng.

Trong DMN, **hit policy** quy định cách diễn giải các luật phù hợp để tạo kết quả. Bài này tập trung vào bốn chính sách trả một kết quả: **Unique (U), Any (A), First (F) và Priority (P)**. Lựa chọn chính sách là một phần nghĩa nghiệp vụ của bảng, không chỉ là thiết lập để phần mềm hết báo lỗi.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Tìm tập luật phù hợp với một đầu vào trước khi xét kết quả bảng.
- Phân biệt số luật phù hợp, giá trị đầu ra và luật được dùng để tạo kết quả.
- Giải thích khác biệt giữa U, A, F, P bằng cùng một tập luật.
- Nhận biết chồng lấn bị cấm bởi U, chồng lấn được A cho phép và chồng lấn có chủ ý dưới F/P.
- Phân biệt thứ tự dòng với thứ tự ưu tiên giá trị đầu ra.
- Chọn chính sách theo ý định nghiệp vụ và tạo ca kiểm chứng phù hợp.
- Giữ điều kiện tiền → chứng từ → cấp của tình huống phiếu, không dùng hit policy để che lỗi quy tắc.

Bảng hỗ trợ hướng dẫn hồ sơ trong bài là **tình huống bổ sung giả định** để so sánh bốn chính sách; không phải chính sách đã được tổ chức thật xác nhận. Ví dụ chọn cấp phiếu dùng đúng quy tắc được cung cấp. Các bảng Markdown minh họa nghĩa logic, chưa phải tệp DMN được thực thi trên công cụ.

## 2. Đọc một bảng theo hai bước

### 2.1. Bước đầu: luật nào phù hợp?

Một luật phù hợp khi các điều kiện trong dòng đó được đáp ứng bởi đầu vào. Các ô điều kiện cùng dòng được xét cùng nhau; muốn biểu diễn quan hệ “hoặc”, phải diễn đạt rõ trong điều kiện hoặc qua các dòng phù hợp.

Ví dụ giả định có hai điều kiện: “cần hướng dẫn = đúng” và “ngôn ngữ đã chọn = tiếng Việt”. Một đầu vào chỉ đáp ứng điều kiện đầu chưa làm dòng phù hợp nếu điều kiện ngôn ngữ không đạt. Không chọn luật vì tên của nó có vẻ liên quan.

Bài dùng từ **luật phù hợp** hoặc **luật khớp điều kiện** cho các dòng thỏa đầu vào. Hit policy được xét sau để xác định kết quả từ tập đó. Trong mô hình thực thi, cách đánh giá có thể được công cụ tối ưu, nhưng tối ưu không được làm thay nghĩa của chính sách.

### 2.2. Bước sau: chính sách cho kết quả nào?

Giả sử đầu vào làm ba dòng cùng phù hợp:

```text
Tập luật phù hợp = {R1, R2, R3}
Đầu ra các dòng = {HUONG_DAN, HUONG_DAN, NHAN_VIEN}
```

Có ba luật nhưng chỉ hai giá trị đầu ra phân biệt. Hai con số này không tương đương:

- U quan tâm có nhiều hơn một luật phù hợp hay không, kể cả cùng giá trị.
- A cho phép nhiều luật phù hợp nếu mọi đầu ra của chúng bằng nhau.
- F chọn luật phù hợp đứng trước trong thứ tự bảng.
- P chọn giá trị ưu tiên cao nhất trong các đầu ra phù hợp theo thứ tự đã khai báo.

Không được gộp các luật cùng đầu ra trước rồi nói U chỉ thấy hai hoặc một luật. Cũng không lấy một giá trị bất kỳ dưới A khi thực tế có hai giá trị khác nhau.

### 2.3. Một kết quả không có nghĩa chỉ có một dòng phù hợp

U, A, F và P thuộc nhóm single hit trong cách phân loại DMN. Đặc tả phân biệt rõ U không cho phép chồng lấn; A chỉ cho chồng lấn khi đầu ra bằng nhau; F theo thứ tự dòng; P theo ưu tiên giá trị đầu ra. [OMG — DMN 1.5, mục 8.2.11](https://www.omg.org/spec/DMN/1.5/PDF).

Một kết quả có thể là một giá trị đơn hoặc một bộ nhiều trường. “Single” không có nghĩa được cộng các giá trị của mọi dòng rồi trả một số; việc cộng thuộc ngữ nghĩa khác, ngoài phạm vi bốn chính sách đang học.

Bảng so sánh nhanh:

| Chính sách | Nhiều luật phù hợp có được phép không? | Chọn kết quả bằng gì? | Vai trò của thứ tự dòng |
|---|---|---|---|
| Unique — U | Không; tối đa một | Đầu ra luật duy nhất | Không dùng để phân thắng thua |
| Any — A | Có, khi tất cả đầu ra bằng nhau | Giá trị chung của các luật phù hợp | Không làm đổi giá trị hợp lệ |
| First — F | Có | Đầu ra luật phù hợp đầu tiên | Là một phần quyết định kết quả |
| Priority — P | Có | Giá trị phù hợp có ưu tiên cao nhất | Không thay thứ tự ưu tiên đầu ra |

Đây là so sánh ngữ nghĩa, không phải lời khẳng định mọi công cụ đều hỗ trợ đủ bốn chính sách. Khi triển khai cần kiểm tra công cụ, phiên bản và cách báo vi phạm.

## 3. Unique: tối đa một luật phù hợp

### 3.1. Khi nào đúng với ý định?

Chọn U khi các vùng điều kiện phải loại trừ nhau: một trường hợp trong miền quyết định không được thuộc hai dòng. Ví dụ bảng chọn cấp cho phiếu đã đủ điều kiện có hai vùng tiền dưới 20 triệu và từ 20 triệu; mỗi giá trị trong miền chỉ thuộc một vùng.

```text
Nếu không có luật phù hợp: chưa có kết quả từ các dòng.
Nếu có đúng một luật phù hợp: lấy đầu ra của luật đó.
Nếu có từ hai luật phù hợp: vi phạm U, dù đầu ra giống nhau.
```

Hai luật “tiền < 20 triệu → trưởng bộ phận” và “tiền < 10 triệu → trưởng bộ phận” cùng phù hợp với 5 triệu. Dù cả hai trả cùng cấp, bảng vẫn chồng lấn và không phù hợp U. Nếu nghiệp vụ muốn các vùng không chồng lấn, cần sửa điều kiện hoặc bỏ dòng thừa, không coi kết quả giống nhau là đủ.

### 3.2. Unique không tự bảo đảm đầy đủ

U nói về **tối đa một**, không tự nói **luôn có đúng một**. Bảng gồm `< 20 triệu` và `> 20 triệu` không chồng lấn nhưng bỏ trống đúng 20 triệu. Có thể không vi phạm số luật khớp của U ở đầu vào đó, nhưng không đáp ứng yêu cầu nghiệp vụ phân cấp đã cho.

Muốn bảng đầy đủ trên miền, cần kiểm tra riêng mọi vùng cần bao phủ. Miền cũng phải được định nghĩa: tiền hợp lệ và chứng từ đủ khác mọi chuỗi hoặc giá trị gửi vào hệ thống.

Không thêm một dòng “bất kỳ → giám đốc” chỉ để đảm bảo có kết quả: nó sẽ chồng lấn với các dòng đã có dưới U và có thể định tuyến đầu vào không hợp lệ. Mặc định hoặc cách xử lý không có dòng phải có nghĩa và nguồn riêng.

### 3.3. Dấu hiệu nên giữ U thay vì đổi chính sách

Nếu quy tắc nghiệp vụ yêu cầu phân loại loại trừ nhau, U giúp lộ sai ngưỡng và các dòng trùng. Chuyển sang F có thể làm công cụ trả một kết quả nhưng không sửa sai nghĩa. Chuyển sang P có thể chọn kết quả đúng ở một ca nhưng vẫn giữ điều kiện sai trong bảng.

Không phải mọi bảng U đều tốt hơn A/F/P. Điều cần xác định là chồng lấn trong miền có được nghiệp vụ cho phép hay không và kết quả phải được chọn theo cơ chế nào.

## 4. Any: có thể nhiều luật, nhưng kết quả phải giống nhau

### 4.1. Nhiều lý do độc lập dẫn tới cùng kết luận

A phù hợp khi nhiều điều kiện khác nhau có thể đồng thời xảy ra và cùng cho một kết quả. Ví dụ giả định hai lý do cần tài liệu hướng dẫn có thể xuất hiện cùng lúc; cả hai vẫn dẫn tới kết quả `HUONG_DAN`.

```text
Một luật phù hợp: lấy đầu ra luật đó.
Nhiều luật phù hợp, mọi đầu ra bằng nhau: trả giá trị chung.
Nhiều luật phù hợp, có đầu ra khác nhau: vi phạm A.
```

Oracle mô tả Any cho phép chồng lấn chỉ khi các luật phù hợp có cùng đầu ra. Any không có nghĩa “chọn bất kỳ kết quả nào cũng được”. [Oracle — Configure a Hit Policy, Single Hit Any](https://docs.oracle.com/en/cloud/paas/process-automation/user-process-automation/configure-hit-policy.html).

A trả một kết quả, không mặc nhiên trả danh sách lý do. Nếu muốn biết những nguyên nhân nào cùng dẫn tới kết quả, cần yêu cầu dấu vết hoặc một quyết định thu thập lý do riêng. Không đổi ngữ nghĩa bảng chỉ để có thêm giải thích.

### 4.2. Giống nhau ở toàn bộ phần đầu ra

Giả sử bảng có hai cột đầu ra:

| Luật phù hợp | Hình thức | Mã lý do |
|---|---|---|
| R1 | HUONG_DAN | LY_DO_A |
| R2 | HUONG_DAN | LY_DO_B |

Hai bộ đầu ra không bằng nhau, dù cột “Hình thức” cùng giá trị. Dưới A, không được bỏ qua cột lý do chỉ vì nhóm chỉ nhìn cột đầu. Nếu mã lý do là một phần kết quả nghiệp vụ, cần thiết kế phù hợp với mục đích giữ nhiều lý do hoặc chọn một lý do.

Một cột **annotation** đúng nghĩa là chú thích, không phải output; khác chú thích không tự làm hai đầu ra khác nhau. Cần xác định rõ vai trò cột trong mô hình. Không chuyển một trường kết quả quan trọng sang annotation chỉ để né vi phạm A.

### 4.3. Any không sửa được điều kiện nguồn sai

Nếu hai dòng đang cùng trả trưởng bộ phận ở đúng 20 triệu, A có thể không phát hiện khác biệt đầu ra trong ca đó, nhưng cả hai vẫn sai quy tắc bài. Ngược lại, nếu một dòng trả giám đốc và một dòng trả trưởng bộ phận, A làm lộ mâu thuẫn nhưng không tự biết nguồn nào đúng.

Chọn A là khẳng định chồng lấn được phép **và không tạo khác biệt kết quả** trong miền. Cần kiểm tra mọi vùng chồng lấn quan trọng, không chỉ một cặp ví dụ có cùng đầu ra.

## 5. First: luật phù hợp đầu tiên quyết định

### 5.1. “Đầu tiên” là theo thứ tự đã xác định

F cho phép nhiều dòng phù hợp nhưng lấy đầu ra của dòng phù hợp xuất hiện trước trong thứ tự bảng. Dòng đầu bảng không phù hợp thì không thắng; dòng 5 có thể là luật phù hợp đầu tiên nếu dòng 1–4 đều không đạt.

```text
Xét các dòng theo thứ tự đã được đặc tả.
Dòng đầu tiên phù hợp → kết quả của bảng.
Những dòng phù hợp đứng sau không thay kết quả đó.
```

F không chọn theo ngày tạo luật, số tiền lớn hơn, mức độ nghiêm trọng hoặc thứ tự thông điệp đến, trừ khi chính thứ tự bảng được xác nhận đã mã hóa chính sách nghiệp vụ tương ứng. Một cột ghi “ưu tiên 100” không tự có tác dụng với F nếu nó không quyết định thứ tự dòng theo cách đã đặc tả.

### 5.2. Thứ tự là nội dung cần quản lý

Ví dụ giả định:

| Thứ tự | Điều kiện | Kết quả |
|---:|---|---|
| 1 | Cần hướng dẫn = đúng | HUONG_DAN |
| 2 | Cần nhân viên = đúng | NHAN_VIEN |

Nếu cả hai đúng, F trả HUONG_DAN. Đổi chỗ hai dòng sẽ trả NHAN_VIEN. Đây là thay nghĩa quyết định với đầu vào đó, không chỉ trình bày lại cho dễ đọc.

Nếu nghiệp vụ thật sự muốn “gặp điều kiện này trước thì dừng, không xét các lựa chọn sau”, F có thể biểu diễn trực tiếp. Cần ghi lý do, thứ tự ổn định và ca có nhiều dòng phù hợp. Không lựa chọn F chỉ vì bảng hiện tại đang mâu thuẫn và nhóm muốn một kết quả chạy qua.

### 5.3. Dòng rộng có thể che dòng hẹp

Nếu dòng đầu là “mọi đầu vào hợp lệ → HUONG_DAN”, mọi dòng hẹp phía dưới đều không thể quyết định kết quả dưới F. Một dòng có thể trông quan trọng nhưng bị che hoàn toàn.

Cần phân biệt:

- **Luật có thể khớp điều kiện:** có đầu vào thỏa nó.
- **Luật có thể tạo kết quả dưới F:** có đầu vào thỏa nó mà không thỏa bất kỳ dòng đứng trước.

Một dòng mới thêm cuối có thể không bao giờ thắng; đưa lên đầu có thể thay nhiều kết quả. Kiểm tra tính đạt tới và tác động thứ tự là phần quan trọng khi bảo trì F.

Nếu đặt dòng bao phủ phần còn lại ở cuối, cần định nghĩa rõ miền và đầu ra. Không mặc định “còn lại” nghĩa được phép/chấp thuận; giá trị thiếu hoặc ngoài phạm vi không được âm thầm xử lý như trường hợp bình thường.

## 6. Priority: ưu tiên giá trị đầu ra, không ưu tiên số dòng

### 6.1. Cần một danh sách đầu ra có thứ tự

P xét các đầu ra của những luật phù hợp và trả giá trị có ưu tiên cao nhất theo danh sách đã khai báo. Với bảng một đầu ra, ví dụ đề xuất:

```text
Thứ tự ưu tiên giảm dần: NHAN_VIEN, HUONG_DAN.
```

Nghĩa là NHAN_VIEN ưu tiên hơn HUONG_DAN **khi có luật phù hợp tạo ra giá trị đó**. Nếu không có luật phù hợp nào trả NHAN_VIEN, P không tự sinh NHAN_VIEN chỉ vì nó đứng đầu danh sách.

Oracle đặt thứ tự ưu tiên trong danh sách giá trị cho phép của cột đầu ra. Vì vậy phải đọc cả danh sách đầu ra và các dòng; chỉ nhìn thứ tự dòng không đủ hiểu P. [Oracle — Configure a Hit Policy, Single Hit Priority](https://docs.oracle.com/en/cloud/paas/process-automation/user-process-automation/configure-hit-policy.html).

### 6.2. “Cao nhất” không tự nghĩa lớn nhất về số hoặc chữ

Nếu giá trị đầu ra là các mức 5 và 10, P không tự có nghĩa lấy 10. Danh sách nghiệp vụ có thể ưu tiên 5 trước 10; cần khai báo đúng ý định. Nếu giá trị là tên cấp, thứ tự chữ cái cũng không xác định ưu tiên.

Một cột tùy ý `priority = 100` ở từng dòng chưa làm nó thành ngữ nghĩa P chuẩn. Cần biết đầu ra nào được ưu tiên và cách mô hình biểu diễn thứ tự đó. Thứ tự ưu tiên của kết quả cũng khác ưu tiên xử lý công việc hoặc ưu tiên triển khai yêu cầu.

### 6.3. Đổi dòng không đổi kết quả, đổi thứ tự đầu ra có thể đổi

Với hai dòng ở ví dụ F, nếu dùng P và thứ tự NHAN_VIEN trước HUONG_DAN, đầu vào cả hai đúng sẽ trả NHAN_VIEN dù dòng nhân viên đứng sau. Đổi thứ tự hai dòng nhưng giữ nguyên điều kiện, đầu ra và danh sách ưu tiên không làm đổi giá trị được chọn theo P.

Ngược lại, đổi danh sách thành HUONG_DAN trước NHAN_VIEN có thể đổi kết quả khi cả hai có mặt. Đó là thay chính sách chọn kết quả và cần nguồn, phiên bản, ca kiểm chứng tương ứng.

Nếu nhiều luật cùng trả giá trị ưu tiên cao nhất giống nhau, kết quả vẫn là giá trị đó; không cần tự bịa một giá trị mới để “phân thắng thua” giữa các mã luật. Nếu yêu cầu cần một mã lý do duy nhất hoặc thông tin khác từ một dòng, phải đặc tả thêm ý nghĩa đầu ra; đừng suy dấu vết dòng được chọn từ giá trị chung.

### 6.4. Giới hạn phạm vi học

Bài tập trung bảng một cột đầu ra để tách rõ U/A/F/P. Bảng nhiều cột đầu ra cần xem quy tắc so sánh/ưu tiên toàn bộ cấu trúc theo chuẩn và khả năng công cụ; không lấy cách nhìn một cột để kết luận cho mọi cột còn lại.

Khi thực thi, cần kiểm tra công cụ đích hỗ trợ P và thứ tự đầu ra như thế nào. Một công cụ không hỗ trợ không cho phép đổi sang F rồi giữ nguyên ý nghĩa trên giấy. Có thể có cách chuyển đổi tương đương, nhưng phải mô tả, quản lý thứ tự và kiểm chứng các tổ hợp liên quan.

## 7. So sánh bằng một bảng chung

### 7.1. Tình huống hỗ trợ giả định

Để tránh sửa quy tắc duyệt phiếu khi luyện hit policy, xét một quyết định **độc lập và được đề xuất riêng**: chọn một hình thức hỗ trợ người dùng chuẩn bị hồ sơ. Nó không chọn cấp, không xác nhận chứng từ đủ và không trao quyền duyệt.

Ba cờ đầu vào đều đã được xác định là đúng hoặc sai:

- `canHuongDan`: cần tài liệu hướng dẫn thao tác.
- `canGiaiThichThuatNgu`: cần tài liệu giải thích thuật ngữ.
- `canNhanVien`: cần tương tác với nhân viên hỗ trợ.

Hai nhu cầu đầu dẫn tới cùng một gói `HUONG_DAN`; nhu cầu thứ ba dẫn tới `NHAN_VIEN`. Đây là **quy tắc giả định chỉ dùng để học**, không phải kết luận rằng mọi người có hai nhu cầu đó phải được hỗ trợ theo cùng cách trong thực tế.

Bảng cơ sở:

| Thứ tự/luật | canHuongDan | canGiaiThichThuatNgu | canNhanVien | Hình thức |
|---|---|---|---|---|
| R1 | Đúng | Bất kỳ đúng/sai đã biết | Bất kỳ đúng/sai đã biết | HUONG_DAN |
| R2 | Bất kỳ đúng/sai đã biết | Đúng | Bất kỳ đúng/sai đã biết | HUONG_DAN |
| R3 | Bất kỳ đúng/sai đã biết | Bất kỳ đúng/sai đã biết | Đúng | NHAN_VIEN |

Cụm “bất kỳ đúng/sai đã biết” là cách viết bằng lời của bảng học tập. Bài không dùng nó như cú pháp DMN và không ngầm bao gồm null, thiếu dữ liệu hoặc một chuỗi bất kỳ. Nếu đầu vào chưa được xác định, nằm ngoài miền của phép so sánh dưới đây; cần hợp đồng và cách xử lý riêng trước khi dùng bảng.

Thứ tự F là R1, R2, R3. Với P, **giả định chính sách ưu tiên được xác nhận cho bài tập** là NHAN_VIEN trước HUONG_DAN. Không suy ưu tiên đó từ tên hoặc độ dài của giá trị.

### 7.2. Một đầu vào, bốn cách diễn giải

Đầu vào cả ba cờ đều đúng. Các dòng R1, R2, R3 cùng phù hợp:

| Chính sách đang giả sử | Kết quả của ca | Lý do |
|---|---|---|
| U | Vi phạm U | Ba luật cùng khớp, không quan trọng có hai đầu ra trùng nhau |
| A | Vi phạm A | Các đầu ra phù hợp có cả HUONG_DAN và NHAN_VIEN |
| F | HUONG_DAN | R1 là dòng phù hợp đầu tiên |
| P | NHAN_VIEN | Giá trị này có trong đầu ra phù hợp và đứng trước trong danh sách ưu tiên |

Nếu chỉ hai cờ đầu đúng còn `canNhanVien = sai`, R1/R2 cùng phù hợp. U vẫn vi phạm; A trả HUONG_DAN; F trả HUONG_DAN từ R1; P trả HUONG_DAN vì không có luật phù hợp nào tạo NHAN_VIEN.

Đây là khác biệt cốt lõi: U giới hạn **số luật**, A kiểm tra **sự đồng nhất đầu ra**, F dùng **vị trí luật**, P dùng **thứ hạng giá trị đầu ra**.

### 7.3. Toàn bộ tám tổ hợp trong miền

Quy ước: Đ = đúng, S = sai; “—” trong cột kết quả nghĩa không có luật phù hợp từ ba dòng, không phải một mã đầu ra. Bảng đang lần lượt giả sử gắn từng policy để học kết quả từng ca.

| canHuongDan | canGiaiThichThuatNgu | canNhanVien | Luật phù hợp | U | A | F | P |
|---|---|---|---|---|---|---|---|
| S | S | S | Không có | — | — | — | — |
| Đ | S | S | R1 | HUONG_DAN | HUONG_DAN | HUONG_DAN | HUONG_DAN |
| S | Đ | S | R2 | HUONG_DAN | HUONG_DAN | HUONG_DAN | HUONG_DAN |
| S | S | Đ | R3 | NHAN_VIEN | NHAN_VIEN | NHAN_VIEN | NHAN_VIEN |
| Đ | Đ | S | R1, R2 | Vi phạm | HUONG_DAN | HUONG_DAN | HUONG_DAN |
| Đ | S | Đ | R1, R3 | Vi phạm | Vi phạm | HUONG_DAN | NHAN_VIEN |
| S | Đ | Đ | R2, R3 | Vi phạm | Vi phạm | HUONG_DAN | NHAN_VIEN |
| Đ | Đ | Đ | R1, R2, R3 | Vi phạm | Vi phạm | HUONG_DAN | NHAN_VIEN |

**Không được kết luận bảng cơ sở là bảng U hoặc A hợp lệ trên toàn miền.** Các tổ hợp chồng lấn đã cho thấy nó vi phạm những policy đó. Việc một ca đơn lẻ chỉ khớp R1 không đủ để xác nhận toàn bộ thiết kế U; tương tự vài ca A cùng đầu ra không xóa các ca A khác đầu ra.

Đối với F/P, bảng cho một kết quả ở những ca có ít nhất một dòng phù hợp nhưng vẫn chưa đầy đủ cho tổ hợp S/S/S. Bảng này cố ý giữ trường hợp đó để thấy tính đầy đủ là câu hỏi riêng.

### 7.4. Cùng điều kiện không có nghĩa được tùy ý đổi policy

Nếu nghiệp vụ muốn mọi nhu cầu cùng tồn tại đều dẫn tới một hình thức có mức ưu tiên cao nhất đã xác nhận, P phù hợp với ví dụ. Nếu nghiệp vụ thật sự muốn “hễ cần tài liệu thì chọn tài liệu trước, chỉ dùng nhân viên khi không có nhu cầu tài liệu”, thứ tự F hiện tại thể hiện ý định khác đó.

Chúng không phải hai cách kỹ thuật tương đương với cùng quy tắc. Ở ca Đ/S/Đ, F và P khác nhau. Người có quyền xác nhận nghiệp vụ phải làm rõ kết quả mong đợi; BA không tự chọn policy theo cái công cụ dễ chạy nhất.

Nếu chỉ muốn dùng A để biểu diễn hai lý do cùng dẫn tới HUONG_DAN, có thể xét bảng riêng chỉ gồm R1/R2. Phần còn lại và nhu cầu nhân viên phải được mô hình hóa rõ ở nơi khác hoặc với một bộ quy tắc được thiết kế lại. Không xóa R3 để A hết lỗi rồi quên mất một nhu cầu nghiệp vụ trong phạm vi.

### 7.5. Thử thay đổi để kiểm tra cách hiểu

Ba phép thử có ý nghĩa khác nhau:

| Thay đổi | F có thể bị ảnh hưởng thế nào? | P có thể bị ảnh hưởng thế nào? |
|---|---|---|
| Đưa R3 lên trước R1/R2, giữ mọi điều kiện/đầu ra | Các ca vừa cần nhân viên vừa cần tài liệu có thể đổi sang NHAN_VIEN | Không đổi nếu danh sách ưu tiên vẫn NHAN_VIEN trước HUONG_DAN |
| Đảo thứ tự ưu tiên đầu ra, giữ thứ tự dòng | Không tác động theo nghĩa F; F không dùng danh sách đó để chọn | Các ca có hai giá trị phù hợp có thể đổi sang HUONG_DAN |
| Đổi R2 từ HUONG_DAN sang NHAN_VIEN | Có thể đổi các ca R2 thắng | Có thể đổi cả tập giá trị ứng viên; A cũng cần rà lại |

Đưa R3 lên đầu F trong **bảng cụ thể này** có thể cho cùng giá trị như P với thứ tự ưu tiên đang xét. Điều đó không làm F và P trở thành cùng một chính sách. Khi thêm một luật mới, người bảo trì F phải đặt đúng vị trí để giữ tương đương; P vẫn dựa trên thứ tự đầu ra được khai báo.

Muốn thay cách biểu diễn vì hạn chế công cụ, cần kiểm tra sự tương đương trên miền/tổ hợp quan trọng và quản lý cách chuyển. Không chỉ thử một ca mà tuyên bố mọi bảng P đều thay được bằng F với thứ tự hiện có.

## 8. Trường hợp không có luật khớp

### 8.1. Không khớp, vi phạm policy và lỗi đầu vào là ba tình huống

| Tình huống | Ví dụ | Ý nghĩa |
|---|---|---|
| Không có luật phù hợp | Bảng hỗ trợ với S/S/S | Chưa có kết quả từ các dòng theo đầu vào đó |
| Vi phạm policy | U có R1/R2 khớp hoặc A có hai đầu ra khác | Kết hợp điều kiện/đầu ra không đáp ứng policy đã khai báo |
| Ngoài hợp đồng/chưa đủ dữ liệu | Một cờ chưa biết hoặc tiền chưa được diễn giải | Chưa được coi là một trường hợp hợp lệ đã đánh giá đầy đủ |

Không có luật khớp không tự nghĩa “từ chối”, “chấp thuận”, “chọn cấp thấp” hay “tiếp tục như cũ”. DMN có khái niệm đầu ra mặc định khi không có dòng khớp; nếu không có mặc định, kết quả không phải một lựa chọn nghiệp vụ tự được cấp thêm. Cần chốt rõ giá trị/mã/trạng thái và kiểm chứng cách công cụ cùng nơi gọi biểu diễn nó.

Trong bài, các bảng ghi “không có kết quả” để người học không nhầm dấu gạch với một quyết định cho phép. Chưa chọn cơ chế mặc định hoặc công cụ cụ thể nên không ghi một mã lỗi thực tế hay khẳng định nền tảng nào sẽ phát sinh sự cố ra sao.

### 8.2. Mặc định khác dòng bắt mọi trường hợp

Dòng “mọi đầu vào hợp lệ → HUONG_DAN” là một **luật có điều kiện rộng**. Nó cùng khớp với R1/R2/R3 nếu đặt trong bảng hỗ trợ, do đó ảnh hưởng U, A, F và P theo cách riêng.

Đầu ra mặc định cho tình huống không có luật khớp không tham gia như một dòng khớp bổ sung. Hai cách này không thể thay nhau mà không xem ngữ nghĩa. Nếu dùng dòng cuối của F để bao phủ phần còn lại, vị trí cuối và miền của nó phải được quản lý; đưa dòng đó lên đầu có thể che mọi dòng sau.

Với U/A, có thể diễn đạt một dòng riêng chỉ khớp tổ hợp S/S/S nếu đó là chính sách được xác nhận. Như vậy nó không chồng lấn các trường hợp khác. Nhưng việc đặt một đầu ra cho S/S/S vẫn cần ý định nghiệp vụ; không bịa giá trị chỉ để báo cáo bảng đã đầy đủ.

## 9. Áp dụng cho phiếu: Unique trên miền đủ điều kiện

### 9.1. Giữ đúng quy tắc đầu vào trước bảng cấp

Dữ kiện bắt buộc:

1. Trước tiên kiểm tra số tiền phải là **số nguyên dương**.
2. Tiền hợp lệ nhưng **thiếu chứng từ phải trả bổ sung trước chọn cấp**.
3. Phiếu hợp lệ và đủ chứng từ: **dưới 20 triệu chọn trưởng bộ phận, từ 20 triệu chọn giám đốc**.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa biết chứng từ có đủ không không được mặc định là đủ. Tải tệp thành công chưa phải xác nhận nội dung đầy đủ. Kết quả chọn cấp khác việc cá nhân nhận việc và khác chấp thuận cuối cùng.

Một luồng minh họa:

```text
Kiểm tra tiền nguyên dương trước
  → tiền không đạt/chưa rõ: xử lý dữ liệu tiền, chưa chọn cấp
  → tiền đạt: xác minh chứng từ
      → thiếu: trả bổ sung trước chọn cấp
      → chưa rõ: làm rõ theo cơ chế được xác nhận, chưa chọn cấp
      → đủ: dùng bảng xác định cấp mục tiêu.
```

Đó là điều kiện áp dụng, không phải việc hit policy tự thực hiện thay quy trình. Nếu bảng được gọi trực tiếp từ nhiều kênh, phải đặc tả nơi chặn, nguồn/phiên bản và cách phát hiện lời gọi ngoài hợp đồng; chỉ một ghi chú tiền đề chưa chứng minh mọi nơi đều tuân thủ.

### 9.2. Bảng chọn cấp đúng

Miền: **tiền đã được kiểm tra nguyên dương, chứng từ đã xác nhận đủ trên cùng phiên bản phiếu**.

| U | Tiền theo đồng | Cấp mục tiêu |
|---|---|---|
| C1 | < 20.000.000 | Trưởng bộ phận |
| C2 | ≥ 20.000.000 | Giám đốc |

Hai vùng không chồng lấn và bao phủ miền tiền nguyên dương. Đúng 20.000.000 chỉ khớp C2. Đây là bảng logic bằng lời để học; việc tạo tệp thực thi còn cần kiểu, biểu thức và cấu trúc công cụ.

U phù hợp vì mỗi phiếu đủ điều kiện phải có một cấp theo ngưỡng, không có hai cấp hợp lệ cạnh tranh để cần chọn ưu tiên. A không thêm giá trị cần thiết cho bảng này; F/P cũng không cần để phân định hai vùng vốn loại trừ nhau.

Khi bảng hợp lệ và chỉ một dòng khớp, cả bốn policy có thể cho cùng giá trị ở các ca thông thường. Chọn U vẫn có ý nghĩa: nó nêu rõ chồng lấn là điều bị cấm và giúp phát hiện thay đổi làm vùng giao nhau. Cùng kết quả trên vài mẫu không chứng minh các policy có cùng nghĩa khi bảo trì.

### 9.3. Sai ngưỡng không phải lý do đổi policy

Giả sử viết sai:

| Luật | Tiền đủ điều kiện | Kết quả |
|---|---|---|
| E1 | ≤ 20.000.000 | Trưởng bộ phận |
| E2 | ≥ 20.000.000 | Giám đốc |

Với đúng 20 triệu:

| Policy gắn vào bảng sai | Điều xảy ra | Vì sao chưa giải quyết đúng vấn đề? |
|---|---|---|
| U | Vi phạm vì E1/E2 cùng khớp | Làm lộ chồng lấn cần sửa |
| A | Vi phạm vì đầu ra khác nhau | Không tự xác định dòng nào đúng |
| F, E1 trước | Trưởng bộ phận | Trả kết quả sai dữ kiện |
| P, giả sử giám đốc ưu tiên hơn | Có thể trả giám đốc | Kết quả của ca này đúng nhưng điều kiện E1 vẫn sai, nguồn chính sách bị diễn đạt lệch |

Cách sửa theo dữ kiện là E1 dùng `< 20.000.000`, không giữ ≤ rồi hy vọng chính sách chọn kết quả che nó. F đưa E2 lên đầu cũng chỉ làm thay đổi sự che lấp ở điểm giao; chưa phải sửa phát biểu ngưỡng gốc.

Tương tự, `< 20 triệu` và `> 20 triệu` không có dòng ở đúng 20 triệu. Không policy nào trong bốn tự biến dấu > thành ≥. Cần sửa logic hoặc làm rõ nguồn nếu chưa có; trong tình huống bài, nguồn đã rõ là từ 20 triệu.

### 9.4. Những ca cần giữ ở cả bảng và quy trình

| Ca | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| V1 | Tiền 0 | Xử lý lỗi tiền đầu tiên; không chọn cấp |
| V2 | Tiền 1.000,5 đồng | Không nguyên; không làm tròn để cho qua |
| V3 | Tiền 12 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp |
| V4 | Tiền 19.999.999, chứng từ đủ | Một dòng C1, trưởng bộ phận |
| V5 | Tiền đúng 20 triệu, chứng từ đủ | Một dòng C2, giám đốc |
| V6 | Tiền 25 triệu, thiếu chứng từ | Chưa chọn cấp, dù ngưỡng tiền rất rõ |
| V7 | Tiền 10 triệu, chứng từ chưa rõ | Chưa đủ căn cứ chọn cấp; cần cơ chế xác minh |

U chỉ áp dụng ngữ nghĩa số luật phù hợp của bảng; nó không tự ngăn người xây dựng đưa V1/V2/V6 vào rồi dùng kết quả sai phạm vi. Ca tích hợp cần chứng minh những phiếu đó không được định tuyến hợp lệ trước điều kiện.

Nếu người có thẩm quyền chưa được ánh xạ tới một cá nhân, không tự hạ cấp. Nếu kết quả chưa có hoặc công cụ báo vi phạm, không tự chọn trưởng bộ phận để tiếp tục. Cần chủ tiếp nhận, thông tin và quyền theo thiết kế được xác nhận.

## 10. Chọn hit policy từ ý định nghiệp vụ

### 10.1. Hỏi về những trường hợp cùng phù hợp

Trước khi chọn ký hiệu, cần trả lời bằng ngôn ngữ nghiệp vụ:

| Câu hỏi | Hướng lựa chọn nếu đúng trong phạm vi |
|---|---|
| Hai dòng cùng phù hợp là lỗi cần phát hiện? | U; thiết kế các vùng loại trừ nhau |
| Nhiều lý do có thể cùng xuất hiện nhưng phải cho đúng cùng kết quả? | A; kiểm tra mọi phần đầu ra và vùng giao |
| Nghiệp vụ có một trình tự xét luật, gặp dòng phù hợp trước thì dùng? | F; quản lý thứ tự như nội dung chính sách |
| Nghiệp vụ chọn kết quả cao nhất theo một thứ hạng đã xác nhận? | P; khai báo và quản lý thứ tự giá trị đầu ra |
| Cần giữ nhiều kết quả cùng lúc? | Chưa nên ép vào bốn policy single hit; phân tích loại kết quả và cách kết hợp phù hợp |
| Chưa thống nhất cơ chế khi nhiều dòng cùng phù hợp? | Ghi điểm cần quyết định; chưa tự chọn F hoặc P để lấp khoảng trống |

Không xem bảng câu hỏi như quy trình bắt buộc ưu tiên U trước mọi cách. U là lựa chọn rõ cho bài phân cấp, còn bảng có nhiều lý do cùng kết luận có thể phù hợp A ngay từ mục đích ban đầu.

Hit policy không chứng minh quy tắc có nguồn hoặc người hiện tại có quyền thay đổi nó. Cần chủ nghiệp vụ xác nhận cơ chế chọn kết quả, nhóm triển khai xác nhận khả năng thực thi và người vận hành hiểu ý nghĩa kết quả. BA ghi rõ giả định và giới hạn bằng chứng.

### 10.2. Mẫu quyết định chọn policy

```text
Quyết định/bảng:
Miền đầu vào và đơn vị:
Kết quả cần trả, gồm những cột nào:
Nhiều luật cùng phù hợp có được phép không, vì sao:
Nếu được phép, các kết quả phải giống nhau hay được chọn theo cơ chế nào:
Policy được chọn và căn cứ nghiệp vụ:
Thứ tự dòng hoặc thứ tự giá trị đầu ra, nếu có vai trò:
Xử lý không có dòng, ngoài miền và vi phạm policy:
Công cụ/phiên bản cần kiểm tra khi thực thi:
Ca kiểm chứng, chủ xác nhận và phần còn mở:
```

Ví dụ cho bảng cấp: miền là tiền nguyên dương, chứng từ đủ cùng phiên bản; kết quả một cấp; nhiều dòng cùng khớp không được phép vì mỗi tiền thuộc đúng một vùng; chọn U; kiểm tra bao phủ tại ngưỡng riêng; nơi gọi không được dùng bảng cho phiếu chưa đủ điều kiện.

Ví dụ cho bảng hỗ trợ: nếu chủ chính sách xác nhận ưu tiên hình thức NHAN_VIEN khi cùng có nhu cầu, chọn P với danh sách đầu ra tương ứng; không đổi nó thành F chỉ vì thứ tự hiện tại tình cờ trả đúng một vài ca.

### 10.3. Những cách chọn không có đủ căn cứ

- “U báo lỗi nên đổi F”: cần xác minh lỗi là chồng lấn không mong muốn hay thứ tự thật sự là chính sách.
- “Có chữ ưu tiên nên dùng P”: cần biết ưu tiên đầu ra, ưu tiên công việc hay ưu tiên triển khai.
- “Đầu ra đều có tên giống nhau nên dùng A”: phải kiểm tra toàn bộ bộ đầu ra, kiểu/giá trị và mọi vùng giao.
- “P lấy cấp cao nhất nên an toàn hơn”: cấp cao hơn không tự cho phép xử lý phiếu thiếu điều kiện; dữ kiện bài yêu cầu đúng cấp theo ngưỡng.
- “Cả bốn cho cùng kết quả với 10 triệu nên dùng cái nào cũng được”: ca chỉ khớp một dòng không phân biệt các ngữ nghĩa khi có chồng lấn hoặc thay đổi.

## 11. Kiểm chứng policy bằng ca và phép thay đổi có chủ ý

### 11.1. Tập ca phải có cả vùng giao

Với một bảng nhiều điều kiện, thử mỗi dòng riêng chưa đủ. Cần tìm giao giữa các vùng và những vùng không có dòng phù hợp.

| Policy | Ca tối thiểu có ý nghĩa |
|---|---|
| U | Một dòng; không có dòng; hai dòng cùng đầu ra; hai dòng khác đầu ra; các ranh giới |
| A | Một dòng; nhiều dòng cùng mọi đầu ra; nhiều dòng khác ít nhất một đầu ra; không có dòng |
| F | Dòng đầu không phù hợp; nhiều dòng khác đầu ra; đổi vị trí có chủ ý; dòng bị che bởi điều kiện rộng |
| P | Một giá trị ứng viên; nhiều giá trị có thứ hạng; đầu ra ưu tiên nhất không có luật khớp; đổi dòng; đổi danh sách ưu tiên |

Hai ca U nhiều dòng cùng/khác đầu ra đều phải bộc lộ vi phạm, dù giao diện công cụ có thể hiển thị lỗi khác nhau. A phải phân biệt hai ca đó. Không kiểm chứng U bằng cách chỉ nhìn một giá trị đầu ra cuối vì công cụ có thể đã bị cấu hình sang policy khác.

Đối với bảng hỗ trợ ba cờ, tám tổ hợp nhỏ nên có thể liệt kê đầy đủ. Với miền lớn, cần phân vùng, xét ranh giới và các giao liên quan; không khẳng định đã kiểm chứng mọi giá trị chỉ vì đã thử một mẫu cho mỗi dòng.

### 11.2. Đổi thứ tự để kiểm tra điều gì đang điều khiển kết quả

Một phép đối chiếu hữu ích là giữ đầu vào, điều kiện và đầu ra, rồi thay thứ tự dòng trên **bản thử**:

- Với U/A hợp lệ, việc sắp xếp lại không nên đổi giá trị kết quả. Với bảng không hợp lệ, sắp xếp không làm mất vi phạm về số khớp/sự đồng nhất.
- Với F, kết quả có thể đổi khi hai dòng khác đầu ra cùng phù hợp bị đổi vị trí. Không phải mọi lần đổi đều đổi kết quả; hai dòng cùng đầu ra hoặc không cùng khớp có thể vẫn cho cùng giá trị.
- Với P, giữ thứ tự giá trị đầu ra thì sắp dòng không đổi giá trị theo nghĩa policy. Đổi danh sách ưu tiên mới có thể đổi kết quả khi các giá trị liên quan cùng có mặt.

Phép thử này giúp phát hiện việc thực thi đang dùng vị trí dòng thay cho danh sách ưu tiên. Không tự đổi mô hình đang vận hành chỉ để thử; dùng môi trường và quy trình kiểm chứng phù hợp. Bài đang mô tả phương pháp, chưa chạy mô hình trên công cụ.

### 11.3. Kiểm tra sự che lấp dưới First

Giả sử F có:

| Thứ tự | Điều kiện | Kết quả |
|---:|---|---|
| 1 | Đầu vào thuộc toàn miền hỗ trợ | HUONG_DAN |
| 2 | canNhanVien = đúng | NHAN_VIEN |

Trong miền đã nêu, R2 không bao giờ quyết định kết quả vì R1 luôn phù hợp trước. Một ca chỉ đánh giá điều kiện R2 sẽ thấy “đúng”, nhưng đó không phải bằng chứng R2 có thể thắng dưới F.

Cần ghi tác động khi thêm dòng bao phủ rộng, di chuyển dòng hoặc thu hẹp/mở điều kiện. Với U, cùng thay đổi đó có thể tạo chồng lấn; với A có thể tạo khác biệt đầu ra; với P có thể thêm một giá trị luôn là ứng viên. Cùng một sửa đổi cần được xem theo policy của bảng.

### 11.4. Cột đầu ra và chú thích có thể thay điều kiện hợp lệ

Nếu A ban đầu chỉ trả `HUONG_DAN`, thêm cột đầu ra “mã lý do” khác nhau ở các dòng làm bộ kết quả khác. Đây là thay đổi nghĩa và cần kiểm tra lại vùng giao. Nếu chỉ thêm chú thích giải thích, cần xác định đúng là annotation và không dùng nó như dữ liệu kết quả ở bước sau.

Với P, thêm một đầu ra phức hợp hoặc thay danh sách giá trị cần được đặc tả theo chuẩn và công cụ, không ngầm lấy cột đầu để phân mọi trường hợp. Bài một đầu ra không phải mẫu thay thế mọi bảng nhiều đầu ra.

### 11.5. Hồ sơ ca cần giữ đủ để người khác đọc lại

```text
Mã ca / miền / dữ liệu đầu vào và phiên bản:
Bảng và policy đang xét:
Thứ tự dòng; danh sách ưu tiên đầu ra nếu áp dụng:
Những dòng phù hợp dự kiến:
Đầu ra của từng dòng phù hợp:
Kết quả bảng hoặc loại vi phạm mong đợi:
Kết quả thực tế, công cụ/phiên bản nếu có chạy:
Giới hạn: phần logic hay hành động sau kết quả nào chưa được kiểm chứng:
```

Ghi tập khớp giúp phân biệt lỗi điều kiện với lỗi chọn kết quả. Một phiếu được chuyển sai cấp có thể do đầu vào, phiên bản mô hình, policy, ánh xạ hoặc hành động sau kết quả; không tự quy mọi lỗi cho hit policy.

## 12. Liên kết kết quả với vận hành và phép đo

### 12.1. Bảng trả kết quả chưa chứng minh đã thực hiện đúng

Giả sử U trả giám đốc cho phiếu đủ điều kiện đúng 20 triệu, nhưng hệ thống đưa phiếu vào hàng chờ trưởng bộ phận. Logic bảng có thể đúng còn tích hợp/hành động sai. Ngược lại, một bảng lỗi ngưỡng có thể được người điều phối sửa tay về cấp đúng; kết quả hiện tại đúng không chứng minh lần đầu đã đúng.

Cần liên kết đầu vào, phiên bản/policy, kết quả cấp mục tiêu, cấp thực tế lần đầu và các lần sửa. Khi không có kết quả hợp lệ, nơi gọi phải xử lý theo hợp đồng được chốt, không tự coi đó là chấp thuận hay chọn một cấp mặc định.

Nếu yêu cầu gửi lại, cần nhận diện cùng yêu cầu và tác động thực tế, không chỉ tính lại bảng. Hit policy chọn kết quả bên trong một lần đánh giá; nó không tự bảo đảm việc tạo nhiệm vụ bên ngoài không bị lặp sau mất phản hồi.

### 12.2. Định nghĩa đo cho tình huống phiếu

Yêu cầu đo chờ và sai cấp được cho trước. Các công thức sau là **đề xuất** cần xác nhận về lịch tính, múi giờ, mã lượt, nguồn sự kiện và kỳ:

```text
Chờ của lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Bốn phiếu đủ điều kiện có một sai ở lần đầu thì tỷ lệ trên tập đó là 25%; sửa sau không xóa lỗi lần đầu. Phiếu thiếu chứng từ vẫn bị chọn cấp là vi phạm đầu vào báo riêng, không thuộc mẫu số đủ điều kiện theo công thức này. Mẫu số 0 thì chưa đánh giá được, không tự báo 0%.

Theo thời gian lịch, cùng ngày/múi giờ: vào 09:00 và bắt đầu 09:30 thì chờ 30 phút. Vào 09:10, chưa bắt đầu ở 12:00 thì tuổi chờ 170 phút; chưa có chờ đã kết thúc và không ghi 0. Thời điểm quyết định cuối không thay thời điểm bắt đầu xử lý.

Lựa chọn policy đúng không tự làm người nhận bắt đầu nhanh hơn. Muốn tuyên bố cải thiện cần đường cơ sở, phạm vi và cách tính tương thích, cùng dữ liệu công việc còn mở. Bài chưa cung cấp các bằng chứng để kết luận một tỷ lệ giảm chờ sau khi dùng U hoặc P.

## 13. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Các ví dụ hỗ trợ là giả định độc lập, không thêm quyền hoặc ngoại lệ vào quy trình phiếu.

### Bài 1 — Phân biệt số khớp và số giá trị

Một bảng có ba luật cùng phù hợp, lần lượt trả `X`, `X`, `Y`. Thứ tự dòng là R1, R2, R3; với P, danh sách ưu tiên là `Y, X`.

Yêu cầu:

1. Nêu kết quả hoặc vi phạm khi dùng U, A, F, P.
2. Nếu chỉ R1/R2 phù hợp thì bốn policy cho gì?
3. Đưa R3 lên đầu có thể đổi F và P ra sao nếu giữ danh sách ưu tiên?
4. Có thể gộp hai giá trị X rồi kết luận U chỉ khớp một luật không?

### Bài 2 — Chọn policy theo ý định

Có bốn quyết định giả định:

- A: các vùng phân loại phải loại trừ nhau; nếu có hai dòng phù hợp thì cần phát hiện lỗi mô hình.
- B: nhiều lý do độc lập có thể cùng xảy ra, nhưng phải cho đúng cùng một kết luận trên toàn bộ đầu ra.
- C: nghiệp vụ xác nhận một trình tự xét luật; dòng phù hợp trước quyết định kết quả.
- D: chọn kết quả cao nhất theo danh sách giá trị đã xác nhận, không phụ thuộc vị trí dòng.

Chọn policy và nêu một ca kiểm chứng đặc trưng cho mỗi quyết định. Nếu công cụ chưa hỗ trợ D, có được đổi tên thành First rồi giữ nguyên thứ tự dòng tùy ý không? Nếu chuyển đổi, cần chứng minh điều gì?

### Bài 3 — Sửa bảng chọn cấp

Quy tắc vẫn là tiền nguyên dương trước; tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Một bảng viết:

| Luật | Tiền | Cấp |
|---|---|---|
| C1 | ≤ 20.000.000 | Trưởng bộ phận |
| C2 | ≥ 20.000.000 | Giám đốc |

Nhóm dùng F với C1 trước để tránh U báo lỗi. Một người khác đề xuất P với giám đốc ưu tiên hơn.

Yêu cầu:

- Đối chiếu đúng 20 triệu, chứng từ đủ theo U/A/F/P với thứ tự và ưu tiên đã nêu.
- Viết bảng đúng và policy phù hợp với ý định phân cấp.
- Nêu kết quả quy trình cho tiền 1.000,5 đồng; phiếu 25 triệu thiếu chứng từ; phiếu 19.999.999 đủ chứng từ.
- Giải thích vì sao P có thể cho đúng một ca nhưng chưa làm bảng sai trở thành đặc tả đúng.

### Bài 4 — Any với nhiều đầu ra và First bị che

Phần A: hai luật cùng phù hợp có đầu ra `(Hình thức = HUONG_DAN, Lý do = A)` và `(Hình thức = HUONG_DAN, Lý do = B)`. Bảng dùng A; Lý do là cột kết quả, không phải chú thích.

Phần B độc lập: bảng F có dòng 1 “mọi đầu vào hợp lệ → HUONG_DAN”, dòng 2 “cần nhân viên = đúng → NHAN_VIEN”.

Yêu cầu:

- Phần A có đáp ứng Any không? Nếu Lý do chỉ là annotation thật sự thì câu trả lời khác ở điểm nào? Có nên đổi cột chỉ để tránh lỗi mà bỏ nhu cầu trả lý do không?
- Phần B có thể trả NHAN_VIEN cho trường hợp trong miền không? Chỉ thử điều kiện dòng 2 đúng đã đủ chưa?
- Nêu một cách sửa theo một ý định nghiệp vụ được ghi rõ, không tự chọn kết quả theo sở thích.

### Bài 5 — Không khớp và bằng chứng vận hành

Một bảng U dùng `< 20 triệu` và `> 20 triệu` trong miền đủ điều kiện. Sau đó nguồn mẫu có bốn phiếu hợp lệ, đủ chứng từ đã được định tuyến lần đầu, trong đó một phiếu đúng 20 triệu vào trưởng bộ phận rồi sửa; thêm một phiếu 12 triệu thiếu chứng từ vẫn bị chọn cấp.

Q1 vào hàng chờ 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu ở 11:00, cùng ngày/múi giờ theo thời gian lịch.

Yêu cầu:

1. Đúng 20 triệu có vi phạm U do nhiều khớp không, hay là vấn đề nào khác? Đổi F có tự giải quyết không?
2. Tính sai cấp lần đầu của tập đủ điều kiện và nêu vi phạm báo riêng.
3. Tính chờ Q1 và tuổi chờ Q2.
4. Nhận xét báo cáo “cấp hiện tại đúng nên không sai; bảng chạy nhanh nên chờ không đáng kể”.

## 14. Gợi ý tự đối chiếu

### Bài 1

| Tập phù hợp | U | A | F, R1 trước | P, Y trước X |
|---|---|---|---|---|
| R1/R2/R3 với X/X/Y | Vi phạm | Vi phạm | X | Y |
| R1/R2 với X/X | Vi phạm | X | X | X |

Đưa R3 lên đầu làm F trả Y ở ca cả ba phù hợp. P vẫn trả Y vì giữ danh sách ưu tiên; ở ca chỉ R1/R2 phù hợp, P trả X vì không có Y trong tập ứng viên. Hai luật cùng X vẫn là hai luật, không được gộp giá trị để né U.

Đây là kết quả từng ca. Nếu toàn miền có thể khớp R1/R2/R3 với đầu ra khác, không được coi cả bảng A hợp lệ chỉ vì ca thứ hai trả được X.

### Bài 2

A chọn Unique; ca đặc trưng là hai luật cùng phù hợp, kể cả cùng kết quả, phải bộc lộ vi phạm. B chọn Any; thử một vùng giao có cùng mọi đầu ra và một sửa đổi khiến ít nhất một cột khác để thấy không còn đáp ứng. C chọn First; thử hai luật khác đầu ra cùng phù hợp và đổi vị trí có chủ ý. D chọn Priority; thử nhiều giá trị có mặt, giữ danh sách ưu tiên rồi đổi dòng để xác nhận giá trị không bị chi phối bởi vị trí.

Không được chỉ đổi policy sang F và giữ thứ tự tùy ý. Nếu chuyển đổi cho công cụ, cần đặc tả thứ tự/cách biểu diễn tạo cùng giá trị theo ưu tiên trên miền, kiểm chứng tổ hợp/ràng buộc và quản lý các thay đổi sau này. Kết quả tương đương của một bản chuyển đổi không làm hai policy có cùng định nghĩa.

### Bài 3

Đúng 20 triệu khớp C1/C2: U vi phạm; A vi phạm do hai cấp khác nhau; F trả trưởng bộ phận, sai dữ kiện; P với giám đốc ưu tiên hơn có thể trả giám đốc. Tuy nhiên C1 vẫn ghi sai điều kiện và chồng lấn với C2, nên cần sửa nghĩa thay vì che.

Bảng đúng trong miền đủ điều kiện: `< 20.000.000 → trưởng bộ phận`; `≥ 20.000.000 → giám đốc`, dùng U vì các vùng phải loại trừ nhau. Kiểm tra đầy đủ ở ngưỡng riêng, không chỉ dựa nhãn U.

Tiền 1.000,5 không hợp lệ, xử lý tiền trước và không làm tròn. Phiếu 25 triệu thiếu chứng từ trả bổ sung trước chọn cấp. Phiếu 19.999.999 đủ chứng từ khớp đúng một dòng và chọn trưởng bộ phận. Không ca nào tự nói phiếu đã được chấp thuận cuối.

### Bài 4

Phần A không đáp ứng Any vì bộ đầu ra khác ở Lý do. Nếu cột đó là annotation đúng nghĩa, khác chú thích không làm đầu ra Hình thức khác; nhưng khi cần trả lý do cho bước sau, chuyển nó thành chú thích không giải quyết yêu cầu. Có thể tách quyết định hình thức và việc thu thập lý do hoặc xác nhận một cơ chế chọn lý do có nguồn, rồi kiểm chứng theo mục đích.

Phần B không thể trả NHAN_VIEN trong miền vì dòng đầu luôn phù hợp trước. Dòng 2 đúng điều kiện chưa chứng minh nó có thể quyết định kết quả dưới F.

Nếu nghiệp vụ muốn nhân viên ưu tiên hơn khi có nhu cầu đó, có thể xác nhận P với thứ tự NHAN_VIEN trước HUONG_DAN và thiết kế điều kiện đúng, hoặc dùng F với dòng nhân viên trước rồi dòng nền cuối theo trình tự đã xác nhận. Nếu nghiệp vụ thật sự muốn luôn trả HUONG_DAN cho toàn miền, dòng 2 là phần không tạo kết quả cần xem lại. Cần chốt ý định trước, không chỉ di chuyển dòng cho ra một kết quả thích mắt.

### Bài 5

Đúng 20 triệu không khớp dòng nào trong bảng `<` và `>`; không phải vi phạm U do nhiều dòng. Đây là khoảng trống logic so với quy tắc phải chọn giám đốc tại ngưỡng. Đổi F không tạo một luật mới; cần sửa > thành ≥ và giữ miền/điều kiện.

Sai cấp lần đầu trên tập bốn phiếu đủ điều kiện là `1/4 × 100% = 25%`. Sửa sau không xóa sai đầu. Phiếu thiếu chứng từ bị chọn cấp là một vi phạm đầu vào báo riêng, không nằm trong mẫu số đủ điều kiện của công thức bài.

Q1 chờ 30 phút. Q2 còn mở, tuổi chờ 170 phút; không có chờ đã kết thúc và không ghi 0. Cấp hiện tại không chứng minh cấp lần đầu đúng. Thời gian bảng tính kết quả cũng không phải chờ từ vào hàng chờ đến lúc người có thẩm quyền bắt đầu; báo cáo đã trộn hai nghĩa và bỏ công việc còn mở.

## 15. Các nhầm lẫn cần nhớ khi bảo trì bảng

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| U nghĩa luôn đúng một dòng | U giới hạn tối đa một; tính đầy đủ cần kiểm tra riêng |
| Hai dòng cùng kết quả thì U vẫn ổn | U vẫn vi phạm nếu có hơn một dòng phù hợp |
| Any là lấy tùy ý một kết quả | Chỉ hợp lệ khi mọi đầu ra phù hợp bằng nhau |
| First là dòng số 1 luôn thắng | Chỉ dòng phù hợp đầu tiên thắng; dòng không phù hợp không được chọn |
| Priority chọn dòng có số lớn nhất | P chọn theo thứ tự ưu tiên giá trị đầu ra được khai báo |
| Đầu ra ưu tiên nhất luôn được trả | Giá trị đó phải được một luật phù hợp tạo ra |
| Đổi thứ tự chỉ làm bảng dễ đọc | Có thể đổi nghĩa dưới F; P dùng thứ tự đầu ra riêng |
| Đổi policy là sửa lỗi ngưỡng | Phải đối chiếu và sửa điều kiện theo nguồn nghiệp vụ |
| Có một kết quả là đủ để thực hiện | Còn cần điều kiện gọi, quyền, phiên bản và hành động theo sau |

Với mỗi bảng, hãy ghi rõ tập đầu vào, tập luật phù hợp và cơ chế tạo kết quả. U nói “không được chồng lấn”, A nói “chồng lấn không được làm khác đầu ra”, F nói “dòng phù hợp trước quyết định”, còn P nói “giá trị phù hợp ưu tiên cao nhất quyết định”. Chọn đúng nghĩa đó giúp bảng giữ được chính sách khi thêm luật, đổi dòng hoặc chuyển sang công cụ thực thi.