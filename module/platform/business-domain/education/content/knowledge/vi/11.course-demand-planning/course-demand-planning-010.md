# Đối chiếu nhu cầu dự kiến với đăng ký thực tế

> **Trọng tâm bài học:** Đối chiếu dự báo với đăng ký còn hiệu lực và nhu cầu hợp lệ chưa được phục vụ trong cùng kỳ, cơ sở, mốc chốt và phiên bản dự báo. **Nguyên tắc cốt lõi:** Không dùng số đăng ký thành công thay cho toàn bộ nhu cầu; phải khử trùng theo người-học-phần, áp dụng chương trình đúng khóa và kiểm chứng suất có thực sự phù hợp trước khi quyết định mở lớp.

## Mục tiêu học tập

- Phân biệt nhu cầu dự kiến F, đăng ký giữ suất R, nhu cầu chưa được phục vụ U và sức chứa duyệt C tại cùng mốc đối chiếu.
- Lập bảng trạng thái theo người-học-phần, loại trùng giữa đổi lớp, danh sách chờ và các lần gửi lại yêu cầu.
- Tính A, chênh lệch dự báo và tỷ lệ phục vụ, đồng thời nêu được giới hạn khi mẫu số bằng 0 hoặc dữ liệu chưa chốt.
- Kiểm chứng ảnh hưởng của tiên quyết, học lại, phúc khảo và công nhận tín chỉ theo chương trình từng khóa và chính sách của cơ sở.
- Thiết kế hồ sơ quyết định xử lý thiếu lớp phù hợp, có tiêu chí nghiệm thu và dấu vết điều chỉnh báo cáo.

## 1. Mục đích và phạm vi đối chiếu

Kế hoạch mở lớp dựa trên dự báo, còn đăng ký học phần cho biết người học đã chọn gì trong những điều kiện cụ thể. Hai nguồn này khác nhau vì người học có thể đổi kế hoạch, chưa đủ điều kiện học vụ, gặp trùng lịch, không còn suất phù hợp hoặc chưa hoàn tất thủ tục đúng hạn.

Đối chiếu tốt phải trả lời được bốn câu hỏi:

1. Nhu cầu học hợp lệ đã thay đổi bao nhiêu so với dự báo?
2. Bao nhiêu nhu cầu đã trở thành đăng ký còn hiệu lực?
3. Bao nhiêu nhu cầu chưa được phục vụ, và vướng ở điều kiện nào?
4. Có cần đổi số lớp, phân bổ suất, lịch học hay giả định dự báo cho đợt tiếp theo?

Không thể kết luận “nhu cầu thấp” chỉ vì số đăng ký thành công thấp. Nếu lớp đầy trước khi người học đủ điều kiện ưu tiên được đăng ký, kết quả quan sát đã bị giới hạn bởi cách cung cấp lớp. Ngược lại, hàng trăm lượt bấm đăng ký không có nghĩa là hàng trăm người cần học.

Bài này tập trung vào nghiệp vụ đào tạo: đối tượng cần đối chiếu, cách chốt dữ liệu học vụ, phân tích chênh lệch và ra quyết định mở lớp. Các ví dụ dùng dữ liệu giả định; không thay thế quy chế của một cơ sở đào tạo thực tế.

## 2. Chốt đúng đơn vị trước khi so sánh

### 2.1. Các đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong đối chiếu | Nhầm lẫn cần tránh |
|---|---|---|
| Học phần | Nội dung học tập có mã, tín chỉ và quan hệ trong chương trình đào tạo | Gộp hai học phần chỉ vì cùng tên |
| Lớp học phần | Một lần tổ chức dạy học phần trong kỳ, có lịch, giảng viên và sức chứa | Đếm mỗi lớp một lần rồi coi đó là số người cần học |
| Kỳ học | Phạm vi thời gian học vụ chứa các đợt đăng ký và lớp được mở | Gộp đăng ký của hai kỳ hoặc hai cơ sở |
| Lần đăng ký | Hồ sơ/yêu cầu đăng ký có trạng thái và lịch sử xử lý | Cộng lần gửi lại, lần đổi lớp và đăng ký hiện tại thành nhiều người |
| Lần thi | Một lần dự thi/đánh giá gắn với kết quả học tập theo quy định | Coi đăng ký thi lại là nhu cầu học lại cả học phần |
| Chương trình áp dụng cho khóa | Căn cứ xác định học phần cần học, nhóm lựa chọn và điều kiện học vụ | Dùng chương trình mới nhất cho mọi khóa |
| Phiên bản chính sách | Bộ quy tắc áp dụng cho cơ sở, đối tượng và thời điểm xác định | Dùng quy định hiện hành để viết lại kết quả của một đợt cũ |

Ví dụ, sinh viên đổi từ lớp CSDL-01 sang CSDL-02 có hai sự kiện nghiệp vụ nhưng chỉ có một nhu cầu học CSDL trong kỳ. Một sinh viên thi lại theo diện được thi mà không cần học lại không tạo thêm nhu cầu chỗ học. Nếu quy chế yêu cầu học lại, người đó chỉ được đưa vào nhu cầu mở lớp sau khi xác định đủ điều kiện tương ứng.

### 2.2. Hạt dữ liệu của nhu cầu và của sức chứa

Đối với một học phần thông thường, có thể chốt hạt nhu cầu là:

> Một người học × một học phần đích × một kỳ học × một cơ sở/phạm vi tổ chức đào tạo.

Sau đó phân nhóm theo khóa, chương trình áp dụng, cơ sở học, hình thức học hoặc đợt đăng ký để giải thích kết quả. Nếu một người có nhiều hồ sơ chương trình, phải có quy tắc xác định một lần học có đáp ứng được nhiều yêu cầu hay không trước khi cộng tổng.

Sức chứa phải được theo dõi ở mức lớp học phần, ca học, phòng hoặc nhóm thành phần tương ứng. Một học phần có lý thuyết và thực hành bắt buộc đi cùng nhau không có hai nhu cầu độc lập. Suất có thể phục vụ người học phải đồng thời đáp ứng tổ hợp thành phần mà chương trình và quy chế yêu cầu.

Không cộng trực tiếp nhu cầu các học phần tự chọn thay thế nhau nếu người học chỉ cần chọn một. Cần phân biệt “quan tâm ba lựa chọn” với “cần ba học phần”.

## 3. Định nghĩa bộ số liệu đối chiếu

### 3.1. Tách nhu cầu khỏi đăng ký thành công

Với từng học phần tại một mốc chốt, sử dụng:

- **F:** nhu cầu học hợp lệ dự kiến theo phiên bản dự báo đã duyệt.
- **R:** số người học có đăng ký còn hiệu lực, được tính là giữ suất theo chính sách tại mốc chốt.
- **U:** số người học có bằng chứng muốn học, đủ điều kiện tương ứng nhưng chưa được phục vụ.
- **A = R + U:** nhu cầu hợp lệ quan sát được.
- **C:** tổng sức chứa được phê duyệt của các lớp trong phạm vi đối chiếu.

R và U phải là hai tập không giao nhau, được khử trùng lặp theo hạt nhu cầu. Một người đã có đăng ký còn hiệu lực tại lớp khác của cùng học phần không được tiếp tục nằm trong U của học phần đó, dù tên vẫn còn trong một danh sách chờ chưa đồng bộ.

