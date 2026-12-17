# Mời SV0242 từ danh sách chờ và kiểm tra lịch thực hành trùng

> **Trọng tâm bài học:** Kiểm chứng lại lịch và điều kiện học vụ của đúng sinh viên khi xử lý lời mời nhận chỗ, kể cả lịch thực hành. **Nguyên tắc cốt lõi:** Quyền ưu tiên và thời hạn giữ chỗ không cho phép xác nhận một lớp đang trùng lịch, còn phương án lớp khác phải được kiểm tra và có sự đồng ý trước khi chuyển.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Tách việc xếp hàng, mời nhận chỗ, giữ chỗ có hạn và xác nhận đăng ký.
- Kiểm tra điều kiện theo chương trình áp dụng cho khóa của sinh viên, không theo một bộ điều kiện chung cho mọi khóa.
- Phát hiện trùng lịch trên từng thành phần của lớp học phần, kể cả thực hành.
- Mô tả việc đổi lớp mà không làm mất dấu lần đăng ký, quyền ưu tiên và sự đồng ý của sinh viên.
- Xác định dữ kiện còn thiếu phải hỏi cơ sở đào tạo trước khi chốt quy tắc vận hành.

## 1. Bối cảnh của bài thực hành

Trong quản lý đào tạo, một chỗ học vừa trống không đồng nghĩa sinh viên đầu danh sách chờ có thể được xác nhận ngay. Từ lúc nộp đăng ký đến lúc nhận lời mời, điều kiện học vụ và lịch học của sinh viên có thể thay đổi. Kiểm tra chỉ ở lúc vào danh sách chờ sẽ bỏ sót các thay đổi này.

Bài thuộc chương **Thực hành xuyên suốt** của **BUSINESS_DOMAIN_EDUCATION**, tập trung vào nghiệp vụ mời từ danh sách chờ, kiểm tra lịch thực hành và xử lý phương án lớp khác. Kết quả cần làm rõ là: **SV0242 không được xác nhận vào CSDL-261-01 khi lịch thực hành đang trùng; lớp 02 chỉ là phương án để kiểm tra và xin sự đồng ý, không phải đích chuyển tự động.**

## 2. Đề bài: ca C của tình huống `hoc-phan-csdl`

### 2.1. Bối cảnh và chính sách áp dụng

Đây là dữ liệu học tập giả lập của **Trường Minh Sơn**, áp dụng chính sách học vụ **HV-2026.1**, kỳ học **2026-1**, múi giờ **UTC+7**. Các mốc giờ dưới đây nằm trong cùng ngày xử lý của ca; đề bài không cung cấp ngày lịch cụ thể.

Những quy tắc được đề bài cho sẵn chỉ áp dụng cho tình huống này. Không xem chúng là quy chế chung của mọi trường hoặc suy ra rằng chính sách giả lập đã quy định mọi ngoại lệ.

| Đối tượng | Dữ kiện để giải ca |
|---|---|
| Học phần | CSDL |
| Lớp học phần đang xét | CSDL-261-01, thuộc kỳ 2026-1, sức chứa 40 |
| Điểm bắt đầu độc lập | 39 đăng ký đã xác nhận; không cộng kết quả từ ca khác |
| SV0241 | Chương trình CT2024; điều kiện tiên quyết là đạt HP101 |
| SV0242 | Chương trình CT2025; chấp nhận HP101 tương đương đã được duyệt |
| Tình trạng ban đầu | Cả hai đủ điều kiện học vụ và không nợ theo dữ kiện ban đầu |
| Thứ tự hợp lệ của hai lần đăng ký | 501 của SV0241 trước 502 của SV0242 |
| Sau phân bổ suất cuối | 501 nhận chỗ thứ 40; 502 vào danh sách chờ |
| Sự kiện giải phóng chỗ | 501 rút lúc 10:00; mời người đứng đầu danh sách chờ, giữ chỗ 30 phút |
| Dữ kiện riêng của ca C | Khi mời SV0242, lịch thực hành của CSDL-261-01 là thứ Ba 08:00–10:00, trùng một môn đã đăng ký 09:00–11:00 cùng thứ Ba |
| Phương án khác | Lớp 02 có lịch thứ Tư và đang còn 2 chỗ; phải kiểm tra lại điều kiện và cần sự đồng ý của sinh viên khi chuyển |

Ở ca này, **không dùng giả định “không trùng lịch” của nhánh khác** để ghi đè dữ kiện riêng tại thời điểm mời. Không cần suy đoán vì sao lịch thay đổi: điều cần phân tích là hệ thống phải dùng lịch và đăng ký hiện hành khi xét lời mời.

SV0242 có thể nhận chỗ của lời mời trước 10:30 **nếu vẫn còn đủ điều kiện**. Việc đứng đầu hàng chờ hoặc còn thời hạn giữ chỗ không miễn kiểm tra trùng lịch.

### 2.2. Nhiệm vụ dành cho người học

Hãy lập kết quả xử lý cho SV0242 và trả lời:

1. Khoảng thời gian trùng là bao lâu? Thành phần lịch nào gây trùng?
2. Sau khi phát hiện trùng, có được xác nhận 502 vào CSDL-261-01 không? Số đăng ký đã xác nhận của lớp có tăng không?
3. Giữ chỗ đến trước 10:30 có khác với quyền được học đã xác nhận không?
4. Thông tin “lớp 02 thứ Tư còn 2 chỗ” đã đủ để tự động chuyển SV0242 chưa?
5. Cần kiểm tra lại những gì khi sinh viên đồng ý nhận lớp 02?
6. Phải lưu dấu vết nào để giải thích vì sao sinh viên được mời nhưng chưa được nhận học?

**Sản phẩm đề nghị:** một bảng diễn biến theo sự kiện, một bảng điều kiện xác nhận và hai kết quả nghiệp vụ: nhận lớp 01 bị chặn; đề xuất lớp 02 chờ kiểm tra và đồng ý.

Dừng ở đây để tự giải trước khi xem phần đối chiếu.

