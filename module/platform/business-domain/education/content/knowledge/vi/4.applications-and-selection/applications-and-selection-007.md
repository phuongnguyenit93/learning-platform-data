# Xử lý đồng điểm tại ranh giới chỉ tiêu

> **Trọng tâm bài học:** Xác định nhóm đồng điểm thực sự cắt qua chỉ tiêu và lập kết quả xét tuyển có thể giải thích theo đúng rổ, dữ liệu chốt và phiên bản chính sách của cơ sở đào tạo. **Nguyên tắc cốt lõi:** Chỉ dùng tiêu chí đã được phép; nếu vẫn đồng hạng cho chỗ cuối, phải giữ ngoại lệ và chặn quyết định thiếu căn cứ thay vì tự thêm thứ tự kỹ thuật.

## Mục tiêu học tập

- Phân biệt đồng điểm xét tuyển với đồng hạng sau toàn bộ tiêu chí phụ, và phân biệt đề xuất phân bổ với quyết định trúng tuyển.
- Tính số chỗ còn lại và xác định nhóm ranh giới trên đúng tập lựa chọn hợp lệ của một rổ chỉ tiêu.
- Áp dụng lần lượt bộ tiêu chí S, M, L của CSĐT-M, TS-2028.1 mà không để tiêu chí phụ lấn át tiêu chí chính.
- Lập bộ kết quả, ngoại lệ và dấu vết phiên bản đủ để đối soát hoặc tái lập một lần chạy xét tuyển.
- Kiểm chứng các tình huống phúc khảo, bổ sung từ danh sách chờ và hai cán bộ cùng sử dụng chỗ cuối mà không tự thay đổi chính sách.

## 1. Vấn đề nghiệp vụ: cùng điểm nhưng không đủ chỗ

Khi số hồ sơ đủ điều kiện lớn hơn chỉ tiêu, một mức điểm có thể chứa nhiều thí sinh hơn số chỗ còn lại. Bài toán không chỉ là “sắp xếp giảm dần rồi lấy đủ N người”. Cơ sở đào tạo phải giải thích được vì sao hai hồ sơ có cùng điểm xét tuyển lại nhận kết quả khác nhau, hoặc vì sao một phần chỉ tiêu chưa thể chốt.

Một kết quả đúng cần đồng thời bảo đảm:

- Sử dụng đúng chỉ tiêu của ngành, chương trình, phương thức và đợt xét tuyển.
- Chỉ so sánh các hồ sơ thuộc cùng một tập cạnh tranh hợp lệ.
- Áp dụng đúng thứ tự tiêu chí đã được phê duyệt và công bố cho đối tượng đó.
- Không biến mã hồ sơ, thứ tự nhập dữ liệu hay thời điểm hệ thống xử lý thành tiêu chí ngầm.
- Giải thích được kết quả từ dữ liệu, phiên bản chính sách và lần chạy xét tuyển.
- Không đồng nhất “đủ điều kiện trúng tuyển”, “đã có quyết định trúng tuyển” và “đã nhập học”.

Trong bài này, mọi quy định mang mã **CSĐT-M, TS-2028.1** và mọi dữ liệu HSxx đều là **giả định học tập**, không phải quy định tuyển sinh hiện hành của một trường hay một quốc gia. Khi áp dụng thực tế phải lấy quy chế, đề án tuyển sinh và quyết định có hiệu lực của đúng cơ sở đào tạo, đúng năm tuyển sinh.

## 2. Đặt đúng ranh giới của đối tượng được xét

### 2.1. Chỉ tiêu nào đang được phân bổ?

Trước khi tìm nhóm đồng điểm, cần xác định một “rổ chỉ tiêu” cụ thể. Ví dụ:

| Thuộc tính | Giá trị trong tình huống |
|---|---|
| Cơ sở đào tạo | CSĐT-M |
| Năm tuyển sinh | 2028 |
| Chương trình | Kỹ thuật phần mềm, hệ chính quy |
| Phương thức | Điểm thi theo đề án giả định của trường |
| Đợt xét | Đợt 1 |
| Rổ chỉ tiêu | R-M-SE-2028-D1 |
| Chỉ tiêu được phép phân bổ trong lần chạy | 6 |
| Phiên bản chính sách | TS-2028.1 |
| Tập dữ liệu chốt | SNAP-01 |
| Phạm vi nguyện vọng | Đã xác định hồ sơ còn được xét trong rổ này |

Sáu chỗ là chỉ tiêu được cấp cho rổ trong tình huống, không phải toàn bộ chỉ tiêu ngành rồi lại cộng thêm các chỗ đã sử dụng ở đợt trước. Nếu rổ có phần dành riêng cho đối tượng khác hoặc dùng chung chỉ tiêu với phương thức khác, phải xác định phần đã phân bổ, phần giữ chỗ và cơ chế chuyển phần còn dư trước khi xếp hạng.

Không tự cộng các chỉ tiêu con nếu chúng thực chất là những cách trình bày khác nhau của cùng một hạn mức. Cũng không lấy chỗ của phương thức khác để xử lý đồng điểm nếu chưa có quyền điều chuyển.

### 2.2. Đơn vị so sánh là lựa chọn xét tuyển hợp lệ

Một người có thể có nhiều hồ sơ hoặc nhiều lựa chọn ngành, phương thức và nguyện vọng. Vì vậy cần phân biệt:

| Đối tượng | Ý nghĩa đối với xét tuyển |
|---|---|
| Thí sinh | Người tham gia tuyển sinh; có định danh chuẩn để chống trùng |
| Hồ sơ tuyển sinh | Bộ thông tin, minh chứng và trạng thái kiểm tra |
| Lựa chọn xét tuyển | Một lựa chọn chương trình, phương thức, nguyện vọng cụ thể |
| Rổ chỉ tiêu | Phạm vi mà các lựa chọn cạnh tranh số chỗ được cấp |
| Lần chạy xét tuyển | Một phép tính trên tập dữ liệu và chính sách đã chốt |
| Quyết định tuyển sinh | Kết quả được người có thẩm quyền phê duyệt theo quy trình |
| Hồ sơ nhập học | Bước sau tuyển sinh; không được suy ra chỉ từ thứ hạng |

Nếu cùng một thí sinh xuất hiện hai lần trong cùng rổ vì trùng hồ sơ, không được để người đó chiếm hai chỗ. Nếu các lựa chọn thuộc hệ thống điều phối nguyện vọng, kết quả ở một rổ còn phải tuân thủ quy tắc điều phối đã được xác định. Không được tự đặt quy tắc “một người chỉ có một lựa chọn trong toàn trường” nếu chính sách không quy định như vậy.

### 2.3. Không nhầm với tranh suất lớp học phần

Đồng điểm tuyển sinh là phân bổ khả năng được tuyển vào chương trình. Đây không phải bài toán tranh suất cuối của một lớp học phần.

- **Học phần** là đơn vị nội dung, tín chỉ và yêu cầu học tập trong chương trình.
- **Lớp học phần** là một lần tổ chức giảng dạy học phần, có lịch và sức chứa.
- **Kỳ học** là khoảng thời gian đào tạo mà lớp học phần được tổ chức.
- **Lần đăng ký** ghi nhận việc một người học đăng ký vào lớp học phần trong một kỳ.
- **Lần thi** ghi nhận một lần dự thi hoặc được đánh giá, không phải một hồ sơ tuyển sinh.