A là lượng nhu cầu đã quan sát được, không mặc nhiên là toàn bộ nhu cầu tiềm ẩn. Người học có thể không thử đăng ký vì đã biết trùng lịch, vì giao diện báo hết chỗ hoặc vì không biết có lớp. Những trường hợp chưa có bằng chứng chỉ được ghi là rủi ro thiếu dữ liệu hoặc ước lượng bổ sung, không tự nhập vào A như số thực tế.

### 3.2. Xác định điều kiện để vào U

Một bản ghi nhu cầu chưa được phục vụ cần có tối thiểu:

1. Người học, học phần đích, kỳ và chương trình áp dụng.
2. Bằng chứng nhu cầu: yêu cầu thất bại, danh sách chờ hợp lệ hoặc xác nhận nhu cầu có định danh.
3. Kết quả kiểm tra học vụ tại mốc chốt hoặc theo ngày hiệu lực mà chính sách quy định.
4. Nguyên nhân chưa có suất phù hợp và lịch sử thay đổi nguyên nhân.
5. Xác nhận chưa có đăng ký còn hiệu lực cho cùng nhu cầu.

Không đưa mọi lỗi đăng ký vào U. Hết chỗ của lớp phù hợp khác với chưa đạt học phần tiên quyết. Lỗi mạng cần đối soát kết quả xử lý trước khi kết luận chưa có chỗ. Một người gửi lại yêu cầu năm lần vẫn chỉ là một nhu cầu.

Nên giữ riêng nhóm **chờ xác minh điều kiện**, chẳng hạn điểm tiên quyết chưa công bố hoặc công nhận tín chỉ chưa có quyết định. Nhóm này không tự động là nhu cầu hợp lệ, cũng không tự động là người không có nhu cầu.

### 3.3. Phân loại trạng thái bằng ý nghĩa nghiệp vụ

| Tình huống tại mốc chốt | R | U | Cách xử lý |
|---|---:|---:|---|
| Đăng ký đã xác nhận và đang giữ suất hợp lệ | 1 | 0 | Tính một lần |
| Đã hủy, không đăng ký lớp khác và không còn nhu cầu | 0 | 0 | Ghi nhận lý do rút nhu cầu |
| Đang chờ lớp đầy, đủ điều kiện và vẫn muốn học | 0 | 1 | Khử trùng giữa các danh sách chờ |
| Đang chờ lớp ưa thích nhưng đã có lớp khác cùng học phần | 1 | 0 | Ghi nhận yêu cầu đổi lớp riêng |
| Chưa đạt tiên quyết theo chương trình áp dụng | 0 | 0 | Theo dõi nhu cầu có điều kiện, không cộng vào A |
| Yêu cầu đang xử lý, chưa rõ có giữ suất hay không | Chưa chốt | Chưa chốt | Đối soát trước khi công bố tổng |
| Chỉ đăng ký thi lại, không phải học lại | 0 | 0 | Chuyển sang nhu cầu tổ chức thi |
| Đã được công nhận tín chỉ và không cần học phần này | 0 | 0 | Loại theo quyết định có hiệu lực |

Trạng thái “chờ thanh toán” không có một cách tính chung. Nếu cơ sở cho giữ suất đến hạn thanh toán, nó có thể thuộc R; nếu chỉ là hồ sơ chưa giữ chỗ, không thể tính như đăng ký xác nhận. Phải ghi rõ chính sách và tránh đồng thời tính người đó vào cả R lẫn U.

## 4. Chuẩn hóa phạm vi và mốc chốt

### 4.1. Khóa phiên bản dự báo

Mỗi lần đối chiếu phải chỉ ra dự báo nào đang được kiểm chứng, gồm:

- Mã phiên bản, thời điểm chốt và người/bộ phận duyệt.
- Kỳ học, cơ sở, học phần và nhóm người học nằm trong phạm vi.
- Đại lượng được dự báo: nhu cầu học, đăng ký thành công hay số lớp cần mở.
- Mốc đích: hết đợt đăng ký chính, hết đợt bổ sung hay hết hạn thêm/bớt.
- Chương trình áp dụng cho từng khóa, giả định về kết quả tiên quyết, học lại và tín chỉ được công nhận.
- Các giả định về lịch, nguồn lực và sức chứa nếu dự báo phụ thuộc vào khả năng tổ chức lớp.

Dự báo 120 người cần học không cùng nghĩa với dự báo 120 đăng ký thành công. Nếu kế hoạch ban đầu chỉ dự báo R, không được thay mục tiêu thành A rồi gọi đó là cùng một phép đo độ chính xác.

### 4.2. Giữ hai loại thời gian

Cần phân biệt:

- **Thời gian nghiệp vụ:** khi đăng ký, hủy, kết quả phúc khảo hoặc công nhận tín chỉ bắt đầu có hiệu lực.
- **Thời gian ghi nhận:** khi hệ thống tiếp nhận và lưu thông tin.

Ví dụ, quyết định công nhận tín chỉ có hiệu lực trước mốc chốt nhưng được nhập sau đó có thể làm phát sinh bản đối chiếu điều chỉnh. Không sửa âm thầm báo cáo đã duyệt. Giữ bản gốc, bản điều chỉnh, nguyên nhân và quy tắc sử dụng bản nào cho từng quyết định.

### 4.3. Mốc theo dõi và mốc đánh giá cuối cùng

Trong thời gian mở đăng ký, bảng đối chiếu là tín hiệu điều hành. Người học ở nhóm ưu tiên sau chưa đến lượt có thể khiến R còn thấp; đó chưa phải bằng chứng dự báo sai.

Sau mốc đích của dự báo, có thể đánh giá sai lệch của đúng đợt đó. Nếu sau đó mở đợt bổ sung, giữ kết quả đợt chính và ghi thêm biến động của đợt bổ sung, không trộn hai mốc rồi so với một dự báo khác phạm vi.

Khi so sánh nhiều kỳ, dùng cùng vị trí trong vòng đời đăng ký, chẳng hạn số giờ sau khi mọi nhóm đã được mở quyền đăng ký, thay vì chỉ so theo ngày trong tháng.

## 5. Quy trình đối chiếu nghiệp vụ

Sơ đồ phân loại từng nhu cầu tại một mốc chốt; sau đó mới cộng thành báo cáo học phần:

```mermaid
flowchart TD
    A["Khóa phạm vi, dự báo và mốc chốt"] --> B["Khử trùng người-học-phần và dựng trạng thái"]
    B --> C{"Kết quả giữ suất đã xác định?"}
    C -->|Chưa| D["Đưa vào nhóm chưa chốt để đối soát"]
    C -->|Rồi| E{"Có đăng ký giữ suất hợp lệ?"}
    E -->|Có| R["Tính một lần vào R"]
    E -->|Không| F{"Còn nhu cầu và đủ điều kiện theo khóa?"}
    F -->|Không| G["Tách nhu cầu có điều kiện hoặc không còn cần học"]
    F -->|Có| U["Tính vào U và xác định rào cản phục vụ"]
    R --> H["Tổng hợp A, so với F và kiểm tra C khả dụng"]
    U --> H
    H --> I["Lập phương án, trình duyệt và kiểm chứng lại"]
    D --> B
```