---

## 3. Tự đối chiếu: nhận diện đúng đối tượng nghiệp vụ

Nếu gộp mọi dữ liệu vào một trạng thái “đăng ký CSDL”, rất khó trả lời sinh viên đang chờ lớp nào và quyền gì đang có hiệu lực.

| Khái niệm | Ý nghĩa trong ca này | Không được nhầm với |
|---|---|---|
| Học phần | CSDL trong chương trình đào tạo | Một lớp được mở với lịch và sức chứa cụ thể |
| Lớp học phần | CSDL-261-01 hoặc lớp 02 trong kỳ 2026-1 | Một lần sinh viên gửi yêu cầu đăng ký |
| Kỳ học | 2026-1 | Một lần thi hoặc một phiên bản chương trình |
| Chương trình áp dụng | CT2024 cho SV0241; CT2025 cho SV0242 | Chính sách vận hành hàng chờ HV-2026.1 |
| Lần đăng ký | 502 của SV0242, có đối tượng lớp, thứ tự hợp lệ và lịch sử xử lý | Kết quả điểm hoặc lần thi |
| Lời mời nhận chỗ | Cơ hội có thời hạn để nhận một chỗ vừa trống | Đăng ký đã xác nhận và quyền học chính thức |
| Lần thi | Đối tượng quản lý việc dự thi theo quy định riêng | Không tự phát sinh chỉ vì sinh viên vào hàng chờ hay nhận lời mời |

Điều kiện của SV0242 phải được đối chiếu với **CT2025** và quyết định công nhận tương đương phù hợp. Không áp máy móc yêu cầu “phải đạt HP101” của CT2024 sang SV0242, cũng không bỏ qua việc kiểm tra hiệu lực của quyết định công nhận ở thời điểm cần xét.

Trong ca C, điều kiện tiên quyết và tình trạng không nợ được cung cấp là đã đáp ứng ban đầu. Khi phân tích thao tác nhận chỗ, vẫn cần kiểm tra dữ liệu hiện hành; không tự tạo thêm một ca công nhận muộn hoặc một khoản nợ không có trong đề.

## 4. Sản phẩm mẫu: phiếu xử lý lời mời 502 trong ca C

### 4.1. Theo dõi suất cuối mà không đếm hai lần

| Mốc/sự kiện | Đã xác nhận tại lớp 01 | Vị trí của SV0242 | Kết quả cần ghi nhận |
|---|---:|---|---|
| Bắt đầu ca C | 39 | Đang được xét cùng SV0241 | Còn 1 chỗ chưa xác nhận |
| Xử lý 501 trước | 40 | Chưa nhận suất cuối | 501 nhận chỗ thứ 40 |
| Xử lý 502 sau | 40 | Chờ | 502 không được nhận thêm chỗ thứ 41 |
| 501 rút lúc 10:00 | 39 | Đầu danh sách chờ, được mời | Chỗ được dành theo lời mời có thời hạn |
| Kiểm tra lịch khi mời/nhận lời mời | 39 | Có xung đột lịch thực hành | Không xác nhận 502 vào lớp 01 |
| Xem xét lớp 02 | Chưa đổi vì chỉ mới đề xuất | Chưa có đăng ký xác nhận ở lớp 02 từ ca này | Chờ đủ kiểm tra và sự đồng ý |

**Lưu ý cách đếm:** sau khi 501 rút, lớp 01 có 39 đăng ký xác nhận, không phải 40. Nếu chỗ trống đang được giữ cho lời mời thì nó có thể chưa được phân bổ cho người khác, nhưng không được cộng thành một đăng ký đã xác nhận của SV0242.

Trong một mô hình có giữ chỗ độc quyền, có thể mô tả lúc lời mời đang hiệu lực là “39 xác nhận + 1 giữ chỗ”. Đây là cách biểu diễn để làm rõ sức chứa, không phải một trường trạng thái bắt buộc được đề bài cung cấp. Cơ sở đào tạo phải chốt cách quản lý lời mời, hủy giữ chỗ và sức chứa trước khi đưa vào vận hành.

### 4.2. Tính khoảng trùng

Hai khoảng học cùng thứ Ba là:

- Thực hành CSDL-261-01: 08:00–10:00.
- Môn đã đăng ký của SV0242: 09:00–11:00.

Giao của hai khoảng là **09:00–10:00, dài 60 phút**. Vì vậy, kết luận không trùng chỉ từ lịch lý thuyết, hoặc chỉ từ thời điểm bắt đầu buổi học, đều sai.

Với hai khoảng trên cùng ngày và cùng phạm vi hiệu lực của lịch, có thể kiểm tra bằng:

```text
Có trùng nếu:
max(thời điểm bắt đầu A, thời điểm bắt đầu B)
<
min(thời điểm kết thúc A, thời điểm kết thúc B)
```

Công thức chỉ hỗ trợ tính giao thời gian. Khi áp dụng cho dữ liệu thật, còn phải xét ngày học cụ thể, tuần học, lịch bù, các nhóm thực hành mà sinh viên thuộc về và phiên bản lịch có hiệu lực. Quy ước hai buổi chỉ chạm giờ kết thúc/bắt đầu có được coi là xung đột do yêu cầu di chuyển hay không phải do Trường Minh Sơn quy định; ca này trùng thực sự 60 phút nên không phụ thuộc quy ước đó.

### 4.3. Kết luận tại thời điểm xét

**Không xác nhận SV0242 vào CSDL-261-01.**

Lý do phải ghi cụ thể: lịch thực hành thứ Ba 08:00–10:00 trùng môn đang đăng ký 09:00–11:00, phần trùng 09:00–10:00. Không dùng thông báo chung như “đăng ký thất bại” nếu cán bộ hoặc sinh viên cần biết phải xử lý điều gì.

Lời mời lúc 10:00 tạo thời hạn nhận chỗ **trước 10:30 UTC+7**. Thời hạn này không phải quyền vượt điều kiện. Một yêu cầu gửi lúc 10:20 vẫn bị chặn nếu lịch còn trùng; một yêu cầu lúc đúng 10:30 không thỏa điều kiện “trước 10:30” đã cho trong đề.