Sau nhập học, khóa tuyển và phiên bản chương trình áp dụng mới là căn cứ kiểm tra điều kiện tiên quyết, học lại, lịch học, lần thi và công nhận tín chỉ. Không đem điểm tuyển sinh dùng để giải quyết đồng hạng đăng ký lớp, hoặc xem trúng tuyển là đã được công nhận tín chỉ.

## 3. “Đồng điểm” phải được định nghĩa bằng chính sách

### 3.1. Tách dữ liệu gốc, điểm xét và điểm hiển thị

Điểm xuất hiện trên màn hình có thể đã được làm tròn. Hai giá trị cùng hiển thị 27,50 chưa chắc được coi là đồng điểm khi xét tuyển.

Cần chỉ rõ ít nhất:

1. Nguồn điểm và phiên bản kết quả đã xác minh.
2. Công thức tính điểm xét tuyển cho từng phương thức.
3. Điểm ưu tiên được tính ở bước nào, trên thang điểm nào.
4. Quy tắc quy đổi, làm tròn, số chữ số và thời điểm làm tròn.
5. Giá trị nào dùng để so sánh, giá trị nào chỉ để hiển thị.
6. Thứ tự tiêu chí phụ và cách xử lý giá trị thiếu.
7. Cách xử lý khi tất cả tiêu chí được phép sử dụng vẫn bằng nhau.

Không được cộng điểm ưu tiên lần thứ hai chỉ vì cần phá đồng điểm. Nếu ưu tiên đã nằm trong tổng điểm, chỉ sử dụng thêm thuộc tính ưu tiên khi chính sách nêu rõ một tiêu chí riêng và cách áp dụng của nó.

Ví dụ hai điểm 27,495 và 27,504 có thể cùng hiển thị 27,50. Chính sách có thể quy định so sánh điểm sau làm tròn hoặc so sánh giá trị chuẩn trước hiển thị. Không có lựa chọn mặc định đúng cho mọi cơ sở đào tạo.

### 3.2. Hai tầng đồng điểm

- **Đồng điểm xét tuyển:** bằng nhau ở điểm chính dùng để xếp hạng.
- **Đồng hạng sau tiêu chí phụ:** vẫn bằng nhau sau toàn bộ tiêu chí được phép sử dụng.

Một nhóm đồng điểm xét tuyển có thể được tách thành nhiều nhóm theo tiêu chí phụ. Hệ thống chỉ phải dừng vì thiếu căn cứ phân bổ khi một nhóm còn đồng hạng ở cấp cuối cắt qua số chỗ còn lại.

Ví dụ một nhóm có bốn người cùng tổng điểm nhưng còn hai chỗ: nếu tiêu chí phụ phân biệt được đúng hai người cao nhất thì có thể chọn đủ hai. Nếu tiêu chí phụ chỉ xác định được một người cao hơn và hai người vẫn ngang nhau cho chỗ cuối, thì chỗ cuối vẫn chưa giải quyết được.

### 3.3. Thứ tự từ điển, không phải tổng điểm tự chế

Giả sử chính sách quy định:

> So sánh điểm xét tuyển trước; nếu bằng nhau, so sánh điểm môn nền tảng; nếu tiếp tục bằng nhau, so sánh điểm ngoại ngữ.

Đây là so sánh theo thứ tự ưu tiên. Không được biến thành tổng có trọng số như “tổng điểm × 100 + môn nền tảng × 10 + ngoại ngữ” khi chính sách không cho phép. Cách gộp tự chế có thể làm tiêu chí phụ lấn át tiêu chí chính.

Cũng không tự mở thêm tiêu chí:

- Nộp hồ sơ sớm hơn.
- Mã hồ sơ nhỏ hơn.
- Tên đứng trước trong bảng chữ cái.
- Nhân viên duyệt trước.
- Kết nối đến hệ thống nhanh hơn.
- Có đủ số điện thoại, email hoặc ảnh đại diện sớm hơn.

Các thuộc tính đó chỉ được tham gia quyết định khi có căn cứ chính sách hợp lệ, được áp dụng đúng phạm vi. Chúng không trở thành hợp lệ chỉ vì dễ dùng trong phần mềm.

## 4. Chính sách giả định dùng xuyên suốt bài

Đối với rổ R-M-SE-2028-D1, chính sách **TS-2028.1 của CSĐT-M** quy định trong tình huống:

| Mã | Quy định giả định |
|---|---|
| R1 | Xét các lựa chọn hợp lệ tại SNAP-01, đã kiểm tra điều kiện, không bị rút và không trùng trong rổ |
| R2 | Có 6 chỗ được cấp, không được tự vượt chỉ tiêu hoặc điều chuyển từ rổ khác |
| R3 | Điểm xét tuyển S đã bao gồm phần ưu tiên hợp lệ; so sánh trên thang chuẩn với hai chữ số thập phân |
| R4 | Xếp giảm dần theo S; nếu bằng S, xếp giảm dần theo điểm môn nền tảng M |
| R5 | Nếu tiếp tục bằng nhau, xếp giảm dần theo điểm ngoại ngữ L |
| R6 | Nếu vẫn đồng hạng mà số người lớn hơn số chỗ còn lại, ghi nhận chưa thể phân bổ nhóm đó và chuyển cấp có thẩm quyền xử lý theo quy trình |
| R7 | Không dùng thời điểm nộp, mã hồ sơ, ngẫu nhiên hoặc xét vượt chỉ tiêu làm tiêu chí dự phòng |
| R8 | Kết quả tính toán là đề xuất; quyết định chính thức cần được phê duyệt và công bố theo quy trình của trường |

Ở đây, M và L là các trường dữ liệu đã xác minh, có cách lấy cụ thể trong đề án giả định. S đã được tính hợp lệ ở bước trước. Bài học không tự suy ra công thức S từ M và L.

R6 không có nghĩa là người phê duyệt được tùy ý chọn một người. Nó chỉ tạo một điểm dừng có kiểm soát để xử lý thiếu căn cứ. Nếu cần một cơ chế bổ sung, cơ sở đào tạo phải xác minh thẩm quyền, tính áp dụng, việc công bố và cách xử lý đối tượng chịu ảnh hưởng trước khi dùng; phần mềm không tự chữa khoảng trống chính sách bằng một thứ tự kỹ thuật.

## 5. Sản phẩm mẫu: bốn người cùng điểm, hai chỗ còn lại

Mục 5 dưới đây là một ca đầu-cuối: tiếp nhận phạm vi và dữ liệu đã chốt, áp dụng TS-2028.1, tạo bộ kết quả RUN-01, ghi nhận ngoại lệ và xác định điều kiện chuyển sang phê duyệt. Kết thúc hợp lệ của ca gốc là **đề xuất năm chỗ và ngoại lệ một chỗ**, không phải cố tạo sáu quyết định trúng tuyển.

### 5.1. Dữ liệu đã chốt

Tất cả lựa chọn dưới đây đều đã qua kiểm tra điều kiện của R1, có dữ liệu đầy đủ và thuộc cùng rổ. Không có ràng buộc nguyện vọng chưa xử lý trong bộ dữ liệu này.