Danh sách chờ chỉ là một nguồn chứng cứ cho bước phân loại, không phải nhánh tự động cộng vào U. Việc một người đang được xử lý giữ suất phải được giải quyết trước khi chốt R và U, tránh tính hai lần.

### Bước 1: Tập hợp dữ liệu đúng nguồn

| Nguồn | Nội dung cần lấy | Chủ thể xác nhận nghiệp vụ |
|---|---|---|
| Kế hoạch nhu cầu đã duyệt | F, giả định và mốc đích | Đơn vị lập kế hoạch đào tạo |
| Chương trình theo khóa | Học phần bắt buộc/tự chọn, quan hệ thay thế, tiên quyết | Đơn vị quản lý chương trình |
| Hồ sơ học tập | Kết quả đã công bố, học lại, công nhận tín chỉ | Đơn vị quản lý học vụ |
| Đăng ký và lịch sử xử lý | Đăng ký còn hiệu lực, hủy, đổi lớp, lỗi có kết quả xác định | Đơn vị quản lý đăng ký |
| Danh sách chờ và yêu cầu chưa thành công | Người học, lớp phù hợp, lý do và mức xác minh | Đơn vị điều hành đăng ký |
| Danh mục lớp và thời khóa biểu | Sức chứa duyệt, suất dành riêng, lịch học/thực hành/thi nếu có | Đơn vị tổ chức đào tạo |
| Chính sách theo phiên bản | Điều kiện, ưu tiên, hạn và thẩm quyền ngoại lệ | Đơn vị ban hành chính sách |

Chỉ dùng dữ liệu cá nhân cần cho mục đích đối soát. Báo cáo quản trị thông thường nên thể hiện số tổng hợp; danh sách định danh để xử lý từng hồ sơ phải được phân quyền.

### Bước 2: Lập bảng trạng thái tại mốc chốt

Đưa sự kiện về trạng thái cuối cùng có hiệu lực, thay vì cộng toàn bộ lịch sử. Kiểm tra các trường hợp:

- Đổi lớp nhưng đăng ký cũ chưa hủy hoặc danh sách chờ chưa được gỡ.
- Một yêu cầu gửi lại sau mất kết nối, có nhiều bản ghi kỹ thuật.
- Giữ suất tạm hết hạn nhưng chưa được giải phóng trong nguồn báo cáo.
- Đăng ký liên cơ sở hoặc liên chương trình bị cộng vào hai nhóm.
- Học phần đổi mã hoặc được thay thế mà chưa có ánh xạ được phê duyệt.
- Lớp bị hủy nhưng người học chưa được chuyển lớp khác.

Dữ liệu đang xử lý chưa đối soát xong phải được công bố thành nhóm chưa chốt, không ép vào một trạng thái chỉ để khớp tổng.

### Bước 3: Kiểm tra lại điều kiện học vụ

Đối với từng nhu cầu, áp dụng chương trình đúng khóa và phiên bản chính sách phù hợp. Kiểm tra tiên quyết, giới hạn khối lượng học, điều kiện học lại, tín chỉ đã được công nhận và quyền đăng ký liên chương trình nếu liên quan.

Điểm sau phúc khảo có thể thay đổi kết quả tiên quyết. Tuy nhiên, chỉ khi quyết định đã có hiệu lực và đáp ứng thời hạn/chính sách áp dụng mới được chuyển người học từ nhóm chờ xác minh sang hợp lệ. Đang đề nghị phúc khảo không đồng nghĩa đã đạt.

Nếu chính sách cho phép đăng ký có điều kiện, phải thể hiện loại điều kiện, ngày phải hoàn tất và cách xử lý khi không đạt; không gom vào đăng ký vô điều kiện.

### Bước 4: Xác định phần chưa được phục vụ

Với người chưa có R, kiểm tra lần lượt:

1. Họ còn muốn học trong kỳ và trong đợt này không?
2. Đã đủ điều kiện học vụ chưa?
3. Có lớp phù hợp với lịch và phạm vi được phép học không?
4. Lớp phù hợp còn suất được phép cấp cho nhóm đó không?
5. Có đang chờ quyết định ngoại lệ hoặc dữ liệu chưa hoàn tất không?

Ghi cả **tập nguyên nhân** và **nguyên nhân chính** phục vụ tổng hợp. Một người có thể vừa thiếu suất lớp phù hợp vừa trùng lịch lớp còn trống. Báo cáo theo nguyên nhân chính phải không đếm trùng; báo cáo đa nguyên nhân phải ghi rõ các cột không cộng ngang được.

### Bước 5: Tính chỉ số và giải thích chênh lệch

Tách ba lớp phân tích:

- **Biến động nhu cầu:** kết quả tiên quyết, học lại, bảo lưu, chuyển ngành, lựa chọn tự chọn, công nhận tín chỉ.
- **Khả năng phục vụ:** thiếu suất, suất dành riêng chưa giải phóng, lịch không phù hợp, thiếu phòng hoặc giảng viên.
- **Chất lượng quan sát:** yêu cầu lỗi, trùng bản ghi, danh sách chờ cũ, dữ liệu nhập chậm.

Không quy tất cả chênh lệch về “sinh viên đổi ý”. Cũng không coi mọi người chưa đăng ký thành công là bằng chứng cần mở thêm lớp.

### Bước 6: Chốt quyết định và giữ vết

Mỗi quyết định cần gắn với học phần/nhóm người học bị ảnh hưởng, phiên bản dữ liệu, phương án được duyệt, người chịu trách nhiệm và thời điểm kiểm tra lại. Khi có điều chỉnh lớp hoặc chính sách, lập dự báo cập nhật để điều hành nhưng giữ dự báo gốc để học từ sai lệch.

## 6. Chỉ số đọc cùng nhau, không đọc riêng lẻ

| Chỉ số | Công thức | Ý nghĩa và giới hạn |
|---|---|---|
| Chênh lệch đăng ký so với nhu cầu dự kiến | R − F | Cho biết số đăng ký đang cao/thấp hơn kế hoạch; không tự giải thích nhu cầu bị chặn |
| Chênh lệch nhu cầu quan sát | A − F | So với dự báo nhu cầu cùng phạm vi; A có thể chưa bao phủ nhu cầu tiềm ẩn |
| Tỷ lệ chênh lệch theo dự báo | (A − F) / F | Chỉ tính khi F > 0 |
| Tỷ lệ phục vụ nhu cầu quan sát | R / A | Chỉ tính khi A > 0; phải bảo đảm R và U không giao nhau |
| Tỷ lệ lấp đầy danh nghĩa | R / C | Chỉ tính khi C > 0; không cho biết suất trống có phù hợp người đang chờ |
| Tỷ lệ hủy | Số người/lần đăng ký bị hủy / mẫu số đã định nghĩa | Phải nêu rõ đếm người hay lần, khoảng thời gian và có tính đổi lớp không |
| Sai lệch tuyệt đối có trọng số theo nhu cầu quan sát | Σ abs(F − A) / ΣA | Dùng khi ΣA > 0; chỉ so sánh các nhóm tương đồng và đủ chất lượng quan sát |

