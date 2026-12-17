# Chuyển nhóm thực hành và kiểm tra quan hệ lớp

> **Trọng tâm bài học:** Ra quyết định chuyển nhóm thực hành trên đúng lần đăng ký, quan hệ lớp, lịch và suất có thể cấp tại thời điểm thực hiện. **Nguyên tắc cốt lõi:** Chỉ kết thúc tư cách nhóm nguồn khi nhóm đích được nhận trọn vẹn theo chương trình của khóa, cơ sở và phiên bản chính sách áp dụng; nếu thất bại phải giữ nguyên quyền học hiện có.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, nhóm thực hành, lần đăng ký và lần thi trong một yêu cầu chuyển nhóm.
- Kiểm chứng tổ hợp lớp sau thay đổi bằng quan hệ ghép và chương trình áp dụng cho đúng khóa, cơ sở, phiên bản chính sách.
- Tính suất có thể cấp và xác định xung đột trên ngày/tuần học thực tế, kể cả chỗ giữ cho danh sách chờ.
- Xác định kết quả hợp lệ khi tranh suất cuối, gửi lặp hoặc có hai yêu cầu dùng cùng nhóm nguồn.
- Lập bộ kết quả chuyển nhóm và tiêu chí nghiệm thu bảo toàn lịch sử học lại, điểm, lần thi và quyết định học vụ đã hiệu lực.

## 1. Bài toán không chỉ là đổi một mã nhóm

Một sinh viên đã đăng ký học phần có thể cần chuyển nhóm thực hành vì thay đổi lịch cá nhân, đổi ca học hoặc được điều chỉnh phân công. Trong hệ thống đào tạo, thao tác này thường giữ nguyên **lần đăng ký học phần**, nhưng thay đổi một thành phần lớp mà sinh viên phải tham gia.

Khó khăn nằm ở chỗ nhóm đích có thể còn chỗ nhưng không thuộc tổ hợp lớp được phép, học vào tuần bị trùng, dành cho một chương trình khác hoặc đã khóa thay đổi do bắt đầu đánh giá. Nếu giải phóng nhóm cũ trước rồi mới thử nhận nhóm mới, sinh viên còn có thể mất cả chỗ học đang có.

Bài học này tập trung vào:

- Xác định nhóm thực hành nào được đi cùng lớp học phần hiện tại.
- Kiểm tra lại điều kiện theo chương trình áp dụng cho khóa, kỳ học và chính sách của cơ sở đào tạo.
- Chuyển nhóm mà không tạo đăng ký kép, vượt sĩ số hoặc mất chỗ cũ khi thất bại.
- Xử lý lịch học, danh sách chờ và dữ liệu đánh giá có liên quan.

Các quy tắc minh họa bên dưới thuộc **Cơ sở đào tạo Minh Hải giả định**, không phải quy định chung của mọi trường. Khi áp dụng thực tế phải thay bằng chính sách đã được cơ sở đào tạo phê duyệt, đúng phạm vi và phiên bản.

## 2. Nhận diện đúng đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong bài toán | Có thay đổi khi chỉ chuyển nhóm thực hành? |
| --- | --- | --- |
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ Cơ sở dữ liệu, 3 tín chỉ | Không |
| Chương trình áp dụng cho khóa | Xác định học phần bắt buộc/tự chọn, tiên quyết và cấu trúc thành phần mà sinh viên phải hoàn thành | Không tự đổi |
| Kỳ học | Đợt tổ chức đào tạo mà lớp được mở, ví dụ HK1-2027 | Không |
| Lớp học phần | Đợt mở cụ thể của học phần trong kỳ, có tổ chức giảng dạy và quản lý danh sách người học | Thường không, nếu yêu cầu chỉ đổi nhóm |
| Nhóm thực hành | Thành phần thực hành có lịch, phòng, giảng viên, sức chứa và quan hệ với lớp học phần | Đổi từ nhóm nguồn sang nhóm đích |
| Lần đăng ký | Bản ghi sinh viên đăng ký một lớp học phần trong kỳ; có định danh và lịch sử riêng | Giữ nguyên định danh trong luồng chuyển nhóm nội bộ |
| Lần thi | Một lần tham gia đánh giá/thi, gắn với lần đăng ký theo mô hình của trường | Không tạo mới chỉ vì chuyển nhóm |

Có cơ sở đào tạo dùng từ “lớp học phần” cho từng thành phần lý thuyết, thực hành; nơi khác dùng nó cho tổ hợp chung rồi có nhóm con. Phân tích cần chốt ý nghĩa nghiệp vụ của thuật ngữ tại cơ sở đào tạo trước khi dùng mã dữ liệu.

Trong bài này, quy ước:

- **Lớp học phần** là đợt mở chung, ví dụ `DB101-L01`.
- **Nhóm thực hành** là thành phần thuộc hoặc được phép ghép với một hay nhiều lớp học phần, ví dụ `DB101-P02`.
- Mỗi lần đăng ký đang học có một lựa chọn nhóm thực hành hiệu lực, nếu cấu trúc học phần bắt buộc đúng một nhóm.

Không suy quan hệ chỉ từ tên mã. Hai nhóm cùng có tiền tố `DB101` chưa chứng minh chúng cùng kỳ, cùng chương trình hay được phép chuyển qua lại.

### Ví dụ phân biệt lần đăng ký và lần thi

Sinh viên SV101 từng học không đạt học phần DB101 ở HK2-2026 với lần đăng ký `ENR-OLD`. Nay sinh viên học lại ở HK1-2027 với lần đăng ký `ENR-NEW`, đang ở nhóm P01.

Chuyển P01 sang P02 trong HK1-2027 phải tác động đến `ENR-NEW`. Không được:

- Chuyển nhóm trên `ENR-OLD` chỉ vì cùng mã học phần.
- Tạo thêm một lần đăng ký mới để mô phỏng thay đổi nhóm.
- Sửa lần thi hoặc điểm của đợt học cũ.

## 3. Mô hình quan hệ lớp cần được thể hiện tường minh

### 3.1. Quan hệ một lớp có nhiều nhóm

Sơ đồ quan hệ minh họa cho các lớp mở trong cùng kỳ:

```mermaid
flowchart TD
    HP["Học phần DB101"] --> KY["Mở lớp trong HK1-2027"]
    KY --> L01["Lớp học phần L01"]
    KY --> L02["Lớp học phần L02"]
    L01 --> P01["Nhóm P01"]
    L01 --> P02["Nhóm dùng chung P02"]
    L02 --> P02
    L02 --> P03["Nhóm P03"]
    L01 --> P04["Nhóm P04 học tuần 6 đến 10"]
```

Các mũi tên lớp → nhóm biểu diễn **được phép ghép**, không biểu diễn sinh viên đã có tư cách thành viên. Nhóm dùng chung P02 chỉ có một sức chứa, dù nhận người từ hai lớp.

Một sinh viên ở L01 có thể chọn P01 hoặc P02 nếu đáp ứng các điều kiện còn lại. Nhóm của L02 không tự động là lựa chọn của L01.

### 3.2. Nhóm dùng chung và tổ hợp được phép

Một nhóm thực hành có thể phục vụ nhiều lớp học phần. Khi đó, nên có quan hệ được cấu hình rõ thay vì chỉ có một trường “lớp cha”.

