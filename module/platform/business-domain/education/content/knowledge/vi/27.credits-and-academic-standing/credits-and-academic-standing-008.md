# Điểm chưa hoàn thành và thời điểm tính lại kết quả

> **Trọng tâm bài học:** Quản lý điểm chưa hoàn thành theo đúng lần đăng ký, thời hạn bổ sung và mốc hiệu lực trước khi tính lại điểm trung bình, tín chỉ và kết quả học vụ. **Nguyên tắc cốt lõi:** Chỉ dùng kết quả đủ hiệu lực theo chính sách của cơ sở đào tạo áp dụng cho chương trình và khóa tương ứng; luôn giữ được bản đã công bố và căn cứ của bản điều chỉnh.

## Mục tiêu học tập

- Phân biệt điểm chưa hoàn thành với ô điểm trống, điểm chưa duyệt, điểm không đạt và hồ sơ phúc khảo.
- Tính riêng tín chỉ đăng ký, tín chỉ tính điểm, tổng điểm có trọng số và tín chỉ tích lũy khi điểm I được thay thế.
- Xác định sự kiện kích hoạt, kỳ gốc, mốc hiệu lực và phạm vi chỉ số phải tính lại.
- Thiết kế hồ sơ điều chỉnh có phiên bản kết quả, chính sách theo khóa và thẩm quyền phê duyệt truy nguyên được.
- Kiểm chứng nhánh hết hạn, kết quả đến muộn và xử lý lặp để không cộng trùng tín chỉ hoặc sửa âm thầm quyết định đã công bố.

## 1. Phạm vi và quy ước

Trong quản lý đào tạo, điểm chưa hoàn thành là tình trạng một kết quả học tập chưa thể kết luận tại thời điểm xét. Sinh viên có thể được phép bổ sung bài đánh giá, chờ một lần thi được phê duyệt hoặc đang có kết quả cần xử lý. Nếu hệ thống coi tất cả tình huống này là điểm 0, hoặc bỏ qua chúng mà vẫn công bố xếp loại chính thức, kết quả học vụ có thể sai theo hai hướng khác nhau.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung nghiệp vụ tích lũy và xếp loại trong quá trình quản lý đào tạo từ tuyển sinh đến xét tốt nghiệp. Nội dung không lặp lại kiến thức BA cơ bản; đầu ra cần chốt là quy tắc học vụ, tập kết quả được chọn và hồ sơ điều chỉnh có căn cứ.

Các mã điểm, thời hạn, cách tính và ngưỡng trong bài đều là **quy ước minh họa**. Khi áp dụng, phải lấy quy định của cơ sở đào tạo, chương trình, khóa tuyển sinh và phiên bản chính sách có hiệu lực. Không mặc định ký hiệu `I`, thời hạn bổ sung hoặc cách loại điểm khỏi điểm trung bình là quy tắc chung cho mọi trường.

## 2. Bắt đầu từ đúng đối tượng học vụ

### 2.1. Năm khái niệm không được gộp

| Khái niệm | Ý nghĩa trong bài toán | Ví dụ minh họa |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, số tín chỉ và yêu cầu hoàn thành | HP-D, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần, gắn với lịch và nhóm người học | HP-D-N01 trong kỳ K1 |
| Kỳ học | Khoảng tổ chức và tổng hợp kết quả học tập | K1 của năm học đang xét |
| Lần đăng ký | Một lần sinh viên tham gia học phần theo đăng ký được chấp nhận | Đăng ký DK-104 của sinh viên SV-01 vào HP-D-N01 |
| Lần thi | Một lần đánh giá theo kế hoạch thi hoặc bổ sung được cho phép | LT-01 vắng có lý do; LT-02 thi bổ sung |

Điểm chưa hoàn thành cần gắn với **đúng lần đăng ký** và các căn cứ đánh giá liên quan. Chỉ gắn `I` vào mã học phần sẽ không cho biết sinh viên đang thiếu kết quả ở lần học nào.

Một lần thi bổ sung không mặc nhiên là một lần đăng ký mới. Ngược lại, học lại ở kỳ sau thường cần một lần đăng ký riêng theo quy định của cơ sở đào tạo. Lịch sử lần thi dùng để giải thích nguồn kết quả; lịch sử lần đăng ký dùng để phân biệt các lần tham gia học phần. Cách chọn kết quả của nhiều lần đăng ký để tính tích lũy là một quy tắc khác, không được suy ra chỉ từ việc đã có điểm mới.

### 2.2. Kết quả chi tiết và kết quả tổng hợp

Cần tách ba lớp:

1. **Dữ liệu đánh giá:** điểm thành phần, lần thi, tình trạng vắng thi, biên bản và minh chứng.
2. **Kết quả của lần đăng ký:** chưa hoàn thành, đạt, không đạt hoặc trạng thái khác theo chính sách.
3. **Kết quả tổng hợp:** điểm trung bình kỳ, điểm trung bình tích lũy, tín chỉ tích lũy, cảnh báo học vụ, điều kiện tiếp tục học và điều kiện xét tốt nghiệp.

Một điểm thi được nhập chưa đủ để thay đổi ngay mọi kết quả tổng hợp. Cần xác định điểm đó đã được duyệt, đã công bố, đã trở thành kết quả có giá trị tính toán hay chưa. Khi có thay đổi, cũng không được chỉ cập nhật điểm trung bình mà bỏ sót tín chỉ hoặc trạng thái học vụ chịu ảnh hưởng.

## 3. Nhận diện đúng điểm chưa hoàn thành

### 3.1. Những tình huống dễ bị đánh đồng

| Tình huống | Bản chất nghiệp vụ | Điều không nên tự suy diễn |
|---|---|---|
| Sinh viên được duyệt bổ sung một bài đánh giá | Chưa hoàn thành nghĩa vụ đánh giá theo một quyết định có điều kiện, có thời hạn | Tự cho là đạt hoặc tự cho điểm 0 |
| Sinh viên vắng thi và được duyệt thi bổ sung | Đang chờ lần thi phù hợp với quyết định được duyệt | Tự tạo lần đăng ký học lại |
| Giảng viên chưa nhập điểm của cả lớp | Dữ liệu tác nghiệp chưa đầy đủ | Gán điểm chưa hoàn thành cho từng sinh viên như một quyết định học vụ |
| Điểm đã nhập nhưng chưa duyệt hoặc chưa công bố | Kết quả đang trong quy trình xác nhận | Dùng như điểm chính thức chỉ vì trường điểm đã có số |
| Sinh viên đang khiếu nại một điểm đã công bố | Có yêu cầu xem xét kết quả hiện hữu | Tự hủy hiệu lực điểm hiện tại nếu chưa có quyết định |
| Sinh viên đã có kết quả không đạt | Đã có kết luận học tập theo quy định | Chuyển sang chưa hoàn thành để kéo dài thời hạn không có căn cứ |

Một cơ sở đào tạo có thể dùng cùng một mã hiển thị cho vài tình huống. Khi đó dữ liệu vẫn cần lưu được **lý do**, **căn cứ**, **người phê duyệt**, **hạn xử lý** và **cách tham gia tính toán**. Chỉ một ký tự trên bảng điểm không đủ để giải thích quyền và nghĩa vụ của sinh viên.

### 3.2. Dữ liệu cần có của một trường hợp chưa hoàn thành

Tối thiểu phải trả lời được:

- Sinh viên nào, thuộc cơ sở đào tạo và chương trình nào?
- Học phần, lớp học phần, kỳ học và lần đăng ký nào bị ảnh hưởng?
- Phần đánh giá nào còn thiếu; đã có những lần thi nào?
- Lý do và căn cứ phê duyệt là gì?
- Hạn bổ sung ban đầu, hạn hiện tại và các lần gia hạn được duyệt là gì?
- Trong thời gian chờ, tín chỉ và điểm của lần đăng ký này được tính thế nào?
- Ai có thẩm quyền xác nhận kết quả thay thế hoặc kết luận hết hạn?
- Chính sách nào chi phối trường hợp này; phiên bản và phạm vi áp dụng nào?

