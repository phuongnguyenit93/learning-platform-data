# Xác định học phần còn thiếu và điểm nghẽn tiên quyết

> **Trọng tâm:** Đối chiếu kết quả đã được công nhận với yêu cầu chương trình để xác định phần còn thiếu, rồi phân tích riêng các điều kiện chặn đường học tiếp. **Nguyên tắc cốt lõi:** Một học phần đã tích lũy tín chỉ vẫn có thể chưa đủ ngưỡng tiên quyết; mọi kết luận phải gắn với cơ sở, khóa tuyển sinh, phiên bản chính sách và mốc đánh giá cụ thể.

## Mục tiêu học tập

- Phân biệt nghĩa vụ còn thiếu của chương trình với điều kiện chưa đạt để đăng ký học phần mục tiêu.
- Tính phần thiếu của nhóm bắt buộc và tự chọn mà không đếm trùng lần đăng ký, lần thi hoặc kết quả tương đương.
- Đánh giá biểu thức tiên quyết VÀ/HOẶC có ngưỡng điểm theo đúng chương trình và chính sách áp dụng cho khóa.
- Truy vết điểm chặn trực tiếp, điểm chặn phía trước và các phương án thay thế hợp lệ.
- Lập báo cáo tiến độ có bằng chứng, trạng thái chưa xác định và giả định về lớp, kỳ, thời hạn phê duyệt.
- Kiểm chứng tác động của học cải thiện, phúc khảo, công nhận tín chỉ và chờ chỗ lên kế hoạch học tập.

## 1. Mục tiêu nghiệp vụ

Một sinh viên có thể đã tích lũy nhiều tín chỉ nhưng vẫn chưa đủ điều kiện học một học phần ở giai đoạn sau. Ngược lại, một học phần chưa từng học không nhất thiết là học phần còn thiếu: sinh viên có thể đã được công nhận tương đương hoặc đã chọn một nhánh tự chọn khác.

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, bài toán này phải trả lời riêng ba câu hỏi:

1. **Còn thiếu yêu cầu nào của chương trình áp dụng cho sinh viên?**
2. **Muốn đăng ký một học phần mục tiêu thì điều kiện nào chưa được đáp ứng?**
3. **Điều kiện nào đang chặn đường học tiếp và có thể làm chậm thời điểm hoàn thành?**

Bài học thuộc phạm vi phân tích nghiệp vụ giáo dục của `BUSINESS_DOMAIN_EDUCATION`, chương **Tiến độ và cảnh báo**. Trọng tâm là xác định phần thiếu, giải thích quan hệ tiên quyết và tạo đầu vào cho cố vấn học tập. Không thay thế quy trình duyệt đăng ký, xếp lớp, công nhận kết quả hay xét tốt nghiệp.

> Mọi mã học phần, điểm số, cơ sở và quy định trong các ví dụ dưới đây đều là dữ liệu giả định. Không xem ngưỡng điểm, cách tính hoặc quyền học cải thiện trong ví dụ là quy định chung cho các trường.

## 2. Phân biệt các đối tượng trước khi tính

| Đối tượng | Ý nghĩa trong bài toán | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Đơn vị học thuật có mã, số tín chỉ và nội dung được quản lý theo phiên bản | Hai mã khác nhau không tự động là hai yêu cầu độc lập; cùng tên cũng không chứng minh tương đương |
| Lớp học phần | Một lần mở giảng dạy cụ thể của học phần, tại cơ sở và kỳ xác định | Có học phần trong chương trình không có nghĩa kỳ tới có lớp để đăng ký |
| Kỳ đào tạo | Khoảng thời gian tổ chức học, thi, khóa sổ và đăng ký theo lịch của cơ sở | Điểm của kỳ trước có thể chưa được phê duyệt tại thời điểm mở đăng ký kỳ sau |
| Lần đăng ký | Quan hệ của sinh viên với một lớp học phần; có thể được chấp nhận, hủy, rút hoặc hoàn tất | Đã đăng ký không đồng nghĩa đã đạt và được tích lũy tín chỉ |
| Lần thi/lần đánh giá | Một lần đánh giá gắn với lần đăng ký hoặc quyết định đánh giá được phép | Thi lại không mặc nhiên tạo lần đăng ký mới, không tạo thêm tín chỉ |
| Kết quả học phần được công nhận | Kết quả đã qua quy trình xác nhận và được chính sách cho phép sử dụng | Điểm đang nhập hoặc đang khiếu nại chưa chắc là kết quả có hiệu lực |
| Yêu cầu chương trình | Nghĩa vụ phải hoàn thành: học phần bắt buộc, nhóm tự chọn, nhánh, tổng tín chỉ hoặc điều kiện khác | Một học phần trong danh mục lựa chọn không phải lúc nào cũng là nghĩa vụ phải học |
| Điều kiện tiên quyết | Biểu thức quy định điều kiện cần đạt trước một mốc nghiệp vụ của học phần đích | Đạt học phần nguồn với điểm tối thiểu của chương trình có thể vẫn chưa đạt ngưỡng tiên quyết cao hơn |

Điểm kiểm soát quan trọng là tách **tín chỉ được tính vào chương trình** khỏi **kết quả được dùng để xét tiên quyết**. Hai cách sử dụng này có thể tuân theo hai chính sách khác nhau.

Ví dụ: học phần A có điểm 5,5 và được tính hoàn thành chương trình, nhưng học phần B yêu cầu A đạt từ 6,0. A không còn thiếu tín chỉ; sinh viên vẫn thiếu điều kiện điểm để học B.

## 3. Chốt phạm vi kiểm tra và phiên bản chính sách

Không được lấy một danh sách chương trình hiện hành rồi so trực tiếp với toàn bộ bảng điểm.

Một lần kiểm tra cần xác định tối thiểu:

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Phạm vi đào tạo | Cơ sở quản lý, chương trình/ngành, trình độ hoặc hình thức đào tạo nếu có ảnh hưởng |
| Hồ sơ áp dụng | Khóa tuyển sinh, phiên bản chương trình, chuyên ngành/nhánh đã được duyệt |
| Chính sách | Mã phiên bản quy định tích lũy, tiên quyết, học lại/cải thiện và công nhận kết quả |
| Thời gian | Thời điểm đánh giá; kỳ dự kiến đăng ký; mốc khóa điều kiện của đợt đăng ký |
| Ngoại lệ cá nhân | Quyết định chuyển chương trình, thay thế học phần, công nhận tương đương, miễn học hoặc cho phép ngoại lệ |
| Dấu vết dữ liệu | Phiên bản bảng kết quả, trạng thái phê duyệt, thời điểm tiếp nhận điều chỉnh |

### 3.1. Phiên bản chương trình và phiên bản tiên quyết không nhất thiết trùng nhau

Cơ sở có thể giữ chương trình cũ cho một khóa nhưng áp dụng quy định đăng ký mới theo điều khoản chuyển tiếp. Vì vậy cần một kết quả phân giải rõ ràng:

- Yêu cầu hoàn thành nào áp dụng cho sinh viên này?
- Quy tắc tiên quyết nào áp dụng cho học phần đích và kỳ đăng ký này?
- Điều khoản chuyển tiếp nào cho phép kết hợp hai bộ quy tắc?
- Quyết định cá nhân nào bổ sung hoặc thay đổi kết quả?

Nếu không xác định được phiên bản có hiệu lực, kết quả phải là **chưa xác định do thiếu căn cứ chính sách**, không phải mặc định sinh viên không đạt.

### 3.2. Mốc dùng kết quả phải được quy định

Cần phân biệt:

- Ngày sinh viên thi.
- Ngày kết quả được duyệt.
- Ngày hiệu lực học thuật của kết quả hoặc quyết định.
- Ngày hệ thống biết và ghi nhận kết quả.
- Hạn kiểm tra điều kiện của đợt đăng ký.

Kết quả được phê duyệt sau khi đóng đăng ký có thể làm thay đổi báo cáo tiến độ hiện tại nhưng không tự động hợp thức hóa một lần đăng ký đã bị từ chối trước đó. Báo cáo phải cho biết đang tính lại theo dữ liệu hiện tại hay đang tái hiện quyết định tại một thời điểm quá khứ.

## 4. Tạo nền kết quả học tập có thể dùng được

Trước khi tìm phần thiếu, cần chuẩn hóa lịch sử học tập thành các kết quả có căn cứ. Không cộng trực tiếp các dòng điểm.

### 4.1. Phân loại kết quả theo khả năng sử dụng

| Tình trạng | Được kết luận điều gì? |
|---|---|
| Đã đạt, đã phê duyệt, đủ điều kiện tính theo chính sách | Có thể đáp ứng yêu cầu được phép sử dụng kết quả đó |
| Đang học | Chỉ là tiến độ dự kiến, chưa làm giảm phần thiếu đã xác nhận |
| Đã thi nhưng chờ duyệt điểm | Chờ kết quả chính thức; chưa được suy đoán đạt |
| Không đạt | Chưa đáp ứng yêu cầu, trừ khi có kết quả khác hợp lệ thay thế |
| Hủy/rút đăng ký | Không coi là đã hoàn thành học phần |
| Điểm đang phúc khảo | Dùng kết quả có hiệu lực theo chính sách; đánh dấu có thể thay đổi |
| Công nhận tương đương đã duyệt | Dùng trong đúng phạm vi, số tín chỉ và mục đích mà quyết định cho phép |
| Miễn học hoặc miễn đánh giá | Chỉ áp dụng đúng quyền được cấp; không tự suy ra có tín chỉ hay đạt ngưỡng điểm tiên quyết |
| Chưa đối soát mã, điểm hoặc quyết định | Chưa xác định; chuyển xử lý dữ liệu thay vì gán lỗi cho sinh viên |

Một quyết định có thể chỉ miễn việc học mà vẫn yêu cầu đánh giá, hoặc công nhận hoàn thành nhưng không cấp điểm số. Khi tiên quyết yêu cầu điểm tối thiểu, phải có quy tắc riêng để đánh giá loại kết quả không có điểm; không tự gán điểm 5,0 hay 10,0.

### 4.2. Nhiều lần đăng ký và nhiều lần thi

Cần giữ toàn bộ lịch sử, đồng thời xác định kết quả được chọn cho từng mục đích:

- Một lần đăng ký có thể có nhiều lần đánh giá được phép.
- Một học phần có thể có nhiều lần đăng ký do học lại hoặc cải thiện.
- Chính sách có thể chọn kết quả cao nhất, kết quả sau cùng hoặc một cách khác.
- Kết quả dùng tính điểm trung bình có thể khác kết quả dùng xác nhận hoàn thành hoặc xét tiên quyết.

Do đó, báo cáo nên giải thích được: “Đã dùng kết quả nào, từ lần đăng ký nào, được chốt bởi quyết định nào, theo quy tắc nào”.

Hai lần đạt cùng học phần không có nghĩa được tích lũy gấp đôi. Nếu hai mã là học phần thay thế, tương đương hoặc loại trừ nhau, cũng phải kiểm tra giới hạn sử dụng tín chỉ.

### 4.3. Tương đương phải có hướng và phạm vi

Không suy diễn rằng A được thay bằng B thì B luôn được thay bằng A, hoặc A tương đương B và B tương đương C thì A tự động tương đương C.

Quyết định cần làm rõ:

- Dùng để hoàn thành yêu cầu chương trình hay còn dùng để xét tiên quyết?
- Áp dụng cho cơ sở, phiên bản chương trình và nhóm sinh viên nào?
- Một học phần thay một học phần hay một tổ hợp thay một học phần?
- Nếu tín chỉ khác nhau, phần chênh lệch được xử lý ra sao?
- Có cần điều kiện điểm, ngày hoàn thành hoặc phê duyệt bổ sung không?

## 5. Xác định phần còn thiếu theo yêu cầu chương trình

### 5.1. Không chỉ lấy danh mục học phần trừ danh mục đã đạt

Phép trừ đơn giản chỉ phù hợp khi mọi yêu cầu đều là học phần bắt buộc độc lập và không có thay thế. Chương trình thực tế có thể bao gồm:

- Tất cả học phần trong một nhóm bắt buộc.
- Chọn một trong nhiều nhánh chuyên môn.
- Đạt ít nhất một số tín chỉ tự chọn từ danh mục hợp lệ.
- Chọn một số lượng học phần hoặc hoàn thành tổ hợp A và B.
- Nhóm có ràng buộc “ít nhất một học phần thuộc phân nhóm X”.
- Giới hạn tối đa tín chỉ được lấy từ một loại học phần.
- Yêu cầu không biểu diễn bằng học phần, như một chuẩn đầu ra hoặc một đợt thực tập được duyệt.

Kết quả cần giữ cấu trúc yêu cầu, thay vì ép mọi trường hợp thành một danh sách học phần bắt buộc.

### 5.2. Phân bổ kết quả vào các nhóm yêu cầu

Một học phần có thể nằm trong nhiều nhóm nhưng không được sử dụng trùng nếu chính sách không cho phép. Việc phân bổ cần tuân theo quy tắc được duyệt và có khả năng giải thích:

1. Tìm các yêu cầu mà từng kết quả đủ điều kiện đáp ứng.
2. Áp dụng giới hạn sử dụng lại, loại trừ và quy tắc ưu tiên.
3. Phân bổ học phần/tín chỉ vào từng nhóm.
4. Tính phần thiếu của nhóm sau phân bổ.
5. Giữ các phương án thay thế khi chưa có lựa chọn chính thức.

