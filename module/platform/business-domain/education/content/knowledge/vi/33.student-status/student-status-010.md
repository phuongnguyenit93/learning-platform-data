# Buộc thôi học và các kết quả được bảo lưu

> **Trọng tâm bài học:** Phân tích quyết định buộc thôi học theo đúng hồ sơ chương trình, căn cứ xét và thời điểm có hiệu lực, đồng thời xác định kết quả học tập nào được giữ và được sử dụng ra sao. **Nguyên tắc cốt lõi:** Chấm dứt quyền tiếp tục học không cho phép xóa lịch sử kết quả; việc dùng kết quả cũ ở chương trình mới phải qua quyết định công nhận riêng theo chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt diện xem xét, quyết định đã ban hành và trạng thái buộc thôi học có hiệu lực.
- Xác định bộ căn cứ xét theo cơ sở đào tạo, chương trình của khóa và phiên bản chính sách có điều khoản chuyển tiếp.
- Kiểm chứng ảnh hưởng của học lại, phúc khảo và kết quả chưa chốt tới kết luận xử lý học vụ.
- Thiết kế đầu ra quyết định và đối soát quyền đăng ký, danh sách chờ, suất học và học phí mà không xóa kết quả nguồn.
- Đánh giá việc công nhận tín chỉ vào chương trình đích, gồm tác động tới tiên quyết và điều kiện đăng ký lớp tiếp theo.

## 1. Bài toán nghiệp vụ

Trong quản lý đào tạo, **buộc thôi học** là một quyết định chấm dứt quyền tiếp tục học của người học trong phạm vi được quyết định xác định. Nó không đồng nghĩa với xóa hồ sơ, xóa mọi điểm đã đạt hoặc tự động từ chối công nhận toàn bộ quá trình học trước đó.

Bài học thuộc chương **Trạng thái học tập** của module **BUSINESS_DOMAIN_EDUCATION**, tập trung vào cách phân tích căn cứ xét buộc thôi học, thời điểm quyết định có hiệu lực và số phận của các kết quả học tập đã phát sinh. Phạm vi liên quan từ nhập học, chương trình áp dụng cho khóa, đăng ký học phần, tổ chức thi và quản lý điểm đến học phí, công nhận tín chỉ và xét tốt nghiệp; không trình bày lại phương pháp BA cơ bản.

Một thiết kế đúng phải trả lời riêng ba câu hỏi:

1. Người học có thuộc diện phải xem xét buộc thôi học theo chính sách áp dụng không?
2. Ai đã ra quyết định, quyết định có hiệu lực khi nào, cho chương trình nào?
3. Từng kết quả học tập được giữ làm chứng cứ, được cấp trong bảng kết quả hay đủ điều kiện đề nghị công nhận ở một chương trình khác?

> Tất cả tên cơ sở, mã chương trình, ngưỡng và ngày trong bài là **giả định phục vụ học tập**, không phải quy định chung hay tư vấn về một cơ sở thật. Khi triển khai phải sử dụng quy chế đã được cơ sở đào tạo phê duyệt, đúng phiên bản, phạm vi áp dụng và điều khoản chuyển tiếp.

## 2. Tách các khái niệm dễ bị gộp nhầm

| Khái niệm | Cách hiểu trong phân tích nghiệp vụ | Không được suy ra |
|---|---|---|
| Thuộc diện xem xét | Dữ liệu hiện có khớp điều kiện đưa vào đợt xét | Đã bị buộc thôi học hoặc phải khóa quyền ngay |
| Quyết định buộc thôi học | Văn bản của người có thẩm quyền, có phạm vi và ngày hiệu lực | Mọi chương trình khác của người đó cũng bị chấm dứt |
| Bảo lưu kết quả học tập | Giữ lại kết quả đã phát sinh và xác định cách sử dụng theo chính sách | Được bảo đảm quyền quay lại học hoặc được miễn học phần ở mọi nơi |
| Bảo lưu thời gian học/nghỉ học tạm thời | Một trạng thái hoặc cơ chế tạm ngừng với điều kiện tiếp tục học riêng | Đồng nghĩa với buộc thôi học |
| Lưu hồ sơ | Giữ chứng cứ theo lịch lưu trữ và quyền truy cập được phê duyệt | Mọi thông tin đều phải giữ vĩnh viễn |
| Công nhận tín chỉ | Quyết định chấp nhận kết quả trước đó vào một chương trình đích cụ thể | Chỉ cần có điểm đạt là tự động được công nhận |
| Khiếu nại quyết định | Yêu cầu xem lại quyết định xử lý học vụ | Tự động đình chỉ hiệu lực quyết định |
| Phúc khảo | Quy trình xem lại kết quả đánh giá của một lần thi/bài đánh giá | Tự động mở lại quyền đăng ký học khi đang bị buộc thôi học |

**Phạm vi trạng thái phải rõ.** Một người có thể có hai hồ sơ theo học ở hai chương trình. Quyết định cho hồ sơ chương trình A không được làm thay đổi hồ sơ B nếu văn bản và chính sách không quy định như vậy. Đồng thời, buộc thôi học vì học vụ, xử lý kỷ luật và tự nguyện thôi học phải có mã lý do, thẩm quyền và quy trình tương ứng; không dùng một điều kiện xét thay cho tất cả.

## 3. Gắn quyết định với chương trình theo khóa và phiên bản chính sách

Không thiết kế một hằng số toàn hệ thống kiểu “hai kỳ điểm thấp thì buộc thôi học”. Trước khi chốt quy tắc, cần xác định:

- **Cơ sở đào tạo và phạm vi:** cơ sở nào, hình thức đào tạo, chương trình, khóa tuyển sinh, trường hợp chuyển chương trình hoặc chuyển cơ sở.
- **Chương trình áp dụng:** phiên bản chương trình của khóa, tổng tín chỉ yêu cầu, học phần bắt buộc, nhóm tự chọn, điều kiện tiên quyết và cách ánh xạ học phần thay thế.
- **Phiên bản chính sách:** mã văn bản, điều khoản, thời gian hiệu lực, đối tượng áp dụng và quy định chuyển tiếp. Phiên bản mới nhất không mặc nhiên áp dụng hồi tố.
- **Cách tính:** kỳ học nào được tính, kỳ nghỉ được phép có tính là kỳ liên tiếp không, điểm đang phúc khảo xử lý thế nào, học lại thay thế hay cùng tồn tại trong từng chỉ số.
- **Thời gian:** ngày chốt dữ liệu, ngày lập danh sách, ngày ký, ngày hiệu lực và thời điểm hệ thống thực thi quyền.
- **Thẩm quyền:** người lập, người kiểm tra, người phê duyệt; đơn vị giải quyết trường hợp ngoại lệ và khiếu nại.