Đề bài chưa quy định phát hiện trùng sẽ lập tức thu hồi lời mời, giữ đến hạn hay đưa sinh viên về một trạng thái chờ xử lý. Không tự lựa chọn một phương án rồi coi đó là HV-2026.1. Điều đã xác định chắc chắn là **không được xác nhận khi còn trùng**; việc giải phóng giữ chỗ và chuyển lời mời cho người kế tiếp cần quy tắc được cơ sở đào tạo phê duyệt.

### 4.4. Phiếu đầu ra hoàn chỉnh cho ca C

Phiếu **MS-C-502-01** dưới đây là sản phẩm phân tích minh họa của người học, không phải số hồ sơ thật do đề bài cấp. Chuyên viên đi từ lần đăng ký 502 và lời mời lúc 10:00, đối chiếu CT2025, căn cứ HP101 tương đương và dữ liệu lịch hiện hành, rồi bàn giao hai kết quả riêng cho lớp 01 và phương án lớp 02.

| Trường của MS-C-502-01 | Kết quả đã có căn cứ |
|---|---|
| Phạm vi | Trường Minh Sơn; HV-2026.1; kỳ 2026-1; UTC+7; ca C độc lập |
| Người học và yêu cầu gốc | SV0242; CT2025; lần đăng ký 502, sau lần 501; lớp CSDL-261-01 |
| Diễn biến sức chứa | Bắt đầu 39; 501 được xác nhận thành 40; 502 chờ; 501 rút 10:00 nên còn 39 xác nhận |
| Cơ hội nhận chỗ | SV0242 được mời từ đầu danh sách chờ; phải nhận trước 10:30 và vẫn đáp ứng điều kiện |
| Bằng chứng chặn | Thực hành thứ Ba 08:00–10:00 giao môn đang đăng ký 09:00–11:00 tại 09:00–10:00, dài 60 phút |
| Kết quả lớp 01 | Không xác nhận 502 khi còn trùng; số xác nhận lớp 01 vẫn 39; chưa phát sinh quyền học chính thức từ lời mời |
| Kết quả lớp 02 | Đề xuất để kiểm tra và xin đồng ý; biết lịch thứ Tư và còn 2 chỗ tại lúc quan sát, chưa đủ căn cứ xác nhận |
| Đầu vào còn thiếu cho lớp đích | Mã lớp chính xác, giờ/ngày/tuần của mọi thành phần, lịch hiện hành của SV0242, chỗ thực tế, quyền chuyển/đăng ký và sự đồng ý đúng lớp |
| Việc cần trường kết luận | Cách xử lý lời mời/giữ chỗ lớp 01 sau phát hiện trùng; phạm vi ưu tiên và thời hạn nếu xét lớp đích |
| Thông báo phù hợp | “Lớp CSDL-261-01 có lịch thực hành trùng 09:00–10:00 thứ Ba nên chưa thể xác nhận. Lớp 02 là phương án đang cần kiểm tra và xác nhận lựa chọn.” |
| Dấu vết bàn giao | Liên kết yêu cầu 502, phiên bản lịch và căn cứ đã dùng, kết luận từng lớp, chủ xử lý, thời điểm kiểm tra thực tế, phản hồi của SV0242 nếu có |

**Ba quyết định thiết kế cần giải thích:**

1. **Tách số đã xác nhận khỏi số đang giữ chỗ.** Nhờ vậy giữ cơ hội cho SV0242 không biến thành chỗ thứ 40 đã nhận học. Nếu trường quản lý giữ chỗ độc quyền, việc theo dõi 39 xác nhận và 1 giữ phải được giải thích bằng quy tắc của trường, không cộng chúng thành 40 đăng ký đã xác nhận.
2. **Lưu kiểm tra theo thành phần và phiên bản lịch.** Một kết luận “không trùng” ở thời điểm vào hàng chờ không thay được kiểm tra thực hành lúc nhận lời mời. Hai khoảng và phần giao giúp chuyên viên tái hiện chính xác lý do bị chặn, thay vì chỉ giữ một cờ hợp lệ.
3. **Tách đề xuất lớp đích khỏi xác nhận và sự đồng ý.** “Thứ Tư còn 2 chỗ” chưa đại diện cho toàn bộ lịch hoặc chỗ lúc thao tác. Kết quả lớp 02 phải truy về lựa chọn đã được SV0242 đồng ý và bộ điều kiện được kiểm tra, không sửa âm thầm 502 thành yêu cầu lớp khác.

**Nhánh hoàn tất có điều kiện:** chỉ khi đã có đủ lịch lớp đích, sự đồng ý và quy tắc chuyển/đăng ký hợp lệ, đồng thời kiểm tra lại thấy mọi điều kiện đạt và chỗ vẫn còn, mới có thể xác nhận lớp 02. Nếu ban đầu lớp đó còn 2 chỗ, không có biến động khác và chỉ SV0242 nhận một chỗ thì còn 1; phải lưu liên kết xử lý 502 và quan hệ chờ lớp 01 theo quy tắc được trường xác nhận. Đây là kết quả dùng để nghiệm thu nhánh thành công, **không khẳng định SV0242 đã chuyển lớp trong dữ kiện ca C**.

**Hai ngoại lệ làm đổi đường xử lý:** nếu SV0242 không đồng ý thì không chuyển, kể cả các kiểm tra khác đều đạt. Nếu đã đồng ý nhưng khi kiểm tra lại lớp đích hết chỗ hoặc lịch đã đổi gây trùng, cũng không xác nhận; giữ lịch sử lựa chọn và giải thích kiểm tra mới. Không tự hủy môn gây trùng, kéo dài lời mời lớp 01 hoặc tự quyết định SV0242 mất ưu tiên khi nguồn chưa quy định.

## 5. Điều kiện phải được kiểm tra ở đúng thời điểm