| Lớp học phần | Nhóm thực hành | Phạm vi được phép |
| --- | --- | --- |
| L01 | P01 | Sinh viên chương trình CT-CNTT-K27 |
| L01 | P02 | Sinh viên chương trình CT-CNTT-K27 |
| L02 | P02 | Chỉ sinh viên CT-CNTT-K27, theo quan hệ ghép đã công bố |
| L02 | P03 | Sinh viên chương trình CT-CNTT-K27 |
| L01 | P04 | Sinh viên chương trình CT-CNTT-K27, lịch tuần 6–10 |

Sức chứa P02 là sức chứa dùng chung của nhóm, trừ khi trường còn đặt hạn mức theo lớp, chương trình hoặc đối tượng. Nếu P02 có 30 chỗ, không được hiểu L01 có riêng 30 chỗ và L02 cũng có riêng 30 chỗ.

Khi có cả hạn mức nhóm và hạn mức đối tượng, sinh viên phải thỏa **đồng thời** các hạn mức áp dụng. “Nhóm còn chỗ” chưa chắc đồng nghĩa “đối tượng này còn suất”.

### 3.3. Thành phần bắt buộc và tổ hợp khóa cùng nhau

Một học phần có thể gồm lý thuyết, thực hành và đồ án. Cần xác định:

- Mỗi loại thành phần phải chọn bao nhiêu nhóm?
- Có nhóm nào tùy chọn, không bắt buộc không?
- Nhóm thực hành có buộc ghép với một nhóm lý thuyết cụ thể không?
- Nếu đổi thực hành, có phải đổi cả nhóm thí nghiệm liên kết không?
- Có cho phép nhóm dùng chung giữa hai cơ sở, hai hình thức đào tạo hoặc hai ngôn ngữ giảng dạy không?

Ví dụ, tổ hợp được phép là `L01 + P01 + TN01` hoặc `L01 + P02 + TN02`. Chuyển riêng P01 sang P02 nhưng giữ TN01 sẽ tạo tổ hợp sai. Hệ thống phải yêu cầu chuyển cả bộ thành phần hoặc từ chối thao tác đơn lẻ, tùy chính sách.

Điều kiện cần kiểm tra là **tổ hợp sau thay đổi hợp lệ**, không phải từng nhóm riêng lẻ đều tồn tại.

## 4. Hồ sơ chính sách cho một quyết định chuyển nhóm

Quy định học vụ không nên bị lưu thành một điều kiện chung áp dụng cho toàn bộ cơ sở đào tạo và mọi khóa.

Một quyết định cần xác định được ít nhất:

| Nhóm dữ liệu | Nội dung cần biết |
| --- | --- |
| Cơ sở và phạm vi đào tạo | Cơ sở đào tạo nào, đơn vị quản lý nào, trình độ/hình thức nào |
| Chương trình | Mã và phiên bản chương trình áp dụng cho sinh viên/khóa |
| Kỳ học | Kỳ của lần đăng ký, lịch tuần học và mốc thời gian liên quan |
| Chính sách điều chỉnh đăng ký | Phiên bản, thời gian hiệu lực, hạn chuyển nhóm, điều kiện ngoại lệ |
| Quan hệ lớp | Phiên bản quan hệ tổ hợp đã công bố cho kỳ đó |
| Phân quyền | Ai được yêu cầu, ai được duyệt, ai được thực hiện ngoại lệ |
| Trạng thái học vụ | Đang học, bảo lưu, bị khóa đăng ký hay trạng thái khác theo trường |

### Chính sách dùng trong ví dụ

Toàn bộ ví dụ và bài tập trong bài dùng:

- Cơ sở đào tạo: **Minh Hải giả định**, mã `MH`.
- Chương trình: `CT-CNTT-K27-v1`, áp dụng cho khóa K27.
- Kỳ học: `HK1-2027`.
- Chính sách: `MH-ADD-DROP-v3`, phiên bản được chỉ định áp dụng cho kỳ HK1-2027.
- Quan hệ tổ hợp: `REL-HK1-2027-v2`.
- Thời gian giao dịch được xét theo múi giờ `Asia/Ho_Chi_Minh`.

Theo chính sách minh họa:

1. Sinh viên được tự chuyển nhóm đến hết 17:00 ngày 12/09/2027; các yêu cầu trong bài đều diễn ra trước hạn, trừ khi tình huống nói khác.
2. Mỗi lần đăng ký DB101 đang học phải có đúng một nhóm thực hành hiệu lực.
3. Chỉ cho phép tự chuyển trong cùng học phần, cùng kỳ và cùng lớp học phần hiện tại.
4. Không cho vượt sức chứa hoặc bỏ qua hàng chờ đã có quyền ưu tiên.
5. Không chấp nhận trùng lịch bắt buộc trên các tuần có giao nhau.
6. Một nhóm đã khóa chuyển do đánh giá thực hành không được đổi bằng luồng tự phục vụ.
7. Sau hạn, hồ sơ cần được đơn vị có thẩm quyền duyệt theo diện ngoại lệ; việc duyệt không mặc nhiên miễn mọi điều kiện còn lại.
8. Nếu chỉ đổi nhóm nội bộ DB101 thì không đổi số tín chỉ và mức học phí trong ví dụ.

Quy tắc số 3 và số 8 là lựa chọn của cơ sở giả định. Ở một trường khác, chuyển nhóm có thể kéo theo chuyển lớp học phần hoặc phát sinh chênh lệch học phí. Khi đó cần luồng phù hợp với chính sách của trường, không sao chép mặc định từ bài này.

## 5. Bộ điều kiện phải kiểm tra

### 5.1. Xác định đúng lần đăng ký nguồn

Cần tìm đúng lần đăng ký đang hiệu lực của sinh viên, không chỉ tra theo sinh viên và mã học phần.

Kiểm tra:

- Lần đăng ký thuộc sinh viên đang yêu cầu.
- Lần đăng ký thuộc kỳ và lớp học phần cần điều chỉnh.
- Trạng thái cho phép chuyển nhóm theo phiên bản chính sách áp dụng.
- Nhóm nguồn hiện tại đúng với nhóm mà yêu cầu đang muốn thay thế.
- Không có yêu cầu khác đã hoàn tất làm thay đổi lựa chọn nhóm kể từ lúc sinh viên mở màn hình.

Nếu sinh viên chọn nhóm đích cũng chính là nhóm hiện tại, có thể trả kết quả “Bạn đang ở nhóm này”. Không tạo lượt chuyển mới, không trừ hoặc cộng suất.

### 5.2. Kiểm tra quan hệ với lớp học phần

Nhóm đích phải:

- Được mở trong cùng kỳ và cho đúng học phần/thành phần.
- Có quan hệ ghép hợp lệ với lớp học phần hiện tại.
- Đáp ứng phạm vi chương trình, khóa, cơ sở, hình thức và ngôn ngữ nếu có.
- Đang mở cho điều chỉnh, không bị hủy hoặc khóa nhận người.
- Tạo thành tổ hợp thành phần hợp lệ sau thay đổi.