Nếu F = 0 nhưng A > 0, ghi số phát sinh ngoài dự báo và điều tra nguyên nhân, không báo tỷ lệ phần trăm vô hạn. Nếu A = 0, không gán tỷ lệ phục vụ 100%. Nếu lớp chưa được mở nhưng có nhu cầu hợp lệ, giữ hàng học phần với C = 0 để nhìn thấy nhu cầu chưa có cung ứng.

Không lấy trung bình đơn giản tỷ lệ chênh lệch của các học phần có quy mô rất khác nhau. Cũng không cộng tín chỉ với số người để tạo một tổng “nhu cầu” không rõ đơn vị. Có thể báo riêng số người-học-phần, số tín chỉ-người học và số lớp, nhưng mỗi chỉ số phải có đơn vị rõ.

Các suất trống danh nghĩa C − R không bằng số suất sử dụng được cho U. Suất ở cơ sở khác, ca bị trùng hoặc thành phần thực hành đã đầy có thể không giúp phục vụ người đang chờ.

## 7. Sản phẩm mẫu: số đăng ký thấp nhưng vẫn thiếu lớp phù hợp

### 7.1. Bối cảnh giả định

Cơ sở đào tạo **Minh Hòa**, mã MH, lập kế hoạch cho **HK1-2028**. Dự báo **MH-DP-2028.1** được khóa trước khi mở đăng ký, dự báo nhu cầu học hợp lệ quan sát được tại cuối đợt chính, lúc **17:00 ngày 20/08/2028**.

Các quy định trong ví dụ thuộc **MH-HV-2028.1**, chỉ áp dụng cho các đối tượng được nêu của đợt này:

- K2027 áp dụng CT-CNTT-K2027-v2; nhóm học lại K2026 áp dụng CT-CNTT-K2026-v1.
- Chỉ tính điều kiện tiên quyết từ kết quả hoặc quyết định đã có hiệu lực tại mốc quy định.
- Mỗi người chỉ được có một đăng ký giữ suất cho một học phần trong kỳ.
- Danh sách chờ không giữ suất và không đảm bảo sẽ được nhận.
- Không tự tăng sức chứa vượt mức đã duyệt.
- Đợt bổ sung từ 21 đến 24/08 chỉ được dùng cho phương án tổ chức đã được phê duyệt; không tự nới điều kiện học vụ.

Ba học phần được đối chiếu là CSDL, Lập trình hướng đối tượng và Xác suất thống kê. Các nhóm người học đã được kiểm tra theo đúng chương trình của mình; không dùng quan hệ tiên quyết của khóa K2027 để mặc nhiên kết luận cho K2026.

### 7.2. Bảng tại mốc khóa sổ đợt chính

F và A cùng nhắm tới nhu cầu hợp lệ của đợt chính. R là kết quả phân bổ suất, không phải đại lượng dự báo thay thế F.

| Học phần | F | C | R | U | A = R + U | R − F | A − F |
|---|---:|---:|---:|---:|---:|---:|---:|
| CSDL | 120 | 120 | 100 | 30 | 130 | −20 | +10 |
| Lập trình hướng đối tượng | 90 | 100 | 100 | 10 | 110 | +10 | +20 |
| Xác suất thống kê | 60 | 60 | 45 | 0 | 45 | −15 | −15 |
| **Tổng người-học-phần** | **270** | **280** | **245** | **40** | **285** | **−25** | **+15** |

Tổng ở đây là số người-học-phần, không phải số người học duy nhất toàn kỳ. Một người học hai học phần đóng góp hai đơn vị.

Một số cách đọc:

- CSDL có R/F = 83,33%, nhưng A/F = 108,33%. Số đăng ký thấp không chứng minh thừa nhu cầu dự báo.
- Tỷ lệ phục vụ nhu cầu quan sát của CSDL là 100/130 = 76,92%.
- Tổng tỷ lệ phục vụ là 245/285 = 85,96%.
- Tổng lấp đầy danh nghĩa là 245/280 = 87,50%.
- Tổng chênh lệch nhu cầu chỉ +15, nhưng có tới 40 nhu cầu chưa được phục vụ.
- Tổng sai lệch tuyệt đối là 10 + 20 + 15 = 45; chỉ số có trọng số là 45/285 = 15,79%.

Chỉ số 15,79% mô tả đối chiếu với A của ví dụ. Nếu quan sát thiếu nhu cầu bị ẩn, không được dùng nó để khẳng định độ chính xác đối với toàn bộ nhu cầu thật.

### 7.3. Tại sao CSDL còn 20 suất nhưng 30 người chưa được phục vụ?

| Lớp CSDL | Sức chứa duyệt | Đăng ký còn hiệu lực | Suất trống | Khả năng phục vụ nhóm U |
|---|---:|---:|---:|---|
| CSDL-01 | 60 | 60 | 0 | Lịch phù hợp với cả 30 người |
| CSDL-02 | 60 | 40 | 20 | Trùng một hoạt động bắt buộc trong lịch của cả 30 người |
| **Tổng** | **120** | **100** | **20** | **Không có suất hiện tại phù hợp cho U** |

Trong 30 người của U, 18 người ở danh sách chờ CSDL-01; 12 người còn lại có yêu cầu chưa thành công và xác nhận vẫn cần học. Sau khử trùng, hai nhóm không giao nhau. Cả 30 người đều đủ điều kiện học vụ nhưng chưa có lớp khả dụng.

Không thể tự chuyển họ sang CSDL-02. Cần kiểm tra khả năng đổi lịch CSDL-02 và tác động lên 40 người đã đăng ký, hoặc mở phương án khác. Đổi lịch để giải quyết cho nhóm chờ nhưng làm nhóm đang học phát sinh trùng lịch chỉ là chuyển vấn đề sang nhóm khác.

### 7.4. Cầu nối giải thích dự báo CSDL

Đối soát từng hồ sơ cho thấy:

| Thay đổi so với giả định dự báo | Tác động số người-học-phần |
|---|---:|
| Dự báo gốc | 120 |
| Phát sinh người học lại đủ điều kiện ngoài giả định ban đầu | +12 |
| Số người đạt tiên quyết và còn muốn học cao hơn giả định | +8 |
| Công nhận tín chỉ đã có hiệu lực, không còn cần học CSDL | −6 |
| Người học đã xác nhận bảo lưu/hoãn học trong kỳ | −4 |
| **Nhu cầu hợp lệ quan sát được** | **130** |

Mỗi người chỉ được phân vào một nhóm điều chỉnh chính trong bảng cầu nối. Chẳng hạn một người vừa bảo lưu vừa được công nhận tín chỉ không được trừ hai lần. Phân rã này cần bằng chứng từng hồ sơ, không phải các con số ước lượng để ép tổng về 130.

Từ 130 nhu cầu tới 100 đăng ký, phần còn lại 30 được giải thích bằng thiếu suất có lịch phù hợp. Đây là hai câu chuyện khác nhau: **biến động nhu cầu +10** và **khả năng phục vụ còn thiếu 30**.

### 7.5. Quyết định có thể đề xuất