Một kiểm tra hợp lệ trước khi vào hàng chờ không bảo đảm hợp lệ khi nhận chỗ. Người học cần đặt điều kiện ở từng điểm quyết định thay vì dùng một cờ “đã kiểm tra” vô thời hạn.

| Điểm quyết định | Kiểm tra tối thiểu liên quan đến ca | Ý nghĩa nếu không đạt |
|---|---|---|
| Xếp vào hàng chờ | Lần đăng ký hợp lệ, chương trình áp dụng, tiên quyết/công nhận tương đương, tình trạng học vụ và nghĩa vụ theo chính sách, lịch tại thời điểm xét | Không dùng một yêu cầu không hợp lệ để chiếm ưu tiên |
| Phát hành lời mời | Chỗ vừa giải phóng, người đầu hàng còn có thể được xét, đăng ký và lịch hiện hành | Không biến lời mời thành xác nhận bỏ qua điều kiện |
| Sinh viên nhận lời mời | Lời mời còn hiệu lực, đúng sinh viên/lớp/kỳ; điều kiện học vụ, lịch và chỗ vẫn hợp lệ | Chặn xác nhận; ghi nguyên nhân có thể giải thích |
| Nhận phương án lớp 02 | Lịch đầy đủ của lớp đích, chỗ thực tế, điều kiện của SV0242 và sự đồng ý đúng lớp | Không tự chuyển chỉ vì nhìn thấy còn chỗ |

Phạm vi “lịch đầy đủ” không chỉ có một dòng thực hành: phải kiểm tra các thành phần bắt buộc mà sinh viên sẽ tham gia, như lý thuyết và thực hành; những ràng buộc lịch khác chỉ đưa vào nếu HV-2026.1 có quy định và có dữ liệu tương ứng.

Nếu sinh viên vừa bỏ môn đang gây trùng, việc bỏ môn phải thực sự có hiệu lực và phải được thực hiện theo quy định riêng. Không tự hủy môn đó để cứu lời mời. Sau thay đổi, nếu còn thời hạn và quy tắc cho phép xét lại, cần kiểm tra lại toàn bộ điều kiện trước khi xác nhận.

## 6. Đề xuất lớp 02: kiểm tra trước, đồng ý trước, xác nhận sau

### 6.1. “Thứ Tư còn 2 chỗ” chưa đủ để kết luận

Lịch thứ Tư không trùng với **hai khoảng thứ Ba được nêu trong đề**, nhưng chưa chứng minh lớp 02 không trùng với toàn bộ lịch của SV0242. Đề chưa cho giờ học thứ Tư, ngày/tuần hiệu lực hoặc các thành phần khác của lớp 02.

Tương tự, “còn 2 chỗ” là tình trạng tại lúc được quan sát, không phải cam kết còn 2 chỗ mãi. Không giảm chỗ lớp 02 chỉ vì hệ thống đã hiển thị gợi ý.

Cần thu thập hoặc kiểm tra:

1. Định danh chính xác lớp 02, học phần CSDL và kỳ 2026-1.
2. Toàn bộ lịch áp dụng cho SV0242 ở lớp đích, đối chiếu với lịch đã đăng ký hiện hành.
3. Số chỗ còn có thể phân bổ khi thực hiện thao tác, kể cả các giữ chỗ đang hiệu lực nếu trường dùng cơ chế đó.
4. Điều kiện CT2025 và công nhận HP101 tương đương còn phù hợp, cùng các điều kiện học vụ liên quan theo HV-2026.1.
5. Quy tắc chuyển lớp: có được chuyển từ hàng chờ lớp 01 sang đăng ký lớp 02 không; có giữ thứ tự 502 không; cần lần đăng ký mới hay liên kết chuyển lớp.
6. Sự đồng ý rõ ràng của SV0242 với đúng lớp đích và lịch được cung cấp.

### 6.2. Trình tự nghiệp vụ đề nghị

```mermaid
flowchart TD
    A["Đọc lời mời và yêu cầu 502 của SV0242"] --> B["Đối chiếu chương trình và lịch hiện hành"]
    B --> C{"Lớp 01 còn trùng thực hành?"}
    C -->|Có| D["Không xác nhận lớp 01, ghi giao 09:00–10:00"]
    C -->|Không| E["Chỉ xét nhận lớp 01 nếu còn hạn và mọi điều kiện đạt"]
    D --> F["Đề xuất lớp 02, thu thập lịch và quy tắc chuyển"]
    F --> G{"SV0242 đã đồng ý đúng lớp và lịch?"}
    G -->|Chưa| H["Không chuyển, giữ trạng thái chờ lựa chọn"]
    G -->|Đã đồng ý| I["Kiểm tra lại chỗ, lịch, điều kiện và phạm vi được chuyển"]
    I --> J{"Mọi căn cứ còn phù hợp?"}
    J -->|Chưa đủ| K["Chờ xác minh, không coi thiếu dữ liệu là đạt"]
    J -->|Không đạt| L["Không xác nhận lớp đích, thông báo lý do"]
    J -->|Đạt| M["Xác nhận lớp đích theo quy tắc đã được trường chấp thuận"]
    M --> N["Lưu lần đăng ký liên quan và xử lý quan hệ chờ lớp cũ"]
    H --> O["Theo dõi lời mời và giữ chỗ theo quy tắc của trường"]
    K --> O
    L --> O
```

Nhánh lớp 02 không kế thừa tự động mốc 10:30 hay thứ tự ưu tiên lớp 01. Sơ đồ thể hiện điểm phải có quyết định, không tự điền phần quy tắc còn thiếu của HV-2026.1.

Nếu tất cả điều kiện lớp đích đều đạt, không có biến động cạnh tranh và chỉ SV0242 nhận một chỗ, số chỗ còn của lớp 02 giảm từ 2 xuống 1. Đây là **kết quả có điều kiện**, không phải kết quả đã xảy ra trong đề.