Nếu chính sách thiếu hướng xử lý một loại kết quả, hệ thống phải đưa trường hợp đó vào danh sách cần quyết định, không tự bổ sung một quy tắc có vẻ hợp lý.

### Hồ sơ căn cứ tối thiểu

| Nhóm | Dữ liệu cần truy vết |
|---|---|
| Hồ sơ theo học | Người học, mã hồ sơ chương trình, cơ sở, khóa, hình thức đào tạo |
| Căn cứ chương trình | Mã và phiên bản chương trình áp dụng, lịch sử thay đổi được duyệt |
| Căn cứ chính sách | Phiên bản, điều khoản xét, ngoại lệ và điều khoản chuyển tiếp |
| Ảnh chụp dữ liệu xét | Các kỳ được tính, các lần đăng ký, kết quả được chọn, trạng thái điểm, thời điểm chốt |
| Quyết định | Số quyết định, phạm vi, lý do, người ký, ngày ký, ngày hiệu lực |
| Đối soát kết quả | Kết quả được giữ, kết quả chưa chốt, kết quả không hợp lệ, hồ sơ công nhận tín chỉ liên quan |
| Thực thi | Quyền nào thay đổi, đăng ký nào bị ảnh hưởng, khi nào hoàn tất, lỗi đang chờ xử lý |

Ảnh chụp dữ liệu xét là bằng chứng của một lần xét, không phải bản thay thế cho sổ điểm. Khi điểm được sửa hợp lệ, phải có quan hệ giữa phiên bản điểm cũ, điểm mới và lần tái xét tương ứng.

## 4. Quy trình xét và thực thi

### 4.1. Luồng chính

```mermaid
flowchart TD
    A["Xác định hồ sơ chương trình và chính sách áp dụng"] --> B["Chốt tập dữ liệu xét và tính chỉ số"]
    B --> C["Lập danh sách đề nghị kèm căn cứ"]
    C --> D{"Còn phúc khảo ảnh hưởng kết luận hoặc sai lệch cần xử lý?"}
    D -->|Có| E["Chờ xử lý và lưu lý do chưa chốt"]
    E --> F["Cập nhật kết quả chính thức và tái xét"]
    F --> B
    D -->|Không| G{"Đủ căn cứ đề nghị?"}
    G -->|Không| H["Kết thúc lần xét và giữ quyền hiện tại"]
    G -->|Có| I["Trình người có thẩm quyền xem xét"]
    I --> J{"Được phê duyệt?"}
    J -->|Không| H
    J -->|Có| K["Ban hành và thông báo quyết định"]
    K --> L["Đến thời điểm hiệu lực mới thực thi quyền theo phạm vi"]
    L --> M["Đối soát đăng ký, suất học, kết quả và học phí"]
    M --> N["Theo dõi khiếu nại và quyết định sửa hoặc hủy nếu có"]
```

Luồng không bắt buộc mọi trường dùng cùng tên bước, nhưng cần giữ các ranh giới: **tính toán**, **đề nghị**, **quyết định** và **thực thi**. Một kết quả chạy tự động không tự trở thành quyết định hành chính/học vụ.

### 4.2. Trạng thái quyết định và trạng thái theo học là hai vòng đời

| Sự kiện | Trạng thái quyết định minh họa | Trạng thái theo học/hiệu ứng |
|---|---|---|
| Phát hiện có thể đủ điều kiện xét | Đang đối soát | Giữ trạng thái hiện tại; chỉ hạn chế riêng nếu có căn cứ khác |
| Hồ sơ đủ điều kiện trình | Đề nghị | Chưa đồng nghĩa với buộc thôi học có hiệu lực |
| Quyết định đã ký, ngày hiệu lực ở tương lai | Đã ban hành | Thực thi theo ngày hiệu lực và điều khoản cụ thể |
| Đến thời điểm hiệu lực | Có hiệu lực | Đánh dấu buộc thôi học trong đúng hồ sơ chương trình |
| Người học nộp khiếu nại | Đang được khiếu nại | Chỉ đổi hiệu lực nếu có quyết định đình chỉ/hủy/sửa tương ứng |
| Cơ quan có thẩm quyền hủy quyết định | Đã bị hủy, liên kết quyết định thay thế | Khôi phục quyền theo phạm vi được duyệt, không xóa lịch sử |

Nếu hệ thống có cả trạng thái “quyết định có hiệu lực” và “đã thực thi xong”, cần tách chúng. Lỗi đồng bộ sang hệ thống đăng ký không làm mất hiệu lực văn bản, nhưng phải được báo để xử lý, tránh tình trạng người học vẫn đăng ký được trái với quyền hiện tại.

### 4.3. Mốc cắt và công việc đang mở

Một người học có thể vừa có đề nghị buộc thôi học, vừa có điểm thi chờ phúc khảo hoặc hồ sơ công nhận tín chỉ chưa được duyệt. Cần quy định rõ loại công việc nào:

- Làm căn cứ tạm dừng việc chốt danh sách.
- Vẫn tiếp tục xử lý để bảo đảm quyền về kết quả đã phát sinh, nhưng không mở quyền đăng ký mới.
- Chỉ được tiếp tục nếu có phê duyệt ngoại lệ.

Không tự coi “chưa có kết quả” là “không đạt”, cũng không coi “đang xin công nhận” là “đã tích lũy”.

## 5. Phân loại kết quả được giữ và cách sử dụng

Cần xây dựng danh mục kết quả theo từng loại, thay vì một cờ `baoLuu = true` cho toàn bộ hồ sơ.

