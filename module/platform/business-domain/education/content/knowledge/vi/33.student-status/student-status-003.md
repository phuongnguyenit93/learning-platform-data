# Tính thời gian nghỉ vào giới hạn đào tạo

> **Trọng tâm bài học:** Xác định chính xác ngày hoặc kỳ nghỉ nào được loại trừ khỏi giới hạn đào tạo của từng hồ sơ sinh viên. **Nguyên tắc cốt lõi:** Chỉ loại trừ theo quyết định hợp lệ và phiên bản chính sách áp dụng tại cơ sở, không đồng nhất nghỉ được duyệt với được kéo dài thời gian học.

## Mục tiêu học tập

- Phân biệt trạng thái nghỉ học với quyền được loại trừ thời gian nghỉ.
- Chuyển quy định học vụ thành cách tính có đơn vị và mốc thời gian rõ ràng.
- Xử lý nghỉ nhiều lần, thời gian chồng lấn, trần loại trừ và quyết định hồi tố.
- Giải thích được từng phần của kết quả, không chỉ trả về một ngày hết hạn.
- Kiểm tra tác động đến lộ trình học theo đúng chương trình của khóa.

## 1. Bài toán nghiệp vụ

Một sinh viên được duyệt nghỉ học không đồng nghĩa với việc mọi ngày nghỉ đều bị trừ khỏi thời gian đào tạo tối đa. Kết quả phụ thuộc vào cơ sở đào tạo, chương trình áp dụng cho khóa, loại nghỉ, quyết định được phê duyệt và phiên bản chính sách có hiệu lực.

Bài này thuộc chương **Trạng thái học tập** của phạm vi **BUSINESS_DOMAIN_EDUCATION**. Mục tiêu là phân tích cách xác định thời gian đã sử dụng, thời gian được loại trừ và thời gian còn lại để tiếp tục học, đăng ký học phần hoặc xét tốt nghiệp. Không trình bày lại các kỹ thuật BA cơ bản.

> Tất cả tên cơ sở, mã chính sách, số ngày và tình huống dưới đây đều là dữ liệu học tập giả định. Chúng không đại diện cho quy định hiện hành của một trường hoặc quy định pháp luật. Khi áp dụng thực tế, phải đối chiếu văn bản được cơ sở đào tạo ban hành và phạm vi áp dụng của từng phiên bản.

## 2. Những đối tượng không được gộp làm một

### 2.1. Hồ sơ đào tạo là phạm vi tính

Không nên gắn một đồng hồ thời gian duy nhất với mã định danh con người. Một người có thể có nhiều hồ sơ đào tạo: học một chương trình chính, học thêm chương trình khác hoặc được tiếp nhận sang chương trình mới.

Đơn vị tính cần được chốt là **hồ sơ sinh viên trong một chương trình tại một cơ sở đào tạo**, kèm khóa tuyển sinh và quy tắc chuyển tiếp. Nếu chuyển cơ sở hoặc chuyển chương trình, phải xác định phần thời gian nào được kế thừa; không tự động đặt lại đồng hồ về không.

### 2.2. Từ vựng nghiệp vụ

| Khái niệm | Ý nghĩa trong bài toán |
|---|---|
| Chương trình áp dụng cho khóa | Bộ yêu cầu cần hoàn thành, gồm học phần, tín chỉ, điều kiện tiên quyết và các điều kiện tốt nghiệp |
| Kỳ học | Khoảng tổ chức đào tạo theo lịch của cơ sở; không mặc nhiên bằng một số ngày cố định |
| Học phần | Đơn vị kiến thức trong chương trình, chẳng hạn Cấu trúc dữ liệu |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch, chỉ tiêu và giảng viên |
| Lần đăng ký | Việc sinh viên đăng ký vào một lớp học phần cụ thể; hủy đăng ký không xóa lịch sử |
| Lần thi | Một lần dự đánh giá theo quy định, có thể là thi lần đầu hoặc thi lại; không đồng nhất với lần đăng ký |
| Khoảng nghỉ | Thời gian có ngày bắt đầu và kết thúc theo một quyết định học vụ |
| Thời gian được loại trừ | Phần khoảng nghỉ mà chính sách cho phép không cộng vào giới hạn đào tạo |
| Giới hạn đào tạo | Ngân sách thời gian hoặc mốc hết hạn được xác lập theo chính sách |
| Ngày đánh giá | Mốc mà tại đó hệ thống chốt số thời gian đã sử dụng |

Học lại thường tạo một lần đăng ký mới. Thi lại có thể chỉ tạo một lần thi mới. Không suy ra rằng hai việc này đều làm tăng giới hạn đào tạo, hoặc rằng sinh viên còn một lần thi thì đương nhiên còn thời gian được đào tạo.

### 2.3. Ba kết quả cần tách riêng

1. **Kết quả đếm thời gian:** đã sử dụng bao nhiêu đơn vị, còn bao nhiêu.
2. **Trạng thái học vụ:** đang học, nghỉ được duyệt, chờ trở lại học, đã hoàn thành, thôi học hoặc trạng thái do trường định nghĩa.
3. **Quyền thực hiện một hành động:** có được đăng ký lớp, thi, xin học lại hoặc vào đợt xét tốt nghiệp cụ thể hay không.

Một sinh viên có thể còn thời gian nhưng đang trong kỳ nghỉ nên không được đăng ký. Ngược lại, một quyết định cho trở lại học không tự động tạo thêm thời gian nếu giới hạn đã hết. Chính sách ngoại lệ phải có quyết định và thẩm quyền riêng.

## 3. Đọc chính sách theo đúng câu hỏi tính toán

Trước khi thiết kế phép tính, cần chốt ít nhất các thuộc tính sau.