Không tự suy ra rằng chuyển lớp sẽ gia hạn mốc 10:30 hoặc giữ đồng thời hai chỗ. Thời hạn và phạm vi của lời mời lớp 01 không tự trở thành một lời mời lớp 02. Nếu cần giữ chỗ lớp đích trong lúc xin đồng ý, đó là một quy tắc riêng cần trường xác nhận.

### 6.3. Bảo toàn ý nghĩa của lần đăng ký

Không âm thầm sửa đối tượng của 502 từ lớp 01 sang lớp 02 rồi làm như sinh viên đã chọn lớp 02 từ đầu.

Có thể thiết kế một hồ sơ chuyển liên kết với 502 hoặc một lần đăng ký mới theo chính sách của trường. Dù chọn cách nào, lịch sử phải trả lời được:

- 502 ban đầu chờ lớp nào và theo thứ tự nào?
- Lời mời nào đã được phát hành và bị chặn bởi xung đột nào?
- Ai đề xuất lớp đích, sinh viên đồng ý khi nào, với lịch nào?
- Lần xác nhận lớp đích đã thay thế hoặc kết thúc quan hệ chờ lớp cũ như thế nào?

Ca này không cung cấp quy tắc bảo lưu thứ tự khi đổi lớp. Vì vậy, không khẳng định SV0242 được ưu tiên hơn người khác ở lớp 02 chỉ nhờ vị trí đầu hàng chờ của lớp 01.

## 7. Hồ sơ xử lý và những điều phải làm rõ

### 7.1. Dữ liệu cần giữ để giải thích quyết định

| Nhóm dữ liệu | Nội dung cần phân biệt |
|---|---|
| Sinh viên và chương trình | SV0242, CT2025 áp dụng, căn cứ công nhận tương đương được dùng khi xét |
| Đăng ký và lớp | 502, CSDL, CSDL-261-01, kỳ 2026-1; liên kết lớp đích nếu có chuyển |
| Lời mời | Thời điểm mời 10:00 UTC+7, hạn nhận trước 10:30, lịch sử hiệu lực/thu hồi/hết hạn |
| Kiểm tra lịch | Lịch lớp và lịch sinh viên có hiệu lực khi xét; hai khoảng gây trùng; kết luận không xác nhận |
| Quyết định và căn cứ | Trường Minh Sơn, HV-2026.1, thời điểm kiểm tra, người hoặc quy trình thực hiện |
| Phương án lớp 02 | Lịch đã cung cấp, kết quả kiểm tra chỗ và điều kiện, nội dung và thời điểm đồng ý hoặc từ chối |
| Kết quả cuối | Chưa xác nhận, đã xác nhận lớp đích hoặc kết quả khác có căn cứ; không xóa lịch sử thất bại |

Chỉ giữ dữ liệu cần cho việc xử lý và giải trình theo quyền truy cập của trường. Không cần đưa toàn bộ hồ sơ học tập vào một thông báo lỗi lịch.

### 7.2. Các quy tắc còn thiếu, không được tự bịa

Trước khi hoàn thiện đặc tả vận hành cho HV-2026.1, cần hỏi đại diện đào tạo của Trường Minh Sơn:

- Khi phát hiện trùng lúc mời, có thu hồi ngay hay cho xử lý đến hạn? Chỗ giữ được giải phóng lúc nào?
- Sinh viên bị chặn có giữ vị trí hàng chờ không? Khi nào được mời người kế tiếp?
- Lớp 02 có quy trình đăng ký riêng hoặc hàng chờ riêng không? Điều gì cho phép chuyển ưu tiên?
- Nếu sinh viên đồng ý gần 10:30 nhưng kiểm tra chưa xong, mốc nào quyết định còn hạn? Không mặc định chỉ bấm nút trước hạn là đủ.
- Khi hai người cùng chọn một chỗ lớp đích, cơ sở đào tạo dùng thứ tự hợp lệ nào để phân bổ?
- Điều chỉnh lịch hoặc thay đổi lớp sau khi xin đồng ý có yêu cầu xin đồng ý lại không?

Những câu hỏi này không làm thay đổi đáp án bắt buộc của ca: **lịch thực hành đang trùng thì không xác nhận lớp 01; chuyển lớp phải kiểm tra lại và cần đồng ý**. Chúng xác định phần còn thiếu để một quy trình thật có kết quả nhất quán.

## 8. Ma trận nghiệm thu và tiêu chí chấp nhận

| Tình huống | Kết quả đúng |
|---|---|
| Chỉ lịch lý thuyết không trùng, nhưng thực hành trùng 09:00–10:00 | Chặn xác nhận lớp 01; nêu rõ xung đột thực hành |
| SV0242 đang giữ lời mời và bấm nhận lúc 10:20, lịch vẫn trùng | Không xác nhận dù còn thời hạn |
| SV0242 bấm nhận đúng 10:30 | Không coi là nhận trước 10:30 |
| Lớp 02 có thứ Tư và còn 2 chỗ, sinh viên chưa đồng ý | Chỉ đề xuất; không xác nhận hoặc tự đổi đối tượng của 502 |
| Sinh viên đồng ý lớp 02, nhưng kiểm tra lại thấy trùng một thành phần khác | Không xác nhận lớp đích; thông báo xung đột mới |
| Sinh viên đồng ý lớp 02, nhưng chỗ đã được phân bổ hết | Không xác nhận vượt sức chứa; xử lý theo quy tắc còn chỗ/hàng chờ của lớp đích |
| Sinh viên đồng ý, mọi điều kiện lớp 02 và quyền chuyển đều hợp lệ, còn chỗ | Có thể xác nhận lớp đích, ghi lịch sử và xử lý quan hệ chờ lớp 01 theo chính sách |
| Không có quy tắc về giữ ưu tiên khi đổi lớp | Ghi điểm cần xác nhận; không tự bảo lưu hoặc xóa ưu tiên như một quy tắc đã có |

Một lời giải đạt yêu cầu phải đồng thời bảo đảm:

- Tính đúng phần trùng là **60 phút**.
- Không tăng số xác nhận lớp 01 từ 39 lên 40 trong khi SV0242 còn xung đột.
- Không nhầm lời mời/giữ chỗ với đăng ký xác nhận hoặc lần thi.
- Áp CT2025 cho SV0242 và nhận diện căn cứ công nhận tương đương.
- Không hủy môn đang trùng hoặc tự chuyển lớp thay sinh viên.
- Không khẳng định lớp 02 chắc chắn hợp lệ chỉ từ dữ kiện “thứ Tư còn 2 chỗ”.
- Ghi rõ quy tắc đã cho, kết quả có điều kiện và vấn đề phải hỏi thêm; không gán các giả định mới thành chính sách HV-2026.1.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng kết quả không trùng lúc vào hàng chờ cho mọi lần nhận lời mời | Bỏ qua lịch thực hành hiện hành, có thể xác nhận SV0242 học hai lớp cùng giờ | Kiểm lại các thành phần bắt buộc ở thời điểm quyết định; lưu hai khoảng thứ Ba và phần giao 60 phút của ca C |
| Cộng lời mời vào số đăng ký xác nhận | Sức chứa và quyền học bị báo sai dù SV0242 chưa được nhận học | Sau khi 501 rút giữ số xác nhận 39; theo dõi giữ chỗ riêng theo cơ chế được phê duyệt, chỉ tăng xác nhận khi thao tác đủ điều kiện thực sự thành công |
| Áp điều kiện CT2024 cho SV0242 hoặc bỏ kiểm tra hiệu lực công nhận | Sai bộ quy tắc khóa/chương trình; có thể từ chối nhầm hoặc cho qua thiếu căn cứ | Dùng CT2025 và căn cứ HP101 tương đương được duyệt; kiểm chứng hiệu lực tại điểm cần xét, không tự mượn mốc 09:00 của ca B |
| Tự chuyển sang lớp 02 vì lịch khác thứ và còn chỗ | Chưa biết đủ lịch, quy tắc chuyển hoặc ý chí người học; đăng ký có thể sai lựa chọn | Thu thập đầy đủ lịch, xác định quyền chuyển và xin SV0242 đồng ý đúng lớp trước khi xác nhận; giữ yêu cầu gốc 502 |
| Dùng số còn 2 chỗ đã xem trước để bỏ kiểm tra chỗ lúc xử lý | Người khác có thể đã nhận chỗ; xác nhận mới vượt sức chứa hoặc xung đột với giữ chỗ hợp lệ | Kiểm tra khả năng phân bổ tại thao tác và áp dụng cơ chế thứ tự/giữ chỗ của lớp đích đã được trường xác nhận |
| Xem đồng ý một lịch là đồng ý mọi phiên bản thay đổi sau đó | Lớp đích được xác nhận trên phương án sinh viên chưa được cung cấp, gây tranh chấp | Gắn phản hồi với lớp và lịch đã thông báo; nếu thay đổi ảnh hưởng lựa chọn, dừng dùng đồng ý cũ và làm rõ yêu cầu xác nhận lại theo quy tắc trường |
| Tự gia hạn 10:30, hủy giữ chỗ hoặc bảo lưu ưu tiên khi bị trùng | Bổ sung chính sách không có trong đề, làm thay đổi quyền của cả hàng chờ | Giữ kết luận chắc chắn không xác nhận lớp trùng; ghi riêng các quy tắc còn thiếu và xin kết luận có thẩm quyền thay vì tự tạo kết quả |

## Bài thực hành

Bốn bài là **bốn lần phân tích độc lập** trên dữ kiện ca C của Minh Sơn, không nối trạng thái giữa các bài, không lấy giả định “không trùng” của ca A hay mốc công nhận 09:00 của ca B để sửa ca C. Lớp 02 chưa được cung cấp giờ học hoặc quyết định chuyển thực tế; các nhánh “nếu” chỉ dùng thiết kế nghiệm thu.

### Bài 1. Tính phần trùng và đối soát chỗ

Dùng CSDL-261-01 sức chứa 40, điểm khởi đầu 39 xác nhận; yêu cầu 501 nhận suất cuối, 502 chờ; 501 rút 10:00. Khi xét lời mời của SV0242, lịch thực hành thứ Ba 08:00–10:00 giao môn đã đăng ký 09:00–11:00. Điều kiện học vụ ban đầu và nghĩa vụ tài chính đạt theo ca C.

Yêu cầu: xuất một bảng gồm phần giao thời gian, số phút trùng, số xác nhận sau mỗi sự kiện và kết luận có xác nhận 502 vào lớp 01 hay không. Nêu lý do không thể gọi “39 xác nhận + 1 lời mời” là 40 người đã nhận học.

### Bài 2. Kiểm chứng hai thời điểm nhận lời mời

Bắt đầu lại ca C độc lập: lời mời phát hành lúc 10:00 UTC+7, cần nhận trước 10:30; lịch thực hành vẫn trùng 09:00–10:00 thứ Ba. Xét **hai nhánh độc lập**, không phải hai lần đăng ký cộng dồn: nhánh T20 nhận yêu cầu lúc 10:20; nhánh T30 nhận lúc đúng 10:30. Không có thông tin trường đã gia hạn hoặc cho phép bỏ qua xung đột.

Yêu cầu: lập hai hàng kết quả với cột kiểm tra thời hạn, kiểm tra lịch, kết luận lớp 01 và căn cứ. Chỉ ra vấn đề giữ chỗ/ưu tiên nào vẫn cần trường xác nhận, không dùng một lý do thất bại để bỏ quên lý do còn lại.

### Bài 3. Thẩm định đề xuất lớp 02

Bắt đầu lại ca C, lớp 01 bị trùng như đề. Dữ kiện lớp 02 chỉ có thứ Tư, còn 2 chỗ ở lúc quan sát và SV0242 **chưa thể hiện đồng ý**. Đề không cho giờ/tuần học lớp đích, toàn bộ lịch hiện hành của SV0242 hoặc quy tắc bảo lưu thứ tự 502.