| Mã lựa chọn | Thí sinh | Điểm S | Môn nền tảng M | Ngoại ngữ L |
|---|---|---:|---:|---:|
| LC01 | HS01 | 29,00 | 9,00 | 8,50 |
| LC02 | HS02 | 28,50 | 8,75 | 8,75 |
| LC03 | HS03 | 28,00 | 9,00 | 8,00 |
| LC04 | HS04 | 27,75 | 8,50 | 8,50 |
| LC05 | HS05 | 27,50 | 9,00 | 8,00 |
| LC06 | HS06 | 27,50 | 8,75 | 8,50 |
| LC07 | HS07 | 27,50 | 8,75 | 8,50 |
| LC08 | HS08 | 27,50 | 8,25 | 9,25 |
| LC09 | HS09 | 27,25 | 9,50 | 8,75 |
| LC10 | HS10 | 26,75 | 9,00 | 9,00 |

Mã lựa chọn và mã thí sinh chỉ dùng để truy vết, không tham gia xếp hạng.

### 5.2. Tìm ranh giới bằng số lượng, không chỉ nhìn điểm

Gọi:

- Q = 6: số chỗ được cấp.
- H = 4: số lựa chọn có S lớn hơn 27,50.
- T = 4: số lựa chọn có S bằng 27,50.
- R = Q − H = 2: số chỗ còn lại cho nhóm đồng điểm.

Vì **H < Q < H + T**, nhóm điểm 27,50 cắt qua ranh giới chỉ tiêu. Không thể kết luận “tất cả từ 27,50 đều được chọn”.

Ba tình huống tổng quát:

| Điều kiện | Ý nghĩa |
|---|---|
| H + T ≤ Q | Cả nhóm còn đủ chỗ, không cần tách nhóm vì chỉ tiêu |
| H ≥ Q | Chỉ tiêu đã được xử lý ở các mức cao hơn; nhóm này không nằm ở ranh giới được chọn |
| H < Q < H + T | Phải phân bổ R chỗ cho T người theo tiêu chí được phép |

Những điều kiện này chỉ áp dụng khi đã xác định đúng tập hợp đủ điều kiện và không có hạn mức chéo chưa được xử lý.

### 5.3. Áp dụng từng tiêu chí

1. **HS01–HS04:** có S cao hơn nhóm ranh giới, chiếm bốn chỗ trong đề xuất.
2. **HS05:** cao nhất về M trong nhóm S = 27,50, được thêm một chỗ.
3. **HS06 và HS07:** cùng S, cùng M và cùng L. Hai người cạnh tranh một chỗ cuối.
4. **HS08:** có M thấp hơn HS06/HS07, dù L cao hơn; L không được vượt qua M.
5. **HS09:** M cao nhưng S thấp hơn; không được vượt qua nhóm S = 27,50.
6. **HS10:** tiếp tục nằm dưới nhóm ranh giới.

Kết quả tính toán:

| Nhóm | Số người | Trạng thái phân bổ trong đề xuất | Giải thích |
|---|---:|---|---|
| HS01–HS04 | 4 | Được phân bổ chỗ | Điểm S cao hơn nhóm ranh giới |
| HS05 | 1 | Được phân bổ chỗ | Cao hơn theo M trong nhóm S = 27,50 |
| HS06–HS07 | 2 | Chờ xử lý đồng hạng cho 1 chỗ | Bằng nhau ở toàn bộ khóa (S, M, L) |
| HS08 | 1 | Chưa được phân bổ chỗ trong lần chạy | Thấp hơn theo M |
| HS09–HS10 | 2 | Chưa được phân bổ chỗ trong lần chạy | Thấp hơn theo S |

Có **5 chỗ đã phân bổ trong đề xuất và 1 chỗ chưa thể phân bổ**, không phải sáu người đã trúng tuyển. Việc phê duyệt phần đã giải quyết hoặc chờ toàn bộ rổ phải theo quy trình của CSĐT-M; chương trình không tự công bố một phần.

Không được bỏ qua nhóm HS06–HS07 để chuyển chỗ cuối cho HS08. Khoảng trống phân bổ đang bị ràng buộc bởi một nhóm có thứ tự ưu tiên cao hơn.

### 5.4. Điểm ranh giới chưa mô tả đủ kết quả

Nếu chỉ công bố “điểm chuẩn 27,50”, người đọc có thể hiểu rằng HS05–HS08 có kết quả giống nhau.

Trong tình huống này cần ghi nhận:

- Điểm ranh giới: 27,50.
- Bộ tiêu chí đang áp dụng: S, rồi M, rồi L.
- Nhóm đồng hạng chưa xử lý: HS06–HS07.
- Số chỗ còn lại gắn với nhóm: 1.
- Trạng thái phê duyệt: chưa hoàn tất theo R6.

Khi công bố chính thức, nội dung và dữ liệu được phép công khai phải theo chính sách của cơ sở đào tạo. Không dùng bảng nội bộ chứa thông tin cá nhân làm danh sách công khai mặc định.

### 5.5. Bộ kết quả bàn giao hoàn chỉnh của RUN-01

Đầu vào của sản phẩm là SNAP-01 gồm mười lựa chọn ở mục 5.1, rổ R-M-SE-2028-D1 có Q = 6, chính sách TS-2028.1. Không có chỗ đã cam kết hoặc đang giữ từ lần trước trong rổ giả định này. Bộ bàn giao nội bộ gồm:

| Thành phần | Nội dung hoàn tất cho ca gốc |
|---|---|
| Định danh lần chạy | RUN-01; CSĐT-M; R-M-SE-2028-D1; SNAP-01; TS-2028.1 |
| Đề xuất phân bổ | LC01, LC02, LC03, LC04, LC05; mỗi lựa chọn một chỗ; tổng 5 |
| Ngoại lệ EX-01 | LC06 và LC07 cùng khóa (27,50; 8,75; 8,50), cạnh tranh 1 chỗ; lý do R6_ALL_ALLOWED_CRITERIA_EQUAL |
| Phần chưa được phân bổ | LC08 thấp hơn theo M; LC09 và LC10 thấp hơn theo S; không được vượt nhóm EX-01 |
| Đối soát chỉ tiêu | 5 chỗ trong đề xuất + 1 chỗ chưa phân bổ gắn EX-01 = 6; không có chỗ thứ bảy |
| Trạng thái hiệu lực | RUN-01 là bản đề xuất; chưa có quyết định trúng tuyển hoặc lời mời nhập học phát sinh từ bản nháp |
| Hồ sơ chuyển xử lý | EX-01 kèm khóa so sánh, hai lựa chọn liên quan, một chỗ đang vướng, R6/R7 và yêu cầu kết luận có căn cứ từ cấp có thẩm quyền |
| Điểm chặn và bước tiếp | Chặn chốt đủ sáu chỗ; giữ EX-01 mở nếu chưa có căn cứ giải quyết. Phần năm chỗ chỉ chuyển phê duyệt/công bố khi quy trình CSĐT-M cho phép; mọi thay thế cần bản được duyệt và liên kết RUN-01 |

**Ba quyết định thiết kế và lý do:**