| Đối tượng | Cần giữ điều gì? | Điều kiện sử dụng sau khi thôi học |
|---|---|---|
| Học phần đã có kết quả chính thức hợp lệ | Mã học phần, tín chỉ tại thời điểm học, điểm, phiên bản thang điểm, liên kết lần đăng ký và lần thi | Cấp bảng kết quả và đề nghị công nhận theo chính sách tương ứng |
| Học phần không đạt | Kết quả thực tế và lịch sử xử lý | Không được tính là tín chỉ đạt; cách thể hiện trên giấy tờ theo mẫu được duyệt |
| Kết quả đang phúc khảo/chưa chốt | Trạng thái đang xử lý, dữ liệu hiện có, hồ sơ phúc khảo | Chưa mô tả là kết quả cuối cùng; cập nhật sau quyết định hợp lệ |
| Kết quả bị hủy do sai phạm/sai dữ liệu | Quyết định hủy, lý do, lịch sử thay đổi | Không sử dụng như tín chỉ hợp lệ; không xóa dấu vết cần kiểm toán |
| Tín chỉ đã được công nhận từ nơi khác | Kết quả nguồn, quyết định công nhận, chương trình đích và điều kiện | Không mặc nhiên được chuyển tiếp lần nữa sang chương trình khác |
| Học phần đang học, chưa đủ đánh giá | Tiến độ, các thành phần đã có, tình trạng lớp và đăng ký | Việc được hoàn thành hay phải dừng cần căn cứ riêng; không tự sinh điểm tổng kết |
| Miễn học/miễn thi hoặc điều kiện ngoại ngữ | Quyết định, phạm vi miễn, giá trị hoặc thời hạn nếu có | Không đồng nhất với học phần đạt có điểm và tín chỉ nếu chính sách không quy đổi |

### Ba lớp cần tách trong dữ liệu

1. **Sự kiện gốc:** người học đăng ký lớp nào, dự lần thi nào, nhận kết quả gì.
2. **Kết quả có hiệu lực:** kết quả nào là chính thức, có bị sửa/hủy, dùng vào chỉ số nào của chương trình đang học.
3. **Quyết định sử dụng ở đích mới:** học phần nào được công nhận, bao nhiêu tín chỉ, có tính vào điểm trung bình không.

Kết quả gốc có thể vẫn tồn tại trong khi quyết định sử dụng ở đích mới là từ chối hoặc chỉ công nhận một phần. Việc bảo lưu không phải cam kết giá trị sử dụng vô thời hạn. Hồ sơ phải có lịch lưu trữ, phân quyền và căn cứ giữ dữ liệu được cơ sở phê duyệt; chỉ các vai trò có nhiệm vụ mới được xem lý do xử lý học vụ.

## 6. Không nhập nhằng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi

Giả sử học phần `EDU210` có ba tín chỉ. Cơ sở mở lớp học phần `EDU210-01` ở `HK1-2026` và lớp `EDU210-02` ở `HK2-2026`. Người học có thể có:

- Lần đăng ký `DK-101` vào `EDU210-01` ở `HK1-2026`, kết quả không đạt.
- Lần đăng ký học lại `DK-208` vào `EDU210-02` ở `HK2-2026`, kết quả đạt.
- Trong `DK-208`, có lần thi chính thức `THI-1` và một hồ sơ phúc khảo gắn với đúng kết quả cần xem lại.

Đây vẫn là một học phần, hai lần đăng ký ở hai lớp thuộc hai kỳ khác nhau. Phúc khảo không tự tạo ra lần đăng ký mới; một lần thi bổ sung, nếu có, cũng không mặc nhiên tạo thêm ba tín chỉ.

Khi người học bị buộc thôi học:

- Không xóa lần không đạt để làm hồ sơ “đẹp hơn”.
- Không cộng cả hai lần đăng ký thành sáu tín chỉ tích lũy của cùng yêu cầu chương trình.
- Không dùng ngày thi hoặc mã lớp để suy ra phiên bản chương trình áp dụng.
- Không tự chọn điểm cao nhất làm căn cứ xét nếu chính sách quy định dùng kết quả khác.
- Không hủy hồ sơ phúc khảo chỉ vì quyền học hiện tại đã chấm dứt; phải kiểm tra điều kiện tiếp tục xử lý và ảnh hưởng tới căn cứ quyết định.

Các chỉ số có thể dùng tập kết quả khác nhau: điểm trung bình kỳ, điểm trung bình tích lũy, tín chỉ đạt, tín chỉ đăng ký và số lần học lại không nhất thiết dùng cùng một cách lọc. Mỗi chỉ số phải truy về quy tắc đã phê duyệt.

## 7. Hệ quả với các phân hệ liên quan

| Phân hệ | Câu hỏi phải quyết định | Điều không nên làm mặc định |
|---|---|---|
| Đăng ký học phần | Chặn tạo mới từ thời điểm nào? Đăng ký tương lai xử lý theo điều khoản nào? | Chặn mọi thao tác ngay khi có danh sách dự kiến |
| Tranh suất cuối | Khi quyền thay đổi đồng thời với yêu cầu giữ chỗ, bước xác nhận kiểm tra quyền nào? | Chấp nhận đăng ký chỉ vì màn hình cũ vẫn hiện nút đăng ký |
| Danh sách chờ | Người đã mất quyền có được tiếp tục xét chuyển vào lớp không? | Chuyển tự động vào lớp chỉ vì đã vào hàng chờ trước đó |
| Xếp lịch và lớp học | Đăng ký bị dừng có được giải phóng suất không, tại mốc nào? | Hủy lịch cả lớp hoặc xóa lịch sử tham gia của người học |
| Tổ chức thi | Lần thi nào còn được phép dự? Kết quả đã phát sinh xử lý thế nào? | Hủy tất cả điểm thi cũ hoặc tự cho dự thi sau ngày hiệu lực |
| Điểm và phúc khảo | Hồ sơ đang mở có làm thay đổi căn cứ xét không? | Sửa điểm rồi bỏ qua quyết định đã dựa trên điểm cũ |
| Học phí | Khoản phải thu, hoàn, miễn giảm căn cứ vào mốc nào? | Tự xóa nợ hoặc tự tạo hoàn tiền chỉ vì đổi trạng thái |
| Xét tốt nghiệp | Hồ sơ có đủ điều kiện dự xét không? Có quyết định thay thế/hủy nào chưa được áp dụng? | Tự cấp kết quả tốt nghiệp chỉ dựa trên đủ tổng tín chỉ |
| Giấy tờ học tập | Ai có quyền yêu cầu, xác nhận, nhận bản kết quả? | Ghi “đã tốt nghiệp” thay cho “đã hoàn thành một số học phần” |