Trong ví dụ, sinh viên L01 không được chuyển sang nhóm chỉ phục vụ L02, dù nhóm đó còn trống. Nếu muốn sang cả L02, đó là yêu cầu chuyển lớp học phần, phải kiểm tra và xử lý như một thay đổi rộng hơn.

### 5.3. Kiểm tra chương trình và điều kiện học vụ

Chuyển nhóm nội bộ không mặc nhiên biến thành một lần đăng ký học phần mới. Tuy nhiên, hệ thống vẫn phải bảo đảm yêu cầu không làm hợp thức hóa một lần đăng ký đã mất hiệu lực.

Cần phân biệt:

- **Điều kiện tiếp nhận ban đầu** của lần đăng ký.
- **Điều kiện tiếp tục hiệu lực** mà chính sách yêu cầu kiểm tra lại lúc chuyển nhóm.
- **Ngoại lệ đã được phê duyệt** và còn hiệu lực.

Ví dụ, theo chương trình CT-CNTT-K27-v1, DB101 cần học phần tiên quyết PR101. Nếu kết quả PR101 đang phúc khảo, không được tự coi sinh viên đã đạt chỉ vì đang có yêu cầu phúc khảo. Nếu có quyết định công nhận tín chỉ PR101 đã hiệu lực và được chương trình chấp nhận, dùng quyết định đó làm chứng cứ thỏa điều kiện.

Không tự lấy chương trình mới nhất thay cho chương trình áp dụng cho khóa. Nếu sinh viên có lần đăng ký được phép học nhờ ngoại lệ học vụ, việc chuyển nhóm cần xử lý theo phạm vi của ngoại lệ, không âm thầm xóa nó hoặc mở rộng nó.

### 5.4. Kiểm tra lịch sau thay đổi

Tạo tập lịch dự kiến bằng cách:

1. Lấy các buổi học bắt buộc còn lại của lần đăng ký và các học phần khác.
2. Loại lịch nhóm nguồn chỉ tại thành phần thực sự được thay thế.
3. Thêm lịch nhóm đích và các thành phần phải chuyển kèm.
4. So sánh trên các ngày/tuần có hiệu lực.

Không so lịch mới với toàn bộ lịch cũ mà quên loại phần bị thay thế. Cách đó có thể báo “trùng với chính nhóm cũ” dù chuyển nhóm là hợp lệ.

Hai buổi học trùng trong mô hình khoảng thời gian `[bắt đầu, kết thúc)` khi:

```text
có ít nhất một ngày học thực tế chung
VÀ bắt_đầu_A < kết_thúc_B
VÀ bắt_đầu_B < kết_thúc_A
```

Cần dùng tuần học, ngày học bù, ngày nghỉ và phiên bản lịch đã công bố. Cùng “thứ Ba, 13:00–15:00” nhưng một lớp chỉ học tuần 1–5 và lớp kia chỉ học tuần 6–10 thì không có giao lịch ở các tuần đó.

Hai buổi liền nhau lúc 15:00 không giao nhau theo công thức trên. Nhưng nếu trường yêu cầu thời gian di chuyển giữa hai cơ sở, phải kiểm tra thêm quy tắc di chuyển. Không đồng nhất “không giao giờ” với “có thể tham gia đầy đủ”.

Với kỳ đã công bố lịch thi, kiểm tra xem chuyển nhóm có làm thay đổi ca đánh giá hoặc nghĩa vụ dự thi không. Nếu lịch thi được xác định độc lập với nhóm thực hành thì giữ nguyên; nếu phụ thuộc nhóm, phải kiểm tra và điều chỉnh có kiểm soát theo quy chế của trường.

### 5.5. Kiểm tra sức chứa và danh sách chờ

Cần biết “chỗ trống” được tính thế nào. Theo ví dụ MH:

```text
chỗ có thể cấp mới
= sức chứa nhóm
- số thành viên hiệu lực
- số chỗ đang được giữ hợp lệ chưa trở thành thành viên
```

Một chỗ được giữ cho người ở danh sách chờ không đồng thời là thành viên hiệu lực. Mô hình dữ liệu phải tránh trừ hai lần cùng một chỗ.

Số chỗ hiển thị trên màn hình chỉ là thông tin tham khảo. Quyết định cấp suất phải kiểm tra lại lúc thực hiện chuyển. Đồng thời cần xét:

- Hạn mức con cho đối tượng của sinh viên, nếu có.
- Chỗ đã được giữ cho người khác.
- Thứ tự và quyền ưu tiên danh sách chờ.
- Trạng thái đủ điều kiện của người được đề nghị nhận chỗ.

Sinh viên đang ở P01 có thể vào danh sách chờ P02 nếu chính sách cho phép. Vào hàng chờ **không phải đã chuyển nhóm**. Theo chính sách ví dụ, sinh viên vẫn ở P01 cho đến khi nhận được suất P02 và toàn bộ điều kiện chuyển đạt tại thời điểm thực hiện.

## 6. Luồng chuyển nhóm nội bộ an toàn

### 6.1. Từ xem lựa chọn đến hoàn tất

| Bước | Hành vi nghiệp vụ | Kết quả cần thể hiện |
| --- | --- | --- |
| 1. Chọn lần đăng ký | Sinh viên mở DB101 của HK1-2027 | Hiện lớp học phần, nhóm hiện tại, chương trình áp dụng |
| 2. Xem nhóm được phép | Lấy nhóm theo quan hệ và phạm vi áp dụng | Không gợi ý nhóm sai quan hệ như một lựa chọn hợp lệ |
| 3. Xem ảnh hưởng | Hiện lịch mới, chỗ còn, học phí nếu thay đổi và điều kiện cần lưu ý | Sinh viên biết mình đổi gì |
| 4. Gửi yêu cầu | Gắn nhóm nguồn dự kiến, nhóm đích và mã yêu cầu duy nhất | Có thể nhận diện yêu cầu lặp |
| 5. Kiểm tra lại | Dùng dữ liệu hiệu lực lúc thực hiện | Phát hiện đổi lịch, hết chỗ, thay đổi trạng thái |
| 6. Hoàn tất nguyên khối | Nhận chỗ đích và kết thúc tư cách nhóm nguồn trong cùng quyết định | Không có trạng thái cuối “mất cả hai nhóm” |
| 7. Ghi nhận kết quả | Cập nhật lịch, danh sách lớp và dấu vết chuyển | Các bên tra được nhóm hiệu lực |

“Nguyên khối” ở đây là yêu cầu nghiệp vụ: việc chuyển hoặc thành công trọn vẹn, hoặc giữ nguyên đăng ký trước đó. Cách thực hiện kỹ thuật có thể khác nhau, nhưng không được để một lỗi nhận nhóm đích làm sinh viên mất chỗ nguồn.

### 6.2. Những điều phải đúng sau khi thành công

Với học phần bắt buộc một nhóm thực hành theo MH-ADD-DROP-v3:

- Vẫn là cùng lần đăng ký, học phần, kỳ và lớp học phần.
- Chỉ có một tư cách nhóm thực hành hiệu lực: nhóm đích.
- Tư cách nhóm nguồn đã kết thúc, không bị xóa khỏi lịch sử.
- Nhóm đích không vượt sức chứa và không chiếm suất đã giữ cho người khác.
- Tổ hợp lớp và lịch dự kiến đáp ứng quy tắc áp dụng.
- Yêu cầu được đánh dấu hoàn tất đúng một lần.
- Tác động học phí đúng theo chính sách; trong ví dụ là không thay đổi.