Yêu cầu: phân loại thông tin đã biết, dữ liệu cần bổ sung và quyết định chưa được phép thực hiện. Viết thông báo 2–3 câu cho SV0242, gồm lý do lớp 01 bị chặn và bước tiếp theo cho lớp 02 mà không hứa chắc còn chỗ hoặc đã chuyển thành công.

### Bài 4. Thiết kế bộ nghiệm thu cho xác nhận lớp đích

Dùng ca C độc lập cùng HV-2026.1, CT2025, kỳ 2026-1. Cần đặc tả thao tác xác nhận lớp đích, không tự quyết các quy tắc mà mục 7.2 còn để ngỏ. Đầu vào của bộ thử gồm ba trạng thái: **D1** chỉ biết thứ Tư còn 2 chỗ và chưa có đồng ý; **D2** đã nhận đồng ý nhưng kiểm tra lại phát hiện hết chỗ hoặc trùng một thành phần; **D3** là nhánh giả định đã có đủ lịch, căn cứ công nhận, đồng ý đúng phương án, quy tắc chuyển hợp lệ và chỗ thực tế còn 2, không có biến động khác, chỉ SV0242 nhận một chỗ.

Yêu cầu: viết ít nhất bốn tiêu chí Given–When–Then phủ D1, D2, D3 và thông báo/yêu cầu lặp cho chính kết quả đã xử lý. Chỉ rõ số chỗ lớp đích ở nhánh thành công, điều kiện xử lý quan hệ chờ lớp cũ và dấu vết giúp không tạo thêm đăng ký chỉ do nhận lại cùng thông điệp. Không khẳng định D3 đã xảy ra trong ca nguồn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Phần giao là 09:00–10:00, bằng 60 phút. Chuỗi số xác nhận lớp 01 là 39 ban đầu → 40 sau 501 → 40 khi 502 chỉ chờ → 39 sau 501 rút → vẫn 39 khi phát hiện lịch trùng. Không xác nhận 502. Lời mời là cơ hội có hạn, chưa phải đăng ký đã nhận học; nếu trường có giữ chỗ độc quyền thì theo dõi nó riêng, không gán quyền học cho SV0242 hoặc cộng thành đăng ký thứ 40.
2. **Bài 2:** T20 đạt kiểm tra thời hạn nhưng không đạt kiểm tra lịch, nên không xác nhận lớp 01. T30 không đáp ứng “trước 10:30” và vẫn có xung đột, nên cũng không xác nhận. Giữ được cả hai kết quả kiểm tra giúp không gợi ý rằng chỉ sửa thời gian là đủ. Đề chưa quyết định khi phát hiện trùng sẽ hủy ngay hay giữ lời mời đến hạn, cách trả chỗ hoặc vị trí ưu tiên; ghi điểm cần trường kết luận thay vì tự chọn một phương án.
3. **Bài 3:** Đã biết lớp 01 trùng 60 phút, lớp 02 có thứ Tư và số chỗ quan sát là 2. Chưa đủ lịch lớp đích, lịch sinh viên, dữ liệu chỗ lúc thao tác, căn cứ chuyển và đồng ý; không được tự sửa 502 hoặc xác nhận lớp 02. Thông báo mẫu: “Lịch thực hành CSDL-261-01 trùng 09:00–10:00 thứ Ba với môn bạn đang đăng ký nên chưa thể xác nhận lớp này. Nhà trường đang kiểm tra phương án lớp 02 vào thứ Tư; sau khi có lịch đầy đủ và kiểm tra chỗ, bạn cần xác nhận lựa chọn trước khi xử lý tiếp.” Không yêu cầu hủy môn kia để giải quyết thay sinh viên.
4. **Bài 4:** Bốn tiêu chí mẫu:
   - **Given** D1 chưa có đồng ý và chưa đủ lịch, **When** chỉ mở phương án lớp 02, **Then** không tạo xác nhận, không giảm 2 chỗ quan sát và không đổi đối tượng của 502.
   - **Given** D2 đã đồng ý nhưng kiểm tra lại không đạt, **When** xử lý xác nhận, **Then** không phân bổ vượt sức chứa hoặc cho qua trùng, lưu kiểm tra mới và thông báo đúng lý do; đồng ý không thay thế điều kiện hợp lệ.
   - **Given** D3 đủ mọi căn cứ như đề thử, **When** xác nhận một chỗ cho SV0242, **Then** số còn của lớp đích từ 2 thành 1, chỉ một đăng ký tương ứng được xác nhận và liên kết yêu cầu gốc; quan hệ chờ lớp 01 được xử lý theo đúng quy tắc đã có thẩm quyền xác nhận, không tự giữ hai chỗ.
   - **Given** đúng kết quả xác nhận đó đã được xử lý, **When** nhận lại cùng định danh thao tác/thông báo, **Then** trả hoặc đối soát kết quả đã có, không giảm chỗ từ 1 thành 0 lần nữa và không tạo đăng ký thứ hai. Giữ định danh người học/lớp/kỳ, thao tác và yêu cầu liên quan, phiên bản lịch, căn cứ chương trình, nội dung đồng ý, kết quả kiểm tra, thời điểm và người/quy trình xử lý. Chính sách chưa rõ về hết lời mời lớp cũ vẫn phải được giải quyết riêng, không suy từ kết quả gửi thông báo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đứng đầu hàng chờ chưa phải là có quyền học chính thức?