Với đăng ký đồng thời, hệ thống cần kiểm tra lại quyền tại bước xác nhận giữ suất theo mốc hiệu lực đã được quy định. Nếu quyết định đã có hiệu lực trước bước xác nhận, yêu cầu không đủ quyền phải bị từ chối; không trừ suất hoặc để một suất bị giữ vô thời hạn. Khi giải phóng suất từ một đăng ký bị dừng, chỉ thực hiện một lần, có đối soát và xét lại quyền của người kế tiếp trong danh sách chờ.

Khôi phục quyền sau khi hủy quyết định không có nghĩa là tự động đẩy người khác ra khỏi lớp để lấy lại suất cũ. Trường hợp lớp đã đầy hoặc trùng lịch cần có phương án bổ sung lớp, đổi lớp hay ngoại lệ được duyệt.

## 8. Sản phẩm mẫu: hồ sơ xét khi phúc khảo làm thay đổi căn cứ

### 8.1. Dữ kiện giả định

Cơ sở đào tạo **An Minh** có chương trình **Công nghệ giáo dục**, khóa `K24`, áp dụng chương trình `CT-CNGD-K24-v1`. Giả định chính sách `AM-HV-2026.2` có hiệu lực từ ngày 01/08/2026 và có điều khoản chuyển tiếp nêu rõ áp dụng cho hồ sơ K24 này.

Các quy tắc được trích cho riêng tình huống:

- Chỉ đề nghị buộc thôi học do điểm thấp khi **hai kỳ chính liên tiếp được tính** đều có điểm trung bình kỳ dưới `1,80/4,00`.
- Không có kỳ nghỉ được phép xen giữa hai kỳ trong dữ kiện này.
- Điểm học phần đang có phúc khảo hợp lệ có khả năng làm thay đổi kết luận thì hồ sơ chưa được chốt để trình.
- Kết quả được dùng để xét là kết quả chính thức sau xử lý; các môn trong bảng đều tính vào điểm trung bình kỳ theo số tín chỉ.
- Những căn cứ buộc thôi học khác không nằm trong tình huống này.

Hồ sơ của **Mai** có điểm trung bình `HK1-2026` là `1,60`. Ở `HK2-2026`:

| Học phần | Tín chỉ | Điểm hệ 4 trước xử lý | Tình trạng |
|---|---:|---:|---|
| EDU101 | 3 | 1,00 | Đã chốt |
| EDU105 | 3 | 2,00 | Đã chốt |
| EDU120 | 4 | 2,00 | Đang phúc khảo hợp lệ |

Điểm tạm tính của kỳ là `(3 × 1,00 + 3 × 2,00 + 4 × 2,00) / 10 = 1,70`.

Phúc khảo kết luận điểm EDU120 phải là `2,50`; thay đổi đã được phê duyệt và chốt chính thức. Điểm trung bình kỳ sau xử lý là `(3 × 1,00 + 3 × 2,00 + 4 × 2,50) / 10 = 1,90`.

### 8.2. Kết luận nghiệp vụ

Mai không còn đáp ứng căn cứ **hai kỳ dưới 1,80** trong tình huống này. Danh sách đề nghị dựa trên `1,70` phải được cập nhật và ghi rõ lý do, không khóa quyền học chỉ vì tên Mai từng xuất hiện trong danh sách sơ bộ.

Nếu quyết định đã bị ban hành từ dữ liệu sai, sửa điểm không tự xóa được quyết định. Đơn vị có thẩm quyền phải xử lý việc hủy/sửa quyết định theo quy trình, xác định hiệu lực và khôi phục quyền liên quan. Lịch sử cần cho thấy dữ liệu nào đã dẫn đến lần đề nghị sai và ai đã phê duyệt sửa.

Nếu kết quả phúc khảo không thay đổi thì hồ sơ mới có thể tiếp tục được xét theo các điều kiện còn lại; không suy từ hai con số sang một quyết định có hiệu lực mà bỏ qua thẩm quyền.

### 8.3. Bộ đầu ra hoàn chỉnh của lần xét

Giả định mã hồ sơ chương trình của Mai là `HS-MAI-K24`, lần xét là `XET-MAI-02`. EDU120 gắn với lần đăng ký `DK-MAI-120`, lớp `EDU120-HK2-01`, lần thi `THI-MAI-120-1` và hồ sơ phúc khảo `PK-MAI-120-1`. Điểm hệ 4 được sửa từ `2,00` sang `2,50` bằng phê duyệt `PD-PK-120`; các mã này chỉ dùng trong tình huống Mai.

| Thành phần đầu ra | Giá trị/kết luận đã xác định |
|---|---|
| Định danh và phạm vi | `XET-MAI-02`, `HS-MAI-K24`, An Minh, K24, `CT-CNGD-K24-v1`; không thay đổi hồ sơ chương trình khác |
| Căn cứ áp dụng | `AM-HV-2026.2`, điều khoản hai kỳ chính liên tiếp dưới `1,80` và điều khoản chuyển tiếp cho K24 |
| Bản dữ liệu trước phúc khảo | HK1: `1,60`; HK2: `1,70`; EDU120 chưa chốt vì `PK-MAI-120-1`; lưu bản này làm dấu vết, không dùng làm bản kết luận cuối |
| Công việc chặn chốt | Chờ phúc khảo có khả năng đổi căn cứ; không trình đề nghị dựa trên bản điểm chưa chốt |
| Bản dữ liệu sau phúc khảo | `PD-PK-120` xác nhận điểm `2,50`; HK2: `1,90`; liên kết với `DK-MAI-120` và `THI-MAI-120-1`, không tạo thêm lần thi hoặc tín chỉ |
| Kết luận lần xét | Không đủ căn cứ hai kỳ dưới `1,80`; rút Mai khỏi đề nghị theo căn cứ này, ghi lý do và người kiểm tra; không kết luận về căn cứ khác ngoài phạm vi dữ kiện |
| Tác động quyền và hồ sơ | Không ban hành quyết định buộc thôi học từ căn cứ đã bị bác; giữ quyền hiện tại, giữ cả hai phiên bản dữ liệu xét và lịch sử phê duyệt |

Các tiêu chí nghiệm thu cho bộ đầu ra:

1. **Given** HK2 đang `1,70` và phúc khảo hợp lệ chưa xong, **When** chốt `XET-MAI-02`, **Then** hồ sơ báo chờ phúc khảo, không tạo đề nghị đã chốt hoặc khóa đăng ký từ lần xét này.
2. **Given** `PD-PK-120` đã chốt điểm `2,50`, **When** tái xét cùng hồ sơ, **Then** HK2 bằng `1,90`, căn cứ hai kỳ dưới ngưỡng không đạt và bản xét cũ vẫn truy vết được.
3. **Given** kết luận mới không đề nghị buộc thôi học, **When** chạy lại tác vụ tổng hợp, **Then** không tạo quyết định hoặc tác động dừng đăng ký cho Mai từ bản `1,70` đã được thay thế.
4. **Given** đã có quyết định sai dựa trên bản cũ, **When** điểm được sửa, **Then** mở hồ sơ xử lý hủy/sửa quyết định và đối soát quyền theo văn bản được duyệt; không tự xóa quyết định chỉ vì điểm đổi.

### 8.4. Vì sao chọn thiết kế này?

- **Lưu hai bản xét thay vì ghi đè:** người kiểm tra có thể giải thích vì sao từng có đề nghị và vì sao kết luận đổi; bản điểm chính thức mới vẫn là căn cứ hiện tại.
- **Liên kết tới đúng lần đăng ký và lần thi:** phúc khảo điều chỉnh kết quả của sự kiện đã có, không phải học lại; cách này tránh sinh thêm tín chỉ hoặc sửa nhầm kết quả kỳ khác.
- **Tách kết luận xét khỏi quyết định và quyền:** chỉ số `1,70` là dữ liệu tính toán, không phải lệnh chấm dứt quyền. Khôi phục từ một quyết định đã có cũng cần thẩm quyền và đối soát riêng.
- **Khóa phạm vi chính sách:** ngưỡng giả định của An Minh không được dùng cho khóa hoặc cơ sở khác khi chưa xác định căn cứ áp dụng.

## 9. Tình huống minh họa: đã buộc thôi học nhưng có thể đề nghị công nhận kết quả

### 9.1. Dữ kiện độc lập

Đây là hồ sơ của **Nam**, không cộng gộp với dữ liệu của Mai. Nam học chương trình `CT-CNGD-K24-v1` tại cơ sở An Minh. Sau quy trình xét hợp lệ, quyết định `QD-47` áp dụng riêng cho hồ sơ chương trình này, có hiệu lực từ ngày **15/01/2027**, chấm dứt quyền tiếp tục học tại chương trình đó.

Giả định điều khoản áp dụng của `AM-HV-2026.2` quy định:

- Giữ các kết quả chính thức hợp lệ để xác nhận quá trình học theo quy trình cấp giấy tờ của cơ sở.
- Không cho đăng ký mới từ ngày hiệu lực; đăng ký của kỳ chưa bắt đầu được dừng theo quyết định, sau đó đối soát suất và học phí riêng.
- Việc học lại sau này chỉ thực hiện khi có hồ sơ tiếp nhận/nhập học mới hợp lệ; việc công nhận kết quả cũ cần quyết định riêng theo chương trình đích.

Nam có học phần `EDU210`, ba tín chỉ, đã đạt chính thức. Nam cũng có một đăng ký học lại `EDU220` chưa bắt đầu ở kỳ kế tiếp và đang đứng trong danh sách chờ một lớp khác.

### 9.2. Xử lý tại ngày hiệu lực

- Giữ nguyên sự kiện và kết quả đạt EDU210; không tạo quyết định công nhận mới chỉ vì đổi trạng thái.
- Dừng đăng ký chưa bắt đầu theo điều khoản của tình huống, ghi rõ lý do và quyết định liên quan. Giải phóng suất một lần sau khi chuyển trạng thái đăng ký thành công.
- Không chuyển Nam từ danh sách chờ vào lớp khi không còn quyền đăng ký. Giữ lịch sử vị trí và lý do kết thúc yêu cầu chờ để tra soát.
- Đối soát học phí đã thu, khoản phải thu và điều kiện hoàn; không coi dừng đăng ký là bằng chứng đã hoàn tiền.
- Nếu có hồ sơ phúc khảo của lần thi cũ được tiếp tục xử lý theo quy định, nó vẫn gắn với lần thi cũ, không mở ra một đăng ký mới.

### 9.3. Sử dụng kết quả ở chương trình mới

Giả sử Nam được tiếp nhận hợp lệ vào khóa `K27`, chương trình đích `CT-CNGD-K27-v2`. EDU210 trước đây không tự động làm hoàn thành học phần `EDU212` của chương trình đích.

Hồ sơ công nhận cần xác định:

1. Kết quả nguồn còn hợp lệ không; có quyết định hủy hay thay đổi sau cấp bảng điểm không?
2. Nội dung, chuẩn đầu ra, khối lượng và thời điểm học có đáp ứng chính sách công nhận `AM-CNTC-2027.1` của chương trình đích không?
3. Quyết định chấp nhận vào học phần/nhóm yêu cầu nào, bao nhiêu tín chỉ; có tính vào điểm trung bình và tiên quyết không?
4. Có giới hạn hoặc thời hạn nào được chính sách đích quy định không?

Nếu quyết định chỉ công nhận ba tín chỉ vào nhóm tự chọn, không được dùng nó để vượt tiên quyết EDU212. Nếu quyết định công nhận EDU212 và quy định cho phép dùng vào tiên quyết, vẫn phải kiểm tra lịch học, quyền đăng ký, sĩ số và chương trình K27 ở thời điểm đăng ký lớp tiếp theo.

Đây là lý do cần lưu cả **bằng chứng nguồn** lẫn **quyết định sử dụng ở chương trình đích**. Một bản sao điểm cũ không đủ thay thế quyết định công nhận.

## 10. Quy tắc bất biến và tiêu chí kiểm chứng

Các quy tắc dưới đây mô tả sự nhất quán cần đạt; điều kiện học vụ cụ thể vẫn do cơ sở ban hành:

1. Mọi quyết định phải truy về đúng hồ sơ chương trình, căn cứ chính sách và phiên bản dữ liệu xét.
2. Chưa có quyết định có hiệu lực thì không gắn trạng thái buộc thôi học chỉ do một phép tính tự động.
3. Mọi thay đổi điểm chính thức phải có lịch sử và cơ chế đánh giá ảnh hưởng tới các quyết định đã dùng điểm đó.
4. Không sửa/xóa kết quả quá khứ chỉ để phù hợp với trạng thái hiện tại.
5. Một kết quả được lưu không mặc nhiên là kết quả được công nhận cho một chương trình mới.
6. Không tính trùng tín chỉ từ nhiều lần đăng ký của cùng yêu cầu chương trình.
7. Quyền đăng ký, dự thi, yêu cầu phúc khảo và yêu cầu giấy tờ là các quyền khác nhau, kiểm tra riêng theo chính sách.
8. Thực thi lại cùng một quyết định không được tạo thêm lần hủy đăng ký, giải phóng suất hay hoàn tiền.
9. Hủy quyết định phải giữ được lịch sử, đồng thời đối soát các tác động đã xảy ra; không chỉ đổi lại một nhãn trạng thái.

| Ca kiểm chứng | Kết quả mong đợi |
|---|---|
| Hai kỳ điểm thấp nhưng một điểm có phúc khảo ảnh hưởng kết luận, chính sách yêu cầu chờ | Hồ sơ chưa đủ điều kiện chốt, hiển thị việc còn chờ |
| Chính sách mới có ngưỡng khác, chưa xác định điều khoản chuyển tiếp cho K24 | Không tự dùng ngưỡng mới; yêu cầu xác định căn cứ áp dụng |
| Quyết định cho chương trình A, người học còn hồ sơ B độc lập | Chỉ thay đổi B nếu có căn cứ phạm vi riêng, không lan truyền theo mã người học |
| Quyết định đã ký nhưng chưa tới ngày hiệu lực | Không thực thi sớm các hạn chế chỉ có hiệu lực từ ngày đó |
| Một yêu cầu giữ suất cuối đến sau mốc mất quyền | Từ chối ở bước xác nhận; suất không bị mất hoặc giữ treo |
| Hệ thống xử lý lại cùng quyết định do lỗi kết nối | Không nhân đôi tác động, có kết quả đối soát |
| Quyết định bị hủy nhưng lớp cũ đã đầy | Khôi phục quyền; xử lý chỗ học theo phương án được duyệt, không tự chiếm suất |
| Đạt một học phần trước khi thôi học, trở lại học ở chương trình khác | Giữ kết quả nguồn, chỉ tính vào đích khi có quyết định công nhận |
| Học lại đạt sau một lần không đạt | Giữ cả hai lần; tổng hợp chỉ số theo quy tắc, không cộng tín chỉ hai lần |
| Dừng đăng ký có học phí đã thu | Tạo tác vụ đối soát theo chính sách, không tuyên bố đã hoàn tiền |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Khóa tài khoản học vụ ngay khi tên xuất hiện trong danh sách đề nghị | Gộp tính toán với quyết định có hiệu lực; người chưa bị chấm dứt quyền không đăng ký được | Tách diện xét, phê duyệt, ngày hiệu lực và kết quả thực thi; chỉ hạn chế quyền theo căn cứ có hiệu lực tương ứng |
| Dùng ngưỡng mới nhất cho mọi khóa | Không giữ đối tượng và chuyển tiếp của chính sách; cùng dữ liệu có thể bị xét sai | Gắn cơ sở, chương trình khóa, phiên bản và điều khoản chuyển tiếp vào từng lần xét; chưa xác định được thì chuyển đối soát |
| Xóa điểm không đạt hoặc toàn bộ kết quả khi buộc thôi học | Coi trạng thái hiện tại là quyền sửa lịch sử; mất chứng cứ và cấp bảng kết quả sai | Giữ sự kiện gốc, phiên bản kết quả và quyết định hủy nếu có; chỉ tổng hợp tín chỉ hợp lệ theo mục đích sử dụng |
| Sửa điểm sau phúc khảo rồi coi quyết định cũ tự mất hiệu lực | Không đánh giá nơi đã sử dụng điểm; quyền học và văn bản vẫn mâu thuẫn | Liệt kê quyết định bị ảnh hưởng, mở tái xét/hủy/sửa có thẩm quyền rồi đối soát quyền và tác động liên quan |
| Chuyển người đứng đầu hàng chờ vào lớp dù đã mất quyền | Chỉ kiểm tra thứ tự và sĩ số; chiếm suất cuối sai đối tượng | Kiểm tra lại quyền tại xác nhận, chương trình áp dụng, tiên quyết và trùng lịch; từ chối không được trừ suất |
| Coi bảo lưu ba tín chỉ là đủ tiên quyết ở chương trình mới | Bỏ qua phạm vi công nhận; kết quả vào nhóm tự chọn bị dùng thay học phần bắt buộc | Lưu quyết định công nhận vào đúng yêu cầu đích, số tín chỉ và quyền dùng cho tiên quyết; không có ánh xạ phù hợp thì không cho vượt |
| Chạy lại quyết định tạo thêm hoàn tiền hoặc giải phóng suất hai lần | Không theo dõi từng tác động đã hoàn tất; sai công nợ hoặc vượt sĩ số | Đối soát theo quyết định và đăng ký bị ảnh hưởng, chỉ xử lý tác động còn thiếu; hoàn tiền cần căn cứ và xác nhận riêng |

## Bài thực hành

Các ca dưới đây độc lập. Chỉ dùng chính sách giả định đã nêu hoặc giả định bổ sung ngay trong từng bài, không cộng dữ liệu giữa các người học.