- **CSDL:** so sánh phương án đổi lịch hoặc bổ sung lớp với danh sách 30 người, lịch hiện có và nguồn lực. Không suy ra chỉ cần thêm 10 suất từ A − C.
- **Lập trình hướng đối tượng:** xác minh 10 người đang chờ còn nhu cầu; đánh giá tăng sức chứa hợp lệ hoặc mở thêm phương án phù hợp trong đợt bổ sung.
- **Xác suất thống kê:** kiểm tra 15 nhu cầu dự báo đã giảm ở nhóm nào và có nhu cầu chưa được ghi nhận không. Không tự hủy lớp chỉ vì còn chỗ.

Trong đợt bổ sung, chỉ chuyển người chờ thành R sau khi họ được phân bổ suất đúng thứ tự, xác nhận theo quy định và hoàn tất kiểm tra tại thời điểm xử lý. Thông báo có thể mở lớp chưa phải đăng ký thành công.

### 7.6. Hồ sơ đối chiếu hoàn chỉnh và tiêu chí nghiệm thu

Đầu ra là bản **MH-DC-HK1-2028-MAIN-v1**, dùng dự báo MH-DP-2028.1 và chính sách MH-HV-2028.1 tại mốc ở mục 7.1. Bảng số liệu mục 7.2, bảng khả dụng mục 7.3 và cầu nối mục 7.4 là ba phụ lục của cùng bản này, không phải ba phép đo khác phạm vi. Kết luận chốt: **A = 285 người-học-phần, R = 245, U = 40; biến động nhu cầu +15, chưa phục vụ 40**, chưa có quyết định tăng sức chứa trong dữ kiện.

| Đối tượng | Quyết định nghiệp vụ của bản đối chiếu | Người/bộ phận tiếp nhận | Điều kiện đóng việc |
|---|---|---|---|
| CSDL | Giữ nguyên R = 100 và U = 30; chuyển hồ sơ đánh giá đổi lịch hoặc bổ sung lớp, không tự cấp 20 suất trống đang trùng lịch | Đơn vị tổ chức đào tạo | Có phương án được người có thẩm quyền duyệt, kiểm tra lịch cho cả 30 người thiếu lớp và 40 người đang ở CSDL-02; sau thực hiện chốt lại R/U |
| Lập trình hướng đối tượng | Giữ U = 10; xác nhận lại nhu cầu trước khi trình phương án tăng sức chứa hoặc thêm lớp | Đơn vị điều hành đăng ký và tổ chức đào tạo | Mỗi nhu cầu được xác minh, sức chứa/lịch được duyệt trước khi cấp suất |
| Xác suất thống kê | Không hủy lớp theo riêng tỷ lệ lấp đầy; giao đối soát nhóm giảm 15 so với F | Đơn vị lập kế hoạch đào tạo | Có lý do và bằng chứng cho chênh lệch hoặc ghi rõ phần chưa giải thích, rồi mới trình quyết định |
| Toàn đợt | Lưu v1 của đợt chính; tạo bản theo dõi riêng nếu có thay đổi trong 21–24/08 | Đơn vị lập kế hoạch đào tạo | Không ghi đè dự báo gốc và không gọi kết quả đợt bổ sung là số chốt đợt chính |

Các tiêu chí chấp nhận sau giúp kiểm chứng hồ sơ bằng dữ kiện, không thay thế quyền phê duyệt của cơ sở:

| Mã | Given – dữ kiện | When – thao tác | Then – kết quả phải có |
|---|---|---|---|
| AC1 | CSDL-01 có 60/60, CSDL-02 có 40/60; 30 người còn nhu cầu đều trùng lịch CSDL-02 | Lập báo cáo khả năng phục vụ hiện tại | R = 100, U = 30, trống danh nghĩa = 20; không kết luận đã có 20 suất khả dụng cho nhóm U |
| AC2 | 18 người chờ CSDL-01 và 12 người bị từ chối đã xác nhận không trùng nhau, chưa ai có R | Tổng hợp nhu cầu CSDL | U = 30, A = 130; không chỉ đếm danh sách chờ rồi bỏ sót 12 người |
| AC3 | Có đề xuất đổi lịch CSDL-02 nhưng chưa duyệt, chưa kiểm tra tác động lên 40 người đã đăng ký | Đóng bản đối chiếu đợt chính | Giữ R/U hiện tại và trạng thái phương án chờ duyệt; không ghi nhận số suất sẽ có như kết quả thực tế |
| AC4 | Một người trong U được cấp suất hợp lệ trong đợt bổ sung sau khi kiểm tra lại, những người khác không thay đổi | Lập bản theo dõi đợt bổ sung | R của CSDL tăng 1, U giảm 1, A không đổi; v1 của đợt chính vẫn giữ R = 100, U = 30 |

Ba lựa chọn thiết kế cần bảo vệ khi bàn giao:

1. **Tách biến động nhu cầu khỏi năng lực phục vụ:** A − F phản ánh sai lệch nhu cầu, còn U cho thấy việc chưa phục vụ; bù trừ +20 và −15 giữa hai học phần không làm người thiếu lớp được học.
2. **Giữ quan hệ người học – lớp phù hợp:** tổng C không biểu diễn trùng lịch và tổ hợp lý thuyết/thực hành. Vì vậy hồ sơ giữ bảng khả dụng để không dùng suất trống ở lớp sai lịch làm phương án giả.
3. **Khóa phiên bản và thẩm quyền:** báo cáo có thể hoàn tất trong khi phương án mở lớp còn chờ duyệt. Tách hai trạng thái này giúp không coi đề xuất là đăng ký thành công và không sửa lịch sử để làm đẹp sai lệch.

Nhánh ngoại lệ AC3 là điểm dừng bắt buộc: nếu đổi lịch giải quyết cho nhóm chờ nhưng gây trùng lịch cho nhóm đã đăng ký, phương án chưa đạt điều kiện đóng việc. Cần đánh giá phương án khác hoặc trình lại tác động; không chuyển người học tự động để ép U giảm trên báo cáo.

## 8. Các ca biên quyết định chất lượng kết quả

### 8.1. Tranh suất cuối

Hai người cùng nhìn thấy một suất trống không tạo ra hai suất. Kết quả đối chiếu phải dựa trên quyết định cấp suất đã được xác nhận:

- Một người giữ suất thành công và thuộc R.
- Người còn lại chưa được cấp suất, có thể thuộc U nếu đủ điều kiện và còn nhu cầu.
- Nếu kết quả chưa rõ do xử lý đang diễn ra, giữ nhóm chưa chốt và đối soát.
- Thứ tự cấp suất theo chính sách cụ thể, không mặc nhiên là thứ tự bấm nút trên màn hình.

Bảng báo cáo không được biến hai lần trả lời “đang xử lý” thành hai đăng ký thành công.

### 8.2. Danh sách chờ và đề nghị đổi lớp

Một người có thể chờ nhiều lớp của cùng học phần. Khi tính nhu cầu học phần, chỉ tính một người. Khi phân tích lịch mong muốn, có thể giữ nhiều lựa chọn nhưng phải ghi đó là lựa chọn, không phải số nhu cầu cộng được.

Trước khi cấp suất từ danh sách chờ, kiểm tra lại tiên quyết, giới hạn đăng ký, lịch và việc người đó đã có lớp khác hay chưa. Một danh sách chờ cũ không phải bằng chứng đủ mạnh để mở lớp nếu người học đã chuyển kế hoạch.