| Thuộc tính | Câu hỏi phải trả lời |
|---|---|
| Cơ sở và phạm vi | Cơ sở nào, trình độ nào, hình thức đào tạo nào, chương trình và khóa nào? |
| Phiên bản | Văn bản nào, hiệu lực từ ngày nào, có điều khoản chuyển tiếp nào? |
| Mốc bắt đầu | Ngày nhập học, ngày được công nhận sinh viên, đầu kỳ đầu tiên hay mốc khác? |
| Đơn vị tính | Ngày lịch, tháng, kỳ học được tính hay mốc năm học? |
| Giới hạn cơ bản | Một số đơn vị cố định hay công thức dựa trên thời gian thiết kế của chương trình? |
| Loại nghỉ | Loại nào được loại trừ, loại nào vẫn tính và loại nào cần xét riêng? |
| Trần | Giới hạn cho mỗi lần nghỉ, cho từng loại hay tổng cộng cả hồ sơ? |
| Điều kiện chứng minh | Phê duyệt nào, giấy tờ nào, ngày nào xác lập quyền được loại trừ? |
| Thời điểm chốt | Chốt hết ngày hôm trước hay gồm ngày đang đánh giá? |
| Trở lại học | Kết thúc nghỉ theo kế hoạch hay theo ngày thực tế được duyệt? |
| Thay đổi sau chốt | Có tính lại do quyết định hồi tố, hủy quyết định hay sửa dữ liệu không? |
| Hết giới hạn | Chỉ cảnh báo, chặn nghiệp vụ nào, hay phải mở quy trình xem xét học vụ? |

Không dùng câu “nghỉ học được bảo lưu” làm một quy tắc tính đầy đủ. Bảo lưu kết quả, giữ tư cách sinh viên, bảo lưu quyền tham gia chương trình và loại trừ thời gian có thể là các quyền khác nhau.

Cũng không lấy phiên bản mới nhất của chính sách để tính cho mọi khóa. Có thể cần giữ phiên bản cũ cho khóa cũ, hoặc áp dụng phiên bản mới từ một mốc chuyển tiếp cụ thể. Nếu văn bản chưa trả lời được việc này, kết quả phải được đánh dấu cần xác minh thay vì tự chọn cách thuận lợi cho sinh viên hoặc cho trường.

## 4. Chọn đơn vị trước khi viết công thức

### 4.1. Tính theo ngày

Nếu chính sách dùng ngày, một quy ước thuận tiện là khoảng nửa mở:

```text
[start_date, end_date_exclusive)
```

Ngày bắt đầu được tính, ngày kết thúc không được tính. Ví dụ, khoảng nghỉ từ đầu ngày 01/02 đến trước ngày 01/03 bao gồm toàn bộ tháng 2.

Nếu quyết định ghi “nghỉ đến hết ngày 31/07”, hệ thống chuyển thành ngày kết thúc loại trừ là 01/08. Phải giữ nguyên văn ngày trên quyết định để truy vết, không làm người dùng tưởng rằng quyết định đã được sửa.

Quy ước này cần thống nhất với múi giờ và lịch ngày của cơ sở đào tạo. Không lấy chênh lệch mili giây giữa hai dấu thời gian tùy ý rồi chia 24 giờ nếu nghiệp vụ đang đếm ngày lịch.

### 4.2. Tính theo kỳ học

Nếu chính sách dùng kỳ học, phải xác định danh sách kỳ thuộc phạm vi:

- Kỳ hè có tính vào giới hạn không?
- Nghỉ từ giữa kỳ có được xem là nghỉ trọn kỳ không?
- Một kỳ có nhiều đợt học có được tính thành nhiều đơn vị không?
- Có yêu cầu nghỉ toàn bộ kỳ mới được loại trừ không?
- Kỳ đã đăng ký nhưng rút toàn bộ học phần được xử lý thế nào?

Ví dụ giả định: chương trình giới hạn 12 kỳ chính, chỉ loại trừ kỳ được duyệt nghỉ trọn kỳ. Sinh viên đã đi qua 9 kỳ chính, trong đó có 2 kỳ đủ điều kiện loại trừ, thì đã sử dụng 7 kỳ và còn 5 kỳ. Nếu một trong hai kỳ chỉ nghỉ nửa kỳ và chính sách không cho loại trừ phần kỳ, kết quả phải là 8 kỳ đã sử dụng, còn 4 kỳ.

Không quy đổi 5 kỳ còn lại thành một số ngày bằng cách nhân với 6 tháng. Muốn suy ra ngày hết hạn phải ghép với lịch kỳ chính thực tế, quy tắc kỳ hè và các kỳ nghỉ đã biết.

### 4.3. Tính theo mốc năm hoặc tháng

Nếu chính sách quy định “đến một ngày” hoặc “sau một số tháng”, phải dùng đúng quy tắc lịch, bao gồm cách xử lý ngày cuối tháng và năm nhuận. Không thay “6 năm” bằng 2.190 ngày nếu văn bản không quy định như vậy.

Trong các phần tiếp theo, bài học dùng chính sách **đếm ngày** để minh họa. Kết quả không được chuyển nguyên xi sang chính sách đếm kỳ học.

## 5. Mô hình dữ liệu phục vụ việc giải thích

Một thiết kế có thể tách các nhóm dữ liệu sau, không bắt buộc theo một công nghệ lưu trữ cụ thể.

| Nhóm | Trường hoặc thông tin quan trọng |
|---|---|
| Hồ sơ đào tạo | Mã hồ sơ, cơ sở, chương trình, khóa, phiên bản chương trình, ngày bắt đầu tính |
| Phiên bản chính sách | Mã phiên bản, phạm vi, đơn vị tính, giới hạn, quy tắc loại trừ, trần, chuyển tiếp |
| Quyết định nghỉ | Mã quyết định, loại nghỉ, khoảng hiệu lực, trạng thái phê duyệt, ngày ký, người có thẩm quyền |
| Điều chỉnh nghỉ | Quyết định gốc, lý do điều chỉnh, khoảng mới, ngày hiệu lực, ngày ghi nhận |
| Kết quả tính | Ngày đánh giá, dữ liệu đầu vào, phiên bản phép tính, đã dùng, loại trừ, còn lại, cảnh báo |
| Dòng giải thích | Khoảng được xét, số ngày, số ngày loại trừ, số ngày vẫn tính, quy tắc và quyết định căn cứ |

Phải phân biệt:

- **Ngày có hiệu lực nghiệp vụ:** từ khi nào quyết định làm thay đổi quyền và cách tính.
- **Ngày được ghi nhận:** khi nào hệ thống nhận được quyết định đó.
- **Ngày thực hiện phép tính:** hệ thống dùng bộ dữ liệu nào để ra kết quả.

Một quyết định được nhập ngày 15/08 nhưng có hiệu lực từ 01/06 không có nghĩa là hệ thống đã biết quyết định đó vào ngày 01/06. Nhờ giữ cả hai trục thời gian, cơ sở có thể trả lời: “Vì sao báo cáo ngày 01/07 khác với kết quả tính lại hôm nay cho cùng mốc 01/07?”

Không sửa mất quyết định cũ để làm cho lịch sử trông nhất quán. Khi một quyết định bị hủy hoặc thay thế, phải giữ liên kết và biết phiên bản nào đã được dùng cho từng lần xét.

## 6. Cách tính và các bất biến

### 6.1. Công thức nền

Với một hồ sơ tính theo ngày, đặt:

```text
S = ngày bắt đầu tính
Q = ngày đánh giá, chốt số liệu đến trước ngày Q
L = giới hạn số ngày được tính
E(Q) = hợp các ngày đủ điều kiện loại trừ trong [S, Q),
       sau khi áp dụng loại nghỉ, quyết định hợp lệ và các trần

elapsed(Q)  = số ngày lịch trong [S, Q)
excluded(Q) = số ngày thuộc E(Q)
used(Q)     = elapsed(Q) - excluded(Q)
remaining(Q)= L - used(Q)
```

Nếu Q trước S, đầu vào không hợp lệ hoặc phải trả trạng thái chưa bắt đầu theo hợp đồng nghiệp vụ; không trả một số ngày đã sử dụng âm.

Nếu remaining âm, nên giữ giá trị âm để thể hiện số ngày vượt. Màn hình có thể hiển thị “đã vượt 12 ngày” thay vì giấu số âm bằng cách ép về 0.

### 6.2. Không cộng trực tiếp độ dài các quyết định

Hai quyết định có thể chồng lấn. Nếu quyết định A bao phủ 01/06–30/06 và quyết định B cũng bao phủ 15/06–30/06, không được loại trừ 30 + 16 ngày cho cùng tháng 6.

Cần:

1. Lọc quyết định có hiệu lực đối với ngày đang xét.
2. Cắt khoảng theo [S, Q).
3. Tách các khoảng giao nhau thành các đoạn không chồng lấn.
4. Xác định quy tắc áp dụng cho từng đoạn.
5. Áp dụng trần theo thứ tự được chính sách quy định.
6. Hợp các ngày thực sự được loại trừ rồi mới đếm.

Nếu hai loại nghỉ có cách xử lý khác nhau cùng bao phủ một ngày, không mặc định “chọn loại có lợi hơn”. Chính sách phải quy định ưu tiên hoặc hồ sơ cần được xử lý xung đột trước khi tính chính thức.

### 6.3. Trần loại trừ không phải trần được nghỉ

Ví dụ: sinh viên được duyệt nghỉ 151 ngày nhưng chỉ còn 88 ngày được loại trừ. Hệ thống có thể vẫn ghi nhận đủ 151 ngày nghỉ hợp lệ, trong đó 63 ngày tiếp tục tiêu hao giới hạn đào tạo.

Do đó, cần ít nhất ba số:

```text
Số ngày nghỉ được duyệt
Số ngày nghỉ được loại trừ
Số ngày nghỉ vẫn tính vào giới hạn
```

Không rút ngắn quyết định nghỉ về 88 ngày chỉ vì trần loại trừ đã hết.

### 6.4. Các bất biến để đối chiếu

Với phép tính theo ngày và dữ liệu hợp lệ:

- Số ngày loại trừ không âm và không lớn hơn số ngày lịch đã đi qua.
- Một ngày không bị loại trừ hai lần.
- used + excluded = elapsed.
- Tổng loại trừ không vượt trần đang áp dụng.
- Các quyết định chưa được duyệt không tạo quyền loại trừ chính thức.
- Khoảng nghỉ ngoài [S, Q) không làm giảm số đã sử dụng tại Q.
- Khi không đổi dữ liệu và chính sách, cùng đầu vào phải cho cùng kết quả.
- Nếu không có thay đổi hồi tố, số đã sử dụng không giảm khi ngày đánh giá tiến lên.

Bất biến cuối cùng không cấm số đã sử dụng giảm khi có một quyết định hồi tố hợp lệ. Khi đó, kết quả mới phải ghi rõ lý do và thay thế kết quả nào.

## 7. Sản phẩm mẫu: ba lần nghỉ và một trần tổng

### 7.1. Hồ sơ và chính sách giả định

Cơ sở đào tạo giả định **Minh Lộ** có hồ sơ sinh viên **SV-27018**:

| Thuộc tính | Dữ liệu |
|---|---|
| Hồ sơ đào tạo | ML-CNTT-2027-SV27018 |
| Chương trình | Công nghệ thông tin, khóa 2027 |
| Phiên bản chương trình | CT-CNTT-K2027-v3, tổng yêu cầu 120 tín chỉ |
| Chính sách thời gian | ML-TGDT-2027.1, áp dụng cho hồ sơ này từ 01/09/2027 |
| Mốc bắt đầu tính | Đầu ngày 01/09/2027 |
| Giới hạn | 2.190 ngày được tính; đây là số ngày quy định riêng của ví dụ, không gọi là “6 năm” |
| Nghỉ y tế được duyệt | Đủ điều kiện loại trừ, nhưng tối đa 270 ngày cho toàn bộ hồ sơ |
| Nghỉ vì nhu cầu cá nhân được duyệt | Vẫn tính toàn bộ vào giới hạn |
| Cách dùng trần | Ưu tiên các ngày đủ điều kiện theo thứ tự thời gian, từ sớm đến muộn |
| Ngày đánh giá | Đầu ngày 01/09/2032, tính đến hết 31/08/2032 |

Không có quyết định gia hạn riêng, không có thời gian kế thừa từ một chương trình trước đó và không có điều chỉnh chuyển tiếp trong tình huống này.