Tình trạng chưa hoàn thành có thể được cho phép nhưng vẫn phải có điểm kết thúc hoặc mốc xem xét. Trường hợp chưa biết hạn phải được ghi nhận là dữ kiện còn thiếu cần xử lý, không nên âm thầm trở thành một trạng thái chờ vô thời hạn.

## 4. Xác định tác động đến tích lũy và xếp loại

### 4.1. Bốn đại lượng cần tách riêng

Với mỗi lần đăng ký, chính sách có thể quyết định khác nhau đối với:

- **Tín chỉ đã đăng ký:** khối lượng học tập đã nhận trong kỳ.
- **Tín chỉ tham gia tính điểm trung bình:** mẫu số khi tính điểm trung bình.
- **Tổng điểm quy đổi có trọng số:** tử số khi tính điểm trung bình.
- **Tín chỉ tích lũy:** tín chỉ được công nhận đã hoàn thành theo chương trình.

Ví dụ, một lần đăng ký 3 tín chỉ đang chưa hoàn thành có thể vẫn thuộc khối lượng đã đăng ký, chưa có tín chỉ tích lũy và tạm chưa tham gia tính điểm trung bình. Đây chỉ là một lựa chọn chính sách minh họa.

Không được lấy số tín chỉ đã đăng ký làm mẫu số điểm trung bình nếu chính sách chỉ cho phép tính các kết quả đủ điều kiện. Cũng không được dùng tín chỉ tích lũy làm mẫu số trong mọi trường hợp: một kết quả không đạt có thể không tạo tín chỉ tích lũy nhưng vẫn tham gia tính điểm trung bình.

### 4.2. Công thức và tập kết quả được chọn

Với tập kết quả đủ điều kiện tham gia phép tính:

```text
Điểm trung bình = Tổng(tín chỉ tính điểm × điểm quy đổi)
                  / Tổng(tín chỉ tính điểm)
```

Trước khi dùng công thức, phải xác định:

1. Phép tính là theo kỳ hay tích lũy?
2. Kết quả nào đã có hiệu lực tại thời điểm xét?
3. Kết quả chưa hoàn thành được loại, quy đổi tạm thời hay xử lý theo cách khác?
4. Nếu có nhiều lần đăng ký cùng học phần, kết quả nào được chọn?
5. Học phần nào chỉ xét đạt/không đạt và không tính điểm trung bình?
6. Quy tắc làm tròn và quy tắc so ngưỡng dùng giá trị nào?

Nếu mẫu số bằng 0, kết quả là **chưa có cơ sở tính điểm trung bình** theo quy ước phù hợp, không tự hiển thị 0,00 như một điểm đã tính được. Cần phân biệt kết quả không xác định với điểm trung bình bằng 0 thực sự.

### 4.3. Chưa hoàn thành không chỉ tác động đến điểm trung bình

Một điểm chưa hoàn thành có thể ảnh hưởng đến:

- Đủ điều kiện công nhận hoàn thành học phần tiên quyết hay chưa.
- Đủ khối lượng tín chỉ tích lũy để xét một mốc học vụ hay chưa.
- Có được đưa vào danh sách xét học bổng, xếp loại hoặc tốt nghiệp tại đợt đang xét không.
- Có cần giữ hồ sơ ở trạng thái chờ hay ban hành kết luận có điều kiện không.
- Có còn nghĩa vụ thi hoặc bổ sung bài đánh giá trong thời hạn cho phép không.

Các kết luận này có thể khác nhau. Chẳng hạn, một trường hợp được tạm loại khỏi điểm trung bình không đồng nghĩa học phần đó đã được công nhận đạt để đăng ký học phần kế tiếp.

## 5. Chính sách phải có phạm vi và phiên bản

Quy tắc cần gắn với đối tượng áp dụng thay vì lưu thành một giá trị chung toàn hệ thống.

| Nhóm quy tắc | Nội dung cần làm rõ |
|---|---|
| Phạm vi | Cơ sở đào tạo, chương trình, trình độ, hình thức đào tạo, khóa tuyển sinh và đối tượng đặc thù |
| Điều kiện | Những lý do nào cho phép chưa hoàn thành; hồ sơ và thẩm quyền phê duyệt |
| Thời hạn | Hạn bổ sung, mốc tính hạn, đơn vị thời gian, ngày nghỉ và điều kiện gia hạn |
| Trong thời gian chờ | Có tham gia điểm trung bình, tín chỉ tích lũy, xếp loại và các đợt xét hay không |
| Khi có kết quả thay thế | Ngày hiệu lực, kỳ học nhận kết quả, đợt tính lại và quy tắc công bố |
| Khi hết hạn | Chuyển sang trạng thái nào, có cần phê duyệt, có điều kiện ngoại lệ hay không |
| Sau khi đã chốt | Quyền mở lại, lập phiên bản thay thế, điều chỉnh hoặc giữ nguyên quyết định cũ |
| Quy tắc chuyển tiếp | Trường hợp phát sinh dưới phiên bản cũ nhưng được xử lý khi phiên bản mới có hiệu lực |

Không mặc định luôn dùng phiên bản chính sách mới nhất. Ví dụ, một trường hợp phát sinh ở kỳ K1 dưới chính sách GD-01 phiên bản 1.2, nhưng kết quả bổ sung được duyệt ở K2 sau khi phiên bản 1.3 có hiệu lực. Việc tính lại phải theo quy tắc chuyển tiếp đã được cơ sở đào tạo phê duyệt, không suy từ ngày hệ thống chạy tính toán.

Nên ghi được chính sách dùng để **xử lý điểm chưa hoàn thành**, chính sách dùng để **tính chỉ số** và chính sách dùng để **xét quyết định học vụ**. Chúng có thể cùng một bộ văn bản, nhưng không vì thế mà bỏ qua phạm vi áp dụng riêng.

## 6. Thời điểm tính lại: cần phân biệt nhiều mốc thời gian

### 6.1. Các mốc có ý nghĩa khác nhau

| Mốc | Câu hỏi nghiệp vụ |
|---|---|
| Thời điểm thực hiện đánh giá | Sinh viên nộp bài hoặc dự thi khi nào? |
| Thời điểm nhập dữ liệu | Điểm được ghi nhận vào hệ thống khi nào? |
| Thời điểm phê duyệt | Người có thẩm quyền chấp thuận kết quả khi nào? |
| Thời điểm công bố | Sinh viên được thông báo kết quả khi nào? |
| Thời điểm hiệu lực | Từ mốc nào kết quả được dùng trong phép tính hoặc quyết định? |
| Thời điểm chạy tính lại | Hệ thống thực hiện tổng hợp khi nào? |
| Mốc chốt của đợt xét | Đợt xét dùng tập dữ liệu nào và có nhận kết quả đến muộn không? |

Các mốc có thể trùng nhau trong quy trình đơn giản, nhưng dữ liệu không nên buộc chúng phải giống nhau. Một sinh viên thi đúng hạn không thể bị coi là hết hạn chỉ vì cán bộ nhập điểm muộn, nếu quy định xác định hạn theo thời điểm dự thi hoặc nộp bài.

Ngược lại, điểm nhập vào trước mốc chốt nhưng chưa được duyệt chưa chắc đã đủ điều kiện tính chính thức. Điều kiện này phải thể hiện trong chính sách xét.

### 6.2. Hai câu hỏi tổng hợp khác nhau

- **Theo thông tin đã biết tại ngày chốt:** Tại ngày ban hành kết quả, cơ sở đào tạo đã có những dữ liệu hợp lệ nào?
- **Theo kết quả hiện đã được điều chỉnh:** Sau khi xử lý bổ sung, kết quả học tập của kỳ gốc hiện là bao nhiêu?

Cả hai câu trả lời đều có giá trị. Kết quả đã công bố ở ngày chốt cần được truy nguyên, trong khi hồ sơ hiện hành cần thể hiện điều chỉnh hợp lệ. Một con số cập nhật không được xóa dấu vết khiến không thể giải thích quyết định trước đó.