1. **Lưu nhóm đồng hạng thay vì gán thứ hạng riêng cho LC06, LC07:** hai lựa chọn không khác nhau theo tiêu chí được phép, nên một thứ tự hiển thị không thể tạo quyền nhận chỗ.
2. **Tách đối soát chỉ tiêu khỏi phê duyệt:** năm dòng được phân bổ trong đề xuất chứng minh phép tính, không chứng minh năm quyết định đã có hiệu lực. Điều này tránh phát lời mời từ bản nháp.
3. **Gắn ngoại lệ với snapshot và chính sách:** cùng một cặp thí sinh có thể không còn đồng hạng sau phúc khảo hợp lệ; lưu phiên bản giúp giải thích cả kết quả cũ và mới mà không sửa lịch sử.

**Tiêu chí nghiệm thu bộ kết quả:**

| Mã | Given — Dữ kiện | When — Hành động | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC01 | Đúng SNAP-01, Q = 6, TS-2028.1 | Tính RUN-01 | Có đúng năm lựa chọn được phân bổ trong đề xuất, EX-01 gồm LC06/LC07 cho một chỗ; LC08–LC10 chưa được phân bổ |
| AC02 | EX-01 còn mở và chưa có căn cứ bổ sung hợp lệ | Cán bộ yêu cầu chọn LC06 do mã nhỏ hơn hoặc chốt đủ sáu chỗ | Không phát sinh phân bổ thứ sáu; lưu lý do từ chối theo R6/R7 và tiếp tục chuyển xử lý ngoại lệ |
| AC03 | SNAP-01 và chính sách không đổi | Đảo thứ tự các dòng đầu vào rồi tính lại | Tập kết quả, nhóm ngoại lệ và lý do không đổi; không tạo thêm quyết định hay chỗ giữ |
| AC04 | RUN-01 chưa được phê duyệt theo R8 | Yêu cầu công bố như kết quả trúng tuyển chính thức | Chặn công bố chính thức từ bản nháp; không suy ra đã nhập học từ trạng thái phân bổ |

Nhánh ngoại lệ EX-01 là một đầu ra cần được quản lý, không phải lỗi của phép tính. Nếu chỉ tiêu được điều chỉnh hợp lệ thành 7 trước lần chạy mới, nhóm LC06/LC07 vừa đủ hai chỗ; ghi căn cứ mới, tạo lần chạy khác và đóng/thay thế ngoại lệ theo quy trình, không sửa Q của RUN-01.

## 6. Luồng xử lý nghiệp vụ

### 6.1. Các bước của một lần xét

```mermaid
flowchart TD
    A["Chốt rổ chỉ tiêu và phiên bản chính sách"] --> B["Chốt hồ sơ hợp lệ, điểm và lựa chọn còn được xét"]
    B --> C["Tạo lần chạy và sắp nhóm theo toàn bộ tiêu chí được phép"]
    C --> D{"Còn chỗ và còn nhóm chưa xét?"}
    D -->|Có| E{"Nhóm đồng hạng cuối đủ chỗ?"}
    E -->|Có| F["Phân bổ cả nhóm và giảm số chỗ còn lại"]
    F --> D
    E -->|Không| G["Ghi ngoại lệ và gắn chỗ còn lại với nhóm"]
    G --> H["Dừng phân bổ nhóm này và các nhóm thấp hơn"]
    D -->|Không| I["Đối soát chỉ tiêu, kết quả và lý do"]
    H --> I
    I --> J{"Có ngoại lệ còn mở?"}
    J -->|Có| K["Chuyển xử lý có thẩm quyền và chặn chốt đủ chỉ tiêu"]
    J -->|Không| L["Trình phê duyệt đúng phiên bản kết quả"]
    K --> M["Chờ căn cứ hợp lệ; phần đã rõ theo quy trình trường"]
    L --> N["Công bố hoặc thông báo bản đã duyệt đúng phạm vi"]
```

Sơ đồ đã gom các tiêu chí S, M, L vào bước lập nhóm đồng hạng cuối. Đi đến nhánh không đủ chỗ nghĩa là không còn tiêu chí hợp lệ nào để tách nhóm, không phải bỏ qua tiêu chí phụ. Nếu cần thay đổi chính sách hoặc dữ liệu, phải tạo căn cứ và lần chạy mới; nhánh chuyển xử lý không tự động dẫn đến quyền chọn một người.

Mã giả diễn đạt quy tắc, không phải thiết kế thuật toán cho mọi loại tuyển sinh:

```text
remaining = quota_of_this_run
groups = group_and_order(eligible_choices, allowed_criteria)

for group in groups:
    if remaining == 0:
        mark(group, NOT_ALLOCATED_IN_RUN)
        continue

    if size(group) <= remaining:
        allocate(group)
        remaining = remaining - size(group)
        continue

    # group đã bằng nhau sau toàn bộ tiêu chí được phép.
    mark(group, BOUNDARY_TIE_UNRESOLVED)
    bind_unallocated_places_to(group, remaining)
    mark_all_lower_groups(NOT_ALLOCATED_IN_RUN)
    stop
```

Hàm group_and_order phải dùng toàn bộ thứ tự hợp lệ, không thêm ID ở cuối để biến mọi người thành thứ hạng duy nhất. Có thể dùng ID để trình bày ổn định các dòng trong một nhóm, nhưng quyết định của cả nhóm không được phụ thuộc thứ tự trình bày đó.

Trong ví dụ, các nhóm cuối cùng lần lượt là: HS01; HS02; HS03; HS04; HS05; {HS06, HS07}; HS08; HS09; HS10. Khi tới nhóm hai người, remaining = 1 nên phát sinh ngoại lệ R6.

### 6.2. Không trộn trạng thái hồ sơ và trạng thái kết quả

| Trục trạng thái | Ví dụ | Vì sao phải tách |
|---|---|---|
| Hồ sơ | Thiếu minh chứng, đã xác minh, không hợp lệ | Quyết định có được đưa vào tập xét hay không |
| Lựa chọn | Còn hiệu lực, đã rút, không còn được xét theo điều phối | Quyết định lựa chọn có còn tham gia rổ không |
| Kết quả tính toán | Được phân bổ, chưa được phân bổ, đồng hạng chưa xử lý | Chỉ phản ánh một lần chạy |
| Phê duyệt | Bản nháp, chờ duyệt, đã duyệt, bị thay thế | Phân biệt tính toán và quyết định có hiệu lực |
| Nhập học | Chưa xác nhận, đã xác nhận, đã hoàn tất theo quy trình | Không phải thứ hạng xét tuyển |

Thiếu điểm môn phụ không đồng nghĩa điểm bằng 0; chờ xử lý đồng hạng không đồng nghĩa thiếu hồ sơ. Người học cũng không trở thành sinh viên chỉ vì phần mềm đánh dấu “được phân bổ”.

### 6.3. Điểm dừng cần nhìn thấy được

Một ngoại lệ cần có ít nhất:

- Mã rổ, lần chạy, nhóm đồng hạng và số chỗ liên quan.
- Bộ giá trị so sánh chung và tiêu chí cuối đã dùng.
- Quy định cho phép chuyển xử lý, vai trò được tiếp nhận.
- Hạn xử lý theo kế hoạch của đợt xét nếu đã được quy định.
- Những thao tác đang bị chặn, chẳng hạn phê duyệt đủ sáu chỗ.
- Kết luận có căn cứ, người phê duyệt và tài liệu liên quan.

Nút “chọn thủ công” không thay thế một quy trình hợp lệ. Nếu người có thẩm quyền chỉ xác nhận lại rằng chưa có cơ chế xử lý, ngoại lệ vẫn còn mở.