### 7.2. Các lần nghỉ

| Quyết định | Loại nghỉ | Khoảng nửa mở | Số ngày |
|---|---|---|---:|
| N-01 | Y tế | [01/02/2028, 01/08/2028) | 182 |
| N-02 | Cá nhân | [01/03/2030, 01/09/2030) | 184 |
| N-03 | Y tế | [01/01/2031, 01/06/2031) | 151 |

Ba quyết định đã được duyệt, có hiệu lực và không chồng lấn. Các khoảng đều nằm sau ngày bắt đầu đào tạo và trước ngày đánh giá.

Năm 2028 có ngày 29/02 nên N-01 có 182 ngày. Không dùng mẫu tháng 2 của năm khác để tính.

### 7.3. Phân bổ phần được loại trừ

Sau N-01, trần còn lại là:

```text
270 - 182 = 88 ngày
```

N-02 không được loại trừ theo ML-TGDT-2027.1, dù đó vẫn là thời gian nghỉ đã được duyệt.

N-03 được nghỉ 151 ngày nhưng chỉ 88 ngày đầu còn nằm trong trần. Với cách ưu tiên ngày sớm trước, phần được loại trừ là [01/01/2031, 30/03/2031). Phần [30/03/2031, 01/06/2031) gồm 63 ngày vẫn tính vào giới hạn.

| Quyết định | Ngày nghỉ | Ngày loại trừ | Ngày nghỉ vẫn tính |
|---|---:|---:|---:|
| N-01 | 182 | 182 | 0 |
| N-02 | 184 | 0 | 184 |
| N-03 | 151 | 88 | 63 |
| Tổng | 517 | 270 | 247 |

247 chỉ là số **ngày nghỉ vẫn tính**, không phải tổng số ngày đào tạo đã sử dụng. Những ngày không nghỉ trong toàn bộ giai đoạn cũng tiêu hao giới hạn.

### 7.4. Kết quả tại ngày đánh giá

```text
Ngày lịch từ 01/09/2027 đến trước 01/09/2032 = 1.827
Ngày loại trừ sau áp dụng trần                     =   270
Ngày đã sử dụng                                   = 1.557
Ngày còn lại                                      =   633
```

Kiểm tra chéo: 1.557 + 270 = 1.827 và 1.557 + 633 = 2.190.

Nếu từ 01/09/2032 trở đi mọi ngày đều được tính, không có quyết định hoặc chính sách mới, thì ranh giới hết ngân sách thời gian là **đầu ngày 27/05/2034**. Theo quy ước này, ngày cuối còn nằm trong ngân sách là **26/05/2034**.

Đây là **mốc dự kiến theo bộ dữ liệu đang biết**, không phải lời hứa sinh viên sẽ được tốt nghiệp vào ngày đó. Lịch mở lớp, điều kiện tiên quyết, kết quả học và quy trình xét tốt nghiệp vẫn phải đáp ứng riêng.

### 7.5. Vì sao không cộng tất cả ngày nghỉ vào hạn cuối?

Nếu cộng cả 517 ngày nghỉ để lùi hạn, phép tính sai ở hai chỗ:

- N-02 có 184 ngày mà chính sách vẫn tính.
- N-03 có 63 ngày vượt trần loại trừ.

Hạn sẽ bị kéo dài thừa 247 ngày. Trường hợp này cho thấy một trường “tổng ngày nghỉ” không đủ để dùng làm dữ liệu gia hạn.

### 7.6. Phiếu kết quả và tiêu chí nghiệm thu hoàn chỉnh

Đầu ra giao cho cán bộ học vụ là phiếu tính dưới đây, đi cùng bảng phân bổ từng quyết định ở mục 7.3. Phiếu không thay thế quyết định cho phép tiếp tục học.

| Trường trên phiếu | Giá trị đã chốt |
|---|---|
| Hồ sơ, cơ sở, chương trình | ML-CNTT-2027-SV27018; Minh Lộ; CT-CNTT-K2027-v3 |
| Chính sách và phạm vi tính | ML-TGDT-2027.1; [01/09/2027, 01/09/2032) |
| Căn cứ quyết định | N-01, N-02, N-03 đã duyệt, có hiệu lực; không có gia hạn riêng |
| Ngày lịch / loại trừ / đã sử dụng | 1.827 / 270 / 1.557 ngày |
| Giới hạn / còn lại | 2.190 / 633 ngày |
| Mốc dự kiến hết ngân sách | Đầu ngày 27/05/2034, nếu mọi ngày sau mốc đánh giá đều tính |
| Giới hạn của kết luận | Chưa xác nhận quyền đăng ký, dự thi hoặc đủ điều kiện tốt nghiệp |
| Hồ sơ giải thích kèm theo | Bảng từng khoảng nghỉ, phần vượt trần, căn cứ chính sách và phiên bản dữ liệu đã dùng |

Bộ tiêu chí sau giúp kiểm chứng phiếu từ đầu vào đến kết quả, kể cả nhánh chưa duyệt:

| Mã | Given — Dữ kiện | When — Thao tác | Then — Kết quả cần nghiệm thu |
|---|---|---|---|
| AC-01 | Đúng hồ sơ và ba quyết định ở mục 7.2 | Tính tại đầu ngày 01/09/2032 | Loại trừ 270, đã dùng 1.557, còn 633 ngày; phiếu giữ đúng mã chương trình và chính sách |
| AC-02 | N-01 dùng 182 ngày trong trần 270, N-02 là nghỉ cá nhân | Phân bổ N-03 theo ngày sớm trước | Chỉ 88 ngày đầu N-03 được loại trừ; 63 ngày còn lại vẫn tính; không cắt ngắn quyết định nghỉ |
| AC-03 | Giữ nguyên mọi dữ kiện khác, riêng N-03 còn chờ duyệt | Tính kết quả chính thức tại cùng mốc | Loại trừ 182, đã dùng 1.645, còn 545 ngày; nếu mô phỏng duyệt N-03 thì phải tách nhãn dự kiến |
| AC-04 | Kết quả đúng là còn 633 ngày, sinh viên chưa có chỗ học A | Tư vấn kế hoạch hoàn thành | Không kết luận được tốt nghiệp; phải kiểm chứng chuỗi A → B → C, lịch lớp và xác nhận các lần đăng ký theo chương trình của khóa |