Không dùng thứ tự duyệt ngẫu nhiên để kết luận một sinh viên thiếu học phần. Nếu X có thể đáp ứng cả nhóm A lẫn B, còn Y chỉ đáp ứng A, phân bổ X vào A trước có thể tạo ra thiếu hụt giả ở B. Phải có cách phân bổ hợp lệ toàn cục hoặc ghi nhận cần xác định phương án theo chính sách.

Với một nhóm tự chọn tín chỉ có quy tắc cộng hợp lệ đơn giản:

```text
Tín chỉ thiếu của nhóm
  = max(0, tín chỉ yêu cầu - tín chỉ hợp lệ đã phân bổ)
```

Công thức này không thay thế kiểm tra phân nhóm, số môn tối thiểu hoặc giới hạn tín chỉ. Nếu cần 6 tín chỉ gồm ít nhất 3 tín chỉ từ nhóm X, có 6 tín chỉ toàn bộ ở nhóm Y vẫn chưa chắc hoàn thành.

### 5.3. Phân biệt thiếu chắc chắn với thiếu có điều kiện

Một kết quả hữu ích gồm các lớp:

| Lớp kết quả | Cách diễn đạt |
|---|---|
| Thiếu đã xác nhận | “Chưa hoàn thành học phần bắt buộc DB201” |
| Khoảng thiếu của nhóm | “Còn thiếu 3 tín chỉ tự chọn hợp lệ, chưa bắt buộc chọn một mã cụ thể” |
| Đang học/chờ công nhận | “Nếu ELE202 được duyệt đạt, nhóm sẽ đủ” |
| Cần chọn nhánh | “Chưa có quyết định chọn nhánh; chưa thể chốt danh sách bắt buộc tương ứng” |
| Chưa xác định | “Thiếu ánh xạ cho kết quả chuyển trường, chưa kết luận phần thiếu” |
| Đã đáp ứng qua thay thế | “Yêu cầu ST201 được đáp ứng bởi quyết định tương đương QD-17” |

Không cộng các phương án loại trừ nhau thành một tổng thiếu. Với yêu cầu “A hoặc B”, báo cáo một nghĩa vụ cần giải quyết và hai lựa chọn; không nói sinh viên thiếu cả A lẫn B.

## 6. Xác định điểm nghẽn tiên quyết

### 6.1. Mô hình điều kiện dưới dạng biểu thức

Tiên quyết không chỉ là một mũi tên giữa hai mã học phần. Nó có thể là:

```text
Được đăng ký SE301 nếu:
  Đạt SE201 với điểm từ 6,0
  VÀ
  (
    Đạt DB201 với điểm từ 5,0
    HOẶC
    Đạt CS102 với điểm từ 7,0
  )
```

Cần giữ nguyên phép VÀ, HOẶC, dấu ngoặc và ngưỡng của từng nhánh. Không chuyển biểu thức trên thành “phải học đủ cả SE201, DB201 và CS102”.

Với nhánh HOẶC, hệ thống trình bày các phương án còn khả thi. Nếu một nhánh đã đạt thì nhánh còn lại không phải việc bắt buộc phải làm. Khi tất cả nhánh chưa đạt, có thể tồn tại nhiều tập hành động thay thế; không tự chọn phương án tốn ít môn nhất nếu còn ràng buộc lịch, điểm, học phí hoặc chương trình.

### 6.2. Các loại quan hệ phải được phân biệt

| Loại điều kiện | Câu hỏi cần làm rõ |
|---|---|
| Học trước | Cần đã tham gia/hoàn tất việc học hay bắt buộc đạt? Bằng chứng nào được chấp nhận? |
| Tiên quyết đạt | Cần kết quả chính thức nào và điểm tối thiểu bao nhiêu? |
| Song hành | Có thể học cùng kỳ không? Có buộc đăng ký đồng thời trong cùng đợt không? |
| Đồng đăng ký bắt buộc | Nếu một lớp bị hủy/rút thì lớp liên quan được xử lý thế nào? |
| Điều kiện tích lũy | Tín chỉ đã công nhận hay cả tín chỉ đang học? Có loại trừ tín chỉ nào không? |
| Điều kiện ngoài học phần | Chuẩn đầu ra, cấp độ, chấp thuận thực tập hoặc trạng thái học vụ nào được yêu cầu? |

Các nhãn có thể khác nhau giữa cơ sở; phải dùng định nghĩa đã ban hành, không suy nghĩa chỉ từ tên nhãn.

Tiên quyết được kiểm tra trước mốc nào cũng ảnh hưởng kết quả. “Trước khi đăng ký”, “trước khi bắt đầu học” và “trước khi đánh giá cuối kỳ” là ba quy tắc khác nhau. Việc cho đăng ký có điều kiện phải được chính sách cho phép và có bước kiểm tra lại, không chỉ đổi màu cảnh báo.

### 6.3. Điểm chặn trực tiếp và điểm chặn gốc

Giả sử:

```text
A đạt  →  B đạt  →  C được đăng ký
```

Nếu A và B đều chưa đạt:

- B là điều kiện trực tiếp chưa đáp ứng của C.
- A là điều kiện phía trước khiến sinh viên chưa thể hoàn thành B.
- Chỉ ghi “thiếu B” không đủ để cố vấn biết phải bắt đầu từ đâu.

Tuy nhiên không gọi A là “môn còn thiếu của chương trình” nếu A chỉ là một trong các nhánh tiên quyết hoặc đã được miễn hợp lệ. Cần ghi riêng vai trò:

- Thiếu để hoàn thành chương trình.
- Thiếu để mở quyền đăng ký mục tiêu.
- Học phần đã đạt nhưng chưa đủ ngưỡng tiên quyết.
- Cần xử lý quyết định công nhận hoặc dữ liệu.
- Cần lớp học phần phù hợp để thực hiện kế hoạch.

### 6.4. Ước lượng mức ảnh hưởng

Một điểm chặn đáng ưu tiên khi:

- Nó mở được nhiều học phần bắt buộc ở giai đoạn tiếp theo.
- Nó nằm trên chuỗi phải học qua nhiều kỳ liên tiếp.
- Lớp phù hợp chỉ được dự kiến mở trong ít kỳ.
- Bỏ lỡ kỳ mở lớp có thể đẩy lùi thực tập hoặc học phần cuối khóa.
- Không có phương án tương đương đã được phê duyệt.
- Hạn chốt kết quả và hạn đăng ký cách nhau quá sát.

Số lượng học phần ở phía sau không tự quyết định mức ưu tiên. Một học phần chỉ mở được một môn nhưng môn đó là khóa luận cuối cùng vẫn có thể quan trọng hơn học phần mở nhiều môn tự chọn chưa cần học.

Khi có nhánh HOẶC, cần tính ảnh hưởng trên từng phương án hợp lệ. Một cạnh trong sơ đồ tiên quyết chưa chắc là một phụ thuộc bắt buộc trên mọi đường hoàn thành.

## 7. Sản phẩm mẫu: thiếu tín chỉ khác với thiếu ngưỡng điểm