### 6.3. Sự kiện nào làm phát sinh tính lại?

| Sự kiện | Tác động cần xem xét |
|---|---|
| Kết quả thay thế được phê duyệt và đủ điều kiện có hiệu lực | Cập nhật kết quả lần đăng ký, điểm trung bình, tín chỉ và các đợt xét liên quan |
| Hạn xử lý kết thúc | Xác minh nghĩa vụ đã hoàn thành đúng hạn, gia hạn và hồ sơ chờ trước khi kết luận |
| Gia hạn được duyệt | Cập nhật hạn; chỉ tính lại chỉ số nếu trạng thái hoặc điều kiện tham gia phép tính thực sự thay đổi |
| Sửa điểm sau phúc khảo hoặc sửa sai | Tính lại từ phiên bản kết quả hợp lệ mới; bảo toàn căn cứ sửa |
| Hủy một kết quả đã duyệt | Đánh giá kết quả thay thế và phạm vi tổng hợp chịu ảnh hưởng |
| Phê duyệt quy tắc chuyển tiếp | Xác định đúng tập hồ sơ bị ảnh hưởng, không tự áp dụng cho toàn trường |
| Mở lại một đợt xét đã chốt | Lập phiên bản kết quả hoặc quyết định thay thế theo thẩm quyền |

Một bản điểm nháp được lưu nhiều lần không nên gây ra nhiều lần thay đổi quyết định học vụ. Mốc kích hoạt chính thức phải gắn với sự kiện nghiệp vụ đủ điều kiện, không chỉ với thao tác lưu dữ liệu.

## 7. Luồng xử lý từ chưa hoàn thành đến kết quả có hiệu lực

### 7.1. Luồng thông thường

1. **Ghi nhận trường hợp:** xác định đúng lần đăng ký, lý do và phần đánh giá còn thiếu.
2. **Phê duyệt:** xác nhận được phép chưa hoàn thành, hạn xử lý và chính sách áp dụng.
3. **Tổng hợp trong thời gian chờ:** thể hiện rõ chỉ số tạm thời hoặc tình trạng hồ sơ chờ; không tự công nhận tín chỉ.
4. **Tiếp nhận bổ sung:** gắn điểm hoặc minh chứng vào đúng lần đánh giá và lần đăng ký.
5. **Duyệt kết quả thay thế:** xác định điểm cuối cùng, trạng thái đạt/không đạt và thời điểm hiệu lực.
6. **Tính lại:** tổng hợp kỳ gốc, tích lũy và danh sách ảnh hưởng.
7. **Xử lý quyết định:** cơ quan có thẩm quyền duyệt điều chỉnh nếu kết quả đã được sử dụng để xét học vụ.
8. **Công bố và lưu vết:** cho biết điều gì đã thay đổi, từ khi nào và căn cứ nào.

Không phải trường hợp nào cũng qua một lần thi mới. Có trường hợp chỉ cần bổ sung bài thực hành hoặc xác minh một điểm đã có.

```mermaid
flowchart TD
    A["Xác định lần đăng ký và phần đánh giá còn thiếu"] --> B["Duyệt I, hạn và phiên bản chính sách theo khóa"]
    B --> C["Công bố chỉ số tạm và giữ chờ kết luận"]
    C --> D{"Có kết quả bổ sung đủ hiệu lực?"}
    D -->|Có| E["Chọn phiên bản kết quả thay thế"]
    D -->|Chưa có| F{"Đã đủ căn cứ kết luận hết hạn?"}
    F -->|Chưa| C
    F -->|Có| G["Duyệt kết luận hết hạn theo chính sách"]
    G --> E
    E --> H["Tính lại kỳ gốc và tích lũy bị ảnh hưởng"]
    H --> I["Đối chiếu phiên bản đầu vào và quyết định phụ thuộc"]
    I --> J["Duyệt điều chỉnh theo thẩm quyền"]
    J --> K["Công bố bản nhất quán và giữ lịch sử"]
```

Nhánh hết hạn chỉ được đi tiếp sau bước xác minh ở mục 7.2. Khi đối chiếu phát hiện có kết quả mới hơn đầu vào của lần tính, bản tổng hợp phải được đánh dấu cũ và tính lại trước khi trình duyệt.

### 7.2. Hết hạn không nên chỉ là một phép đổi mã

Trước khi chuyển một trường hợp chưa hoàn thành sang không đạt hoặc trạng thái khác, cần kiểm tra:

- Sinh viên có nộp bài hoặc dự thi đúng hạn nhưng kết quả chưa được nhập không?
- Có gia hạn hợp lệ đã được duyệt không?
- Lịch thi bổ sung có bị cơ sở đào tạo thay đổi không?
- Có hồ sơ đang chờ phê duyệt mà chính sách cho phép tạm hoãn kết luận không?
- Hạn đang dùng có đúng phiên bản và đúng cách tính thời gian không?
- Ai được quyền quyết định kết luận, ai được thông báo?

Nếu chính sách cho phép kết luận tự động, hệ thống vẫn phải ghi nhận căn cứ và phiên bản hạn đã kiểm tra. Một lần xử lý hết hạn chạy lại không được tạo thêm một kết luận mới hoặc cộng trùng tín chỉ.

### 7.3. Gia hạn sau khi đã kết luận hết hạn

Gia hạn sau khi đã công bố không chỉ là sửa ngày hạn. Cần xác định quyết định hết hạn cũ có bị thu hồi hoặc thay thế không, kết quả nào đang có hiệu lực và những chỉ số nào cần tính lại. Không thể vừa để kết quả không đạt đang có hiệu lực, vừa coi hồ sơ quay lại trạng thái chưa hoàn thành mà không giải quyết mâu thuẫn.

## 8. Sản phẩm mẫu: bổ sung điểm sau khi chốt kỳ

### 8.1. Dữ kiện và chính sách giả định

Cơ sở đào tạo **Minh An** áp dụng chính sách minh họa **GD-01 phiên bản 1.2** cho sinh viên SV-01, khóa tuyển sinh TS2025, chương trình CT-CNTT-2025. Các dữ kiện dưới đây là tình huống giả định, không phải quy chế của một trường có thật:

- Thang điểm quy đổi từ 0 đến 4; điểm từ 1,0 được xem là đạt trong ví dụ.
- Điểm `I` chỉ dùng cho trường hợp được duyệt chưa hoàn thành.
- Trong thời gian `I`, lần đăng ký chưa được tính vào tử số, mẫu số điểm trung bình và chưa có tín chỉ tích lũy.
- Sau khi kết quả thay thế được duyệt, điểm được quy về kỳ gốc của lần đăng ký.
- Nếu đủ điều kiện kết luận hết hạn mà không có kết quả hợp lệ, `I` chuyển thành `F = 0`, được tính vào điểm trung bình nhưng không tạo tín chỉ tích lũy.
- Điểm trung bình trình bày đến hai chữ số thập phân; xét ngưỡng trên giá trị chưa làm tròn.
- Ngưỡng minh họa để xem xét cảnh báo kỳ là điểm trung bình kỳ **nhỏ hơn 2,60**. Hồ sơ còn `I` được giữ chờ, không ban hành kết luận cuối cùng chỉ từ chỉ số tạm.

Trước K1, SV-01 có 30 tín chỉ được chọn để tính điểm trung bình tích lũy, tổng điểm có trọng số là 90 và đã tích lũy 30 tín chỉ. Không có học lại, miễn trừ, học phần đạt/không đạt hoặc thay thế tương đương trong ví dụ.

Kết quả K1:

| Học phần | Tín chỉ | Điểm có hiệu lực tại ngày chốt | Tổng điểm có trọng số |
|---|---:|---:|---:|
| HP-A | 3 | 3,0 | 9 |
| HP-B | 3 | 2,0 | 6 |
| HP-C | 2 | 3,5 | 7 |
| HP-D | 3 | I | Chưa đưa vào phép tính |

HP-D thuộc lớp HP-D-N01. SV-01 có lần đăng ký DK-104; lần thi LT-01 vắng có lý do được duyệt, chờ lần thi bổ sung LT-02.