Ba lựa chọn thiết kế đáng chú ý:

1. **Giữ bảng phân bổ từng quyết định bên cạnh tổng số:** cán bộ giải thích được 247 ngày nghỉ vẫn tính đến từ đâu và phát hiện việc cộng nhầm toàn bộ ngày nghỉ.
2. **Chốt phạm vi nửa mở và phiên bản chính sách trên phiếu:** phép tính được tái lập đúng, kể cả khi có ngày nhuận hoặc chính sách mới xuất hiện sau ngày chốt.
3. **Tách kết quả thời gian khỏi quyền đăng ký và tốt nghiệp:** còn ngân sách không bỏ qua tiên quyết, tranh suất cuối, danh sách chờ, phúc khảo hay công nhận tín chỉ chưa có quyết định.

AC-02 là biên vượt trần; AC-03 là nhánh ngoại lệ về trạng thái phê duyệt. Mỗi nhánh độc lập, không cộng thay đổi của AC-03 vào kết quả gốc AC-01.

## 8. Kiểm chứng khả năng hoàn thành theo chương trình của khóa

Số thời gian còn lại phải được đặt cạnh các yêu cầu của CT-CNTT-K2027-v3, không chỉ cạnh tổng tín chỉ.

Giả sử tại 01/09/2032, SV-27018 còn:

- Học phần A là điều kiện tiên quyết của học phần B.
- B là điều kiện để đăng ký đồ án tốt nghiệp C.
- 18 tín chỉ chưa hoàn thành, trong đó có A, B và C.
- Một đề nghị công nhận 3 tín chỉ đang chờ quyết định, chưa được tính là đã đạt.

Một chuỗi ba học phần có điều kiện nối tiếp có thể khiến 633 ngày còn lại không đủ theo lịch tổ chức thực tế, dù số tín chỉ còn thiếu không lớn.

| Điểm kiểm chứng | Cách phân tích đúng |
|---|---|
| Điều kiện tiên quyết | Dùng phiên bản chương trình của khóa và trạng thái kết quả đã có hiệu lực, không chỉ điểm đang hiển thị tạm thời |
| Trùng lịch | Kiểm tra lịch của các lớp học phần dự kiến sau khi sinh viên trở lại; còn thời gian không miễn kiểm tra trùng lịch |
| Tranh suất cuối | Lần đăng ký phải được xác nhận theo cơ chế giữ chỗ của lớp; “còn 1 chỗ” trên màn hình không bảo đảm đã đăng ký |
| Danh sách chờ | Chờ chỗ không phải là một lần đăng ký đã thành công, cũng không tự ngừng đồng hồ đào tạo |
| Học lại | Xác định lớp học phần mới, kỳ tổ chức và cách dùng kết quả theo chính sách; không tự gia hạn vì sinh viên phải học lại |
| Thi lại | Xác định lần thi và thời điểm được phép dự thi; không nhầm với việc phải đăng ký học lại toàn học phần |
| Phúc khảo | Điểm có thể thay đổi và làm thay đổi học phần còn thiếu; việc chờ phúc khảo chỉ dừng đồng hồ nếu có quy định cụ thể |
| Công nhận tín chỉ | Chỉ giảm phần học còn thiếu khi có quyết định hợp lệ; giảm yêu cầu học không mặc nhiên đặt lại ngày bắt đầu đào tạo |

Ví dụ, A chỉ mở vào một kỳ mỗi năm, B không cho học đồng thời với A và C cần B đã hoàn thành trước ngày đăng ký. Kế hoạch phải đặt cả ngày công bố kết quả và ngày đóng đăng ký lên lịch. Việc A kết thúc trước hạn cuối không đủ nếu kết quả chính thức chỉ có sau hạn đăng ký B.

Nếu một lớp B hết chỗ và sinh viên vào danh sách chờ, không tự gắn thêm số ngày chờ vào phần được loại trừ. Đây có thể là tình huống cần nhà trường xử lý bằng phương án mở lớp hoặc ngoại lệ có thẩm quyền, nhưng không phải quy tắc gia hạn ngầm.

## 9. Quyết định hồi tố, rút ngắn nghỉ và thay đổi chính sách

### 9.1. Nhập muộn một quyết định hợp lệ

Giả sử một quyết định y tế được phê duyệt muộn nhưng cho hiệu lực từ một ngày trước đó. Cần xác định:

1. Quyết định có được phép áp dụng hồi tố không?
2. Trần còn lại vào các đoạn thời gian liên quan là bao nhiêu?
3. Việc thêm khoảng sớm hơn có làm đổi phần được loại trừ của khoảng sau không?
4. Những lần cảnh báo, từ chối đăng ký hoặc xét học vụ nào đã dùng kết quả cũ?

Nếu trần đã đầy, tổng ngày loại trừ có thể không đổi nhưng các ngày cụ thể được loại trừ có thể đổi. Kết quả cho một ngày đánh giá ở giữa hai khoảng có thể đổi, dù kết quả ở cuối toàn bộ giai đoạn không đổi.

Không tự động “hoàn tác” một quyết định thôi học hay tự khôi phục đăng ký đã bị từ chối chỉ vì số thời gian mới tốt hơn. Hệ thống nên mở việc rà soát những quyết định bị ảnh hưởng theo quy trình của cơ sở.

### 9.2. Trở lại sớm hoặc muộn

Khi sinh viên được duyệt trở lại sớm, khoảng nghỉ thực tế được chốt bằng quyết định điều chỉnh. Không giữ toàn bộ khoảng kế hoạch cũ làm thời gian loại trừ nếu quyền nghỉ đã kết thúc.

Khi sinh viên không trở lại đúng hạn, phần từ ngày kết thúc được duyệt đến ngày trở lại thực tế không tự động được xem là nghỉ hợp lệ. Có thể là vắng học, chờ xử lý hoặc cần quyết định gia hạn nghỉ. Loại xử lý nào được tính vào giới hạn phải có căn cứ, không suy ra từ việc sinh viên không đăng ký lớp.