### 8.3. Học lại, thi lại và cải thiện điểm

Cần xác định theo phiên bản chính sách của cơ sở:

- Thi lại mà không học lại: nhu cầu tổ chức thi, không phải nhu cầu chỗ học.
- Học lại bắt buộc: có thể tạo nhu cầu lớp nếu đủ điều kiện và còn thiếu học phần.
- Học cải thiện tự nguyện: theo dõi riêng vì xác suất tham gia và quyền ưu tiên có thể khác.
- Phúc khảo làm thay đổi kết quả: xác định lại nhu cầu sau quyết định có hiệu lực, không dựa vào mong đợi của người học.

Không suy luận số người cần học lại chỉ từ số lượt thi không đạt. Một người có thể có nhiều lần thi của cùng học phần, hoặc được xử lý theo cơ chế khác.

### 8.4. Công nhận tín chỉ và học phần thay thế

Quyết định công nhận tín chỉ có thể làm giảm nhu cầu; cũng có thể chỉ công nhận một phần yêu cầu chương trình. Phải xem học phần đích, số tín chỉ, phạm vi và ngày hiệu lực của quyết định.

Chỉ chuyển nhu cầu từ học phần cũ sang học phần thay thế khi có ánh xạ và điều kiện được phê duyệt cho đúng khóa. Nếu cả hai mã vẫn xuất hiện trong dữ liệu, giữ dấu liên kết để không tính người đó cần cả hai một cách vô lý.

### 8.5. Hủy lớp và thay đổi sức chứa

Khi hủy lớp, R của lớp bị hủy không đồng nghĩa nhu cầu biến mất. Nếu người học vẫn cần học và đủ điều kiện nhưng chưa được chuyển lớp, họ chuyển sang nhóm chưa được phục vụ.

Khi giảm sức chứa, lưu cả sức chứa kế hoạch ban đầu và sức chứa duyệt hiện tại. Nếu chỉ nhìn C hiện tại, có thể bỏ sót nguyên nhân làm phát sinh U. Số suất tối đa của phòng cũng chưa đủ nếu thiếu thiết bị thực hành hoặc giảng viên.

## 9. Tổ chức quyết định sau đối chiếu

Một hồ sơ xử lý chênh lệch nên có:

| Nội dung | Câu hỏi phải trả lời |
|---|---|
| Chênh lệch đã xác minh | Cao/thấp hơn dự kiến ở học phần và nhóm nào? |
| Nhu cầu chưa được phục vụ | Bao nhiêu người đủ điều kiện, còn nhu cầu và chưa có lớp? |
| Nguyên nhân | Do nhu cầu thay đổi, cung ứng không phù hợp hay dữ liệu chưa chốt? |
| Phương án | Mở thêm, đổi lịch, giải phóng suất dành riêng, gộp lớp hay giữ nguyên? |
| Ràng buộc | Giảng viên, phòng, thiết bị, lịch học/thi, khối lượng, thời hạn và ngân sách nào? |
| Tác động | Ai được phục vụ thêm, ai có nguy cơ bị ảnh hưởng và cần xác nhận lại? |
| Thẩm quyền | Ai được duyệt lớp, sức chứa, ngoại lệ và phiên bản kế hoạch? |
| Kiểm chứng kết quả | Sau thay đổi, R tăng bao nhiêu và U thực sự giảm bao nhiêu? |

Ngưỡng cảnh báo cần do cơ sở định nghĩa. Sai lệch nhỏ ở học phần bắt buộc cuối khóa có thể đáng xử lý hơn sai lệch lớn ở một lựa chọn chưa cấp thiết. Không áp dụng một mức phần trăm chung mà bỏ qua khả năng chậm tốt nghiệp, cam kết đào tạo và lịch mở lại học phần.

Cập nhật dự báo cho lần sau cần sửa đúng giả định: tỷ lệ đạt tiên quyết, nhu cầu học lại, mức chuyển đổi từ ý định sang đăng ký hoặc độ phù hợp của lịch. Không điều chỉnh F bằng đúng R một cách máy móc, vì R có thể đang bị giới hạn bởi sức chứa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo “dự báo dư 20 người” vì CSDL có R = 100, F = 120 | Tráo nhu cầu với số đã cấp suất; che khuất 30 người hợp lệ chưa có lớp | Sai: lấy R − F để kết luận nhu cầu giảm. Đúng: báo riêng R − F = −20 và A − F = +10, kèm U = 30 |
| Cộng toàn bộ danh sách chờ vào R | Người chờ nhiều lớp hoặc đã có lớp khác bị đếm lặp; quy mô mở lớp bị phóng đại | Khử trùng theo hạt nhu cầu, loại người đã thuộc R, xác minh đủ điều kiện và còn nhu cầu rồi mới tính U |
| Thấy C − R = 20 nên bảo 20 người chờ tự chuyển lớp | C bỏ qua trùng lịch, thành phần thực hành và suất dành riêng; người học vẫn không thể đăng ký | Lập bảng người/nhóm nhu cầu với lớp khả dụng; chỉ coi suất là giải pháp sau khi kiểm tra toàn bộ lịch và quyền được nhận |
| Luôn tính “chờ thanh toán” vào R ở mọi cơ sở | Cùng nhãn nhưng chính sách giữ suất khác nhau; báo cáo có thể vượt số suất thật | Gắn trạng thái với chính sách cơ sở, thời hạn giữ suất và hiệu lực tại mốc chốt; hồ sơ chưa rõ đưa vào nhóm đối soát |
| Ghi đè F bằng R cuối đợt rồi báo sai lệch bằng 0 | Dùng kết quả bị giới hạn bởi cung làm dự báo mới; mất bằng chứng để cải thiện kế hoạch | Giữ dự báo gốc và mục tiêu dự báo; tạo phiên bản cập nhật riêng, ghi rõ giả định nào đổi và không dùng nó thay chuẩn đánh giá cũ |
| Xóa lịch sử hoặc sửa âm thầm báo cáo khi có công nhận tín chỉ nhập muộn | Lẫn thời gian hiệu lực với thời gian ghi nhận; số liệu từng dùng để duyệt lớp không còn truy vết | Giữ bản gốc, tạo bản điều chỉnh có căn cứ hiệu lực và chênh lệch; sự kiện chỉ có hiệu lực sau mốc chốt đi vào mốc sau |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập, không cộng các nhóm người hay chỉ số giữa các bài. Dùng cơ sở MH và chính sách MH-HV-2028.1, trừ quy tắc bổ sung giả định được nêu rõ trong từng bài; mọi điều kiện học vụ phải được kiểm tra theo chương trình đúng khóa.

### Bài 1. Khử trùng nhu cầu chưa được phục vụ

Dùng bối cảnh và chính sách giả định MH ở trên. Một học phần khác có F = 80, C = 80. Sau khi đối soát tại mốc đích:

- Có 70 người đang giữ suất hợp lệ.
- Có 18 người khác nhau xuất hiện trong danh sách chờ.
- Trong 18 người đó, 6 người đã thuộc nhóm 70 người giữ suất tại lớp khác của cùng học phần.
- Có 4 người trong số còn lại chưa đạt tiên quyết và không được phép đăng ký có điều kiện.
- Các người chờ còn lại đủ điều kiện, vẫn muốn học và chưa có suất.
- Có thêm 3 người học đã xác minh đủ điều kiện, không trùng các nhóm trên, bị từ chối do lớp có lịch phù hợp đã đầy.
- Các suất trống danh nghĩa đều nằm ở ca bị trùng với lịch bắt buộc của nhóm chưa được phục vụ.

Hãy xác định:

1. R, U, A và A − F.
2. Vì sao không lấy R cộng toàn bộ 18 người chờ?
3. Có thể kết luận chỉ cần bổ sung một suất vì A − C = 1 không?
4. Cần thêm dữ kiện nào trước khi quyết định mở lớp?

### Bài 2. Điều chỉnh dữ liệu ghi nhận muộn

Một học phần có F = 30, C = 30. Bản v1 tại mốc T có R = 27 và U = 3, đã khử trùng và không có nhóm chưa chốt. Sau khi phát hành v1, đơn vị học vụ nhập quyết định công nhận tín chỉ cho **2 người thuộc U**: cả hai quyết định có hiệu lực trước T và đáp ứng toàn bộ yêu cầu học phần nên hai người không còn cần học. Chính sách MH trong bài cho phép lập bản điều chỉnh tại T bằng quyết định này. Ngoài ra, một người thuộc R hủy đăng ký, không còn nhu cầu, nhưng việc hủy chỉ có hiệu lực sau T.

Yêu cầu: lập hàng F/C/R/U/A và A − F của v1 và v2 cùng mốc T; giải thích có đưa hủy sau T vào v2 không; liệt kê thông tin tối thiểu phải lưu để không xóa lịch sử.

### Bài 3. Tranh một suất cuối và nhiều lần gửi lại

Một học phần mới có F = 2, C = 1 và chỉ có hai người S1, S2 có nhu cầu. Cả hai đã đủ tiên quyết theo chương trình áp dụng, không trùng lịch và chưa có đăng ký khác. Tại mốc chốt, quyết định cấp suất đã xác nhận S1 giữ suất duy nhất; S2 bị từ chối do hết suất nhưng còn nhu cầu. S2 gửi lại ba yêu cầu và vào danh sách chờ hai lớp dự kiến chưa được duyệt mở. S1 cũng còn tên trong danh sách chờ cũ. Không có kết quả đang xử lý chưa rõ.

Yêu cầu: xác định R/U/A/C và tỷ lệ phục vụ; phân loại các yêu cầu/danh sách chờ; viết hai tiêu chí Given–When–Then chống đếm trùng và cấp vượt sức chứa. Giải thích vì sao lớp chưa duyệt không làm C tăng.

### Bài 4. Thiết kế phương án giải quyết thiếu lớp phù hợp

Một học phần có F = 40, C = 40, R = 30, U = 10; các tập đã xác minh đủ điều kiện, không giao nhau. Lớp A có sức chứa 20, R = 20; lớp B có sức chứa 20, R = 10. Cả 10 người thuộc U trùng lịch B hiện tại. Phương án X bổ sung lớp sức chứa 10 nhưng dùng cùng ca bị trùng. Phương án Y đổi lịch B sang ca mà cả 10 người đang ở B và 10 người thuộc U đều xác nhận không trùng; phòng và giảng viên đáp ứng đủ 20 người tại ca mới. Cả hai phương án chưa được người có thẩm quyền duyệt.

Yêu cầu: chọn phương án nên trình duyệt và giải thích tác động đến C, R, U; viết ít nhất ba điều kiện nghiệm thu. Tính R/U/A **nếu sau khi Y được duyệt và thực hiện, cả 10 người U đều xác nhận và được cấp suất hợp lệ**, không có biến động khác. Nêu cách lưu kết quả trước và sau thay đổi.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- R = 70.
- U = (18 − 6 − 4) + 3 = 11.
- A = 70 + 11 = 81; A − F = +1.
- Tỷ lệ phục vụ nhu cầu quan sát là 70/81 ≈ 86,42%.
- Có 10 suất trống danh nghĩa, nhưng chúng không phục vụ được 11 người đang thiếu lớp phù hợp.
- Không thể coi 18 người chờ là 18 nhu cầu tăng thêm: 6 người đã có R, 4 người chưa hợp lệ.
- C = 80 nhỏ hơn A = 81 một suất, nhưng thiếu hụt khả dụng hiện tại là 11 người. Chỉ bổ sung một suất mà không giải quyết lịch sẽ không xử lý hết vấn đề.

Trước khi mở lớp, cần biết lịch có thể bố trí, thành phần lý thuyết/thực hành, nguồn lực, mức tham gia được xác nhận lại, thời hạn xử lý và phương án không làm ảnh hưởng nhóm đã có đăng ký.

### Bài 2

| Bản cùng mốc T | F | C | R | U | A | A − F |
|---|---:|---:|---:|---:|---:|---:|
| v1 đã phát hành | 30 | 30 | 27 | 3 | 30 | 0 |
| v2 điều chỉnh | 30 | 30 | 27 | 1 | 28 | −2 |

Hai người có công nhận tín chỉ không còn nhu cầu tại T nên loại khỏi U trong v2, không chuyển sang R. Người hủy sau T vẫn thuộc R ở cả hai bản tại T; đưa việc hủy vào v2 sẽ lẫn hai mốc nghiệp vụ. Lưu mã quyết định, học phần đích, người học được phân quyền truy cập, ngày hiệu lực, ngày ghi nhận, chính sách cho phép điều chỉnh, người duyệt và liên kết v1–v2 kèm chênh lệch. Việc lưu v1 cho biết dữ liệu nào từng được dùng để ra quyết định.

### Bài 3

R = 1, U = 1, A = 2, C = 1; tỷ lệ phục vụ = 1/2 = 50%. S1 chỉ thuộc R dù còn tên chờ. S2 chỉ tạo một U dù có nhiều lần gửi và nhiều lựa chọn lớp, vì các bản ghi cùng một nhu cầu người-học-phần. Hai lớp dự kiến chưa duyệt không phải năng lực được phép cấp suất nên không cộng vào C.

- **Given** S2 gửi ba yêu cầu cùng học phần và còn nhu cầu hợp lệ, **When** tổng hợp tại mốc chốt, **Then** S2 được tính đúng một U, còn ba yêu cầu được giữ để truy vết chứ không cộng thành ba người.
- **Given** C = 1 và S1 đã được cấp suất hợp lệ, **When** đối chiếu kết quả của S2, **Then** R vẫn bằng 1, S2 không được ghi nhận giữ suất thứ hai; kiểm tra cả kết quả cấp suất chứ không chỉ thông báo trên màn hình.

### Bài 4

Nên trình Y vì nó làm 10 suất trống hiện có trở nên khả dụng mà không tăng C; X dù tăng sức chứa danh nghĩa lên 50 khi được duyệt vẫn không giải quyết trùng lịch cho nhóm U đã biết. Trước khi Y được duyệt và thực hiện, số liệu vẫn là R = 30, U = 10, A = 40, C = 40; đề xuất chưa tạo đăng ký.