### 8.2. Tại ngày chốt K1

```text
Tín chỉ đã đăng ký K1                 = 11
Tín chỉ tham gia điểm trung bình K1   = 8
Tổng điểm có trọng số K1              = 22
Điểm trung bình K1 tạm thời           = 22 / 8 = 2,75
Tín chỉ tích lũy được từ K1           = 8

Điểm trung bình tích lũy tạm thời     = (90 + 22) / (30 + 8)
                                     = 112 / 38 ≈ 2,95
Tín chỉ tích lũy toàn bộ              = 30 + 8 = 38
```

Không được nói SV-01 đã tích lũy 11 tín chỉ K1. Cũng không được kết luận chính thức không thuộc diện cảnh báo chỉ vì 2,75 cao hơn ngưỡng 2,60: chính sách giả định yêu cầu chờ xử lý `I`.

Bảng điểm cần cho thấy đang có một kết quả chưa hoàn thành và chỉ số nào là tạm thời.

### 8.3. Kết quả bổ sung được duyệt sau ngày chốt

SV-01 dự LT-02 trong hạn. Kết quả cuối cùng của DK-104 được duyệt là **2,0**, đủ điều kiện có hiệu lực. Không phát sinh lần đăng ký mới.

```text
Điểm có trọng số bổ sung HP-D         = 3 × 2,0 = 6
Điểm trung bình K1 sau tính lại       = (22 + 6) / (8 + 3)
                                     = 28 / 11 ≈ 2,55
Tín chỉ tích lũy được từ K1           = 11

Điểm trung bình tích lũy mới          = (90 + 28) / (30 + 11)
                                     = 118 / 41 ≈ 2,88
Tín chỉ tích lũy toàn bộ              = 41
```

Điểm trung bình kỳ giảm từ 2,75 xuống khoảng 2,55 dù sinh viên vừa hoàn thành thêm một học phần. Đây là kết quả có thể xảy ra vì điểm mới thấp hơn mức trung bình cũ, không phải dấu hiệu tính sai.

Theo ngưỡng giả định, hồ sơ cần được xét cảnh báo vì 28/11 nhỏ hơn 2,60. Việc ghi nhận cảnh báo phải theo quy trình phê duyệt tương ứng. Không biến thao tác tính lại một chỉ số thành một quyết định đã ban hành nếu quy định còn yêu cầu xét duyệt.

### 8.4. Nhánh thay thế: hết hạn hợp lệ, chuyển sang F

Đây là **nhánh độc lập**, không diễn ra tiếp sau nhánh đạt 2,0. Giả sử SV-01 không hoàn thành, không có gia hạn và việc kết luận hết hạn đã đủ căn cứ:

```text
Điểm trung bình K1                   = (22 + 0) / 11 = 2,00
Tín chỉ tích lũy được từ K1           = 8
Điểm trung bình tích lũy              = (90 + 22) / 41 ≈ 2,73
Tín chỉ tích lũy toàn bộ              = 38
```

Mẫu số điểm trung bình tích lũy là 41, nhưng tín chỉ tích lũy chỉ là 38. Chênh lệch này xuất phát từ việc 3 tín chỉ không đạt vẫn tham gia phép tính theo chính sách giả định.

Nếu SV-01 học lại HP-D ở kỳ sau, đó là tình huống lần đăng ký khác. Không xóa DK-104 hoặc sửa lịch sử của LT-01 thành một điểm đạt.

### 8.5. Hồ sơ đầu ra hoàn chỉnh của nhánh đạt

Gọi T0 là mốc chốt K1; T1 là mốc duyệt và có hiệu lực của kết quả bổ sung trong K2. Quy tắc chuyển tiếp của tình huống giữ GD-01 phiên bản 1.2 cho khóa TS2025. Hồ sơ sau T1 phải đủ để cán bộ đào tạo đối chiếu cả bản cũ lẫn bản hiện hành:

| Thành phần hồ sơ | Giá trị đầu ra phải lưu |
|---|---|
| Định danh áp dụng | Minh An; SV-01; TS2025; CT-CNTT-2025; GD-01 phiên bản 1.2 |
| Đối tượng kết quả | HP-D; lớp HP-D-N01; kỳ gốc K1; lần đăng ký DK-104 |
| Căn cứ đánh giá | LT-01 vắng có lý do đã duyệt; LT-02 dự trong hạn, kết quả cuối lần đăng ký được duyệt 2,0 |
| Phiên bản kết quả | KQ-104-v1 = I tại T0; KQ-104-v2 = đạt 2,0, hiệu lực T1 và thay thế v1; không xóa v1 |
| Bản tổng hợp tại T0 | TH-K1-v1: điểm kỳ 22/8 = 2,75; tích lũy 112/38; tín chỉ tích lũy 38; kết luận cảnh báo giữ chờ |
| Bản tổng hợp sau T1 | TH-K1-v2 thay thế v1: điểm kỳ 28/11; tích lũy 118/41; tín chỉ tích lũy 41; lưu cả giá trị chưa làm tròn và giá trị hiển thị |
| Đề xuất học vụ | Thuộc điều kiện xem xét cảnh báo do 28/11 < 2,60; chờ người có thẩm quyền duyệt, chưa gán là quyết định đã ban hành |
| Phạm vi ảnh hưởng | Tổng hợp K1, các mốc tích lũy từ K1 và đợt xét đã dùng chúng; không cộng HP-D vào điểm trung bình riêng K2 |
| Hồ sơ điều chỉnh | Liên kết bản bị thay thế, căn cứ duyệt LT-02 và kết quả cuối cùng, người duyệt theo phân quyền, T0/T1, thời điểm chạy, danh sách quyết định cần rà soát |
| Công bố | Trong lúc chờ: đánh dấu đang tính lại; sau duyệt: công bố điểm, tín chỉ và chỉ số cùng phiên bản, lưu thông báo điều chỉnh theo quy trình |

Người duyệt và thời điểm thực tế phải được điền từ hồ sơ xử lý khi triển khai; tên vai trò trong mẫu không thay cho chữ ký/phê duyệt. Đây là bộ đầu ra nghiệp vụ, không yêu cầu viết mã triển khai.

**Các tiêu chí chấp nhận cho đầu-cuối:**

| Given | When | Then |
|---|---|---|
| DK-104 đang là I và LT-02 mới có điểm nháp | Giảng viên lưu nháp | Chưa thay thế KQ-104-v1, chưa đổi tín chỉ hoặc kết luận cảnh báo |
| Kết quả cuối 2,0 đã đủ điều kiện hiệu lực T1 theo GD-01 phiên bản 1.2 | Tổng hợp K1 chạy và đối chiếu đầu vào thành công | Tạo TH-K1-v2 đúng các phân số nêu trên, nhận diện quyết định phụ thuộc và trình duyệt điều chỉnh |
| KQ-104-v2 đã được tính vào TH-K1-v2 | Cùng sự kiện duyệt được tiếp nhận lại | Kết quả vẫn là 28/11, 118/41 và 41 tín chỉ; không tạo thêm lần đăng ký hoặc cộng thêm 3 tín chỉ |
| Đã qua hạn nhưng có minh chứng dự LT-02 đúng hạn, điểm đang chờ duyệt | Tác vụ rà soát hết hạn chạy | Giữ hồ sơ cần xử lý, không tự chuyển F chỉ vì ngày nhập điểm muộn |
| Một đầu vào đổi phiên bản sau khi bắt đầu tổng hợp | Cán bộ chuẩn bị duyệt bản tổng hợp | Chặn duyệt bản cũ, tính lại với tập đầu vào được xác nhận trước khi công bố |

**Ba lựa chọn thiết kế và lý do:**

1. Gắn kết quả vào DK-104 và kỳ gốc K1, còn LT-02 chỉ là căn cứ đánh giá. Cách này không biến thi bổ sung thành học lại và không làm sai điểm kỳ K2.
2. Lưu phiên bản kết quả và bản tổng hợp thay thế, thay vì cộng thêm điểm vào số đang hiển thị. Nhờ vậy xử lý lặp không cộng trùng, vẫn giải thích được số đã công bố tại T0.
3. Tách chỉ số, đề xuất cảnh báo và quyết định đã duyệt. Tính toán đúng chưa đủ để tự đổi một quyết định học vụ vượt thẩm quyền.