### 9.3. Đổi phiên bản quy định

Giả sử có ML-TGDT-2032.2 nâng trần loại trừ. Chưa thể tính lại cho SV-27018 chỉ từ con số trần mới. Phải kiểm tra:

- Phiên bản mới có áp dụng cho khóa 2027 không?
- Áp dụng cho cả lịch sử hay chỉ cho thời gian từ ngày hiệu lực?
- Trần mới thay thế trần cũ hay là phần tăng thêm?
- Các quyết định đã chốt có được xét lại không?

Một phép tính có thể cần nhiều đoạn chính sách nếu điều khoản chuyển tiếp yêu cầu. Khi đó, bảng giải thích phải chỉ ra đoạn nào dùng phiên bản nào, tránh vừa áp trần cũ vừa cấp thêm toàn bộ trần mới không có căn cứ.

## 10. Luồng xử lý nghiệp vụ và thời điểm chặn

Một luồng tối thiểu có thể là:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu nghỉ"] --> B["Kiểm tra hồ sơ và khoảng đề nghị"]
    B --> C{"Được phê duyệt?"}
    C -->|Không| D["Thông báo từ chối; không tạo ngày loại trừ"]
    C -->|Có| E["Ghi nhận quyết định và khoảng có hiệu lực"]
    E --> F["Chọn chính sách của hồ sơ; cắt và hợp khoảng"]
    F --> G["Áp dụng trần; tính lại đồng hồ đào tạo"]
    G --> H["Thông báo ngày loại trừ và ngày vẫn tính"]
    H --> I["Khi trở lại: xác nhận hoặc điều chỉnh khoảng nghỉ"]
    I --> J["Tính lại; kiểm chứng chương trình và kế hoạch học"]
    J --> K["Kiểm tra quyền thực hiện từng hành động học vụ"]