Điều kiện nghiệm thu: (1) thay đổi lịch có phê duyệt và lưu phiên bản; (2) lịch mới không gây trùng cho cả 10 người đang ở B lẫn 10 người từ U, giảng viên/phòng và thành phần học vẫn đáp ứng; (3) khi cấp suất phải kiểm tra lại điều kiện, ghi nhận xác nhận của người học và không vượt sức chứa B = 20; (4) đối soát danh sách chờ để người đã có R không còn bị đếm vào U. Theo nhánh đã thực hiện thành công trong đề: B có R = 20, toàn học phần R = 40, U = 0, A = 40, C = 40; tỷ lệ phục vụ từ 75% lên 100%. Lưu bản trước và bản sau với mốc riêng, không sửa hồi tố kết quả ban đầu, vì thay đổi khả năng phục vụ không làm nhu cầu ban đầu tự tăng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao A là nhu cầu hợp lệ quan sát được nhưng chưa chắc là toàn bộ nhu cầu thật?
2. Khi một người đổi từ lớp A sang B cùng học phần, số lần đăng ký và hạt nhu cầu khác nhau ra sao?
3. Vì sao không áp dụng chương trình mới nhất cho tất cả các khóa khi kiểm tra U?
4. Nếu F = 0 và A > 0, báo cáo chênh lệch thế nào? Nếu A = 0, có được báo tỷ lệ phục vụ 100% không?
5. Một hồ sơ đang xin phúc khảo điểm tiên quyết có tự động vào U không? Thi lại không học lại có tạo nhu cầu lớp không?
6. Khi lớp bị hủy, điều kiện nào khiến R giảm nhưng A không giảm tương ứng?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. A chỉ gồm người có bằng chứng và đã xác minh điều kiện. Người không thử đăng ký vì biết hết suất hoặc trùng lịch có thể chưa được quan sát; phải nêu giới hạn dữ liệu, không tự cộng ước lượng vào A như số thực tế.
2. Có thể có nhiều hồ sơ/sự kiện đăng ký, hủy và đổi lớp, nhưng chỉ có một nhu cầu theo người × học phần đích × kỳ × phạm vi cơ sở. Dùng trạng thái còn hiệu lực giúp không cộng cả đăng ký cũ lẫn mới thành hai người.
3. Tiên quyết, học phần thay thế và điều kiện học lại có thể khác giữa chương trình các khóa. Dùng phiên bản sai sẽ loại người hợp lệ hoặc đưa người chưa đủ điều kiện vào U, làm sai quyết định mở lớp.
4. Báo chênh lệch tuyệt đối A − F = A và ghi phát sinh ngoài dự báo; tỷ lệ theo F không xác định vì mẫu số bằng 0. Khi A = 0, R/A cũng không xác định, không được gán 100% vì không có nhu cầu quan sát để tính tỷ lệ phục vụ.
5. Không tự động. Khi điểm tiên quyết chưa có kết quả đủ hiệu lực và chưa được phép đăng ký có điều kiện, hồ sơ ở nhóm chờ xác minh; chỉ chuyển theo kết quả và chính sách áp dụng. Thi lại không học lại thuộc nhu cầu tổ chức thi, không tạo thêm nhu cầu chỗ học.
6. Nếu người đã có R vẫn đủ điều kiện, còn muốn học nhưng chưa được chuyển lớp, họ từ R sang U. Tổng A = R + U giữ nguyên khi chỉ thay đổi khả năng phục vụ; cần kiểm chứng không có người đồng thời thuộc cả hai tập.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ kỳ, cơ sở, đợt, mốc đích và phiên bản dự báo.
- [ ] F dự báo đại lượng gì đã được xác nhận; không tráo nhu cầu với đăng ký thành công.
- [ ] Chương trình theo khóa và phiên bản chính sách đã được lưu làm căn cứ.
- [ ] Đã phân biệt học phần, lớp học phần, lần đăng ký và lần thi.
- [ ] R là trạng thái còn hiệu lực, không phải tổng số yêu cầu từng phát sinh.
- [ ] U có bằng chứng, đã xác minh điều kiện và không giao với R.
- [ ] Danh sách chờ nhiều lớp, đổi lớp và gửi lại yêu cầu đã được khử trùng.
- [ ] Nhóm chưa chốt, nhu cầu có điều kiện và nhu cầu chưa quan sát được được thể hiện riêng.
- [ ] Suất trống đã được kiểm tra khả dụng theo lịch, thành phần và quyền được nhận.
- [ ] Phúc khảo, công nhận tín chỉ, hủy lớp và thay đổi sức chứa đã có cách xử lý theo ngày hiệu lực.
- [ ] Các chỉ số có đơn vị, mẫu số và giới hạn diễn giải.
- [ ] Quyết định có người duyệt, đối tượng bị ảnh hưởng và mốc kiểm chứng lại.
- [ ] Dự báo gốc và bản đối chiếu cũ không bị ghi đè bởi bản cập nhật.

**Kết luận:** Đối chiếu nhu cầu với đăng ký thực tế là nối dự báo, điều kiện học vụ và khả năng cung cấp lớp trong cùng một phạm vi. Kết quả hữu ích không chỉ là “thừa hay thiếu bao nhiêu”, mà là xác định đúng ai còn cần học, vì sao họ chưa có lớp và phương án nào thực sự giải quyết được nhu cầu đó.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ cấu trúc dữ liệu và căn cứ kiểm tra nhu cầu; không quy định thay chính sách MH giả định. F/R/U/A là quy ước phân tích của bài, không phải công thức bắt buộc do các chuẩn này ban hành. Khi áp dụng thực tế, bổ sung quy chế của đúng cơ sở, chương trình theo khóa và phiên bản có hiệu lực.

1. **European Commission – ECTS Users’ Guide 2015**, mục 4 về công nhận tín chỉ và mục 7.1 về Course Catalogue.
   Tra cứu thông tin chương trình, học phần, kỳ cung cấp và tiên quyết để xác định người còn cần học trước khi so dự báo với đăng ký. [Bản PDF chính thức](https://education.ec.europa.eu/sites/default/files/document-library-docs/ects-users-guide_en.pdf).
2. **1EdTech – Edu-API Specification 1.0, Candidate Final**, các mô hình AcademicSession, CourseOffering và Enrollment.
   Tra cứu cách tách kỳ học, tổ chức học phần và hồ sơ ghi danh khi đối soát nguồn dữ liệu; không dùng nhãn ghi danh của chuẩn để tự suy ra chính sách giữ suất của cơ sở. [Tài liệu chính thức](https://www.imsglobal.org/node/205881).
3. **Common Education Data Standards – CEDS**, nhóm phần tử Course Section Enrollment Status Type, Start Date và End Date.
   Tra cứu trạng thái và khoảng hiệu lực đăng ký; ví dụ CEDS Connect cho thấy cần ghép trạng thái với mốc đếm khi xác định số đăng ký, thay vì cộng tất cả lịch sử. [Ví dụ đối soát chính thức của CEDS](https://ceds.ed.gov/connectReport.aspx?uid=30839). Đây là ví dụ báo cáo K–12 để tham khảo cách xác định mốc đếm, không phải quy chế đăng ký đại học Việt Nam.