Theo CT-CNTT-2025, nếu HP-D là tiên quyết của HP-E thì nhánh I chưa xác nhận hoàn thành tiên quyết; nhánh đạt 2,0 chỉ làm thay đổi điều kiện tiên quyết. Đăng ký HP-E vẫn phải kiểm tra lịch, suất còn lại và danh sách chờ tại thời điểm chấp nhận đăng ký. Công nhận tín chỉ tương đương hoặc chọn điểm khi học lại phải có quyết định và quy tắc của chương trình áp dụng, không tự suy từ kết quả thi bổ sung này.

## 9. Kết quả đến muộn và phạm vi tính lại

### 9.1. Phải xác định kỳ gốc và những kỳ bị ảnh hưởng

Nếu điểm được nhập ở K2 nhưng thuộc DK-104 của K1, không tự cộng thành điểm của K2. Trong chính sách giả định ở trên:

- Điểm trung bình K1 cần có phiên bản điều chỉnh.
- Điểm trung bình tích lũy tại cuối K1 thay đổi.
- Các báo cáo tích lũy ở mốc sau K1 có thể bị ảnh hưởng nếu dùng kết quả này.
- Điểm trung bình riêng của K2 không thay đổi chỉ vì thời điểm nhập điểm nằm ở K2.
- Những đợt xét dùng dữ liệu K1 hoặc tích lũy liên quan cần được nhận diện.

Phạm vi phụ thuộc phương thức tổng hợp và chính sách áp dụng. Không nhất thiết tính lại mọi sinh viên, mọi kỳ học hoặc mọi quyết định trong hệ thống.

### 9.2. Chưa chốt và đã chốt cần xử lý khác nhau

| Trạng thái đợt xét | Hướng xử lý nghiệp vụ cần xác định |
|---|---|
| Chưa chốt | Dùng kết quả mới đủ hiệu lực trong lần tổng hợp tiếp theo |
| Đã tổng hợp nhưng chưa duyệt | Đánh dấu bản tổng hợp cũ không còn mới; tính lại trước khi duyệt |
| Đã duyệt nhưng chưa công bố | Kiểm tra thẩm quyền thay thế bản đã duyệt |
| Đã công bố | Lập điều chỉnh có căn cứ và thông báo theo quy định; không sửa âm thầm |
| Đã dùng cho một quyết định khác | Đánh giá riêng việc thay thế, thu hồi hoặc giữ nguyên quyết định phụ thuộc |

Ví dụ, tính lại điểm trung bình tích lũy có thể làm thay đổi điều kiện tốt nghiệp. Điều đó không đồng nghĩa hệ thống tự thu hồi một quyết định tốt nghiệp đã ban hành. Cần đưa hồ sơ tới đúng thẩm quyền theo quy định xử lý sau công bố.

### 9.3. Giữ được bản chụp kết quả của từng lần xét

Một lần tổng hợp có ý nghĩa cần lưu được:

- Sinh viên, kỳ học hoặc đợt xét và phạm vi dữ liệu.
- Mốc chốt và thời điểm chạy.
- Các phiên bản kết quả đầu vào được chọn.
- Phiên bản chính sách áp dụng.
- Tử số, mẫu số, giá trị trước và sau làm tròn.
- Tín chỉ tích lũy, kết luận, trạng thái phê duyệt.
- Lần tổng hợp trước bị thay thế và căn cứ điều chỉnh.

Nhờ vậy, cán bộ có thể trả lời đồng thời: “Ngày chốt đã công bố gì?” và “Kết quả hiện hành sau điều chỉnh là gì?”. Không dùng nhật ký thao tác nhập điểm để thay thế toàn bộ lịch sử quyết định học vụ.

## 10. Tính nhất quán khi nhiều bộ phận cùng xử lý

### 10.1. Phân định trách nhiệm nghiệp vụ

- **Giảng viên hoặc đơn vị đánh giá:** xác nhận dữ liệu đánh giá thuộc phạm vi được giao.
- **Bộ phận quản lý đào tạo:** kiểm tra lần đăng ký, hạn xử lý, chính sách và tổ chức xét.
- **Người có thẩm quyền:** duyệt chưa hoàn thành, gia hạn, kết quả thay thế hoặc điều chỉnh theo phân quyền.
- **Bộ phận sử dụng kết quả:** tiếp nhận ảnh hưởng tới học bổng, điều kiện đăng ký, tốt nghiệp hoặc báo cáo theo đúng phạm vi.

Trách nhiệm cụ thể do cơ sở đào tạo quy định. Việc cùng xem được hồ sơ không đồng nghĩa mọi người đều có quyền sửa điểm hoặc mở lại đợt xét.

### 10.2. Các bảo đảm nghiệp vụ quan trọng

1. Một lần đăng ký chỉ có một phiên bản kết quả đang có hiệu lực tại cùng một mốc xét, trừ khi mô hình chính sách quy định rõ cách khác.
2. Kết quả bổ sung phải liên kết được với căn cứ đánh giá; không nhập một điểm cuối cùng không rõ nguồn.
3. Xử lý lại cùng một sự kiện không làm cộng trùng điểm hoặc tín chỉ.
4. Điểm mới được duyệt trong lúc đang tính phải được nhận diện. Một bản tổng hợp dùng dữ liệu cũ không được giả làm bản mới nhất.
5. Thay đổi chính sách không âm thầm sửa những hồ sơ ngoài phạm vi áp dụng.
6. Nếu điểm đã sửa nhưng tổng hợp chưa cập nhật, cần thể hiện trạng thái đang chờ tính lại.
7. Công bố kết quả nên cho thấy phiên bản đủ nhất quán, tránh bảng điểm hiển thị điểm mới nhưng tín chỉ và điểm trung bình cũ như thể đã hoàn tất.

Tính lại một cách đáng tin cậy nên tổng hợp từ tập kết quả có hiệu lực đã xác định. Chỉ cộng thêm chênh lệch mà không biết lần xử lý trước đã thành công tới đâu dễ gây sai lệch khi có sửa, hủy hoặc xử lý lại.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả | Cách sửa cụ thể và câu hỏi cần chốt |
|---|---|---|
| Coi ô trống, I và F là một | Trộn thiếu dữ liệu với trạng thái đã duyệt; sai điểm trung bình và quyền bổ sung | Tách trạng thái nhập điểm khỏi kết quả học vụ. Ô trống → chờ nhập; I → cần căn cứ duyệt và hạn; F → kết quả không đạt theo chính sách. Đây là thiếu dữ liệu hay quyết định học vụ? |
| Dùng tín chỉ đã đăng ký làm mẫu số | Tính cả kết quả chưa đủ điều kiện, khiến điểm kỳ sai | Chọn tập kết quả theo chính sách trước khi cộng mẫu số. Ví dụ tại T0: sai 22/11 → đúng 22/8. Kết quả nào được phép tham gia? |
| Bỏ I nhưng công bố xếp loại chính thức | Tính được chỉ số tạm bị hiểu thành hồ sơ đã đủ điều kiện xét | Hiển thị nhãn tạm và giữ chờ quyết định khi GD-01 yêu cầu; chỉ kết luận sau xử lý I và duyệt. Đợt xét có cho kết luận khi còn I không? |
| Xét hết hạn theo ngày nhập điểm | Nhập muộn bị hiểu là sinh viên hoàn thành muộn, dẫn đến kết luận sai | Đối chiếu ngày dự thi/nộp bài, gia hạn và hồ sơ chờ trước khi trình kết luận. Mốc nào chứng minh hoàn thành đúng hạn? |
| Ghi điểm bổ sung vào kỳ nhập dữ liệu | Nhầm ngày tác nghiệp với kỳ sở hữu, làm sai lịch sử và báo cáo tiến độ | Dùng liên kết DK-104 → K1 để tính lại K1; không cộng vào điểm kỳ K2 chỉ vì nhập ở K2. Lần đăng ký và kỳ gốc nào bị ảnh hưởng? |
| Tự áp dụng chính sách mới nhất | Bỏ qua phạm vi theo khóa hoặc điều khoản chuyển tiếp | Lưu phiên bản áp dụng trong hồ sơ, kiểm tra cơ sở đào tạo/chương trình/khóa và quy tắc chuyển tiếp trước khi tính. Phiên bản nào thực sự chi phối? |
| Cộng thêm kết quả mà không bỏ phiên bản cũ | Thiếu quy tắc thay thế hoặc xử lý lặp, dẫn đến trùng tử số, mẫu số và tín chỉ | Chọn một phiên bản có hiệu lực cho mỗi lần đăng ký tại mốc xét, tổng hợp lại từ tập đó; thử nhận lại cùng sự kiện và so số trước/sau. Phiên bản nào bị thay thế? |
| Sửa điểm nhưng bỏ qua các đợt xét | Không lưu quan hệ phụ thuộc, khiến điểm mới và kết luận học vụ cũ lệch nhau | Lập danh sách đợt xét đã dùng phiên bản cũ; đánh dấu cần tính lại hoặc rà soát theo trạng thái. Những kết luận nào đã sử dụng kết quả đó? |
| Ghi đè quyết định đã công bố | Nhầm cập nhật dữ liệu với quyền thay quyết định, mất khả năng giải thích lịch sử | Giữ quyết định cũ, lập hồ sơ điều chỉnh liên kết bản thay thế, thẩm quyền và thông báo. Quy trình thu hồi/thay thế/giữ nguyên nào được phép? |