```

Mỗi thông báo cần nói rõ kết quả dựa trên chính sách nào, chốt đến ngày nào và còn điều kiện gì. Ví dụ:

> Theo ML-TGDT-2027.1, tính đến hết 31/08/2032, hồ sơ đã sử dụng 1.557/2.190 ngày. Có 270 ngày được loại trừ và còn 633 ngày. Mốc dự kiến hết thời gian là đầu ngày 27/05/2034 nếu không có thay đổi. Kết quả này chưa xác nhận đủ điều kiện đăng ký hoặc tốt nghiệp.

Các điểm cần dùng kết quả không chỉ là lúc duyệt nghỉ:

- Khi tư vấn trước khi nghỉ để cho sinh viên thấy tác động dự kiến.
- Khi xét trở lại học.
- Khi mở lần đăng ký mới, nhất là lớp kết thúc sau mốc hết giới hạn.
- Khi xếp lịch thi hoặc cho phép một lần thi lại.
- Khi lập danh sách xét tốt nghiệp.
- Khi một quyết định hồi tố làm thay đổi dữ liệu đã dùng.

Mỗi điểm phải chốt quy tắc: so thời gian tại ngày đăng ký, ngày kết thúc lớp, ngày hoàn thành điều kiện hay ngày xét. Không tự áp một kiểu kiểm tra cho tất cả. Nếu văn bản cho phép hoàn thành trước hạn nhưng xét tốt nghiệp sau hạn, hệ thống phải phân biệt hai mốc đó.

Hai tiến trình đồng thời, như cập nhật quyết định nghỉ và xác nhận đăng ký lớp, cần biết kết quả nào còn hiệu lực. Có thể yêu cầu kiểm tra lại phiên bản dữ liệu trước khi xác nhận hành động quan trọng. Không để một kết quả cũ được dùng như thể vẫn là kết quả hiện tại.

## 11. Các tình huống đối chiếu cần có

| Tình huống | Kết quả hoặc điều cần kiểm tra |
|---|---|
| Không có nghỉ | Đã sử dụng bằng số ngày lịch trong phạm vi |
| Chỉ có nghỉ cá nhân theo ví dụ | Ghi nhận nghỉ nhưng không giảm số ngày đã sử dụng |
| Nghỉ y tế dưới trần | Loại trừ đúng phần nằm trong phạm vi đánh giá |
| Nghỉ y tế vượt trần | Chỉ loại trừ đến trần; phần vượt vẫn tính |
| Quyết định đến hết ngày cuối tháng | Chuẩn hóa ngày kết thúc loại trừ sang ngày kế tiếp |
| Khoảng chứa 29/02 | Đếm đúng ngày nhuận, không dùng số ngày tháng cố định |
| Hai khoảng liền nhau | Có thể hợp khoảng để đếm nhưng vẫn giữ căn cứ từng quyết định |
| Hai khoảng chồng lấn | Một ngày chỉ loại trừ một lần |
| Nghỉ bắt đầu trước ngày nhập học | Không loại trừ phần trước mốc bắt đầu tính |
| Nghỉ kết thúc sau ngày đánh giá | Chỉ dùng phần đã đi qua để tính số đã sử dụng tại mốc đó |
| Yêu cầu nghỉ đang chờ duyệt | Không loại trừ chính thức; có thể hiển thị một kịch bản dự kiến riêng |
| Sinh viên không đăng ký trong một kỳ | Không tự suy ra có nghỉ được duyệt hoặc được loại trừ |
| Hủy quyết định nghỉ | Tính lại từ dữ liệu có hiệu lực và đánh dấu kết quả cũ đã bị thay thế |
| Còn đúng 0 ngày | Xử lý theo quy ước ranh giới và chính sách hành động, không hiển thị “vẫn còn thời gian” |
| Chuyển chương trình | Kiểm tra thời gian được kế thừa, không đặt lại đồng hồ mặc định |
| Điểm thay đổi sau phúc khảo | Cập nhật kế hoạch học còn thiếu; không tự thay công thức thời gian |

Bảng này phục vụ kiểm chứng cách hiểu nghiệp vụ. Các giá trị kỳ vọng cụ thể phải đi cùng phiên bản chính sách và bộ dữ liệu, không chỉ đi cùng tên tình huống.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng toàn bộ 517 ngày nghỉ vào hạn cuối | Nhầm quyền nghỉ với quyền loại trừ; kéo dài thừa 247 ngày trong ví dụ | Phân loại N-01/N-02/N-03, áp trần 270 và xuất riêng 247 ngày nghỉ vẫn tính |
| Cộng 30 ngày của quyết định A với 16 ngày của B dù cùng tháng 6 | Cộng độ dài bản ghi thay vì hợp ngày; loại trừ một ngày hai lần | Cắt theo phạm vi đánh giá, hợp phần đủ điều kiện; tháng 6 này chỉ có tối đa 30 ngày được loại trừ |
| Ghi “đến hết 31/07” thành khoảng kết thúc loại trừ 31/07 | Lẫn ngày kết thúc bao gồm và không bao gồm; lệch một ngày | Lưu nguyên văn quyết định, chuẩn hóa thành end_date_exclusive = 01/08 và kiểm thử ngày 31/07 |
| Lấy N-03 chờ duyệt để giảm ngay 151 ngày | Không phân biệt yêu cầu với quyết định hợp lệ, lại bỏ qua trần | Kết quả chính thức chỉ loại trừ 182 ngày từ N-01; chỉ mô phỏng N-03 ở kịch bản gắn nhãn riêng |
| Dùng trần 360 ngày của phiên bản mới cho mọi khóa | Bỏ qua phạm vi và chuyển tiếp; thay đổi kết quả không có căn cứ | Xác minh khóa 2027 và phạm vi hồi tố; trước khi xác minh vẫn giữ ML-TGDT-2027.1 |
| Kết luận còn 633 ngày thì đăng ký hoặc tốt nghiệp được | Nhầm ngân sách thời gian với quyền học vụ; chuỗi tiên quyết, chỗ học và điểm chính thức vẫn có thể chặn | Kiểm tra CT-CNTT-K2027-v3, từng lớp học phần/lần đăng ký/lần thi và mốc chính sách yêu cầu; không tự dừng đồng hồ khi chờ chỗ hoặc phúc khảo |

## Bài thực hành

Dùng đúng hồ sơ và ML-TGDT-2027.1 ở phần 7. Các câu dưới đây là các nhánh độc lập, không cộng dồn thay đổi giữa các câu.

1. Một nhân viên tính ngày đã sử dụng bằng 1.827 - 517. Hãy chỉ ra số sai và giải thích bằng từng loại nghỉ.
2. Nếu N-03 vẫn chỉ là yêu cầu chờ duyệt tại ngày đánh giá, còn N-01 và N-02 đã được duyệt, số ngày loại trừ, đã sử dụng và còn lại là bao nhiêu?
3. Một bản nhập lặp của N-01 xuất hiện với mã bản ghi khác nhưng cùng quyết định và cùng khoảng ngày. Có được loại trừ thêm 182 ngày không? Cần xử lý dữ liệu thế nào?
4. Sinh viên còn thiếu A, B, C theo chuỗi tiên quyết và được đứng đầu danh sách chờ lớp A. Hãy kết luận có đủ căn cứ xác nhận kế hoạch tốt nghiệp khả thi chỉ vì còn 633 ngày hay không, rồi liệt kê các kiểm tra còn thiếu trước khi xác nhận kế hoạch.
5. Một chính sách mới nâng trần lên 360 ngày, nhưng chưa có thông tin áp dụng cho khóa 2027. Hãy đề xuất cách xử lý kết quả chính thức và kịch bản mô phỏng, kèm danh sách thông tin chính sách cần xác minh trước khi tính lại.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Câu 1:** Cách tính sai cho ra 1.310 ngày đã sử dụng. Kết quả đúng là 1.557 ngày. Chênh lệch 247 ngày gồm 184 ngày nghỉ cá nhân và 63 ngày y tế vượt trần. Cả hai phần vẫn tính vào giới hạn.

**Câu 2:** Chỉ N-01 tạo 182 ngày loại trừ. Đã sử dụng 1.827 - 182 = 1.645 ngày; còn 2.190 - 1.645 = 545 ngày. Không dùng số ngày của N-03 để giảm kết quả chính thức khi chưa được duyệt.

**Câu 3:** Không được loại trừ hai lần. Cần nhận diện trùng căn cứ quyết định, bảo toàn dấu vết và đưa bản trùng vào quy trình xử lý phù hợp. Phép hợp khoảng vẫn là lớp bảo vệ để không đếm lặp một ngày, nhưng không thay thế việc xử lý nguồn dữ liệu trùng.

**Câu 4:** Chưa thể kết luận. Danh sách chờ không phải đăng ký thành công. Cần kiểm tra mở lớp, chỗ học, lịch không trùng, thời điểm có kết quả và các lần đăng ký kế tiếp theo CT-CNTT-K2027-v3. Đồng thời cần biết chính sách yêu cầu hoàn thành điều kiện trước mốc nào.

**Câu 5:** Không. Giữ phép tính đang có và yêu cầu xác minh phạm vi, hiệu lực, điều khoản chuyển tiếp của chính sách mới. Có thể mô phỏng riêng nếu cần tư vấn nhưng phải gắn nhãn chưa áp dụng, không thay kết quả chính thức.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên gắn một đồng hồ đào tạo duy nhất vào mã định danh con người?
2. Quyết định cho nghỉ hợp lệ có thể chứa cả ngày được loại trừ lẫn ngày vẫn tính không? Vì sao?
3. Khi phép tính cho remaining = -12, có nên lưu lại thành 0 để màn hình dễ đọc không?
4. Học lại và thi lại khác nhau thế nào khi kiểm tra mốc giới hạn đào tạo?
5. Vì sao một quyết định hồi tố có thể làm đổi kết quả tại mốc giữa hai khoảng nghỉ, dù tổng loại trừ cuối giai đoạn không đổi?
6. Công nhận tín chỉ hoặc điểm tăng sau phúc khảo có tự đặt lại ngày bắt đầu tính thời gian không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không nên, vì một người có thể có nhiều hồ sơ thuộc chương trình hoặc cơ sở khác nhau. Phạm vi tính là hồ sơ đào tạo kèm khóa, chương trình và quy tắc kế thừa, không phải chỉ là con người.
2. Có. Quyền được nghỉ và trần loại trừ là hai quy tắc khác nhau; ví dụ N-03 nghỉ hợp lệ 151 ngày nhưng chỉ 88 ngày còn nằm trong trần.
3. Không. Giữ -12 trong kết quả để chứng minh đã vượt 12 ngày; giao diện có thể diễn đạt dễ đọc mà không làm mất thông tin dùng cho xét học vụ.
4. Học lại thường cần lần đăng ký mới vào một lớp học phần; thi lại có thể chỉ cần lần thi mới. Phải kiểm tra mốc hành động tương ứng theo chính sách, không coi cơ hội thi còn lại là quyền kéo dài đào tạo.
5. Với trần ưu tiên ngày sớm trước, quyết định hồi tố có thể chuyển quyền loại trừ từ đoạn muộn sang đoạn sớm. Tại mốc ở giữa, tập ngày đã được loại trừ thay đổi dù cuối cùng vẫn chạm cùng một trần.
6. Không tự động. Hai việc này có thể giảm phần chương trình còn thiếu sau quyết định hợp lệ, nhưng việc đổi đồng hồ cần căn cứ riêng về chuyển chương trình, kế thừa hoặc điều chỉnh thời gian.

</details>

## Checklist nghiệm thu

- [ ] Xác định hồ sơ đào tạo, cơ sở, khóa và phiên bản chương trình áp dụng, không chỉ mã sinh viên.
- [ ] Ghi mã chính sách, phạm vi hiệu lực và điều khoản chuyển tiếp; chưa rõ thì đánh dấu cần xác minh.
- [ ] Chốt đơn vị ngày/kỳ/tháng và mốc bắt đầu, mốc đánh giá; không tự đổi năm thành số ngày cố định.
- [ ] Chuẩn hóa ngày kết thúc bao gồm sang khoảng nửa mở và đối chiếu ngày cuối tháng, ngày nhuận.
- [ ] Chỉ đưa quyết định đã duyệt, có hiệu lực vào phép tính chính thức; kịch bản chờ duyệt được tách riêng.
- [ ] Cắt khoảng theo phạm vi đánh giá, xử lý chồng lấn và bản nhập trùng trước khi đếm ngày.
- [ ] Áp đúng trần và thứ tự ưu tiên; bảng giải thích tách ngày nghỉ, ngày loại trừ, ngày nghỉ vẫn tính.
- [ ] Đối chiếu used + excluded = elapsed và remaining = L - used, giữ số âm khi đã vượt.
- [ ] Mốc dự kiến hết thời gian nêu giả định tương lai và ngày cuối còn trong ngân sách, không gọi đó là cam kết tốt nghiệp.
- [ ] Lưu dấu vết phiên bản dữ liệu và mở rà soát quyết định bị ảnh hưởng khi có hồi tố hoặc hủy quyết định.
- [ ] Kiểm chứng tiên quyết, trùng lịch, chỗ học, danh sách chờ, học lại/lần thi, phúc khảo và công nhận tín chỉ theo chương trình của khóa.
- [ ] Quy định rõ mốc chặn cho đăng ký, hoàn thành học phần, dự thi và xét tốt nghiệp; không dùng một ngày chặn cho mọi nghiệp vụ.

## 13. Chốt kiến thức

Tính thời gian nghỉ vào giới hạn đào tạo là phép xác định **ngày hoặc kỳ nào tiêu hao ngân sách thời gian của một hồ sơ đào tạo**, không phải phép cộng mọi lần nghỉ để lùi hạn.

Một kết quả đáng tin cậy phải trả lời được năm câu hỏi:

1. Hồ sơ này theo chương trình của khóa nào và chính sách nào?
2. Ngày hoặc kỳ nào đã được đếm, ngày hoặc kỳ nào được loại trừ?
3. Có chồng lấn, trần, chuyển tiếp hoặc quyết định hồi tố nào ảnh hưởng không?
4. Còn bao nhiêu thời gian theo một mốc đánh giá được định nghĩa rõ?
5. Với thời gian đó, sinh viên còn phải vượt qua những điều kiện đăng ký, thi và hoàn thành chương trình nào?

Nếu chưa trả lời được một trong các câu hỏi trên, không nên biến một ngày hết hạn đơn lẻ thành kết luận chắc chắn về quyền tiếp tục học hoặc khả năng tốt nghiệp.

## Tài liệu tham khảo

Các văn bản dưới đây là nguồn tra cứu theo từng trình độ, không phải nguồn cho các con số giả định của Minh Lộ. Khi dùng thực tế, tra cứu tình trạng hiệu lực, văn bản sửa đổi và quy chế được cơ sở ban hành cho đúng khóa; không lấy quy định của trình độ này áp sang trình độ khác.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra cứu nội dung về thời gian học tập, nghỉ học tạm thời và thôi học để xác định những phần phải cụ thể hóa bằng quy chế của cơ sở. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/), tìm theo số hiệu.
2. **Bộ Giáo dục và Đào tạo — Thông tư 23/2021/TT-BGDĐT, ban hành Quy chế tuyển sinh và đào tạo trình độ thạc sĩ.** Tra cứu khung thời gian đào tạo và quy định nghỉ học tạm thời của trình độ thạc sĩ; đối chiếu trước khi thiết kế đồng hồ cho hồ sơ sau đại học. Nguồn chính thức: [Cổng thông tin Bộ Giáo dục và Đào tạo](https://moet.gov.vn/), tìm theo số hiệu.
3. **Bộ Giáo dục và Đào tạo — Thông tư 24/2021/TT-BGDĐT, ban hành Quy chế tuyển sinh và đào tạo trình độ tiến sĩ.** Tra cứu thời gian đào tạo, các trường hợp điều chỉnh và quản lý quá trình đào tạo tiến sĩ để nhận diện yêu cầu chính sách riêng theo trình độ, không tái sử dụng máy móc mô hình đại học. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/), tìm theo số hiệu.