Nếu thất bại, nhóm nguồn và quyền học hiện có phải giữ nguyên. Một bản ghi yêu cầu thất bại không được tính vào sĩ số nhóm đích.

### 6.3. Tranh suất cuối

Giả sử P02 chỉ còn một suất thực sự có thể cấp. SV101 ở P01 và SV102 ở P03 cùng gửi yêu cầu sang P02.

Không chấp nhận cách xử lý:

1. Cả hai cùng đọc thấy còn một suất.
2. Cả hai đều được nhận.
3. Sau đó mới phát hiện vượt sĩ số và chọn ngẫu nhiên người phải rời nhóm.

Yêu cầu đúng:

- Hai quyết định cấp chỗ phải được phân xử trên trạng thái nhất quán.
- Chỉ một yêu cầu được nhận suất cuối.
- Người không nhận được suất vẫn ở nhóm nguồn.
- Người chưa được nhận chỉ vào danh sách chờ khi đã chọn hoặc chính sách cho phép rõ ràng.
- Không dùng việc gửi thông báo nhanh hơn làm tiêu chí xác định ai đã chuyển thành công.

Nếu nhóm đích có hàng chờ đang có quyền ưu tiên, chỗ vừa trống phải được xử lý theo hàng chờ trước. Sinh viên ngoài hàng chờ không được “chen” nhờ mở màn hình đúng thời điểm.

### 6.4. Hai yêu cầu từ cùng một sinh viên

SV101 mở hai tab:

- Tab A: P01 → P02.
- Tab B: P01 → P04.

Nếu A hoàn tất trước, B không còn được thực hiện với giả định “nguồn hiện tại là P01”. Hệ thống phải trả trạng thái đã thay đổi và cho người học xem lại lựa chọn đang hiệu lực. Không tự biến B thành P02 → P04, vì đó không phải thay đổi sinh viên vừa xác nhận.

Khi người dùng nhấn lại hoặc mất mạng rồi gửi lại **cùng mã yêu cầu**, trả kết quả đã biết của yêu cầu đó. Không tạo thêm lịch sử chuyển, không giữ chỗ hai lần và không phát sinh thêm khoản thu.

## 7. Lịch sử nhóm, điểm và lần thi

### 7.1. Lưu lịch sử thay vì viết đè

Dữ liệu tối thiểu có thể được biểu diễn như sau:

| Trường | Ví dụ |
| --- | --- |
| Mã yêu cầu | TRF-2027-001 |
| Lần đăng ký | ENR-NEW |
| Nhóm nguồn → nhóm đích | P01 → P02 |
| Thời điểm yêu cầu và thực hiện | Hai thời điểm riêng, kèm múi giờ |
| Người yêu cầu/người thực hiện | SV101 / hệ thống, hoặc cán bộ có thẩm quyền |
| Kết quả | Thành công, từ chối, chờ phê duyệt hoặc chờ suất |
| Chính sách và quan hệ áp dụng | MH-ADD-DROP-v3, REL-HK1-2027-v2 |
| Căn cứ ngoại lệ | Mã quyết định nếu có |
| Thời điểm hiệu lực tư cách nhóm | Kết thúc nguồn, bắt đầu đích |

Có thể lưu thêm phiên bản lịch, kết quả kiểm tra và lý do nghiệp vụ để giải thích quyết định. Chỉ lưu dữ liệu cần thiết; không dùng lý do chuyển nhóm để thu thập thông tin cá nhân nhạy cảm không liên quan.

### 7.2. Không chuyển điểm theo tên nhóm một cách máy móc

Trước khi cho đổi nhóm đã học một thời gian, cần biết điểm và chuyên cần gắn vào đâu:

- Gắn với lần đăng ký học phần hay tư cách nhóm?
- Có cùng cấu trúc đánh giá và trọng số không?
- Người chấm nhóm nguồn đã xác nhận điểm chưa?
- Nhóm đích có buổi đánh giá bắt buộc sinh viên đã bỏ lỡ không?
- Có hồ sơ phúc khảo đang xử lý trên phần đánh giá liên quan không?

Theo chính sách MH trong ví dụ, nhóm đã khóa vì đánh giá không cho tự chuyển. Hồ sơ ngoại lệ phải có quyết định về việc công nhận hoạt động đã hoàn thành, trách nhiệm tiếp tục đánh giá và người duyệt.

Không xóa điểm nguồn để làm dữ liệu nhóm đích “sạch”. Không sao chép điểm vào một cột khác rồi làm thay đổi kết quả học phần mà không có căn cứ học vụ.

### 7.3. Tách chuyển nhóm khỏi sửa lần thi

Nếu sinh viên đã được lập danh sách thi hoặc có lần thi, cần xác định chuyển nhóm có tác động đến danh sách đó theo quy định cụ thể không.

- Thi chung toàn học phần, không phụ thuộc nhóm: chuyển nhóm có thể không làm thay đổi lần thi.
- Đánh giá thực hành theo nhóm/ca: có thể cần điều chỉnh phân công hoặc tạo yêu cầu riêng.
- Đã dự thi hoặc đang phúc khảo: không đổi danh tính lần thi, đáp án, điểm hay lịch sử chỉ vì tư cách nhóm thay đổi.

Chuyển nhóm không phải một cách lách điều kiện học lại, số lần thi hoặc trạng thái phúc khảo. Các trạng thái đó cần được giữ riêng và chỉ thay đổi bằng nghiệp vụ tương ứng.

## 8. Danh sách chờ chuyển nhóm

Một hàng chờ cần chỉ rõ người học đang chờ **chuyển từ đâu đến đâu**, thay vì chỉ có mã sinh viên và nhóm đích.

Ví dụ:

```text
Yêu cầu: WAIT-031
Sinh viên: SV103
Lần đăng ký: ENR-103
Nguồn dự kiến: L01/P01
Đích: L01/P02
Trạng thái: Đang chờ
Chính sách: MH-ADD-DROP-v3
```

Các trạng thái có thể dùng:

| Trạng thái | Ý nghĩa | Nhóm nguồn còn hiệu lực? |
| --- | --- | --- |
| Đang chờ | Chưa được cấp suất đích | Có |
| Được đề nghị nhận suất | Có chỗ giữ tạm theo thời hạn được công bố | Có, theo chính sách ví dụ |
| Đã chuyển | Người học chấp nhận và điều kiện được kiểm tra lại đều đạt | Không |
| Hết hạn đề nghị | Không nhận suất trong thời hạn quy định | Có |
| Không còn đủ điều kiện | Không còn nguồn hợp lệ, trùng lịch mới hoặc vi phạm điều kiện khác | Không suy ra; phải xem trạng thái nguồn thực tế |
| Đã hủy yêu cầu chờ | Người học hoặc người có quyền hủy | Không bị thay đổi chỉ bởi việc hủy chờ |

Khi có suất, không dùng lại kết quả kiểm tra từ lúc vào hàng chờ. Có thể đã xảy ra:

- Sinh viên chuyển sang một nhóm nguồn khác.
- Một lớp khác đổi lịch gây trùng.
- Lần đăng ký bị hủy hoặc sinh viên bảo lưu.
- Đã quá hạn được phép chuyển.
- Nhóm đích khóa do đánh giá.
- Quan hệ lớp được cập nhật theo quyết định có hiệu lực.

Khi một người từ chối hoặc hết hạn, chỗ được trả về cơ chế phân phối của nhóm. Không tự chọn người tiếp theo bằng thứ tự hiển thị giao diện; dùng đúng quy tắc hàng chờ của cơ sở đào tạo.

Không hứa chắc “đứng đầu là sẽ vào được”. Đứng đầu tạo quyền được xem xét/nhận đề nghị theo chính sách, vẫn cần thỏa điều kiện khi chuyển.

## 9. Bảng quyết định minh họa

Bảng dưới dùng MH-ADD-DROP-v3 và giả định các điều kiện không nêu đều đạt.

| Tình huống | Kết quả | Tác động lên nhóm nguồn |
| --- | --- | --- |
| Nhóm đích đúng quan hệ, có suất, không trùng lịch, còn hạn | Chuyển thành công | Kết thúc tư cách nguồn sau khi quyết định thành công |
| Nhóm đích chỉ liên kết với lớp học phần khác | Từ chối chuyển nhóm nội bộ | Giữ nguyên |
| Nhóm đầy, người học chưa chọn vào hàng chờ | Báo hết suất | Giữ nguyên |
| Nhóm đầy, người học chọn hàng chờ hợp lệ | Tạo yêu cầu chờ, chưa chuyển | Giữ nguyên |
| Còn chỗ vật lý nhưng đã giữ cho người ưu tiên trong hàng chờ | Không cấp chỗ đó cho người ngoài | Giữ nguyên |
| Nhóm đích trùng lịch bắt buộc trong các tuần giao nhau | Từ chối, chỉ rõ buổi xung đột | Giữ nguyên |
| Hai buổi cùng giờ nhưng không có ngày/tuần học chung | Không từ chối vì lý do trùng giờ đó | Chỉ đổi nếu các điều kiện khác đạt |
| Đã hết hạn tự phục vụ | Không chuyển trực tiếp; có thể lập hồ sơ ngoại lệ | Giữ nguyên trong lúc chờ |
| Nhóm khóa vì đã bắt đầu đánh giá | Từ chối luồng tự phục vụ | Giữ nguyên |
| Mã yêu cầu đã hoàn tất trước đó | Trả lại kết quả cũ | Không thay đổi thêm |
| Nhóm nguồn thực tế khác với nguồn trong yêu cầu | Yêu cầu xem lại trạng thái | Giữ nguyên nhóm hiện tại |
| Quyết định công nhận tín chỉ đã làm lần đăng ký không còn được duy trì | Không thực hiện như chuyển nhóm thông thường | Xử lý theo trạng thái học vụ đã hiệu lực |

Từ chối nên trả một lý do cụ thể có thể hiểu được. “Không hợp lệ” không giúp sinh viên biết cần chọn nhóm khác, kiểm tra lịch hay liên hệ đơn vị nào.

Ví dụ thông báo:

> Nhóm P03 không được ghép với lớp L01 trong HK1-2027. Lần đăng ký và nhóm P01 của bạn vẫn giữ nguyên.

Hoặc:

> Nhóm P02 vừa hết suất. Bạn vẫn ở P01. Bạn có thể chọn vào danh sách chờ nếu còn đủ điều kiện theo quy định.

Không hiển thị danh tính người vừa nhận suất cuối cho người bị từ chối.

## Sản phẩm mẫu: hồ sơ chuyển nhóm hoàn chỉnh

### Bối cảnh và đầu vào

Tại cơ sở MH, SV101 có lần đăng ký `ENR-101` của DB101, 3 tín chỉ, lớp L01, kỳ HK1-2027, chương trình `CT-CNTT-K27-v1`. Áp dụng `MH-ADD-DROP-v3` và `REL-HK1-2027-v2`. Ngày 09/09/2027 lúc 10:00, múi giờ Asia/Ho_Chi_Minh, sinh viên xác nhận yêu cầu `TRF-101-04`: chuyển P01 → P04, giữ L01. Đây là dữ liệu giả định của riêng ca mẫu, không cộng dồn vào bài thực hành.

| Dữ kiện | Giá trị lúc kiểm tra để quyết định |
| --- | --- |
| Nhóm nguồn P01 | 28/30 thành viên, thứ Ba 08:00–10:00 tuần 1–10 |
| Nhóm đích P04 | 18/20 thành viên, không có chỗ giữ, thứ Ba 13:00–15:00 tuần 6–10 |
| Quan hệ ghép | L01 được chọn P01 hoặc P04; không có thành phần buộc chuyển kèm |
| Lịch ngoài DB101 | Lớp X thứ Ba 14:00–16:00 tuần 1–5; không có lịch khác xung đột |
| Điều kiện học vụ | ENR-101 hiệu lực, đủ tiên quyết theo chương trình K27, không bị khóa điều chỉnh |
| Đánh giá và ưu tiên | Chưa có điểm/lần thi cần điều chỉnh; hai nhóm chưa khóa; không có hàng chờ ưu tiên hoặc hạn mức con |

### Sản phẩm đầu ra: quyết định và bộ tiêu chí chấp nhận

Sinh viên xem lịch thay thế rồi gửi yêu cầu mang định danh lần đăng ký, nguồn dự kiến và đích. Khi xử lý, kiểm tra lại cho thấy còn hạn, P04 đúng quan hệ, có `20 - 18 - 0 = 2` suất cấp mới; P04 và lớp X không chung tuần học. Việc chuyển được hoàn tất trọn vẹn rồi mới cập nhật danh sách và gửi thông báo.

| Thành phần kết quả của TRF-101-04 | Giá trị hoàn chỉnh sau quyết định |
| --- | --- |
| Kết quả nghiệp vụ | Thành công; ENR-101 vẫn thuộc DB101/L01/HK1-2027 |
| Tư cách nhóm hiệu lực | P04; tư cách P01 kết thúc tại thời điểm hiệu lực của cùng quyết định |
| Sĩ số sau chuyển | P01: 27/30; P04: 19/20; không phát sinh chỗ giữ riêng từ ca này |
| Lịch của ENR-101 | Bỏ lịch thực hành P01, thêm lịch P04; giữ các thành phần khác và lớp X |
| Tín chỉ, học phí | 3 tín chỉ, học phí không đổi theo MH-ADD-DROP-v3 |
| Điểm, lần thi | Không tạo lần thi, không sửa kết quả học cũ; trong ca này chưa có đánh giá cần chuyển giao |
| Dấu vết kiểm chứng | Mã yêu cầu, ENR-101, P01 → P04, người yêu cầu, thời điểm yêu cầu/thực hiện/hiệu lực, hai phiên bản chính sách và quan hệ, kết quả kiểm tra |
| Thông báo người học | “Đã chuyển sang P04. Lần đăng ký ENR-101 vẫn thuộc L01; lịch thực hành mới áp dụng tuần 6–10.” |

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả nghiệm thu |
| --- | --- | --- | --- |
| AC1 | Toàn bộ dữ kiện ca mẫu còn hiệu lực | Xử lý TRF-101-04 lần đầu | Thu được đầy đủ kết quả ở bảng trên; chỉ một nhóm thực hành hiệu lực |
| AC2 | TRF-101-04 đã thành công nhưng sinh viên chưa nhận thông báo | Sinh viên gửi lại đúng mã và nội dung yêu cầu | Trả kết quả thành công cũ; P01 vẫn 27, P04 vẫn 19; không thêm lượt chuyển hay khoản thu |
| AC3 | Tình huống độc lập: P04 có 20/20 thành viên trước khi cấp suất; nguồn vẫn P01 | Xác nhận yêu cầu mới sang P04 | Không chuyển, không tự đưa vào hàng chờ; P01 vẫn có 28 thành viên và ENR-101 vẫn ở P01 |
| AC4 | Tình huống độc lập: một yêu cầu khác đã đổi nguồn của ENR-101 trước khi yêu cầu này được xét | Yêu cầu vẫn ghi nguồn P01 | Báo nguồn đã thay đổi, giữ nhóm hiện tại thực tế; không tự diễn giải thành chuyển từ nguồn mới |