### 7.1. Dữ kiện và chính sách giả định

Xét một **trích đoạn chương trình**, không phải toàn bộ điều kiện tốt nghiệp, tại cơ sở **CS-A**, áp dụng cho khóa tuyển sinh **K2025**, phiên bản **CT-IS-2025-v3**, bộ quy tắc **DK-03**. Báo cáo được lập sau khi khóa sổ kết quả kỳ hiện tại, gọi là bản chụp **S0**; không có quyết định chuyển đổi chương trình riêng cho sinh viên trong tình huống này.

Trích đoạn yêu cầu:

- 24 tín chỉ bắt buộc trong bảng bên dưới.
- 6 tín chỉ tự chọn từ ELE201, ELE202, ELE203; mỗi học phần 3 tín chỉ.
- Mỗi kết quả chỉ được sử dụng một lần trong trích đoạn này.
- Điểm từ 5,0 được công nhận đạt. Kết quả cao nhất đã phê duyệt được dùng xét tiên quyết trong ví dụ.
- Học cải thiện được phép theo quy trình của CS-A, nhưng không tạo thêm tín chỉ cho học phần đã được công nhận.
- Kết quả chờ duyệt không được dùng làm kết quả chắc chắn.
- Tiên quyết phải được đạt chính thức trước khi chốt đăng ký; các học phần trong chuỗi ví dụ không được học song hành.
- QD-17 đã duyệt công nhận ST201 đủ 3 tín chỉ trong chương trình này.

### 7.2. Trạng thái từng học phần bắt buộc

| Học phần | Tín chỉ | Điều kiện liên quan | Lịch sử/kết quả có hiệu lực |
|---|---:|---|---|
| CS101 | 3 | Không có trong trích đoạn | Đã đạt 7,0 |
| CS102 | 3 | CS101 từ 5,0 | Lần đăng ký 1: 4,0; lần đăng ký 2: 6,0, đã duyệt |
| DB201 | 3 | CS102 từ 5,0 | Chưa học |
| SE201 | 3 | CS102 từ 6,0 | Đã đạt 5,5 |
| ST201 | 3 | Không có trong trích đoạn | Đã được công nhận theo QD-17 |
| SE301 | 3 | SE201 từ 6,0 VÀ (DB201 từ 5,0 HOẶC CS102 từ 7,0) | Chưa học |
| CAP301 | 6 | DB201 từ 5,0 VÀ SE301 từ 5,0 | Chưa học |

Tổng tín chỉ bắt buộc: 3 + 3 + 3 + 3 + 3 + 3 + 6 = **24**.

Nhóm tự chọn:

| Học phần | Tín chỉ | Trạng thái |
|---|---:|---|
| ELE201 | 3 | Đã đạt 7,0, đã duyệt |
| ELE202 | 3 | Đã thi, đang chờ duyệt kết quả |
| ELE203 | 3 | Chưa học |

Không có kết quả nào được sử dụng chéo giữa hai nhóm trong tình huống này.

### 7.3. Kết quả kiểm tra phần thiếu

**Nhóm bắt buộc:**

- Đã đáp ứng: CS101, CS102, SE201, ST201 = **12 tín chỉ**.
- Còn thiếu: DB201, SE301, CAP301 = **12 tín chỉ**.
- CS102 chỉ được tính 3 tín chỉ dù có hai lần đăng ký.
- SE201 đã hoàn thành yêu cầu chương trình ở mức 5,5; không đưa lại 3 tín chỉ của SE201 vào tổng thiếu.

**Nhóm tự chọn:**

- Đã đáp ứng chắc chắn: ELE201 = **3 tín chỉ**.
- Còn thiếu chắc chắn so với mức 6 tín chỉ: **3 tín chỉ**.
- ELE202 là phương án đang chờ kết quả, không phải tín chỉ đã được xác nhận.
- ELE203 không phải nghĩa vụ phải học thêm nếu ELE202 được công nhận đạt và không có ràng buộc khác.

**Tổng trích đoạn:**

```text
Yêu cầu                 : 24 + 6 = 30 tín chỉ
Đã được công nhận       : 12 + 3 = 15 tín chỉ
Còn thiếu đã xác nhận   : 12 + 3 = 15 tín chỉ

Nếu ELE202 được duyệt đạt:
Đã được công nhận       : 18 tín chỉ
Còn thiếu               : 12 tín chỉ
```

Không cộng SE201 cải thiện vào số tín chỉ còn thiếu. Khối lượng phải đăng ký/học lại và số tín chỉ còn thiếu để hoàn thành là hai chỉ số khác nhau.

### 7.4. Kết quả phân tích điểm nghẽn

| Mục tiêu | Đánh giá điều kiện | Kết luận |
|---|---|---|
| DB201 | CS102 = 6,0, đạt ngưỡng 5,0 | Đủ điều kiện tiên quyết; còn phải kiểm tra lớp và các điều kiện đăng ký khác |
| SE301 | SE201 = 5,5 < 6,0; DB201 chưa đạt; CS102 = 6,0 < 7,0 | Chưa đủ điều kiện; thiếu ngưỡng SE201 và chưa có nhánh HOẶC nào đạt |
| CAP301 | DB201 và SE301 chưa đạt | Hai điểm chặn trực tiếp; có phụ thuộc sâu hơn qua SE201 và CS102/DB201 |

Tập hành động hợp lệ cho SE301 có thể gồm:

- Cải thiện SE201 đạt từ 6,0 **và** hoàn thành DB201 đạt từ 5,0.
- Cải thiện SE201 đạt từ 6,0 **và** cải thiện CS102 đạt từ 7,0, nếu quyền cải thiện và kết quả mới được công nhận đúng hạn.

Nhưng DB201 vẫn là yêu cầu bắt buộc độc lập và là tiên quyết trực tiếp của CAP301. Cải thiện CS102 để mở SE301 không xóa nghĩa vụ hoàn thành DB201.

Đây là lý do cần xem đồng thời cấu trúc chương trình và cấu trúc tiên quyết. “Ít bước nhất để mở SE301” không nhất thiết là “ít khối lượng nhất để hoàn thành trích đoạn chương trình”.

### 7.5. Kế hoạch kỳ học chỉ là phương án có điều kiện

Giả sử cơ sở cung cấp kế hoạch mở lớp như sau:

- Kỳ kế tiếp K1: dự kiến có DB201 và lớp cải thiện SE201 phù hợp.
- K2: dự kiến có SE301.
- K3: dự kiến có CAP301.
- Chưa có xung đột lịch trong phương án dự kiến, nhưng chỗ học và lịch chính thức chưa được xác nhận.

Một phương án là:

```text
K1: DB201 + cải thiện SE201
    Điều kiện chuyển bước: DB201 >= 5,0 và SE201 >= 6,0,
    được phê duyệt trước hạn chốt đăng ký K2.

K2: SE301
    Điều kiện chuyển bước: SE301 >= 5,0,
    được phê duyệt trước hạn chốt đăng ký K3.

K3: CAP301
    Điều kiện hoàn thành: đạt theo quy định áp dụng.
```

Theo riêng chuỗi này, cần tối thiểu ba kỳ nối tiếp từ K1 nếu mọi giả định đều đúng. Đây không phải cam kết thời gian tốt nghiệp: còn nhóm tự chọn đang chờ, điều kiện ngoài trích đoạn, giới hạn tải học, trạng thái học vụ, lịch lớp, số chỗ và khả năng đạt kết quả.

Nếu điểm cải thiện SE201 chưa được duyệt trước hạn K2, không được coi SE301 là chắc chắn có thể đăng ký. Nếu lớp SE301 không mở, phải cập nhật phương án thay vì tiếp tục hiển thị lộ trình như đã bảo đảm.

### 7.6. Bộ kết quả bàn giao hoàn chỉnh

Đầu ra tại S0 gửi sinh viên và cố vấn gồm các dòng sau, không phải quyết định cho phép đăng ký:

| Phạm vi báo cáo | Kết luận tại S0 | Bằng chứng và hành động tiếp theo |
|---|---|---|
| Căn cứ | CS-A; K2025; CT-IS-2025-v3; DK-03; bản chụp S0; kế hoạch K1–K3 | Giữ cùng căn cứ trên mọi dòng; lần tính lại phải có bản chụp mới |
| Bắt buộc | Đã hoàn thành 12/24; thiếu DB201, SE301, CAP301 = 12 tín chỉ | CS101, CS102, SE201 đã đạt; ST201 có QD-17; không cộng lại lần đăng ký cũ của CS102 |
| Tự chọn | Đã hoàn thành 3/6; khoảng thiếu 3 tín chỉ | ELE202 chờ duyệt; nếu đạt thì không phải học thêm ELE203 để bù nhóm này |
| SE201 | Đã tích lũy 3 tín chỉ; còn thiếu ngưỡng 6,0 để mở SE301 | Điểm có hiệu lực 5,5; xem quyền cải thiện, không ghi thiếu thêm 3 tín chỉ |
| Đường đi tới CAP301 | K1 học DB201 và cải thiện SE201; K2 học SE301; K3 học CAP301, có điều kiện | DB201 và SE201 phải được duyệt đúng ngưỡng trước hạn K2; SE301 phải được duyệt đạt trước hạn K3; kiểm tra lịch, chỗ và điều kiện ngoài tiên quyết |
| Tổng trích đoạn | Đã công nhận 15/30; còn thiếu 15 tín chỉ | Không đưa tải học cải thiện vào tổng thiếu; không suy thành kết luận tốt nghiệp |

Các quy tắc nghiệm thu đầu ra:

1. **Cho trước** S0 và QD-17 hợp lệ, **khi** tính tiến độ, **thì** ST201 đóng góp đúng 3 tín chỉ, CS102 đóng góp đúng 3 tín chỉ và tổng thiếu là 15.
2. **Cho trước** chỉ ELE202 được duyệt đạt sau S0, **khi** lập S1, **thì** tổng thiếu giảm còn 12; tiên quyết SE301 vẫn chưa đạt vì SE201 còn 5,5 và chưa đạt nhánh DB201/CS102.
3. **Cho trước** SE201 đạt 6,0 và DB201 đạt 5,5 được duyệt trước hạn K2, **khi** xét riêng tiên quyết SE301, **thì** kết luận đủ điều kiện tiên quyết; không tự tạo lần đăng ký vào lớp.
4. **Cho trước** kết quả SE201 thay đổi nhưng chưa được duyệt, **khi** lập báo cáo xác nhận, **thì** vẫn dùng kết quả có hiệu lực theo DK-03 và trình bày phương án mới ở phần dự kiến.

Ba lựa chọn thiết kế cần bảo vệ:

- **Tách tiến độ và quyền đăng ký:** nếu gộp thành một trạng thái, SE201 sẽ bị tính thiếu tín chỉ sai hoặc SE301 sẽ được mở sai ngưỡng.
- **Lưu biểu thức VÀ/HOẶC thay vì danh sách môn:** nhánh CS102 có thể mở SE301 nhưng không xóa nghĩa vụ DB201 của chương trình và CAP301.
- **Giữ bằng chứng và bản chụp:** QD-17, điểm được chọn và thời hạn duyệt giúp tái hiện kết luận cũ khi phúc khảo hoặc công nhận tín chỉ làm thay đổi kết quả.

### 7.7. Ngoại lệ khi chuyển từ lộ trình sang đăng ký lớp

Để kiểm chứng giới hạn của sản phẩm, bổ sung giả định riêng: quy trình đăng ký **DKL-02 của CS-A** chỉ giữ chỗ sau khi kiểm tra lại điều kiện, lịch và xác nhận suất; nếu hết chỗ thì nhận yêu cầu vào danh sách chờ theo thứ tự hợp lệ. Quy trình này không thay đổi DK-03 về tín chỉ và tiên quyết.

- Sinh viên đủ tiên quyết DB201 nhưng lớp K1 trùng lịch với lớp cải thiện SE201 đã chọn: phương án K1 chưa khả thi; tìm lớp khác hoặc dời một hoạt động, không xóa nghĩa vụ DB201 hay cộng thiếu tín chỉ SE201.
- Hai sinh viên cùng thấy suất cuối của DB201: báo cáo tư vấn không được hứa giữ chỗ. Sau bước xác nhận của DKL-02, người không được suất chỉ có yêu cầu chờ; chưa coi là đã đăng ký hoặc sẽ hoàn thành DB201 ở K1.
- Chưa đến lượt được xác nhận từ danh sách chờ trước hạn đăng ký: đánh dấu lộ trình K1–K3 có nguy cơ trễ và kiểm tra lại kế hoạch, không tự chuyển thành lịch học chắc chắn.
- SE201 đang phúc khảo từ 5,5 lên mức dự kiến 6,0: kết quả dự kiến không mở SE301. Chỉ khi có quyết định điều chỉnh có hiệu lực đúng hạn mới tính lại; lưu cả báo cáo cũ và lý do thay đổi.

## 8. Luồng đánh giá nghiệp vụ

Một luồng khái niệm có thể được tổ chức như sau; đây không phải mã triển khai hay quy định bắt buộc:

```mermaid
flowchart TD
    A["Xác định cơ sở, khóa, chương trình và chính sách"] --> B["Chụp kết quả, quyết định và kỳ mục tiêu"]
    B --> C{"Đủ căn cứ và dữ liệu để đánh giá?"}
    C -->|Không| U["Đánh dấu phạm vi chưa xác định và yêu cầu đối soát"]
    C -->|Có| D["Chuẩn hóa lần đăng ký, lần thi và kết quả có hiệu lực"]
    D --> E["Phân bổ kết quả theo yêu cầu và giới hạn sử dụng"]
    E --> F["Tính yêu cầu đã đáp ứng và phần còn thiếu"]
    F --> G["Phân giải tiên quyết VÀ/HOẶC theo phiên bản"]
    G --> H["Đánh giá điều kiện và truy vết điểm chặn"]
    H --> I["Đối chiếu lớp, kỳ, lịch, chỗ và thời hạn phê duyệt"]
    I --> J["Báo cáo bằng chứng, hướng xử lý và giả định"]
    U --> J
```

Nhánh thiếu căn cứ chỉ làm chưa xác định các kết luận phụ thuộc dữ liệu đó; các phần độc lập đã đủ bằng chứng vẫn được đánh giá. Khi nhận dữ liệu hoặc quyết định mới, chạy lại phần bị ảnh hưởng và giữ bản chụp cũ.

### 8.1. Xử lý quan hệ đặc biệt

- **Vòng tiên quyết:** A phải đạt trước B, B phải đạt trước A là dấu hiệu cần kiểm tra cấu hình hoặc điều khoản đặc biệt. Không yêu cầu sinh viên tự giải một chuỗi bất khả thi.
- **Song hành:** Không coi quan hệ học cùng kỳ là vòng tiên quyết sai nếu chính sách cho phép; phải đánh giá theo nhóm điều kiện cùng kỳ.
- **Mã cũ/mã mới:** Dùng ánh xạ được duyệt, không nối tự động theo tên.
- **Nhánh chưa chọn:** Nêu các kịch bản theo từng nhánh; không cộng thiếu của tất cả các nhánh.
- **Thay đổi chương trình:** Tính lại theo quyết định chuyển đổi của sinh viên, không áp bản mới cho toàn bộ khóa chỉ vì vừa ban hành.
- **Ngoại lệ cá nhân:** Quyền đăng ký ngoại lệ có thể chỉ mở một lần đăng ký cụ thể, không đồng nghĩa hoàn thành học phần nguồn hoặc miễn mọi tiên quyết về sau.
- **Thiếu thông tin:** Trả về chưa xác định và nêu trường dữ liệu/quyết định còn thiếu; không tự chuyển thành chưa đạt.

### 8.2. Tính lại khi có sự kiện làm thay đổi căn cứ

Những sự kiện đáng chú ý gồm phê duyệt hoặc điều chỉnh điểm, có quyết định công nhận, đổi nhánh/chương trình, rút/hủy đăng ký, thay đổi chính sách có hiệu lực, thay đổi lớp dự kiến và phê duyệt ngoại lệ.

Khi tính lại, giữ dấu vết để trả lời:

- Kết luận trước và sau khác nhau ở đâu?
- Do kết quả học tập thay đổi, chính sách thay đổi hay dữ liệu được sửa?
- Cảnh báo nào hết hiệu lực, cảnh báo nào mới xuất hiện?
- Phương án đăng ký nào cần sinh viên/cố vấn xem lại?

Không xóa lịch sử quyết định chỉ để báo cáo hiện tại trông nhất quán. Một điều chỉnh hồi tố cần lưu được cả căn cứ mới và trạng thái mà người ra quyết định từng nhìn thấy.

## 9. Thiết kế đầu ra cho sinh viên và cố vấn

Một dòng “còn thiếu 15 tín chỉ” là chưa đủ để hành động. Mỗi nghĩa vụ hoặc điểm chặn nên có:

| Trường thông tin | Ví dụ trong tình huống |
|---|---|
| Yêu cầu bị ảnh hưởng | Bắt buộc SE301, 3 tín chỉ |
| Tình trạng hoàn thành | Chưa hoàn thành |
| Trạng thái tiên quyết | Chưa đủ |
| Nguyên nhân | SE201 chưa đạt 6,0; nhánh DB201/CS102 chưa đạt |
| Bằng chứng | Kết quả SE201 5,5 và CS102 6,0 đã duyệt; chưa có kết quả DB201 |
| Căn cứ | CS-A, CT-IS-2025-v3, DK-03, kỳ mục tiêu |
| Hướng xử lý | Xem phương án DB201 + cải thiện SE201, nếu được phép mở lớp |
| Ảnh hưởng | Chặn SE301, tiếp tục ảnh hưởng CAP301 |
| Giả định/rủi ro | Lịch mở lớp dự kiến; kết quả phải duyệt trước hạn đăng ký |
| Thời điểm đánh giá | Mốc chụp dữ liệu và mốc đăng ký được dùng |

Với nhóm tự chọn, nên viết:

> Còn thiếu 3 tín chỉ tự chọn. ELE202 đang chờ duyệt; nếu được công nhận đạt thì nhóm đủ. Chưa có căn cứ yêu cầu học thêm ELE203.

Với SE201, nên viết:

> Đã hoàn thành 3 tín chỉ SE201. Điểm 5,5 chưa đáp ứng ngưỡng 6,0 để đăng ký SE301 theo DK-03. Cần xem quyền và lịch cải thiện; không phát sinh thêm 3 tín chỉ tích lũy.