2. Vì sao một kiểm tra lịch lúc vào hàng chờ không dùng được vô thời hạn?
3. Phân biệt “không có xung đột với hai khoảng thứ Ba đã biết” và “không trùng toàn bộ lịch” của lớp 02.
4. CT2024 và CT2025 tác động khác nhau thế nào đến việc kiểm chứng HP101 trong ca này?
5. Khi phát hiện trùng, điều gì đã biết chắc và điều gì không được tự suy về ưu tiên/giữ chỗ?
6. Vì sao phải giữ yêu cầu 502 và phiên bản phương án mà SV0242 đã đồng ý khi chuyển lớp?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hàng chờ xác định thứ tự được xét; lời mời vẫn có thời hạn và còn phải kiểm tra điều kiện. Chỉ đăng ký xác nhận hợp lệ mới tạo quyền học tương ứng, nên không lấy vị trí chờ hoặc lời mời để tăng số người đã được nhận.
2. Lịch, lần đăng ký khác và căn cứ học vụ có thể đổi trước khi nhận chỗ. Cần đối chiếu các thành phần hiện hành tại điểm quyết định và lưu phiên bản, không chỉ cờ “đã kiểm tra”.
3. Khác thứ chứng minh không giao với hai khoảng cụ thể của thứ Ba. Chưa có giờ, tuần học, thành phần khác của lớp 02 và toàn bộ lịch SV0242 thì chưa thể kết luận không trùng; thiếu dữ liệu không phải bằng chứng đạt.
4. SV0241 thuộc CT2024 yêu cầu đạt HP101; SV0242 thuộc CT2025 chấp nhận tương đương đã phê duyệt. Kiểm chứng đúng căn cứ của mỗi chương trình, không bắt SV0242 dùng điều kiện của SV0241 hoặc tự gán mốc hiệu lực từ ca B độc lập.
5. Đã biết chắc không xác nhận lớp đang trùng. Chưa biết trường hủy hay giữ lời mời, trả chỗ khi nào, giữ thứ tự hay mời người kế tiếp thế nào; các nội dung này cần quy tắc có thẩm quyền, không suy từ giao thời gian 60 phút.
6. Yêu cầu gốc giải thích sinh viên đã chọn/chờ lớp nào và vì sao bị chặn. Phiên bản phương án cùng đồng ý giải thích việc nhận lớp đích dựa trên lựa chọn nào; giữ hai quan hệ giúp phát hiện chuyển nhầm lớp, dùng đồng ý cũ hoặc ghi trùng đăng ký.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định ca C độc lập, Trường Minh Sơn, HV-2026.1, kỳ 2026-1 và UTC+7.
- [ ] Gắn SV0242 với CT2025 và đúng căn cứ công nhận tương đương HP101 có hiệu lực khi xét.
- [ ] Đối soát chuỗi 39 → 40 → 39 xác nhận lớp 01 và giữ riêng lời mời/giữ chỗ.
- [ ] Kiểm tra cả lý thuyết, thực hành và các thành phần bắt buộc có dữ liệu áp dụng.
- [ ] Tái tính được phần giao thứ Ba 09:00–10:00, đúng 60 phút, và chặn xác nhận lớp 01.
- [ ] Kiểm tra mốc nhận trước 10:30, không coi 10:30 là còn hạn hoặc tự gia hạn sang lớp khác.
- [ ] Nhận diện đủ dữ liệu còn thiếu của lớp 02, không suy toàn bộ lịch từ một nhãn thứ Tư.
- [ ] Gắn đồng ý với đúng sinh viên, lớp đích và lịch/phương án đã cung cấp; không tự hủy môn gây trùng.
- [ ] Kiểm tra chỗ thực tế và điều kiện hiện hành ngay trước xác nhận theo cơ chế của trường.
- [ ] Không tự gán bảo lưu ưu tiên, thu hồi lời mời hoặc giữ đồng thời hai chỗ khi chưa có quy tắc.
- [ ] Giữ yêu cầu 502, liên kết chuyển/đăng ký, kết quả từng lần kiểm tra và kiểm soát tác động lặp.
- [ ] Thông báo và quyền xem dữ liệu đủ giải thích lý do, không lộ hồ sơ học tập ngoài phạm vi xử lý.

## 9. Kết luận

Danh sách chờ xác định thứ tự được xét chỗ, không thay thế việc kiểm tra điều kiện tại thời điểm nhận chỗ. Với SV0242, lịch thực hành thứ Ba tạo xung đột 60 phút nên **không xác nhận CSDL-261-01**. Lớp 02 là phương án tiếp theo để kiểm tra, cung cấp thông tin và xin đồng ý; chỉ khi đủ điều kiện hiện hành và còn chỗ mới có thể xác nhận theo quy tắc của Trường Minh Sơn.

Điểm cốt lõi của phân tích nghiệp vụ ở đây là giữ đúng ranh giới giữa **ưu tiên hàng chờ, lời mời có hạn, tính hợp lệ học vụ và lựa chọn của sinh viên**, đồng thời gắn mọi quyết định với đúng cơ sở đào tạo và phiên bản chính sách.

## Tài liệu tham khảo

Các dữ kiện Minh Sơn và HV-2026.1 là giả lập. Nguồn dưới đây dùng đối chiếu khung đào tạo và mô hình dữ liệu; khi triển khai phải kiểm tra hiệu lực, chuyển tiếp và quy chế của đúng cơ sở, chương trình, khóa. Không nguồn nào ở đây tự xác lập thời hạn 30 phút hoặc quyền chuyển ưu tiên cho ca C.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đào tạo, đăng ký và trách nhiệm cụ thể hóa quy tắc tại cơ sở để phân biệt điều kiện học vụ với thao tác nhận chỗ; đối chiếu văn bản đầy đủ và quy chế áp dụng trước khi vận hành. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cấu trúc và căn cứ chương trình để gắn điều kiện HP101 với đúng chương trình/khóa, không lấy phiên bản khác làm điều kiện chung cho mọi sinh viên. [Trang văn bản chính thức](https://vanban.chinhphu.vn/?docid=203478&pageid=27160).
3. **1EdTech, OneRoster 1.2 Standard.** Tra mô hình và trao đổi dữ liệu về học phần, lớp, người học và đăng ký để giữ các đối tượng tách biệt khi tích hợp; chuẩn chủ yếu phục vụ K–12, chỉ tham khảo mô hình, không thay quy chế đăng ký đại học Việt Nam hay quy tắc hàng chờ của Minh Sơn. [Đặc tả chính thức OneRoster 1.2](https://www.imsglobal.org/spec/oneroster/v1p2).