Đối với ngưỡng xếp loại, phải chốt cả dấu so sánh. “Nhỏ hơn 2,60” khác “nhỏ hơn hoặc bằng 2,60”. Nếu quy định xét trên số chưa làm tròn, một giá trị hiển thị 2,60 chưa đủ để xác định thuộc hay không thuộc ngưỡng.

## Bài thực hành

Các cơ sở đào tạo và chính sách trong bốn bài dưới đây đều là giả định độc lập, không ghép dữ liệu hoặc nhánh kết quả giữa các bài.

### Bài 1 — Tính chỉ số trước và sau khi xử lý I

Cơ sở đào tạo Bình Minh dùng chính sách giả định BM-02 phiên bản 2.0:

- I được loại khỏi tử số, mẫu số điểm trung bình và tín chỉ tích lũy khi chưa xử lý xong.
- Khi được duyệt, điểm bổ sung tính vào kỳ gốc.
- Điểm quy đổi từ 1,0 là đạt; F bằng 0 tham gia tính điểm trung bình nhưng không tạo tín chỉ tích lũy.
- Chỉ số hiển thị hai chữ số thập phân, xét ngưỡng trên số chưa làm tròn.
- Cảnh báo kỳ nếu điểm trung bình kỳ nhỏ hơn 2,00. Hồ sơ còn I chưa được kết luận cuối cùng.

Sinh viên SV-02 có trước kỳ K3: 24 tín chỉ tính điểm, tổng điểm có trọng số 72 và 24 tín chỉ tích lũy. Trong K3, sinh viên đã đạt 9 tín chỉ, tổng điểm có trọng số 24. Một lần đăng ký khác của học phần 3 tín chỉ đang là I, chờ bổ sung trong hạn.

Yêu cầu:

1. Tính điểm trung bình kỳ và tích lũy tạm thời; chỉ ra điều chưa được kết luận.
2. Nếu kết quả bổ sung được duyệt là 1,0, tính lại các chỉ số và xét ngưỡng cảnh báo giả định.
3. Trong một nhánh khác, nếu I chuyển thành F sau xử lý hết hạn hợp lệ, mẫu số điểm trung bình và tín chỉ tích lũy khác nhau thế nào?
4. Điểm bổ sung thuộc K3 nhưng được duyệt trong K4. Những kết quả nào cần được xem xét lại?
5. Nếu đợt xét K3 đã công bố, cần lưu thêm thông tin gì ngoài điểm mới?

<details>
<summary>Đáp án gợi ý Bài 1</summary>

**Câu 1:**

```text
Điểm trung bình K3 tạm thời       = 24 / 9 ≈ 2,67
Điểm trung bình tích lũy tạm thời = (72 + 24) / (24 + 9)
                                 = 96 / 33 ≈ 2,91
Tín chỉ tích lũy toàn bộ          = 33
```

Chưa được kết luận cuối cùng về cảnh báo theo chính sách đề bài vì vẫn còn I.

**Câu 2:**

```text
Điểm bổ sung có trọng số         = 3 × 1,0 = 3
Điểm trung bình K3               = 27 / 12 = 2,25
Điểm trung bình tích lũy         = 99 / 36 = 2,75
Tín chỉ tích lũy toàn bộ         = 36
```

Điểm trung bình K3 không nhỏ hơn 2,00 nên không thuộc điều kiện cảnh báo đang xét. Đây chỉ là kết luận theo điều kiện giả định, không thay thế những điều kiện học vụ khác nếu có.

**Câu 3:** Trong nhánh hết hạn, điểm trung bình K3 là 24/12 = 2,00; điểm trung bình tích lũy là 96/36 ≈ 2,67; tín chỉ tích lũy toàn bộ vẫn là 33. Ngưỡng dùng dấu nhỏ hơn nên 2,00 không kích hoạt điều kiện cảnh báo nêu trong đề. Không cộng nhánh này với nhánh đạt ở câu 2.

**Câu 4:** Xem xét điểm trung bình K3, tích lũy tại các mốc liên quan, tín chỉ tích lũy và những đợt xét đã dùng kết quả. Không đưa điểm đó vào điểm trung bình riêng K4 chỉ vì ngày duyệt thuộc K4.

**Câu 5:** Lưu bản kết quả trước, phiên bản thay thế, mốc chốt, thời điểm và căn cứ hiệu lực, chính sách áp dụng, người phê duyệt cùng những quyết định phụ thuộc cần xử lý. Tính lại chỉ số và ban hành điều chỉnh là hai bước có thể cần thẩm quyền khác nhau.

</details>

### Bài 2 — Phân xử hết hạn và dữ liệu đến muộn

Trung Sơn áp dụng TS-I phiên bản 1.0 cho CT-CNTT-2026, khóa TS2026: hạn hoàn thành được xét theo ngày dự thi có minh chứng; điểm nháp chưa được tính; chỉ người được phân quyền mới duyệt kết luận hết hạn. Trong khi chờ, I không tham gia điểm trung bình và chưa tích lũy tín chỉ.

Hai sinh viên cùng có lần đăng ký 3 tín chỉ đang là I, hạn 15/01 của kỳ đang xét:

- SV-A có biên bản dự thi ngày 14/01; điểm nháp nhập ngày 17/01, chưa duyệt.
- SV-B không dự thi, không nộp bổ sung, không có gia hạn hoặc hồ sơ chờ; việc rà soát căn cứ đã hoàn tất ngày 16/01.

**Đầu ra:** Lập bảng quyết định cho tác vụ rà soát ngày 16/01 và cho thời điểm tiếp nhận điểm nháp ngày 17/01. Nêu trạng thái, việc được làm/không được làm cho từng sinh viên và ít nhất bốn dữ kiện cần lưu. Xử lý thêm trường hợp toàn bộ kết quả đang chọn đều là I nên mẫu số bằng 0.

### Bài 3 — Chính sách theo khóa, phúc khảo và công nhận tín chỉ

Hải Đăng dùng HD-2025 phiên bản 1.0 cho CT-KT-2025, khóa TS2025. Chính sách minh họa quy định: I tạm loại khỏi điểm trung bình và tích lũy; điểm đạt từ 1,0; bổ sung và phúc khảo có hiệu lực được tính về kỳ gốc; tín chỉ được công nhận tương đương chỉ tính tích lũy, không tham gia điểm trung bình; một học phần không được cộng trùng tín chỉ. HD-2026 phiên bản 2.0 chỉ áp dụng khóa TS2026, không có điều khoản chuyển tiếp sang TS2025.