## 7. Dữ liệu phải lưu để giải thích và tái lập

Một kết quả đáng tin không chỉ lưu một trường “đậu/rớt”.

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Phạm vi chính sách | Cơ sở đào tạo, năm, chương trình, phương thức, đợt, đối tượng áp dụng |
| Phiên bản chính sách | Mã phiên bản, hiệu lực, căn cứ phê duyệt, tiêu chí theo thứ tự |
| Chỉ tiêu | Mã rổ, hạn mức cho lần chạy, phân bổ trước đó nếu có, phần giữ riêng, điều chuyển được duyệt |
| Dữ liệu đầu vào | Mã snapshot, thời điểm chốt, phiên bản điểm, minh chứng hợp lệ, trạng thái lựa chọn |
| Lần chạy | Mã run, thời điểm chạy, người yêu cầu, trạng thái, phiên bản quy tắc thực thi |
| Kết quả từng lựa chọn | Giá trị S/M/L, nhóm đồng hạng, trạng thái phân bổ, lý do, số chỗ tại ranh giới |
| Phê duyệt | Quyết định, người có thẩm quyền, thời điểm, phiên bản kết quả được duyệt |
| Thay đổi | Giá trị trước/sau, lý do, nguồn thay đổi, liên kết lần chạy thay thế |

Ví dụ bản ghi giải thích cho HS06:

```yaml
institution: CSĐT-M
policyVersion: TS-2028.1
quotaPool: R-M-SE-2028-D1
snapshot: SNAP-01
selectionRun: RUN-01
choiceId: LC06
candidateId: HS06
comparisonValues:
  S: "27.50"
  M: "8.75"
  L: "8.50"
tieGroup: TG-S2750-M875-L850
tieGroupSize: 2
placesAvailableForGroup: 1
allocationStatus: BOUNDARY_TIE_UNRESOLVED
reason: R6_ALL_ALLOWED_CRITERIA_EQUAL
approvalStatus: DRAFT
```

Đây là minh họa dữ liệu nghiệp vụ, không phải cấu trúc lưu trữ bắt buộc. TG-S2750-M875-L850 chỉ nhận diện nhóm trong lần chạy; không được coi là một nhóm vĩnh viễn sau khi điểm thay đổi.

Cần bảo toàn dữ liệu đầu vào hoặc khả năng truy hồi chính xác phiên bản đã dùng. Chỉ lưu thời điểm chạy nhưng đọc lại điểm “mới nhất” sẽ không tái lập được kết quả cũ.

## 8. Khi chính sách có cơ chế giải quyết đồng hạng

Không có một cách xử lý cuối cùng đúng cho mọi trường. Mỗi lựa chọn dưới đây chỉ được dùng khi có căn cứ áp dụng rõ ràng:

| Cơ chế có thể gặp | Câu hỏi nghiệp vụ phải khóa |
|---|---|
| Thêm tiêu chí đã công bố | Thứ tự, chiều so sánh, nguồn minh chứng, trường hợp thiếu dữ liệu là gì? |
| Tiếp nhận cả nhóm | Có được vượt hạn mức không, ai phê duyệt và sức chứa đào tạo có đáp ứng không? |
| Bốc thăm theo quy trình được phép | Tập tham gia, số chỗ, người giám sát, biên bản và cách kiểm chứng kết quả là gì? |
| Đánh giá bổ sung | Có thẩm quyền tổ chức không, tiêu chuẩn đánh giá, lịch và quyền phản hồi được quy định thế nào? |
| Điều chuyển chỉ tiêu | Rổ nguồn và đích, số lượng, giới hạn và hiệu lực quyết định là gì? |
| Chờ hướng dẫn hoặc xử lý có thẩm quyền | Có được công bố phần đã rõ không, ngoại lệ còn lại được theo dõi và thông báo ra sao? |

Trong **TS-2028.1**, không được tự chọn bốn cơ chế đầu để lấp chỗ. Một cơ chế “được trường khác sử dụng” không có hiệu lực tại CSĐT-M.

Nếu nhận được văn bản hướng dẫn mới, phải kiểm tra đây là giải thích chính sách hiện hành, sửa sai hay thay đổi chính sách; có áp dụng được cho đợt đang xét và nhóm đang chờ không. Không ghi đè nội dung TS-2028.1 thành một phiên bản khác rồi giả vờ RUN-01 đã sử dụng nó.

Khi có căn cứ hợp lệ để chạy lại:

1. Lưu quyết định và phạm vi áp dụng.
2. Tạo phiên bản chính sách hoặc bản diễn giải được kiểm soát theo quy trình.
3. Chốt dữ liệu cần thiết, tạo lần chạy mới.
4. So sánh người được lợi, người bị ảnh hưởng và thay đổi số chỗ.
5. Phê duyệt trước khi thay thế kết quả có hiệu lực.
6. Giữ liên kết từ kết quả mới về kết quả cũ.

Nếu kết quả cũ đã được công bố hoặc người trúng tuyển đã xác nhận nhập học, không coi chạy lại là thao tác kỹ thuật vô hại.

## 9. Thay đổi điểm, danh sách chờ và tranh chỗ cuối

### 9.1. Phúc khảo làm thay đổi thứ hạng

Phúc khảo điểm thi và khiếu nại về kết quả xét tuyển là hai quy trình khác nhau. Một đơn phúc khảo chưa có kết quả chính thức không tự làm tăng S hoặc M.

Giả sử sau RUN-01, kết quả phúc khảo hợp lệ làm **M của HS07 từ 8,75 thành 9,00**, còn S vẫn là 27,50 theo dữ kiện điều chỉnh được xác nhận. Không được tự tính lại S từ M trong bài này vì công thức S không được cung cấp.

Nếu kết quả mới được phép dùng trong đợt đang xét:

- HS05 và HS07 cùng M = 9,00.
- L của HS07 = 8,50 cao hơn HS05 = 8,00.
- Cả hai vẫn nằm trong hai chỗ của nhóm S = 27,50.
- HS06 không còn đồng hạng với HS07 và chưa được phân bổ chỗ.
- Tạo snapshot và lần chạy mới, không sửa dấu vết RUN-01.

Nếu thay đổi M trên thực tế cũng làm đổi S theo công thức của trường, phải tính lại S đúng phiên bản trước khi xếp hạng. Không được giữ S cũ chỉ để đạt một kết quả mong muốn.

Nếu kết quả phúc khảo đến sau mốc chốt, việc có tiếp nhận và xử lý hồi tố hay không phải theo chính sách cụ thể. Không đặt mặc định “mọi phúc khảo đến muộn đều bị bỏ qua” hoặc “luôn đẩy người khác ra”.

### 9.2. Có chỗ trống không đồng nghĩa gọi người đầu danh sách

Giả sử có người rút hoặc không hoàn tất xác nhận đúng quy định. Trước khi mời bổ sung cần xác minh:

- Chỗ đó đã thực sự được giải phóng hay còn trong thời gian giữ chỗ.
- Có được bổ sung trong cùng đợt không, hay phải chuyển sang đợt khác.
- Thí sinh trong danh sách chờ còn đủ điều kiện và còn lựa chọn hợp lệ không.
- Danh sách chờ có thứ tự hợp lệ hay còn nhóm đồng hạng chưa giải quyết.
- Chính sách có yêu cầu cập nhật điểm, kiểm tra điều phối nguyện vọng hoặc tính lại cả rổ không.