### Ba lựa chọn thiết kế và cách xử lý biên

1. **Dùng ENR-101 thay vì chỉ mã DB101:** Cùng học phần có thể xuất hiện trong lần học lại; quyết định chỉ điều chỉnh đăng ký hiện hành, không chạm lần học hay lần thi cũ.
2. **Kiểm tra lịch theo tuần sau khi thay thế:** P04 giao giờ với X nhưng không giao tuần, nên không từ chối sai. Bỏ đúng lịch P01, không bỏ cả lịch lý thuyết L01.
3. **Cấp đích và kết thúc nguồn trong một quyết định trọn vẹn:** Bảo toàn quyền học khi nhận đích thất bại; kết quả gửi lặp dựa trên mã yêu cầu để không trừ nguồn hai lần.

AC3 và AC4 là hai nhánh biên phải kiểm tra trên trạng thái lúc thực hiện, không dựa vào màn hình đã xem. Nếu thông báo thất bại sau AC1, chỉ gửi lại thông báo hoặc cho tra kết quả; không đảo ngược tư cách P04 đã có hiệu lực.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Cho chọn nhóm vì cùng tiền tố DB101 | Tên mã không chứng minh cùng kỳ hay quan hệ ghép; L01 có thể bị gắn nhầm P03 của L02 | Sai: so mã học phần là đủ → Đúng: kiểm tra cùng kỳ, thành phần, quan hệ REL và phạm vi chương trình |
| Sửa đăng ký học cũ khi sinh viên học lại | Tra theo sinh viên + học phần không phân biệt các lần học; lịch sử ENR-OLD bị thay đổi | Gắn yêu cầu vào định danh ENR-NEW, kiểm tra chủ sở hữu, kỳ và nguồn hiện tại trước khi quyết định |
| Báo trùng chỉ vì cùng thứ và giờ | Bỏ qua tuần học hoặc chưa loại lịch nhóm nguồn; từ chối nhầm P04 so với lớp X | Dựng lịch sau thay thế, so ngày thực học và khoảng giờ; P04 tuần 6–10 không giao X tuần 1–5 |
| Tính chỗ trống bằng sức chứa trừ thành viên mà bỏ chỗ giữ | Chiếm suất người trong hàng chờ hoặc vượt hạn mức đối tượng | Trừ chỗ giữ hợp lệ chưa tính vào thành viên, xét quyền ưu tiên và hạn mức; 30 - 29 - 1 = 0 suất cấp mới |
| Nhả P01 trước khi xác nhận nhận được P04 | Nhận đích có thể thất bại vì suất cuối đã được cấp; sinh viên mất nhóm đang học | Quyết định thành công trọn vẹn hoặc giữ nguyên nguồn; kiểm chứng cả trạng thái tư cách và sĩ số khi thất bại |
| Dùng kết quả kiểm tra cũ khi đến lượt chờ hoặc xét yêu cầu ở tab thứ hai | Lịch, nguồn, trạng thái hoặc chính sách có thể đã đổi; sự đồng ý của sinh viên bị diễn giải sai | Kiểm tra lại điều kiện và nguồn dự kiến; nếu nguồn đổi phải yêu cầu xem lại, không tự chuyển tiếp từ nhóm mới |
| Chuyển điểm hoặc sửa lần thi chỉ vì đổi tên nhóm | Điểm, phúc khảo và lần thi có định danh, thẩm quyền riêng; mất chứng cứ học tập | Giữ lịch sử; xác định phạm vi chuyển giao đánh giá theo quyết định học vụ, không tạo/xóa lần thi bằng luồng đổi nhóm |

## Bài thực hành

### Dữ kiện chung

Dùng cơ sở MH, chương trình CT-CNTT-K27-v1, kỳ HK1-2027, chính sách MH-ADD-DROP-v3 và quan hệ REL-HK1-2027-v2 đã nêu.

Học phần DB101 có 3 tín chỉ, yêu cầu một nhóm thực hành, các nhóm có cùng cấu trúc đánh giá. Các lần đăng ký trong bài đều đang hiệu lực, đủ điều kiện học vụ, chưa có điểm thực hành và chưa có lần thi cần điều chỉnh. Chỉ đổi nhóm nội bộ không đổi học phí.

Các lịch sau là lịch đã công bố, không có ngày nghỉ hoặc học bù phát sinh trong các tuần xét:

| Nhóm | Lớp được phép ghép | Lịch thực hành | Sức chứa | Thành viên hiệu lực | Chỗ giữ chưa thành thành viên |
| --- | --- | --- | ---: | ---: | ---: |
| P01 | L01 | Thứ Ba 08:00–10:00, tuần 1–10 | 30 | 28 | 0 |
| P02 | L01, L02 | Thứ Ba 13:00–15:00, tuần 1–10 | 30 | 29 | 0 |
| P03 | L02 | Thứ Tư 13:00–15:00, tuần 1–10 | 24 | 20 | 0 |
| P04 | L01 | Thứ Ba 13:00–15:00, tuần 6–10 | 20 | 18 | 0 |

P02 là nhóm dùng chung; 29 thành viên là tổng của tất cả lớp ghép. Không có hạn mức con. Các nhóm chưa khóa chuyển.

Sinh viên SV101 có lần đăng ký ENR-101 ở L01/P01. Ngoài DB101, sinh viên có lớp X:

- Thứ Ba 14:00–16:00, tuần 1–5.
- Không có lịch khác xung đột trong bài.

Mỗi câu bên dưới là một tình huống **độc lập**, bắt đầu lại từ dữ kiện chung, trừ khi câu đó nêu thay đổi. Không cộng dồn sĩ số giữa các câu.

### Đề bài độc lập

Bài 1–3 kiểm tra điều kiện cơ bản; bài 4–5 xử lý suất và ưu tiên; bài 6–7 xử lý thay đổi trạng thái. Mỗi bài cần trả kết luận, căn cứ và trạng thái nhóm/lần đăng ký sau quyết định; chỉ tính sĩ số khi đề yêu cầu hoặc dữ kiện đủ xác định.