1. **Phạm vi và mốc hiệu lực.** An Minh có người học H với hồ sơ A thuộc `CT-CNGD-K24-v1` và hồ sơ B thuộc chương trình khác độc lập. Quyết định `QD-H-01` theo `AM-HV-2026.2` chỉ áp dụng A, có hiệu lực lúc 00:00 ngày 15/01/2027 theo giờ của cơ sở. A có EDU210 đã đạt, đăng ký EDU220 của kỳ chưa bắt đầu và yêu cầu chờ lớp EDU230. Không có căn cứ hạn chế B. Hãy lập bảng xử lý ở 14/01 và 15/01 cho trạng thái A/B, đăng ký, hàng chờ; liệt kê ít nhất ba loại dữ liệu phải giữ, cùng việc cần đối soát về học phí.
2. **Phúc khảo và tái xét.** Lan thuộc K24 của An Minh, áp dụng đúng `AM-HV-2026.2` và chương trình `CT-CNGD-K24-v1`. HK1 của Lan là `1,75`; HK2 gồm X có 2 tín chỉ điểm `1,00` và Y có 4 tín chỉ điểm `2,00`; cả hai tính vào điểm kỳ. X đang phúc khảo hợp lệ, sau đó được chốt `2,50`. Không có kỳ nghỉ xen giữa hoặc căn cứ khác. Hãy tính HK2 trước/sau, kết luận trạng thái hồ sơ trước/sau phúc khảo và nêu dấu vết cần giữ. Nếu quyết định đã lỡ ban hành từ điểm cũ, bổ sung hành động bắt buộc.
3. **Tranh suất cuối sau thay đổi quyền.** Nam là hồ sơ ở mục 9, quyết định có hiệu lực lúc 00:00 ngày 15/01/2027 theo giờ cơ sở. Nam gửi yêu cầu lấy suất cuối trước mốc này nhưng xác nhận sau mốc; không có ngoại lệ giữ quyền. Linh đang chờ cùng lớp, còn quyền học tại chương trình của mình và đã thỏa tiên quyết, lịch và các điều kiện khác. Lớp còn đúng một suất tại lúc xử lý. Hãy viết ba tiêu chí Given–When–Then cho từ chối Nam, cấp suất cho Linh và xử lý lại cùng yêu cầu mà không sai sĩ số.
4. **Công nhận rồi đăng ký ở chương trình đích.** Nam đã nhập học hợp lệ K27 ở An Minh, áp dụng `CT-CNGD-K27-v2` và `AM-CNTC-2027.1`. Quyết định R1 công nhận EDU210 cũ thành ba tín chỉ nhóm tự chọn, không phải EDU212. EDU310 yêu cầu đã hoàn thành EDU212. Ở nhánh độc lập R2, quyết định thay R1 công nhận hoàn thành EDU212 và cho dùng vào tiên quyết. Nam đang học lớp khác thứ Hai 08:00–10:00; lớp EDU310-A học thứ Hai 09:00–11:00; EDU310-B học thứ Ba 08:00–10:00, còn chỗ. Không có miễn trùng lịch. Hãy lập bảng kết quả kiểm tra tiên quyết/lịch cho R1 và R2, chỉ ra lớp có thể đề nghị đăng ký ở R2 và những điều kiện vẫn cần xác nhận.
5. **Hủy quyết định và đối soát phục hồi.** Một hồ sơ K24 khác của An Minh đã bị dừng đăng ký kỳ tới theo quyết định có hiệu lực; suất đã được cấp hợp lệ cho người kế tiếp và lớp hiện đầy. Sau đó văn bản hủy quyết định được phê duyệt, quy định khôi phục quyền từ ngày hủy và không tự hủy suất của người khác. Tác vụ hoàn học phí cũ mới ở trạng thái chờ, chưa chi tiền. Hãy lập bốn dòng đối soát: quyền học, chỗ/lịch học, kết quả đã có, học phí. Mỗi dòng nêu hành động và bằng chứng hoàn tất; không giả định khôi phục quyền là đã phục hồi mọi đăng ký.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Phạm vi và thời điểm:** ngày 14/01 chưa áp dụng hạn chế chỉ có hiệu lực ngày 15/01; giữ trạng thái A/B hiện tại và chỉ xử lý quyền theo các căn cứ đang có. Từ mốc hiệu lực, A chuyển buộc thôi học, dừng EDU220 chưa bắt đầu và kết thúc khả năng chuyển chờ EDU230 theo điều khoản; B không đổi vì nằm ngoài phạm vi quyết định. Giữ kết quả EDU210, các lần đăng ký/lần thi và quyết định kèm dữ liệu xét. Đối soát khoản đã thu, còn phải thu và điều kiện hoàn cho EDU220, không đánh dấu đã hoàn tiền chỉ từ việc dừng đăng ký. Việc tách A/B ngăn một quyết định lan sai sang mọi hồ sơ của H.
2. **Tính và chốt:** trước phúc khảo HK2 bằng `(2 × 1 + 4 × 2) / 6 = 10/6`, khoảng `1,67`; sau phúc khảo bằng `(2 × 2,5 + 4 × 2) / 6 = 13/6`, khoảng `2,17`. Trước xử lý, dù tạm tính hai kỳ dưới `1,80`, hồ sơ phải chờ vì kết quả chưa chốt có thể đổi kết luận. Sau xử lý, không đủ căn cứ hai kỳ dưới ngưỡng. Giữ bản điểm và bản xét cũ/mới, liên kết phúc khảo với đúng lần thi và phê duyệt sửa. Nếu quyết định đã ban hành, phải tái xét và xử lý hủy/sửa bằng thẩm quyền, rồi đối soát quyền; sửa điểm đơn lẻ không thay thế việc này.
3. **Ba tiêu chí:** (a) Given Nam mất quyền trước xác nhận, When xác nhận yêu cầu, Then từ chối do quyền không hợp lệ, không trừ suất dù yêu cầu được gửi trước; (b) Given Linh còn quyền và mọi điều kiện hợp lệ, lớp còn một suất, When xác nhận chuyển chờ, Then chỉ tạo một đăng ký và số suất còn lại bằng không; (c) Given kết quả yêu cầu đã được ghi nhận, When xử lý lại cùng yêu cầu, Then trả kết quả cũ, không tạo đăng ký hoặc trừ suất lần hai. Kiểm tra tại xác nhận mới ngăn được màn hình hoặc hàng chờ cũ cấp quyền sai.
4. **Hai nhánh độc lập:** R1 không đạt tiên quyết EDU212, nên cả A và B không được xác nhận chỉ nhờ ba tín chỉ tự chọn. R2 đạt tiên quyết nhưng A trùng 09:00–10:00 với lớp hiện có, phải từ chối khi không có miễn trùng lịch; B không trùng theo dữ kiện nên có thể đề nghị. Khi xác nhận B vẫn kiểm tra quyền học K27, phiên bản quyết định công nhận còn hiệu lực, thời hạn đăng ký và suất còn lại thực tế. Không cộng ba tín chỉ của R1 với R2 vì R2 thay R1, không phải hai kết quả cộng dồn.
5. **Bốn dòng đối soát:** quyền học khôi phục đúng phạm vi/ngày của văn bản hủy, bằng chứng là hồ sơ quyền đã đồng bộ và văn bản liên kết; chỗ/lịch cần bố trí lớp khác hoặc phương án được duyệt, bằng chứng là đăng ký mới hợp lệ và không trùng lịch, không đẩy người đang có suất ra; kết quả cũ giữ nguyên tính hợp lệ và liên kết lịch sử, bằng chứng là bảng kết quả khớp sổ điểm; học phí rà soát và xử lý tác vụ hoàn còn chờ theo thẩm quyền, bằng chứng là trạng thái tài chính đã đối soát với quyết định mới, không tự chi tiền hoặc xóa công nợ. Các hiệu ứng có vòng đời riêng nên phải xác nhận từng dòng.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao tên trong danh sách đề nghị chưa đủ để gắn trạng thái buộc thôi học có hiệu lực?
2. Phúc khảo của một lần thi có tạo ra lần đăng ký học phần mới hoặc thêm tín chỉ không? Khi học lại, vì sao phải giữ cả lần không đạt?
3. Vì sao một kết quả được giữ trong hồ sơ sau thôi học chưa chắc được dùng làm tiên quyết ở chương trình mới?
4. Quyền yêu cầu bảng kết quả, quyền phúc khảo và quyền đăng ký mới có nhất thiết cùng bị chấm dứt không?
5. Một tác vụ chuyển danh sách chờ chỉ kiểm tra vị trí và sĩ số đang bỏ sót nguyên tắc nào? Nếu có quyền nhưng trùng lịch thì sao?
6. Vì sao thay đổi trạng thái về đang học sau khi hủy quyết định chưa đủ chứng minh đã phục hồi toàn bộ quá trình học?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh sách là đầu ra xét và còn có thể phải sửa do phúc khảo hoặc sai lệch. Cần quyết định đúng thẩm quyền, phạm vi và thời điểm có hiệu lực mới áp dụng tác động tương ứng; phép tính không tự là quyết định.
2. Không. Phúc khảo sửa hoặc xác nhận kết quả của lần thi/bài đánh giá đã có. Học lại là lần đăng ký khác; giữ lần không đạt để truy vết và tính từng chỉ số theo chính sách, không cộng hai lần thành gấp đôi tín chỉ của một yêu cầu chương trình.
3. Giữ kết quả là bảo toàn bằng chứng nguồn; dùng cho chương trình đích cần quyết định công nhận xác định đúng yêu cầu, số tín chỉ và quyền dùng cho tiên quyết. Công nhận vào nhóm tự chọn không tự hoàn thành một học phần bắt buộc khác.
4. Không nhất thiết. Mỗi quyền có căn cứ và điều kiện riêng; chấm dứt quyền đăng ký có thể vẫn cho phép xử lý kết quả cũ hoặc cấp giấy tờ theo chính sách. Phải kiểm tra từng quyền thay vì khóa chung mọi thao tác.
5. Bỏ sót kiểm tra quyền của đúng hồ sơ chương trình tại bước xác nhận và các điều kiện học vụ liên quan. Còn quyền nhưng trùng lịch vẫn không đủ điều kiện nếu không có ngoại lệ hợp lệ; hàng chờ không thay thế kiểm tra tiên quyết, lịch và phạm vi chương trình.
6. Văn bản hủy và quyền mới không tự đảo các đăng ký đã dừng, suất đã cấp cho người khác, lịch học hoặc tài chính. Cần đối soát từng tác động, giữ lịch sử và thực hiện phương án được duyệt; không thể khẳng định đã có chỗ học chỉ từ một nhãn trạng thái.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần xét xác định được cơ sở, hồ sơ chương trình, khóa và phiên bản chương trình áp dụng.
- [ ] Ngưỡng, kỳ được tính và điều khoản chuyển tiếp truy về đúng phiên bản chính sách; không mặc định hồi tố bản mới.
- [ ] Điểm đang phúc khảo và công việc chưa chốt được phân loại, có kết luận rõ có chặn chốt hồ sơ hay không.
- [ ] Dữ liệu xét phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi; học lại không làm cộng trùng tín chỉ.
- [ ] Danh sách đề nghị, quyết định đã ban hành, hiệu lực và trạng thái thực thi được kiểm tra riêng.
- [ ] Mốc hiệu lực và phạm vi quyền được kiểm thử cả trước/sau mốc, kể cả người có nhiều hồ sơ chương trình.
- [ ] Từ chối đăng ký hoặc chuyển chờ sau mất quyền không trừ suất; xử lý lại không giải phóng hoặc cấp suất hai lần.
- [ ] Kết quả nguồn hợp lệ, bản sửa/hủy và lịch sử phê duyệt được giữ theo lịch lưu trữ, với quyền truy cập đúng vai trò.
- [ ] Kết quả dùng ở chương trình đích có quyết định công nhận riêng; kiểm tra đúng tiên quyết, quyền đăng ký và trùng lịch.
- [ ] Hủy/sửa quyết định có đối soát đăng ký, suất học và học phí; không tự hoàn tiền hoặc thu hồi suất người khác.