Nếu danh sách chờ có hai người đồng hạng đầu và chỉ còn một chỗ, việc gọi điện được cho một người trước không tự là tiêu chí lựa chọn. Đây vẫn là vấn đề đồng hạng ở ranh giới.

### 9.3. Hai cán bộ cùng phân bổ chỗ cuối

Một chỗ đã được giữ bởi một lời mời còn hiệu lực không được xem là trống cho cán bộ khác. Cần một trạng thái phân bổ dùng chung, không chỉ hai bảng tính riêng.

Với rổ hạn mức cứng, kiểm soát tại cùng một thời điểm phải bảo đảm:

**Số chỗ đã cam kết còn hiệu lực + số chỗ đang giữ hợp lệ ≤ chỉ tiêu được cấp.**

Hai nhóm phải loại trừ nhau: một chỗ chuyển từ đang giữ sang đã cam kết không được bị đếm hai lần. Số đã nhập học thường là một tập con của số đã cam kết, không phải một số cộng thêm độc lập.

Quy tắc nghiệp vụ khi có xung đột:

- Kiểm tra lại phiên bản rổ và số chỗ trước lúc chốt.
- Nếu dữ liệu đã đổi, dừng đề xuất cũ và đối soát, không cố lưu cho đủ chỉ tiêu.
- Gửi lại cùng một yêu cầu phê duyệt không được tạo thêm một quyết định hay một chỗ giữ.
- Hết hạn lời mời chỉ giải phóng chỗ khi điều kiện hết hạn đã được xác nhận theo quy trình.
- Mọi ngoại lệ vượt chỉ tiêu phải là một quyết định có căn cứ, không phải hậu quả của hai người thao tác đồng thời.

Đây là tranh chỗ trong quy trình tuyển sinh, không phải cơ chế “ai bấm đăng ký trước thắng” của một lớp học phần.

## 10. Một số biên dễ làm sai

| Tình huống | Xử lý cần thể hiện |
|---|---|
| Tổng số hồ sơ hợp lệ ít hơn chỉ tiêu | Phân bổ theo điều kiện chính sách; không cần tạo một tiêu chí phụ để phân biệt người không cạnh tranh chỗ |
| Nhóm đồng điểm vừa khít số chỗ còn lại | Chọn cả nhóm; không loại thêm chỉ vì tồn tại đồng điểm |
| Thiếu điểm L trong nhóm cần dùng L | Đưa về kiểm tra dữ liệu theo quy định; không tự điền 0 hay coi là cao nhất |
| Hai phương thức có thang điểm khác nhau | Không xếp chung điểm thô; cần quy tắc chung hoặc rổ riêng đã được xác định |
| Ưu tiên đã nằm trong S | Không cộng lần nữa; chỉ dùng tiêu chí riêng nếu chính sách thực sự cho phép |
| Người nộp hai hồ sơ | Đối soát định danh và lựa chọn; không tự xóa một người chỉ vì trùng họ tên |
| Rút hồ sơ sau snapshot | Không âm thầm đổi snapshot; xác định thời điểm có hiệu lực và lần chạy cần thay thế |
| Tăng chỉ tiêu sau khi đã chạy | Kiểm tra quyết định điều chỉnh, tạo lần chạy có căn cứ mới; không sửa Q của lần cũ |
| Phê duyệt một bản trong khi có bản tính mới | Phải chọn rõ phiên bản được duyệt; chặn dùng nhầm bản hết hiệu lực |
| Chuyển trường hoặc công nhận tín chỉ | Là quy trình riêng gắn với hồ sơ học tập và chương trình áp dụng; không tự cộng tín chỉ vào điểm tuyển sinh |

Một thay đổi chương trình cho khóa nhập học mới cũng không tự đổi thứ tự xét tuyển nếu đề án tuyển sinh không thay đổi tương ứng. Ngược lại, được tuyển vào chương trình không miễn việc kiểm chứng điều kiện học vụ của chương trình áp dụng cho khóa đó.

## 11. Các kiểm chứng nghiệp vụ trước khi chốt

Không cần lặp lại toàn bộ kỹ thuật BA cơ bản. Với bài toán này, trọng tâm là các quy tắc có thể đối soát trực tiếp:

| Mã | Dữ kiện kiểm chứng | Kết quả cần có |
|---|---|---|
| K01 | Dữ liệu ở mục 5, Q = 6, TS-2028.1 | 5 chỗ trong đề xuất; HS06–HS07 chờ xử lý cho 1 chỗ; không vượt 6 |
| K02 | Đảo thứ tự các dòng đầu vào của K01 | Kết quả và nhóm đồng hạng không đổi |
| K03 | Chỉ đổi mã LC06 và LC07, giữ nguyên người và điểm | Không đổi quyền được chọn; ID không phá đồng hạng |
| K04 | Chỉ còn HS05 và HS06 trong nhóm S = 27,50, bốn người cao hơn vẫn còn | Cả HS05 và HS06 được phân bổ; không còn ngoại lệ ranh giới |
| K05 | K01 nhưng thiếu L của HS06 trước lúc chốt dữ liệu | Không tự coi L = 0; xử lý thiếu dữ liệu theo chính sách trước khi chốt kết quả liên quan |
| K06 | HS08 có L cao nhất nhóm nhưng M thấp hơn | Không vượt HS05, HS06 hay HS07 bằng L |
| K07 | HS09 có M cao hơn mọi người trong nhóm S = 27,50 | Vẫn không vượt nhóm có S cao hơn |
| K08 | Cùng dữ liệu đã chốt, cùng chính sách, chạy lại không có thay đổi | Kết quả và lý do tương đương; không phát sinh quyết định/chỗ giữ trùng |
| K09 | Có kết quả phúc khảo hợp lệ như mục 9.1 và được tiếp nhận | Lần chạy mới chọn HS01–HS05 và HS07; giữ nguyên lịch sử RUN-01 |
| K10 | Một lời mời còn hiệu lực đang giữ chỗ cuối | Không phát hành thêm lời mời dùng cùng một chỗ |
| K11 | Tổng điểm hiển thị bằng nhau nhưng giá trị dùng so sánh khác nhau theo chính sách | Chỉ tạo nhóm đồng điểm khi giá trị so sánh thực sự bằng nhau |
| K12 | Một lựa chọn không còn được xét theo điều phối nguyện vọng | Không tiếp tục chiếm chỗ chỉ vì thứ hạng ở bản nháp cũ cao |