Báo cáo tiến độ không tự biến thành quyết định kỷ luật hoặc cảnh báo học vụ chính thức. Nếu cơ sở có quy trình cảnh báo, phải kiểm tra thêm tiêu chí, thẩm quyền duyệt và cách thông báo của đúng phiên bản chính sách.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cộng tín chỉ theo từng dòng điểm | Nhầm lịch sử học với nghĩa vụ học thuật; học lại làm tăng giả tín chỉ | CS102 có hai lần đăng ký vẫn chỉ phân bổ 3 tín chỉ; giữ cả lịch sử nhưng chọn kết quả theo đúng mục đích |
| Tính học phần đang học hoặc chờ duyệt như đã đạt | Trộn dự kiến với xác nhận, làm giảm giả phần thiếu và mở sai tiên quyết | ELE202 tại S0 chưa cộng vào 15 tín chỉ đã công nhận; chỉ nêu kịch bản đạt sẽ còn thiếu 12 |
| Dùng cùng ngưỡng cho đạt môn và tiên quyết | Bỏ sót điểm chặn như SE201 hoặc tính thiếu lại tín chỉ đã đạt | SE201 5,5 hoàn thành 3 tín chỉ nhưng chưa mở SE301 yêu cầu 6,0; lưu hai kết luận riêng |
| Liệt kê mọi môn tự chọn chưa học | Biến quyền lựa chọn thành nghĩa vụ và làm tăng tải học không cần thiết | Báo thiếu 3 tín chỉ nhóm; ELE202 và ELE203 là phương án thay thế, không yêu cầu học cả hai |
| Dùng tương đương không đúng phạm vi | Suy diễn từ tên/mã hoặc chiều thay thế khiến mở quyền đăng ký không có căn cứ | Với QD-17, ghi rõ đáp ứng ST201 trong CT-IS-2025-v3; không suy thêm điểm số hay quyền thay mọi tiên quyết |
| Chỉ xét điều kiện trực tiếp | Không truy vết nên sinh viên biết thiếu SE301 nhưng không biết phải bắt đầu từ đâu | Với CAP301, chỉ ra DB201 và SE301 là chặn trực tiếp, rồi truy về ngưỡng SE201 và nhánh DB201/CS102 |
| Đếm cạnh để suy số kỳ | Bỏ qua song hành, nhánh HOẶC, lịch mở lớp và hạn duyệt kết quả | Chỉ nêu K1–K3 có điều kiện; khi SE301 không mở ở K2 thì tính lại lộ trình, không hứa tốt nghiệp sau ba kỳ |
| Gắn lớp học phần với chương trình như học phần | Lớp bị hủy làm mất giả nghĩa vụ, hoặc có tên lớp là bị coi đã đăng ký | DB201 còn là yêu cầu dù lớp K1 hết chỗ; lưu riêng nghĩa vụ DB201, lớp mở và lần đăng ký/chờ xác nhận |
| Áp phiên bản mới cho mọi sinh viên | Bỏ qua khóa/cơ sở và chuyển tiếp nên kết luận thiếu sai | Chốt CS-A, K2025, CT-IS-2025-v3 và DK-03; chỉ đổi căn cứ khi có điều khoản hoặc quyết định áp dụng |
| Mặc định dữ liệu thiếu là không đạt | Cảnh báo oan khi thiếu quyết định hoặc ánh xạ dữ liệu | Nếu QD-17 chưa đối soát, ghi ST201 chưa xác định và chuyển đầu mối công nhận; không yêu cầu học lại ngay |
| Ngoại lệ đăng ký được xem là miễn học phần | Trộn quyền đăng ký với hoàn thành khiến mất nghĩa vụ chương trình | Ngoại lệ SE301 ở K2 chỉ mở đúng quyền được duyệt; giữ nghĩa vụ DB201 và yêu cầu kết quả đạt SE301 |

## Bài thực hành

Dùng dữ kiện CS-A, K2025, CT-IS-2025-v3 và DK-03 ở mục 7 làm đầu vào chung. Bốn bài là **các ca độc lập từ S0**, không cộng dồn thay đổi; giữ nguyên dữ liệu không được nêu là thay đổi.