Trong kỳ đầu K1, SV-C có 12 tín chỉ đạt tham gia điểm trung bình, tổng điểm có trọng số 30. Trong số đó, DK-P có 3 tín chỉ và điểm 2,0. Ngoài ra SV-C đã có quyết định công nhận 2 tín chỉ của một học phần khác, không trùng các học phần trên, và DK-I có 3 tín chỉ đang là I. Ban đầu tổng tín chỉ tích lũy là 14. Không có kết quả từ kỳ trước.

Hai sự kiện xảy ra **nối tiếp**, đều đã đủ hiệu lực trong K2:

1. DK-I được bổ sung điểm 3,0.
2. DK-P được duyệt phúc khảo từ 2,0 lên 3,0, thay thế điểm cũ trong cùng lần đăng ký.

**Đầu ra:** Tính điểm kỳ, điểm tích lũy và tín chỉ tích lũy sau mỗi sự kiện; chỉ ra phiên bản chính sách được chọn, lý do tín chỉ công nhận không vào mẫu số và vì sao phúc khảo không tạo thêm tín chỉ. Nêu bộ phiên bản cần lưu nếu bản K1 ban đầu đã công bố.

### Bài 4 — Thiết kế phạm vi tính lại và phụ thuộc đăng ký

Tây Hà áp dụng TH-I phiên bản 1.1 cho CT-2024, khóa TS2024. SV-D có DK-301 của HP-P, lớp HP-P-N01 ở K1 đang là I. LT-02 bổ sung được duyệt đạt 2,0 ở K2; theo chính sách này kết quả có hiệu lực tính về K1. HP-P có 3 tín chỉ, chưa từng được tích lũy; không có tín chỉ tương đương. Sự kiện duyệt mang mã EV-301-v2 được tiếp nhận hai lần. Bản K1 đã công bố, bảng tích lũy cuối K2 và hồ sơ xét tốt nghiệp nháp có dùng kết quả K1; chưa ban hành quyết định tốt nghiệp.

CT-2024 yêu cầu hoàn thành HP-P trước khi được chấp nhận đăng ký HP-N; không cho đăng ký có điều kiện. Sinh viên có thể đứng trong danh sách chờ HP-N khi chưa đủ tiên quyết nhưng không giữ suất. Lớp HP-N-N01 chỉ còn một suất; một sinh viên khác chiếm suất đó trước khi yêu cầu của SV-D được xét. Khi xác nhận từ danh sách chờ, phải kiểm tra lại tiên quyết, suất và trùng lịch. Lịch HP-N-N01 hiện trùng lớp SV-D đã đăng ký; chính sách cho giữ vị trí chờ nhưng chặn xác nhận cho đến khi hết trùng lịch và có suất.

**Đầu ra:** Viết tối thiểu năm tiêu chí Given–When–Then bao phủ xử lý sự kiện lặp, phạm vi kỳ cần tính lại, bản K1 đã công bố, hồ sơ tốt nghiệp nháp và việc SV-D có được xác nhận vào HP-N-N01 không. Chỉ rõ dữ kiện nào phải được kiểm tra lại lúc cấp suất, thay vì coi điểm mới là một lệnh tự động đăng ký học phần kế tiếp.

<details>
<summary>Đáp án gợi ý Bài 2–4</summary>

**Bài 2:**

| Hồ sơ | Rà soát ngày 16/01 | Khi tiếp nhận điểm nháp ngày 17/01 |
|---|---|---|
| SV-A | Giữ I, chuyển xử lý kết quả chờ; không kết luận hết hạn vì có biên bản dự thi 14/01 | Tiếp nhận điểm nháp vào căn cứ đánh giá, chưa thay I và chưa tính lại chính thức vì chưa được duyệt |
| SV-B | Đủ căn cứ trình người có thẩm quyền kết luận; tác vụ chưa được tự gán kết quả cuối chỉ vì đã qua hạn | Điểm nháp của SV-A không ảnh hưởng SV-B; SV-B chỉ đổi trạng thái khi có kết luận hợp lệ theo TS-I 1.0 |

Lưu ít nhất định danh sinh viên/lần đăng ký/kỳ gốc, hạn và phiên bản hạn, biên bản/ngày dự thi, trạng thái điểm, kết quả kiểm tra gia hạn/hồ sơ chờ, phiên bản chính sách và người/thời điểm kết luận. Nếu mẫu số bằng 0, ghi chưa có cơ sở tính và giữ trạng thái chờ, không hiển thị 0,00 như một điểm đã tính. TS-I 1.0 của đề không chỉ định kết quả sau hết hạn là F hay mã nào khác, nên không được tự bịa mã hoặc giá trị tính điểm; cần chốt quy tắc đó trước khi tính nhánh sau kết luận.

**Bài 3:**

| Mốc | Tổng điểm có trọng số / tín chỉ tính điểm | Điểm kỳ và tích lũy | Tín chỉ tích lũy |
|---|---|---|---:|
| Trước hai sự kiện | 30/12 | 2,50, còn I nên thể hiện tạm | 14 |
| Sau DK-I đạt 3,0 | (30 + 3 × 3,0)/(12 + 3) = 39/15 | 2,60 | 17 |
| Sau phúc khảo DK-P | (39 - 3 × 2,0 + 3 × 3,0)/15 = 42/15 | 2,80 | 17 |

Điểm kỳ và tích lũy bằng nhau vì đây là kỳ đầu, không có kết quả trước K1. Dùng HD-2025 1.0 vì SV-C thuộc TS2025; ngày duyệt ở K2 không làm HD-2026 2.0 có quyền áp dụng. Hai tín chỉ tương đương chỉ tăng khối lượng đã được công nhận theo quy tắc đề bài, không đưa vào tử số/mẫu số. Phúc khảo thay điểm của DK-P vốn đã đạt nên không tăng thêm 3 tín chỉ.

Giữ bản kết quả trước, bản sau DK-I và bản sau phúc khảo; mỗi bản tổng hợp liên kết các phiên bản DK-I, DK-P, quyết định công nhận 2 tín chỉ và HD-2025 1.0. Lập điều chỉnh K1 và các mốc tích lũy bị ảnh hưởng; không đưa điểm vào điểm kỳ riêng K2. Các bản trung gian chỉ được công bố nếu đã qua quy trình duyệt tương ứng, không mặc nhiên coi mọi lần tính là bản công bố.

**Bài 4:** Có thể nghiệm thu bằng sáu tiêu chí sau:

1. **Given** EV-301-v2 đã được xử lý, **When** nhận lại cùng mã sự kiện và cùng phiên bản kết quả, **Then** DK-301 vẫn có một kết quả hiện hành, chỉ tăng 3 tín chỉ tích lũy một lần; không phát sinh đăng ký học lại hoặc lần thi mới. Vì sự kiện lặp không phải một lần hoàn thành mới.
2. **Given** LT-02 thuộc DK-301 của K1, **When** kết quả đủ hiệu lực ở K2, **Then** tính lại K1, tích lũy cuối K1 và các mốc sau có dùng nó, gồm tích lũy cuối K2; không thêm HP-P vào điểm trung bình riêng K2. Kỳ sở hữu khác thời điểm nhập/duyệt.
3. **Given** bản K1 đã công bố, **When** có bản tổng hợp thay thế, **Then** giữ bản cũ, lập hồ sơ điều chỉnh và trình đúng thẩm quyền trước công bố lại. Tính lại không cho phép ghi đè lịch sử.
4. **Given** hồ sơ tốt nghiệp còn nháp, **When** tập kết quả K1 thay đổi, **Then** đánh dấu hồ sơ xét cần cập nhật, tổng hợp lại theo CT-2024 trước khi duyệt; không tự cấp bằng chỉ từ việc HP-P vừa đạt. Những điều kiện tốt nghiệp khác vẫn phải được kiểm tra.
5. **Given** HP-P đã đạt nhưng suất cuối đã hết và HP-N-N01 còn trùng lịch, **When** xét yêu cầu của SV-D, **Then** không xác nhận vào lớp, không chiếm suất, giữ vị trí chờ theo chính sách đề bài và hiển thị hai lý do chặn. Đủ tiên quyết chỉ gỡ một điều kiện, không gỡ mọi ràng buộc đăng ký.
6. **Given** sau đó có suất trống và SV-D đã xử lý trùng lịch, **When** đến lượt cấp suất theo danh sách chờ, **Then** kiểm tra lại kết quả tiên quyết còn hiệu lực theo CT-2024, điều kiện đăng ký hiện hành, lịch hiện tại, vị trí chờ và suất còn lại ngay lúc xác nhận. Hai người cùng tranh suất cuối chỉ được có một đăng ký được chấp nhận; một kết quả kiểm tra cũ không bảo đảm còn suất ở thời điểm xác nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ô chưa nhập điểm không đủ để kết luận sinh viên được duyệt chưa hoàn thành?
2. Hai sinh viên cùng hiển thị điểm trung bình 2,60 có chắc có cùng kết quả so ngưỡng nhỏ hơn 2,60 không?
3. Khi nào việc duyệt gia hạn chỉ thay hạn mà không làm thay đổi điểm trung bình?
4. Vì sao thời điểm chạy tính lại không thể thay thế thời điểm có hiệu lực của kết quả?
5. Đã có một yêu cầu phúc khảo thì có phải tự bỏ điểm đang có khỏi mọi phép tính không?
6. Vì sao cần giữ cả bản chụp ngày chốt và kết quả hiện hành sau điều chỉnh?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Ô trống chỉ phản ánh dữ liệu chưa được nhập. Quyền bổ sung phải có lý do, quyết định/phê duyệt, hạn và chính sách áp dụng; tự suy thành I có thể cấp sai quyền và làm sai tập kết quả tính điểm.
2. Không chắc. Giá trị 2,596 và 2,604 đều có thể hiển thị 2,60 khi làm tròn hai chữ số, nhưng nếu xét trên số chưa làm tròn thì chỉ 2,596 nhỏ hơn 2,60. Cần lưu giá trị gốc và đúng dấu so sánh của chính sách.
3. Khi hồ sơ vẫn là I với cùng quy tắc tham gia phép tính, gia hạn chỉ dời mốc xử lý. Chỉ khi trạng thái hoặc tập kết quả đủ điều kiện thay đổi mới có cơ sở cập nhật chỉ số liên quan; vẫn phải lưu lịch sử gia hạn.
4. Thời điểm chạy là lúc tác nghiệp, còn hiệu lực quyết định kết quả được dùng trong phép tính nào và từ mốc nào. Chạy lại ở K2 không tự biến kết quả của đăng ký K1 thành điểm của K2 hoặc áp chính sách mới nhất.
5. Không. Yêu cầu phúc khảo là hồ sơ xem xét, chưa phải quyết định thay thế/hủy hiệu lực. Phải theo quy định của cơ sở đào tạo về hiệu lực điểm trong thời gian chờ và chỉ tính theo phiên bản đủ điều kiện tương ứng.
6. Bản ngày chốt giải thích căn cứ của quyết định đã ban hành; bản hiện hành phục vụ việc sử dụng kết quả đã điều chỉnh hợp lệ. Chỉ giữ một bản sẽ không giải thích được lịch sử hoặc sẽ tiếp tục dùng dữ liệu cũ cho đợt xét mới.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ xác định đúng cơ sở đào tạo, chương trình áp dụng theo khóa và phiên bản chính sách, có kiểm tra điều khoản chuyển tiếp.
- [ ] Mỗi I liên kết đúng học phần, lớp học phần, kỳ học, lần đăng ký và căn cứ đánh giá/lần thi liên quan; không tự tạo đăng ký học lại từ thi bổ sung.
- [ ] Phân biệt được ô trống, điểm nháp, I, F và yêu cầu phúc khảo bằng dữ kiện và thẩm quyền tương ứng.
- [ ] Hạn, gia hạn, minh chứng hoàn thành đúng hạn và hồ sơ chờ được kiểm tra trước khi kết luận hết hạn.
- [ ] Tách tín chỉ đăng ký, tín chỉ tính điểm, tổng điểm có trọng số và tín chỉ tích lũy; mẫu số bằng 0 không bị hiển thị thành 0,00 đã tính.
- [ ] Đầu vào tính lại chỉ gồm phiên bản đủ hiệu lực tại mốc xét; bản tổng hợp cũ bị chặn duyệt nếu đầu vào đã đổi phiên bản.
- [ ] Kết quả đến muộn được quy về đúng kỳ theo chính sách; danh sách tích lũy và đợt xét phụ thuộc bị ảnh hưởng được lưu cụ thể.
- [ ] Kiểm thử sự kiện lặp, phúc khảo, học lại và công nhận tương đương không cộng trùng điểm hoặc tín chỉ; việc chọn kết quả tuân theo chương trình/chính sách áp dụng.
- [ ] So ngưỡng trên đúng giá trị và dấu so sánh đã quy định; tách chỉ số tạm, đề xuất học vụ và quyết định đã duyệt.
- [ ] Bản đã công bố được bảo toàn, bản thay thế có căn cứ/thẩm quyền/thông báo; điểm và chỉ số hiện hành được công bố nhất quán.
- [ ] Kết quả tiên quyết sau điều chỉnh không tự cấp suất: khi xác nhận đăng ký kế tiếp có kiểm tra lại lịch, suất cuối và danh sách chờ.

## Ghi nhớ

Điểm chưa hoàn thành là một tình trạng cần quản lý căn cứ, thời hạn và đường xử lý, không phải một điểm số mặc định. Muốn tính lại đúng phải biết kết quả thuộc **lần đăng ký nào**, phát sinh từ **lần đánh giá nào**, thuộc **kỳ học nào**, có hiệu lực **từ khi nào** và áp dụng **chính sách phiên bản nào**.

Một quy trình đầy đủ phải giữ được cả kết quả hiện hành lẫn lịch sử đã công bố; cập nhật đúng điểm trung bình, tín chỉ và các đợt xét bị ảnh hưởng; đồng thời không tự biến việc cập nhật dữ liệu thành quyết định học vụ vượt thẩm quyền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khung và đối chiếu mô hình chính sách. Không lấy mã I, hạn hoặc cách tính của một trường nước ngoài áp thành quy tắc chung; khi triển khai phải bổ sung quy chế đã ban hành của đúng cơ sở đào tạo và phiên bản áp dụng.

1. **Bộ Giáo dục và Đào tạo — Quy chế đào tạo trình độ đại học ban hành kèm Thông tư 08/2021/TT-BGDĐT.** Tra cứu khung đánh giá kết quả học tập, tính điểm, xử lý học vụ và trách nhiệm ban hành quy định của cơ sở đào tạo; đối chiếu văn bản sửa đổi và quy chế áp dụng tại thời điểm triển khai. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **Stanford University, Stanford Bulletin — General University Grading System, mục Incomplete.** Tra cứu một ví dụ chính sách cấp trường về kết quả chưa hoàn thành và việc xử lý kết quả; khi đối chiếu cần chọn đúng niên khóa Bulletin. Cổng chính thức: [bulletin.stanford.edu](https://bulletin.stanford.edu/).
3. **University of California, Berkeley — Academic Guide, quy định Grades và Incomplete Grades.** Tra cứu điều kiện và đường xử lý điểm chưa hoàn thành theo quy định của một cơ sở đào tạo cụ thể, dùng để kiểm tra vì sao phải quản lý hạn và phạm vi chính sách riêng. Cổng chính thức: [guide.berkeley.edu](https://guide.berkeley.edu/).
4. **European Commission — ECTS Users’ Guide 2015.** Tra cứu nguyên tắc tích lũy và công nhận tín chỉ, phân biệt tín chỉ được công nhận với việc chọn kết quả để tính điểm trung bình theo chính sách địa phương. Cổng giáo dục chính thức: [education.ec.europa.eu](https://education.ec.europa.eu/).