K05 không quy định sẵn thiếu L phải bị loại, được bổ sung hay tạm hoãn; đó là khoảng cần được chính sách của cơ sở đào tạo trả lời. Một hệ thống trả “thành công” nhưng âm thầm điền giá trị mặc định là sai về nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Thêm mã hồ sơ vào cuối khóa xếp hạng để luôn chọn đủ Q | Nhầm thứ tự trình bày với quyền được chọn; LC06 thắng LC07 chỉ do ID, vi phạm R7 | Sai: chọn LC06 vì mã nhỏ. Đúng: giữ nhóm LC06/LC07 và EX-01 cho một chỗ; ID chỉ dùng hiển thị ổn định |
| Gộp S, M, L thành một tổng có trọng số tự đặt | Làm tiêu chí phụ lấn át thứ tự chính sách; HS08 có thể vượt người có M cao hơn | Sai: so tổng tự chế. Đúng: so S trước, chỉ dùng M khi bằng S, chỉ dùng L khi bằng cả S và M |
| Nhóm theo điểm hiển thị hoặc tự điền điểm thiếu bằng 0 | Mất độ chính xác hoặc biến chưa có dữ liệu thành điểm thấp; nhận diện sai nhóm cạnh tranh | Sai: thấy cùng 27,50 là gom nhóm. Đúng: dùng giá trị so sánh theo phiên bản quy định; trường thiếu trả về kiểm tra dữ liệu, không mặc định 0 |
| Bỏ nhóm đồng hạng và cấp chỗ trống cho người thấp hơn | Xem ngoại lệ như hồ sơ bị loại; HS08 nhận chỗ dù đứng sau LC06/LC07 | Sai: bỏ EX-01 để đủ sáu người. Đúng: gắn một chỗ với EX-01, không vượt nhóm ưu tiên và chỉ xử lý theo căn cứ có thẩm quyền |
| Sửa trực tiếp điểm hoặc Q trong RUN-01 sau phúc khảo/điều chỉnh | Chỉ giữ dữ liệu mới nhất nên không tái lập được kết quả đã tính hoặc công bố | Sai: thay M cũ của HS07 rồi giữ nguyên run. Đúng: kiểm tra hiệu lực thay đổi, tạo snapshot/run mới, lưu liên kết và đối soát ảnh hưởng trước phê duyệt |
| Mời cả hai người đồng hạng cho chỗ cuối, ai xác nhận nhanh thì nhận | Tự thêm tiêu chí tốc độ phản hồi và có nguy cơ cam kết quá một chỗ | Sai: phát hai lời mời cùng dùng một chỗ. Đúng: giải quyết đồng hạng hợp lệ trước; kiểm tra chỗ giữ/đã cam kết dùng chung, chống lặp yêu cầu và từ chối phân bổ xung đột |

## Bài thực hành

Sử dụng đúng dữ liệu mục 5 và TS-2028.1. Các câu sau là **những ca độc lập**, không cộng dồn thay đổi.

1. **Nhóm vừa khít số chỗ:** Chỉ tiêu tăng từ 6 lên 7 bằng quyết định hợp lệ trước lần chạy mới. Lập danh sách được phân bổ, số chỗ còn lại và giải thích có cần tách HS06/HS07 nữa không.
2. **Ranh giới chuyển lên:** Chỉ tiêu giảm từ 6 xuống 5 bằng quyết định hợp lệ trước lần chạy mới. Lập kết quả theo nhóm và kết luận có phải cứ tồn tại nhóm điểm 27,50 là phải dừng toàn bộ nhóm hay không.
3. **Tiêu chí cuối phân biệt được:** Giữ Q = 6, chỉ đổi L của HS07 thành 8,75, mọi điểm khác giữ nguyên. Xác định hai người nhận chỗ trong nhóm S = 27,50 và ghi lý do so sánh tại từng cấp; không tự tính lại S vì công thức không được cung cấp.
4. **Thiếu căn cứ phá đồng hạng:** Giữ toàn bộ dữ liệu gốc; cán bộ đề xuất dùng thời điểm nộp hồ sơ để chọn HS06 thay HS07. Viết quyết định chấp nhận/từ chối đề xuất, mã quy tắc và đầu ra xử lý ngoại lệ; nêu điều kiện cần có nếu muốn dùng một cơ chế bổ sung.
5. **Thiết kế thông tin kết quả:** Bản nội bộ vẫn là RUN-01 còn EX-01, nhưng bảng dự kiến công khai chỉ có S và ghi “ngưỡng 27,50”. Lập danh mục thông tin cần bổ sung và điểm chặn trước công bố, phân biệt bản giải thích nội bộ với nội dung được phép công khai.
6. **Danh sách chờ và tranh chỗ cuối:** HS06/HS07 vẫn đồng hạng đầu danh sách chờ theo TS-2028.1; đúng một chỗ đã được xác nhận giải phóng, cả hai vẫn đủ điều kiện, chưa có lời mời còn hiệu lực. Hai cán bộ đề xuất mời cả hai rồi nhận người xác nhận nhanh hơn. Viết kết luận và ba kiểm soát nghiệp vụ để không tự thêm tiêu chí, không dùng trùng chỗ và không tạo lời mời lặp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 6 bài thực hành</summary>

1. **Q = 7:** bốn người ở trên cùng, HS05 và cả HS06–HS07 được phân bổ, tổng bảy, còn 0 chỗ. Nhóm hai người vừa đủ hai chỗ nên không cần chia tiếp. HS08–HS10 chưa được phân bổ.
2. **Q = 5:** bốn người ở trên cùng và HS05 được phân bổ; HS06–HS10 chưa được phân bổ, còn 0 chỗ. M đã phân biệt HS05 với các thành viên khác; nhóm HS06–HS07 nằm ngoài số chỗ còn lại. Không có một chỗ bắt buộc phải chia giữa hai người.
3. **L của HS07 = 8,75:** HS05 đứng trước theo M; HS07 đứng trước HS06 theo L. Hai chỗ thuộc HS05 và HS07. Không dùng L của HS07 để vượt HS05 vì M vẫn được ưu tiên.
4. **Từ chối.** R7 cấm dùng thời điểm nộp làm dự phòng. Giữ EX-01 cho HS06/HS07 và chuyển xử lý theo R6; không chọn tùy ý để có đủ số lượng. Cơ chế bổ sung phải có thẩm quyền, phạm vi và hiệu lực áp dụng hợp lệ cho đợt/nhóm này, cùng quy trình phê duyệt/công bố cần thiết; không sửa âm thầm TS-2028.1.
5. **Bổ sung phạm vi và căn cứ, chưa công bố như kết quả hoàn tất.** Cần điều kiện hợp lệ, mã rổ/chương trình/phương thức/đợt, phiên bản chính sách, thứ tự S–M–L, ý nghĩa ngưỡng, trạng thái phê duyệt và cách tra cứu lý do của từng lựa chọn. Nội bộ phải thấy nhóm hai người, một chỗ và EX-01; công khai chỉ dùng thông tin được phép, không mặc định lộ hồ sơ hay bảng điểm cá nhân. Điểm chặn là chưa có bản được duyệt và chưa có căn cứ xử lý phần còn mở theo R8/R6.
6. **Không theo TS-2028.1.** Tốc độ xác nhận không có trong tiêu chí, hai lời mời có thể cùng chiếm một chỗ. Ba kiểm soát: (a) giữ ngoại lệ đồng hạng và chỉ mời sau khi có cơ chế phân bổ hợp lệ; (b) tại lúc chốt kiểm tra trạng thái chỗ dùng chung và phiên bản rổ, từ chối yêu cầu xung đột; (c) cùng một yêu cầu gửi lại không tạo lời mời/chỗ giữ mới. Do thứ tự chưa được giải quyết, cả hai đề xuất mời hiện tại đều chưa đủ căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Đồng điểm xét tuyển và đồng hạng sau tiêu chí phụ khác nhau thế nào? Khi nào đồng hạng mới tạo ngoại lệ tại chỉ tiêu?
2. Vì sao mã lựa chọn có thể dùng để hiển thị ổn định nhưng không được dùng để quyết định ai nhận chỗ trong TS-2028.1?
3. Hai giá trị đều hiện 27,50 trên màn hình đã đủ để kết luận đồng điểm chưa? Cần kiểm tra căn cứ nào?
4. Vì sao một chỗ chưa phân bổ gắn với nhóm đồng hạng không được tự chuyển cho người có điểm thấp hơn?
5. Có kết quả phúc khảo chính thức nghĩa là được sửa kết quả đã phê duyệt ngay không? Phải xác định những gì trước?
6. “Được phân bổ trong lần chạy”, “đã trúng tuyển” và “đã nhập học” có thể dùng thay nhau không? Phiên bản chương trình áp dụng cho khóa được dùng ở đâu?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Đồng điểm chỉ bằng điểm chính S; đồng hạng cuối là bằng cả bộ tiêu chí được phép. Ngoại lệ xuất hiện khi nhóm cuối lớn hơn số chỗ còn lại nhưng vẫn còn chỗ cần chia; nếu nhóm vừa đủ hoặc hoàn toàn dưới ranh giới thì không cần chia nhóm.
2. Hiển thị ổn định chỉ giúp người xem đối soát dòng. Quyền nhận chỗ phải xuất phát từ R4–R7; nếu đổi ID làm đổi người được chọn thì ID đã trở thành tiêu chí ngầm không được phép.
3. Chưa đủ, vì điểm hiển thị có thể đã làm tròn. Cần kiểm tra giá trị dùng so sánh, bước làm tròn, độ chính xác và phiên bản chính sách; không tùy ý chọn dùng điểm thô hay điểm màn hình.
4. Nhóm đang vướng vẫn có thứ tự ưu tiên cao hơn người bên dưới và chưa bị loại hợp lệ. Chuyển chỗ cho người thấp hơn né tránh R6, làm kết quả không còn tuân theo thứ tự xét tuyển.
5. Không. Phải xác định kết quả mới có được dùng trong đợt này, mốc chốt/hồi tố, công thức điểm và ảnh hưởng đến người khác; sau đó tạo dữ liệu/run mới và phê duyệt thay thế theo thẩm quyền. Lưu kết quả cũ vì đó là căn cứ giải thích quyết định trước thay đổi.
6. Không: lần chạy là tính toán, trúng tuyển cần quyết định có hiệu lực, nhập học còn cần quy trình xác nhận/hoàn tất. Chương trình áp dụng cho khóa là căn cứ học vụ sau đó, như tiên quyết, học lại và công nhận tín chỉ; không tự là tiêu chí phá đồng hạng tuyển sinh.