1. SV101 xin chuyển P01 → P02. Còn một suất có đủ để cho chuyển không? Chỉ rõ căn cứ.
2. SV101 xin chuyển P01 → P03. Nhóm còn bốn suất và không trùng lịch. Có được chuyển bằng luồng nội bộ không?
3. SV101 xin chuyển P01 → P04. Cùng giờ với lớp X vào thứ Ba có bắt buộc từ chối không? Nếu chuyển thành công, sĩ số P01 và P04 là bao nhiêu?
4. Trong tình huống riêng, SV101 không học lớp X. SV102 cũng ở L01/P01 và không có lịch xung đột. Hai người đồng thời xin chuyển sang P02, đang có đúng một suất. Nêu các kết quả cuối hợp lệ và điều gì không được xảy ra.
5. P02 vẫn có 29 thành viên nhưng một chỗ đã được giữ hợp lệ cho người đứng đầu danh sách chờ. SV101 không học lớp X và chưa vào hàng chờ. Có được lấy “30 - 29 = 1” để cho chuyển không?
6. SV101 đã vào hàng chờ P02 khi chưa có lớp X. Sau đó lớp X được công bố theo lịch dữ kiện chung. Khi đến lượt, hệ thống có được tự chuyển dựa vào kết quả kiểm tra cũ không?
7. Trong tình huống riêng, SV101 không học lớp X. Yêu cầu TRF-A ở tab A đã chuyển ENR-101 từ P01 sang P04 thành công; mọi điều kiện khác của P02 đều đạt, suất và quan hệ không đổi. Tab B gửi TRF-B vẫn ghi nguồn P01, đích P02. Hệ thống có được tự chuyển tiếp P04 → P02 không? Viết ba tiêu chí Given–When–Then cho: xử lý TRF-B với nguồn cũ, gửi lại nguyên TRF-A và sinh viên xem trạng thái mới rồi xác nhận yêu cầu mới TRF-C từ P04 sang P02. Chỉ rõ nhóm hiệu lực và sĩ số sau từng quyết định.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

**Câu 1:** Không. P02 học thứ Ba 13:00–15:00 tuần 1–10, lớp X học 14:00–16:00 tuần 1–5. Hai lớp giao nhau 14:00–15:00 vào các tuần 1–5. Sĩ số P01 vẫn là 28, P02 vẫn là 29.

**Câu 2:** Không theo luồng chuyển nhóm nội bộ của MH-ADD-DROP-v3. P03 chỉ được ghép với L02, trong khi ENR-101 thuộc L01. Còn chỗ và không trùng lịch không thay thế điều kiện quan hệ lớp. ENR-101 vẫn ở L01/P01; sĩ số P01 và P03 không đổi.

**Câu 3:** Không có xung đột với lớp X vì P04 học tuần 6–10, lớp X học tuần 1–5. Theo toàn bộ giả định đã cho, có thể chuyển. P01 từ 28 xuống 27, P04 từ 18 lên 19; ENR-101 vẫn thuộc L01 và vẫn là 3 tín chỉ.

**Câu 4:** Chỉ một trong hai sinh viên được nhận suất P02. Không đủ dữ kiện để chỉ định người thắng nếu chưa biết cơ chế phân xử yêu cầu đồng thời của cơ sở. Kết quả cuối: P02 có 30 thành viên, P01 có 27 thành viên; người không nhận được suất vẫn ở P01. Không được có 31 người ở P02 hoặc làm người thua mất chỗ nguồn.

**Câu 5:** Không. Chỗ có thể cấp mới là `30 - 29 - 1 = 0`. Suất giữ thuộc cơ chế hàng chờ, không phải chỗ trống cho người ngoài. SV101 vẫn ở P01.

**Câu 6:** Không. Phải kiểm tra lại lịch tại thời điểm thực hiện. Với lịch mới, P02 trùng lớp X trong tuần 1–5. Chưa có căn cứ chuyển thành công; ENR-101 vẫn ở L01/P01, không giải phóng chỗ nguồn chỉ vì đã đến lượt.

**Câu 7:** Không tự chuyển tiếp vì nguồn trong TRF-B không còn đúng. Sau TRF-A, P01 có 27 người, P04 có 19 người, P02 có 29 người. Ba tiêu chí mẫu:

| Given | When | Then |
| --- | --- | --- |
| ENR-101 đang ở P04 sau TRF-A | Xử lý TRF-B ghi nguồn P01 | Từ chối vì nguồn đã đổi; ENR-101 vẫn P04; sĩ số P01/P04/P02 giữ 27/19/29 |
| TRF-A đã thành công | Gửi lại nguyên mã và nội dung TRF-A | Trả kết quả thành công cũ, không chuyển lần nữa; ENR-101 vẫn P04; sĩ số giữ 27/19/29 |
| Sinh viên đã xem P04 và xác nhận TRF-C từ P04 sang P02; mọi điều kiện vẫn đạt | Xử lý TRF-C lần đầu | Chuyển thành công; ENR-101 ở P02; sĩ số P01/P04/P02 là 27/18/30 |

Hai trường hợp đầu không thay đổi trạng thái, nên trường hợp thứ ba bắt đầu từ P04 đã được sinh viên xác nhận. TRF-C là sự đồng ý mới cho một chuyển đổi mới, không phải cách diễn giải lại TRF-B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuyển nhóm thực hành nội bộ thường không tạo một lần đăng ký học phần hay lần thi mới?
2. Một nhóm dùng chung cho L01 và L02 có 30 chỗ có đồng nghĩa mỗi lớp được nhận riêng 30 sinh viên không?
3. Hai buổi học kết thúc và bắt đầu liền nhau lúc 15:00 có luôn đủ điều kiện để sinh viên tham gia cả hai không?
4. Vì sao hồ sơ phúc khảo tiên quyết đang chờ xử lý không thể thay cho quyết định công nhận tín chỉ đã hiệu lực?
5. Nếu yêu cầu ngoại lệ sau hạn được duyệt, có được tự bỏ qua sức chứa và điều kiện quan hệ lớp không?
6. Thông báo chuyển nhóm gửi thất bại sau khi quyết định đã hoàn tất có làm sinh viên quay về nhóm cũ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vì thay đổi nằm ở tư cách tham gia thành phần của cùng lần đăng ký. Lần thi là đối tượng đánh giá riêng; chỉ nghiệp vụ tương ứng theo chính sách mới tạo hoặc điều chỉnh nó, không suy ra từ việc đổi nhóm.
2. Không. 30 là sức chứa chung của nhóm; nếu đặt hạn mức con thì còn phải kiểm tra từng hạn mức áp dụng. Cộng hai sức chứa tưởng tượng sẽ dẫn đến nhận vượt phòng hoặc năng lực tổ chức thực hành.
3. Không luôn. Khoảng giờ không giao nhau theo mô hình nửa mở, nhưng cần xét ngày thực học, địa điểm và thời gian di chuyển bắt buộc theo cơ sở; không thể chỉ kết luận từ mốc 15:00.
4. Hồ sơ phúc khảo mới thể hiện yêu cầu xem xét, chưa xác lập kết quả đạt. Quyết định công nhận tín chỉ chỉ được dùng khi đã hiệu lực, đúng học phần tương đương và được chương trình của khóa chấp nhận; cả hai phải được xét theo chứng cứ học vụ thực tế.
5. Không. Phê duyệt chỉ miễn hoặc thay đổi điều kiện nằm trong phạm vi được cho phép và thẩm quyền của quyết định. Vẫn phải kiểm tra những điều kiện khác, không biến quyền duyệt sau hạn thành quyền vượt mọi giới hạn.
6. Không. Tư cách nhóm căn cứ quyết định nghiệp vụ đã hoàn tất, không căn cứ việc đọc thông báo. Cần cho tra kết quả và gửi lại thông báo mà không lặp việc chuyển hoặc đảo nhóm.