1. **Đối soát tín chỉ:** ELE202 được duyệt đạt 6,0. Lập bảng đầu ra gồm tín chỉ đã công nhận/còn thiếu của nhóm bắt buộc, tự chọn và tổng trích đoạn; kết luận riêng SE301 đã đủ tiên quyết chưa, kèm điều kiện còn chặn.
2. **Phân tích biểu thức:** Chỉ SE201 được cải thiện lên 6,5, kết quả đã duyệt trước mốc xét. Viết biểu thức tiên quyết SE301 sau khi thay dữ kiện, nêu các tập hành động còn khả thi và số tín chỉ thiếu toàn trích đoạn. Giải thích vì sao cải thiện không tự giảm phần thiếu.
3. **Kiểm tra nhánh thay thế:** Chỉ CS102 được cải thiện lên 7,5, đã duyệt đúng hạn. Lập hai dòng kết luận cho SE301 và CAP301, chỉ rõ điểm chặn trực tiếp và phía trước; kết luận nghĩa vụ DB201 có được xóa không. Đầu ra phải phân biệt nhánh HOẶC được thỏa mãn với học phần bắt buộc còn thiếu.
4. **Tổng hợp báo cáo tư vấn:** DB201 được duyệt đạt 5,5 và SE201 được cải thiện lên 6,0 trước hạn đăng ký K2. Lớp SE301 của K2 đã hết chỗ; sinh viên có yêu cầu chờ theo DKL-02 nhưng chưa được xác nhận suất. Lập báo cáo gồm phần thiếu bắt buộc/tự chọn, kết luận tiên quyết SE301, trạng thái đăng ký lớp và tác động tới lộ trình CAP301; viết một tiêu chí Given–When–Then ngăn hệ thống hứa chắc sinh viên sẽ học SE301 ở K2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Nhóm bắt buộc: công nhận **12/24**, thiếu **12** gồm DB201, SE301, CAP301. Nhóm tự chọn: công nhận **6/6**, thiếu **0**, vì ELE201 và ELE202 đủ 6 tín chỉ. Tổng: công nhận **18/30**, thiếu **12**. SE301 vẫn thiếu SE201 từ 6,0 và chưa đạt nhánh DB201 từ 5,0 hoặc CS102 từ 7,0; việc đạt tự chọn không thay đổi tiên quyết này.
2. Biểu thức còn lại là `Đúng VÀ (DB201 >= 5,0 HOẶC CS102 >= 7,0)`. Cần hoàn thành DB201 từ 5,0 hoặc cải thiện CS102 từ 7,0, với kết quả được phép sử dụng đúng hạn. Toàn trích đoạn vẫn thiếu **15 tín chỉ** như S0 vì SE201 vốn đã hoàn thành 3 tín chỉ; thay đổi chỉ giải phóng ngưỡng SE201. DB201 vẫn là nghĩa vụ chương trình và tiên quyết CAP301, nên chọn nhánh CS102 không thay thế được toàn bộ kế hoạch hoàn thành.
3. SE301: nhánh CS102 từ 7,0 đã đạt, nhưng SE201 vẫn 5,5 nên chưa đủ điều kiện. CAP301: thiếu trực tiếp DB201 và SE301; thiếu ngưỡng SE201 là chặn phía trước qua SE301. DB201 không được miễn chỉ vì nhánh CS102 đã đạt, vì đó là yêu cầu bắt buộc độc lập và là tiên quyết trực tiếp CAP301. Tổng thiếu tín chỉ vẫn **15**, không giảm nhờ cải thiện CS102 vốn đã được tính một lần.
4. Bắt buộc còn SE301 **3** và CAP301 **6**, tổng **9 tín chỉ**; tự chọn vẫn thiếu **3** vì ELE202 chưa thay đổi; tổng thiếu **12**. SE301 đủ tiên quyết được nêu nhưng chưa có lần đăng ký được chấp nhận vào lớp K2, chỉ đang chờ. Chưa bảo đảm hoàn thành SE301 đúng hạn để học CAP301 ở K3. Tiêu chí mẫu: **Cho trước** sinh viên đủ tiên quyết nhưng lớp SE301 K2 hết chỗ và yêu cầu còn ở danh sách chờ, **khi** sinh báo cáo lộ trình, **thì** hiển thị K2 là phương án chưa xác nhận và không ghi nhận đã đăng ký/đã giữ suất; lý do là quyền học thuật không tạo ra chỗ học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lớp DB201 bị hủy không làm mất nghĩa vụ học phần DB201 của chương trình? Lần thi lại có tự tạo thêm một lần đăng ký không?
2. Vì sao phải chốt cơ sở, khóa, chương trình và mốc phê duyệt thay vì chỉ dùng danh mục chương trình mới nhất?
3. Một nhân viên đề nghị cộng thêm 3 tín chỉ khi sinh viên cải thiện SE201. Vì sao cách tính này sai trong chính sách giả định?
4. Nếu QD-17 bị phát hiện chưa được phê duyệt và không có căn cứ khác xác nhận ST201, nên diễn đạt kết luận ra sao trước khi hoàn tất đối soát?
5. Phê duyệt ngoại lệ chỉ cho phép đăng ký SE301 trong K2 có tự hoàn thành SE201, DB201 hoặc SE301 không?
6. Nếu điểm phúc khảo được duyệt sau hạn chốt đăng ký, có thể dùng báo cáo tiến độ mới để kết luận quyết định từ chối đăng ký cũ là sai không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Học phần là đơn vị học thuật, lớp là lần mở trong một kỳ; hủy lớp chỉ làm mất phương án tổ chức học, không xóa yêu cầu DB201. Lần thi là hoạt động đánh giá thuộc lần đăng ký hoặc quyết định đánh giá được phép; thi lại không mặc nhiên tạo lần đăng ký mới hay thêm tín chỉ.
2. Các khóa/cơ sở có thể theo phiên bản và điều khoản chuyển tiếp khác nhau; kết quả chỉ dùng được tại mốc có hiệu lực phù hợp. Dùng danh mục mới nhất hoặc điểm duyệt muộn để xét mọi trường hợp sẽ làm thay đổi căn cứ mà không có quyết định áp dụng.
3. Học cải thiện thay đổi kết quả dùng xét điều kiện, không tạo thêm một nghĩa vụ chương trình đã hoàn thành. SE201 chỉ được tính **3 tín chỉ một lần**, nên phải theo dõi riêng tải học cải thiện và tín chỉ còn thiếu.
4. Ghi ST201 **chưa xác định do thiếu quyết định công nhận hợp lệ**, chuyển đối soát và nêu tổng tiến độ bị ảnh hưởng. Không tiếp tục khẳng định 3 tín chỉ đã được công nhận, cũng không kết luận phải học lại ngay vì căn cứ còn đang làm rõ.
5. Không. Ngoại lệ chỉ tác động tới quyền đăng ký đúng lớp/kỳ hoặc phạm vi được duyệt. Hoàn thành học phần và tích lũy tín chỉ vẫn cần kết quả hoặc quyết định công nhận riêng; không tự xóa nghĩa vụ DB201 hay ngưỡng SE201 cho mọi lần đăng ký sau.
6. Không tự động. Báo cáo mới phản ánh căn cứ mới; đánh giá quyết định cũ phải tái hiện kết quả và chính sách có hiệu lực tại mốc cũ. Nếu có điều khoản hồi tố hoặc quy trình xem xét lại, xử lý theo đúng thẩm quyền và lưu cả hai bản, không sửa lịch sử như thể điểm đã có từ đầu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi báo cáo xác định được cơ sở, khóa, phiên bản chương trình, chính sách và bản chụp dữ liệu.
- [ ] Phân biệt học phần, lớp học phần, kỳ, lần đăng ký và lần thi trong dữ liệu lẫn cách diễn đạt.
- [ ] Kết quả chưa duyệt hoặc đang học không được cộng vào tín chỉ đã công nhận.
- [ ] Mỗi kết quả chỉ được phân bổ trong giới hạn sử dụng; học lại/cải thiện không làm tăng trùng tín chỉ.
- [ ] Tách số tín chỉ còn thiếu với ngưỡng tiên quyết chưa đạt và tải học phải đăng ký.
- [ ] Biểu thức tiên quyết giữ đúng VÀ/HOẶC, dấu ngoặc, ngưỡng và mốc kiểm tra của từng nhánh.
- [ ] Nhóm tự chọn báo khoảng thiếu và lựa chọn hợp lệ, không biến tất cả mã chưa học thành nghĩa vụ.
- [ ] Tương đương, miễn học và ngoại lệ có quyết định, phạm vi, mục đích và hiệu lực rõ ràng.
- [ ] Thiếu căn cứ được trả về chưa xác định, kèm dữ liệu cần đối soát; không tự gán không đạt.
- [ ] Phương án kỳ học đã chỉ rõ giả định mở lớp, trùng lịch, chỗ học và danh sách chờ; không hứa chắc lộ trình khi chưa xác nhận.
- [ ] Có kiểm thử SE201 5,5 đã đủ tín chỉ nhưng chưa đủ ngưỡng 6,0, và CS102 đạt 7,0 không miễn DB201 khỏi chương trình.
- [ ] Khi phúc khảo/công nhận thay đổi kết quả, lưu được báo cáo trước/sau, căn cứ mới và tác động tới kỳ mục tiêu.

## Kết luận

Xác định học phần còn thiếu là kiểm tra mức đáp ứng **yêu cầu chương trình**; xác định điểm nghẽn tiên quyết là kiểm tra **khả năng đi tiếp**. Hai kết quả liên quan nhưng không thay thế nhau.

Một báo cáo đáng tin cậy phải tách học phần, lớp học phần, kỳ, lần đăng ký và lần thi; không đếm trùng tín chỉ; giữ nguyên lựa chọn VÀ/HOẶC; và nêu rõ cơ sở, phiên bản chính sách, bằng chứng cùng thời điểm đánh giá. Khi đưa ra phương án kỳ học, cần thể hiện điều kiện và rủi ro thực tế thay vì hứa chắc thời điểm hoàn thành.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra cứu khung về đánh giá kết quả, học lại, công nhận kết quả học tập và trách nhiệm ban hành quy định cụ thể của cơ sở. Tìm văn bản tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/); đối chiếu văn bản sửa đổi, hiệu lực tại mốc đánh giá và quy chế của cơ sở, không lấy ngưỡng giả định DK-03 làm quy định chung.
2. **European Commission, ECTS Users’ Guide (2015)** — Tra cứu tích lũy, chuyển đổi và công nhận tín chỉ, thông tin chương trình/học phần làm căn cứ lập lộ trình học tập. Tìm tài liệu tại [European Education Area](https://education.ec.europa.eu/); đây là nguồn tham chiếu mô hình tín chỉ, không thay thế quy chế học vụ Việt Nam hay chính sách CS-A.
3. **1EdTech, Comprehensive Learner Record Standard 2.0 (CLR)** — Tra cứu cách biểu diễn kết quả học tập, đơn vị cấp và bằng chứng để phân biệt kết quả được xác nhận với dữ liệu dự kiến trong báo cáo. Tìm đặc tả tại [1EdTech](https://www.1edtech.org/); chuẩn trao đổi bản ghi không tự quy định ngưỡng tiên quyết, cách phân bổ tín chỉ hoặc quyền đăng ký của từng trường.