</details>

## Checklist nghiệm thu

- [ ] Xác định được CSĐT, năm, chương trình, phương thức, đợt và mã rổ duy nhất; không cộng trùng các chỉ tiêu cùng nguồn.
- [ ] Truy hồi được phiên bản chính sách có hiệu lực, thứ tự tiêu chí, độ chính xác so sánh và căn cứ xử lý hết tiêu chí.
- [ ] Tập dữ liệu đã chốt chỉ gồm lựa chọn còn hợp lệ; định danh trùng và điều phối nguyện vọng đã được đối soát.
- [ ] Phân biệt giá trị so sánh với điểm hiển thị; dữ liệu tiêu chí thiếu không bị mặc định bằng 0 hoặc tự bỏ qua.
- [ ] Tính đúng H, T, R; chỉ tách nhóm khi nhóm cắt qua ranh giới và số người lớn hơn số chỗ còn lại.
- [ ] Với dữ liệu gốc, kết quả là HS01–HS05 trong đề xuất, HS06/HS07 chờ cho một chỗ; HS08 không được vượt nhóm đang vướng.
- [ ] Đảo dòng hoặc đổi mã kỹ thuật không làm thay đổi quyền phân bổ; không dùng tiêu chí ngoài S–M–L trong TS-2028.1.
- [ ] Ngoại lệ ghi đủ nhóm, số chỗ, lý do, người/vai trò xử lý và điểm chặn; không coi chuyển cấp là quyền chọn tùy ý.
- [ ] Kiểm chứng chỗ đã cam kết và đang giữ không đếm trùng, không vượt hạn mức; yêu cầu lặp hoặc tranh chỗ cuối không tạo thêm cam kết.
- [ ] Thay đổi do phúc khảo/chỉ tiêu có căn cứ áp dụng, snapshot/run mới và liên kết bản bị thay thế; không ghi đè lịch sử.
- [ ] Bản đề xuất, bản được duyệt và hồ sơ nhập học có trạng thái riêng; chỉ công bố đúng bản, đúng phạm vi và dữ liệu cá nhân được phép.

## Tổng kết

Xử lý đồng điểm tại ranh giới chỉ tiêu là kiểm soát một quyết định tuyển sinh có giới hạn nguồn lực và trách nhiệm giải trình. Cần nhìn thấy cả ba lớp:

1. **Đúng tập cạnh tranh:** đúng rổ chỉ tiêu, lựa chọn hợp lệ và dữ liệu đã chốt.
2. **Đúng căn cứ so sánh:** điểm chuẩn hóa, thứ tự tiêu chí và phiên bản chính sách của cơ sở đào tạo.
3. **Đúng hiệu lực quyết định:** ngoại lệ được giữ lại, kết quả được phê duyệt, thay đổi được truy vết và số chỗ không bị dùng trùng.

Không phân biệt được hai người bằng các tiêu chí được phép là một kết quả nghiệp vụ cần được ghi nhận, không phải lỗi cần che bằng cách sắp xếp thêm mã hồ sơ. Một chỗ chưa thể chốt nhưng có lý do rõ ràng tốt hơn một quyết định đủ số lượng mà không thể giải thích.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra cứu căn cứ tuyển sinh và công khai thông tin, không biến TS-2028.1 thành quy định thực tế. Khi dùng tại một trường, cần kiểm tra văn bản sửa đổi/thay thế, đề án và quyết định của đúng cơ sở đào tạo, đúng năm; danh mục này không khẳng định đã bao quát mọi cập nhật tại thời điểm áp dụng. Liên kết trỏ đến cổng chính thức để tra theo số hiệu, không giả định một đường dẫn văn bản chi tiết.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2022/TT-BGDĐT, Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non.** Tra khung quy chế tuyển sinh, căn cứ xây dựng phương án xét tuyển và trách nhiệm của cơ sở đào tạo; đối chiếu các bản sửa đổi trước khi áp dụng. Cổng tra cứu: [Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 06/2025/TT-BGDĐT sửa đổi, bổ sung một số điều của Quy chế ban hành kèm Thông tư 08/2022/TT-BGDĐT.** Dùng để đối chiếu phiên bản quy chế và phạm vi thay đổi thay vì chỉ đọc văn bản gốc; không suy ra tiêu chí S–M–L giả định từ văn bản này. Cổng tra cứu: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **Bộ Giáo dục và Đào tạo — Thông tư 09/2024/TT-BGDĐT, Quy định về công khai trong hoạt động của các cơ sở giáo dục thuộc hệ thống giáo dục quốc dân.** Tra phạm vi thông tin cơ sở đào tạo phải công khai và đối chiếu bản thông tin tuyển sinh dự kiến công bố; không mặc định bảng giải thích nội bộ được công khai nguyên trạng. Cổng tra cứu: [Bộ GDĐT](https://moet.gov.vn/).