</details>

## 11. Bộ kiểm chứng cho nghiệp vụ chuyển nhóm

Khi đặc tả hoặc kiểm thử tính năng, cần có các tình huống sau:

### Quan hệ và chương trình

- Cùng mã học phần nhưng khác kỳ.
- Nhóm đúng học phần nhưng không ghép được với lớp hiện tại.
- Nhóm dùng chung giữa hai lớp và sĩ số được tính chung.
- Nhóm có hạn mức riêng theo chương trình hoặc đối tượng.
- Một cấu trúc bắt buộc chuyển cả bộ thực hành và thí nghiệm.
- Học lại có hai lần đăng ký ở hai kỳ khác nhau, chỉ tác động lần hiện tại.
- Công nhận tín chỉ hoặc kết quả phúc khảo làm thay đổi điều kiện theo quyết định đã hiệu lực.
- Cùng sinh viên nhưng áp dụng phiên bản chương trình của khóa, không dùng nhầm chương trình mới.

### Thời gian và lịch

- Gửi đúng trước hạn, đúng mốc hết hạn và sau hạn theo cách tính được trường quy định.
- Cùng giờ nhưng tuần học không giao nhau.
- Giao một phần thời gian trong một số tuần.
- Nhóm cũ được loại đúng khỏi tập lịch dự kiến.
- Lịch đổi sau khi sinh viên xem lựa chọn nhưng trước khi xác nhận.
- Lịch học bù, lịch đánh giá hoặc yêu cầu di chuyển tạo xung đột mới.

### Suất và tính toàn vẹn

- Tranh đúng một suất cuối.
- Hai tab cùng chuyển từ một nguồn.
- Gửi lại cùng một yêu cầu sau khi mất kết nối.
- Nhóm đích đã giữ chỗ cho người trong danh sách chờ.
- Người đến lượt chờ không còn đủ điều kiện.
- Lỗi khi hoàn tất chuyển không làm mất chỗ nguồn.
- Cập nhật danh sách/lịch hiển thị bị chậm nhưng không thực hiện lại quyết định chuyển.
- Thông báo gửi thất bại không đảo ngược một chuyển nhóm đã hoàn tất.

Kết quả kiểm chứng không chỉ là thông báo trên màn hình. Cần đối chiếu lần đăng ký, tư cách nhóm hiệu lực, sĩ số, lịch và lịch sử thay đổi.

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu xác định được sinh viên, lần đăng ký, kỳ, lớp học phần, nhóm nguồn dự kiến và nhóm đích; không tác động lần học lại cũ.
- [ ] Có bằng chứng chương trình áp dụng cho khóa, cơ sở, phiên bản chính sách và quan hệ lớp được dùng cho quyết định.
- [ ] Tổ hợp sau chuyển thỏa số thành phần bắt buộc, quan hệ ghép và phạm vi đối tượng, kể cả thành phần phải chuyển kèm.
- [ ] Lịch sau thay thế được kiểm tra theo ngày/tuần học thực tế, lịch bù và thời gian di chuyển nếu có; không tự bỏ lịch thành phần giữ nguyên.
- [ ] Suất cấp mới tính cả thành viên, chỗ giữ hợp lệ, hạn mức con và hàng chờ; không trừ hai lần cùng một người/chỗ.
- [ ] Ca tranh đúng một suất cuối chỉ có một người nhận; người còn lại không mất nhóm nguồn và không bị tự đưa vào hàng chờ ngoài chính sách.
- [ ] Ca hai tab phát hiện nguồn đã thay đổi; gửi lại cùng mã trả kết quả cũ, không tạo thêm lịch sử chuyển hay khoản thu.
- [ ] Ca thất bại khi nhận đích giữ nguyên tư cách và sĩ số nguồn; ca thành công chỉ còn một nhóm thực hành hiệu lực theo cấu trúc DB101.
- [ ] Ca đến lượt chờ kiểm tra lại lịch, nguồn, hạn và trạng thái học vụ; chỗ hết hạn được trả về đúng cơ chế ưu tiên.
- [ ] Điểm, lần thi, phúc khảo và quyết định công nhận tín chỉ giữ được định danh, hiệu lực và dấu vết riêng; ngoại lệ chỉ tác động trong phạm vi được duyệt.
- [ ] Danh sách nhóm, lịch và lịch sử phản ánh cùng quyết định; lỗi gửi thông báo không lặp hoặc đảo việc chuyển.
- [ ] Thông báo nêu lý do và nhóm còn hiệu lực, không tiết lộ danh tính người vừa nhận suất cho người khác.

## 12. Kết luận

Chuyển nhóm thực hành là thay đổi **quan hệ tham gia một thành phần lớp trong một lần đăng ký cụ thể**. Muốn quyết định đúng cần kết hợp:

1. Quan hệ học phần, lớp học phần và tổ hợp thành phần.
2. Chương trình áp dụng cho khóa cùng chính sách của cơ sở đào tạo đúng phiên bản.
3. Lịch học, sức chứa và quyền ưu tiên tại thời điểm thực hiện.
4. Lịch sử học tập, đánh giá và các quyết định học vụ đã có hiệu lực.
5. Cơ chế chuyển trọn vẹn để thất bại không làm mất chỗ cũ.

Một nhóm “còn chỗ” chỉ là một điều kiện. Câu hỏi nghiệp vụ đầy đủ là: **lần đăng ký này có được chuyển sang tổ hợp đó, theo quy định nào, và sau thay đổi mọi quyền học tập cùng giới hạn lớp còn được giữ đúng hay không?**

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu cách cơ sở đào tạo tổ chức đăng ký và thay đổi lớp. Tra cứu mục tương ứng từ trang chính thức; không mặc định quy định của một trường là quy định áp dụng cho MH hoặc cho mọi trường tại Việt Nam.

1. **MIT Registrar – Registration & Classes** — [Trang chính thức MIT Registrar](https://registrar.mit.edu/).
   Dùng tra cứu quy trình đăng ký, thay đổi môn/lớp và mốc điều chỉnh của một cơ sở cụ thể, để xác định những nội dung phải cấu hình theo trường.
2. **Cornell University Registrar – Course Enrollment** — [Trang chính thức Cornell University Registrar](https://registrar.cornell.edu/).
   Dùng tra cứu việc chọn lớp và thành phần giảng dạy trong đăng ký, phục vụ đặt câu hỏi về quan hệ giữa lớp chính và nhóm thực hành/thảo luận.
3. **University of Washington Registrar – Registration Policies and Procedures** — [Trang chính thức UW Registrar](https://registrar.washington.edu/).
   Dùng tra cứu chính sách thay đổi đăng ký và thủ tục cần thiết, phục vụ đối chiếu luồng tự phục vụ với luồng cần phê duyệt hoặc xử lý theo hạn.