## Kết luận

Phân tích buộc thôi học cần bảo vệ đồng thời **tính đúng của quyết định**, **quyền theo học theo thời điểm** và **tính toàn vẹn của kết quả đã phát sinh**. Thiết kế tốt không đánh đồng việc chấm dứt quyền học với xóa thành tích, cũng không đánh đồng bảo lưu kết quả với quyền được quay lại hoặc miễn học tự động. Mọi kết luận phải gắn với đúng cơ sở, hồ sơ chương trình theo khóa, phiên bản chính sách và quyết định có thẩm quyền.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra cứu khung xử lý kết quả học tập, thôi học và công nhận kết quả/tín chỉ; đối chiếu quy chế triển khai của cơ sở và văn bản sửa đổi, thay thế hoặc chuyển tiếp có liên quan. Tìm theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **European Commission, ECTS Users’ Guide (2015)** — Tra cứu các phần credit accumulation, transfer và recognition để phân biệt lưu kết quả học tập với việc chấp nhận kết quả vào chương trình đích. Tài liệu chính thức trên [European Education Area](https://education.ec.europa.eu/); không dùng ECTS làm ngưỡng buộc thôi học cho cơ sở Việt Nam.
3. **UNESCO, Global Convention on the Recognition of Qualifications concerning Higher Education (2019)** — Tra cứu nguyên tắc xem xét công nhận trình độ và quá trình học, phục vụ phân tích hồ sơ đề nghị công nhận sau khi thôi học. Tra theo tên công ước trên [UNESCO](https://www.unesco.org/); phạm vi áp dụng thực tế phải được xác định, không suy ra quyền tự động chuyển tín chỉ hoặc quay lại học.

