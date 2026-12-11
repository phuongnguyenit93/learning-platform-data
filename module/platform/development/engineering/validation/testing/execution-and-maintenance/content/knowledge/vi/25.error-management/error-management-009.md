# Chuyển nguyên nhân gốc thành hành động ngăn tái diễn

Một defect được đóng khi lỗi cụ thể đã được sửa chưa có nghĩa là hệ thống đã tránh được lỗi tương tự trong tương lai. Nếu nhóm chỉ sửa dữ liệu sai, thêm một điều kiện kiểm tra tại nơi phát hiện lỗi hoặc chạy lại test cho đến khi xanh, nguyên nhân tạo ra defect có thể vẫn còn ở thiết kế, quy trình phát triển, cấu hình, dữ liệu hoặc cơ chế giám sát. Muốn ngăn tái diễn, cần chuyển kết quả phân tích nguyên nhân gốc thành các hành động có thể thực hiện, có người chịu trách nhiệm và có cách xác minh hiệu quả.

Trong hoạt động tổ chức và vận hành kiểm thử, công việc này nối phân tích thất bại với quản lý defect, bảo trì test suite và cải tiến CI/CD. Hành động tốt phải xử lý cơ chế gây lỗi, bổ sung lớp phát hiện phù hợp và kiểm chứng rằng thay đổi đã giảm rủi ro trong điều kiện vận hành thực tế.

## 1. Phân biệt sửa lỗi, khắc phục và phòng ngừa

Các hành động sau có mục tiêu khác nhau và thường cần phối hợp:

| Loại hành động | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Containment (khoanh vùng) | Hạn chế tác động hiện tại trong khi điều tra/sửa lỗi | Tắt tạm feature flag gây lỗi, cô lập job có dữ liệu hỏng |
| Correction (sửa sai hiện tại) | Sửa biểu hiện hoặc dữ liệu sai đã phát sinh | Sửa bản ghi lỗi, khôi phục cấu hình đúng |
| Corrective action (hành động khắc phục) | Loại bỏ nguyên nhân của defect đã xảy ra để ngăn nó tái diễn | Bổ sung validation tại ranh giới API và kiểm tra contract tương ứng |
| Preventive action (hành động phòng ngừa) | Giảm khả năng một tình huống tương tự xảy ra ở thành phần/quy trình khác | Chuẩn hóa schema validation cho các endpoint dùng chung request model |
| Detective action (hành động phát hiện) | Phát hiện sớm khi lỗi hoặc điều kiện rủi ro xuất hiện | Thêm metric theo dõi request bị từ chối, cảnh báo khi tỷ lệ lỗi tăng |

Ví dụ, một job CI triển khai nhầm image do tag bị ghi đè. Khoanh vùng có thể là rollback về digest đã xác minh. Sửa sai là cập nhật deployment về artifact đúng. Hành động khắc phục là ghim image theo digest và kiểm tra digest trước khi deploy. Hành động phòng ngừa là áp dụng chính sách artifact bất biến cho các pipeline khác. Hành động phát hiện là cảnh báo khi digest đang chạy khác digest được phê duyệt.

Một kế hoạch ngăn tái diễn không nhất thiết phải có mọi loại hành động cho mọi defect. Chọn loại phù hợp với nguyên nhân, mức rủi ro và khả năng kiểm soát. Không gọi một thay đổi chỉ sửa dữ liệu hiện tại là corrective action nếu cơ chế gây lỗi vẫn tồn tại.

## 2. Chỉ lập hành động sau khi nguyên nhân được mô tả đủ rõ

Một hành động chỉ có thể xử lý nguyên nhân nếu quan hệ giữa nguyên nhân và giải pháp được giải thích. Trước khi lập kế hoạch, xác nhận hồ sơ phân tích có:

- Triệu chứng và phạm vi defect: test ID, test run, commit/artifact, môi trường và thành phần.
- Nguyên nhân trực tiếp và nguyên nhân gốc đã xác nhận, hoặc trạng thái chưa chắc chắn được nêu rõ.
- Bằng chứng hỗ trợ: log, trace, reproduction bundle, dữ liệu và kết quả thử nghiệm phân biệt.
- Các yếu tố góp phần như fixture, quyền truy cập, cấu hình, dependency hoặc quy trình review.
- Giới hạn của kết luận và giả thuyết còn chưa được kiểm tra.

Nếu nguyên nhân gốc vẫn là giả thuyết, có thể thực hiện biện pháp khoanh vùng ít rủi ro và một bước kiểm chứng tiếp theo. Tránh triển khai một thay đổi rộng chỉ dựa trên suy đoán. Ghi rõ mức độ chắc chắn và điều kiện cần có để nâng kết luận lên mức đã xác nhận.

### Viết nguyên nhân theo cơ chế có thể hành động

Mô tả “developer quên kiểm tra null” thường chưa đủ để thiết kế phòng ngừa. Hãy hỏi vì sao hệ thống hoặc quy trình cho phép thiếu sót đó lọt qua.

Ví dụ:

| Mô tả chưa đủ | Mô tả cơ chế có thể hành động |
| --- | --- |
| Test bị fail | Test dùng chung database record; teardown không rollback khi assertion ném lỗi, nên test sau nhận dữ liệu tồn dư |
| API bị lỗi null | Request model cho phép `discount=null`; validation ở endpoint không áp dụng constraint trước khi gọi hàm tính giá |
| Deploy nhầm phiên bản | Pipeline publish bằng tag có thể ghi đè; bước deploy lấy tag tại thời điểm chạy thay vì digest đã kiểm thử |
| Báo cáo thiếu test | Job shard bị hủy không tạo report, nhưng bước tổng hợp vẫn coi các shard còn lại là toàn bộ suite |
| Test flaky | Test dựa vào delay cố định thay vì đợi điều kiện đồng bộ; thời gian phản hồi biến động làm assertion chạy trước khi trạng thái sẵn sàng |

Mô tả theo cơ chế cho phép nhóm chọn đúng điểm kiểm soát: transaction/fixture, schema validation, artifact identity, kiểm tra completeness hoặc synchronization condition.

## 3. Từ nguyên nhân tới hành động bằng chuỗi nhân quả

Mỗi hành động nên có một liên kết rõ ràng với nguyên nhân và kết quả mong đợi. Có thể dùng cấu trúc:

```text
Nguyên nhân gốc
    -> Cơ chế cho phép lỗi xảy ra
        -> Hành động thay đổi cơ chế đó
            -> Kiểm tra xác nhận hành động hoạt động
                -> Chỉ số theo dõi hiệu quả theo thời gian
```

Ví dụ về test dữ liệu tồn dư:

| Thành phần | Nội dung |
| --- | --- |
| Nguyên nhân gốc | Test tạo dữ liệu dùng chung và teardown không chạy khi test thất bại |
| Cơ chế gây lỗi | Test kế tiếp đọc bản ghi do test trước để lại |
| Hành động khắc phục | Dùng transaction rollback hoặc namespace dữ liệu riêng; đặt cleanup trong fixture teardown luôn chạy |
| Kiểm tra xác nhận | Chạy test độc lập, chạy đảo thứ tự và chạy lặp sau khi cố ý làm assertion thất bại |
| Chỉ số hiệu quả | Số lỗi do dữ liệu tồn dư, số test phụ thuộc thứ tự và tỷ lệ cleanup thất bại |

Nếu hành động không tác động tới cơ chế đã nêu, cần xem lại kế hoạch. Ví dụ, thêm retry cho test có dữ liệu tồn dư có thể làm lỗi ít xuất hiện hơn nhưng không cô lập trạng thái. Đó là biện pháp che triệu chứng, không phải hành động ngăn nguyên nhân tái diễn.

## 4. Chọn lớp kiểm soát phù hợp

Ngăn defect hiệu quả thường cần nhiều lớp kiểm soát ở những điểm khác nhau trong vòng đời phát triển:

| Lớp kiểm soát | Câu hỏi | Ví dụ hành động |
| --- | --- | --- |
| Thiết kế và yêu cầu | Quy tắc nghiệp vụ có rõ và kiểm tra được không? | Bổ sung invariant, acceptance criteria và contract cho trạng thái biên |
| Code và review | Cơ chế lỗi có thể bị ngăn tại nơi tạo ra không? | Dùng type/schema validation, API an toàn, review checklist theo rủi ro |
| Unit/component test | Logic có được kiểm tra ngay tại thành phần không? | Thêm test cho null, biên, exception và chuyển trạng thái |
| Integration/contract test | Các thành phần có trao đổi đúng hợp đồng không? | Kiểm tra schema, compatibility và lỗi dependency |
| Test data/environment | Trạng thái có được tạo và dọn dẹp độc lập không? | Fixture cô lập, snapshot có phiên bản, environment preflight |
| CI/CD | Artifact và kết quả có được kiểm tra trước phát hành không? | Ghim digest, chặn khi thiếu report, xác minh deployment target |
| Monitoring/operations | Lỗi có được nhận diện sớm sau triển khai không? | Metric, log có correlation ID, alert theo ngưỡng và runbook |

Đặt kiểm soát càng gần điểm tạo ra nguyên nhân càng tốt, đồng thời bổ sung kiểm soát ở lớp sau để phát hiện khi lớp trước không đủ. Không nên dựa hoàn toàn vào một test cuối pipeline để bù cho một quy tắc chưa được xác định ở thiết kế.

## 5. Ví dụ chuyển các nguyên nhân phổ biến thành hành động

### Dữ liệu và trạng thái dùng chung

**Nguyên nhân:** nhiều test ghi vào cùng một record; kết quả phụ thuộc thứ tự chạy và cleanup không bảo đảm.

Hành động phù hợp:

- Tạo dữ liệu riêng theo test hoặc execution ID.
- Dùng transaction rollback khi phù hợp với loại test.
- Đặt cleanup trong fixture teardown/finally và có TTL cho tài nguyên có thể tồn tại sau khi runner bị hủy.
- Bổ sung kiểm tra chạy đảo thứ tự và chạy song song có kiểm soát.
- Theo dõi số lỗi do va chạm dữ liệu và tài nguyên tồn dư.

Không chỉ xóa thủ công dữ liệu sau mỗi lần CI đỏ. Cách đó khôi phục môi trường hiện tại nhưng không sửa vòng đời dữ liệu trong test.

### Validation và hợp đồng API

**Nguyên nhân:** request có trường null hoặc thiếu trường được chuyển tới logic nghiệp vụ mà không qua validation đúng.

Hành động phù hợp:

- Xác định rõ khác biệt giữa trường bị thiếu, `null`, chuỗi rỗng và giá trị hợp lệ theo contract.
- Áp dụng validation ở ranh giới API và trả lỗi có cấu trúc, nhất quán.
- Thêm unit test cho validator và integration test cho endpoint.
- Kiểm tra các endpoint khác dùng chung request model hoặc validator.
- Theo dõi tỷ lệ request bị từ chối theo mã lỗi mà không ghi payload nhạy cảm.

Nếu API cho phép null theo nghiệp vụ, logic xử lý cần định nghĩa hành vi rõ thay vì từ chối tùy tiện. Hành động phải theo contract đã được chủ sở hữu sản phẩm xác nhận.

### Artifact và triển khai

**Nguyên nhân:** pipeline sử dụng tag có thể thay đổi; artifact được triển khai có thể khác artifact đã kiểm thử.

Hành động phù hợp:

- Publish artifact bất biến và lưu digest/checksum.
- Promote cùng một digest qua staging và production.
- So sánh digest trong test evidence, approval và deployment record.
- Chặn deployment khi digest không khớp hoặc provenance không đầy đủ.
- Theo dõi phiên bản/digest thực tế trong môi trường sau rollout.

Rollback có thể giảm tác động tức thời, nhưng chỉ quy tắc định danh và xác minh artifact mới xử lý được cơ chế triển khai sai.

### Test flaky do timing

**Nguyên nhân:** test dùng sleep cố định; thời gian phản hồi của service thay đổi khiến assertion chạy quá sớm.

Hành động phù hợp:

- Thay delay cố định bằng wait theo điều kiện có timeout rõ ràng.
- Ghi lại thời gian chờ, trạng thái polling và timeout để phân tích.
- Dùng clock giả lập cho logic thời gian nếu kiến trúc hỗ trợ.
- Giữ lại lịch sử attempt và đo tỷ lệ lỗi theo runner/môi trường.
- Chỉ dùng retry như biện pháp tạm thời có giới hạn, đồng thời theo dõi và xử lý nguyên nhân.

### Thiếu bằng chứng khi test thất bại

**Nguyên nhân:** report chỉ ghi assertion fail; browser, container hoặc service bị teardown trước khi log/trace được thu thập.

Hành động phù hợp:

- Thu thập screenshot, log, network trace và metadata trước teardown.
- Gắn evidence với test ID, run ID, attempt, commit và môi trường.
- Upload report trong bước luôn chạy kể cả khi job thất bại.
- Kiểm tra trạng thái completeness và cảnh báo khi artifact bị thiếu.
- Làm sạch secret trước khi chia sẻ bằng chứng.

## 6. Ưu tiên hành động theo rủi ro và khả năng giảm tái diễn

Không phải mọi hành động đều cần thực hiện ngay. Ưu tiên dựa trên mức tác động, khả năng tái diễn, phạm vi ảnh hưởng và mức độ chắc chắn của nguyên nhân.

Một ma trận đơn giản:

| Mức ưu tiên | Điều kiện thường gặp | Cách xử lý |
| --- | --- | --- |
| Khẩn cấp | Đang gây ảnh hưởng nghiêm trọng, có thể mất dữ liệu hoặc lan rộng | Khoanh vùng ngay, thông báo chủ sở hữu, triển khai biện pháp an toàn và lập kế hoạch sửa nguyên nhân |
| Cao | Lỗi đã xác nhận, dễ tái diễn hoặc ảnh hưởng nhiều môi trường/nhóm người dùng | Đưa vào kế hoạch gần nhất, gắn owner và mốc xác minh rõ |
| Trung bình | Tác động giới hạn, có workaround và chưa có dấu hiệu lan rộng | Lên lịch cải tiến, theo dõi metric và xác định điều kiện nâng ưu tiên |
| Thấp | Rủi ro nhỏ, ít khả năng tái diễn hoặc kiểm soát hiện tại đã giảm tác động | Ghi backlog hoặc chấp nhận rủi ro có thời hạn và người phê duyệt |

Đây là khung tham khảo; dùng thang severity/priority chính thức của tổ chức nếu có. Severity mô tả mức tác động của lỗi, còn priority mô tả thứ tự xử lý. Một lỗi nghiêm trọng nhưng ít khả năng tái hiện vẫn có thể cần ưu tiên cao do hậu quả tiềm tàng.

Khi nguyên nhân chưa chắc chắn, tách hành động giảm tác động khỏi hành động dài hạn. Ví dụ, giới hạn một luồng xử lý có thể là containment ngay lập tức; xác minh race condition và thiết kế lại transaction là công việc khắc phục cần bằng chứng.

## 7. Viết action item đủ cụ thể để thực hiện

Một action item nên có các trường sau:

| Trường | Nội dung cần ghi |
| --- | --- |
| Action ID | Định danh duy nhất để liên kết defect, PR và kết quả kiểm chứng |
| Root cause link | Nguyên nhân hoặc yếu tố góp phần mà hành động xử lý |
| Action | Động từ và thay đổi cụ thể, ví dụ “thêm rollback cho fixture database” |
| Scope | Thành phần, repository, pipeline, môi trường hoặc nhóm test bị ảnh hưởng |
| Owner | Một người/nhóm chịu trách nhiệm hoàn tất |
| Due date | Thời hạn có múi giờ hoặc mốc release cụ thể |
| Priority | Mức ưu tiên theo quy tắc đã thống nhất |
| Verification | Test, review, metric hoặc bằng chứng dùng để xác nhận |
| Effectiveness measure | Chỉ số và khoảng thời gian theo dõi hiệu quả sau triển khai |
| Status | Open, in progress, blocked, done hoặc effectiveness review |

Tránh action item như “cải thiện test”, “tăng chất lượng code” hoặc “đào tạo team”. Những câu này không xác định thay đổi nào cần hoàn tất và không có tiêu chí nghiệm thu. Nếu đào tạo là một phần giải pháp, cần gắn với thay đổi quy trình cụ thể và cách xác minh hành vi mới được áp dụng.

### Ví dụ action plan

| ID | Hành động | Owner | Xác minh hoàn thành | Đo hiệu quả |
| --- | --- | --- | --- | --- |
| ACT-01 | Tạo namespace dữ liệu theo execution ID và cleanup trong teardown | Nhóm test automation | Chạy suite đảo thứ tự và song song; không có record dùng chung | Theo dõi lỗi dữ liệu tồn dư trong 4 tuần |
| ACT-02 | Bổ sung validation cho trường `discount` theo API contract | Nhóm API | Unit test validator và integration test null/missing/valid | Theo dõi 5xx liên quan xử lý discount sau phát hành |
| ACT-03 | Promote image theo digest và kiểm tra digest trước deployment | Nhóm CI/CD | Staging và production dùng cùng digest đã phê duyệt | Đối chiếu digest sau mỗi release |

Các ID, owner và thời hạn trong ví dụ cần được thay bằng thông tin thực tế của tổ chức. Không tự gán người phụ trách hoặc cam kết ngày hoàn thành khi chưa có xác nhận.

## 8. Xác minh hành động đã được triển khai

“Đã merge PR” hoặc “ticket đã đóng” chỉ chứng minh công việc được ghi nhận hoàn tất theo một quy trình, chưa chứng minh kiểm soát mới hoạt động. Xác minh nên có ít nhất ba lớp:

1. **Xác minh thay đổi (implementation verification):** code, cấu hình, tài liệu hoặc quy trình đã được cập nhật đúng phạm vi.
2. **Xác minh chức năng kiểm soát (control verification):** test hoặc kiểm tra có thể chứng minh kiểm soát mới ngăn hoặc phát hiện điều kiện gây lỗi.
3. **Xác minh hiệu quả (effectiveness review):** sau một khoảng vận hành phù hợp, dữ liệu cho thấy lỗi tương tự giảm hoặc không tái diễn trong phạm vi đã xác định.

Ví dụ với validation API:

- Implementation: validator đã được áp dụng ở endpoint và contract được cập nhật.
- Control: test cho `null`, field bị thiếu và giá trị hợp lệ cho kết quả đúng; payload gây lỗi cũ không còn tạo HTTP 500.
- Effectiveness: theo dõi lỗi 5xx cùng loại và tỷ lệ request bị từ chối trong một số release; kiểm tra các endpoint dùng chung model.

Không dùng riêng số lần test pass làm thước đo hiệu quả nếu test không bao phủ điều kiện gốc. Cần kiểm tra test mới thực sự thất bại trước bản sửa hoặc có một phép thử đối chứng chứng minh nó bắt được lỗi cũ.

## 9. Đo hiệu quả ngăn tái diễn

Chọn chỉ số phù hợp với cơ chế nguyên nhân. Chỉ số nên có định nghĩa, nguồn dữ liệu, baseline, mục tiêu và khoảng thời gian đánh giá.

| Loại nguyên nhân | Chỉ số gợi ý | Lưu ý khi diễn giải |
| --- | --- | --- |
| Lỗi logic/validation | Số defect cùng mã lỗi hoặc cùng invariant theo release | Chuẩn hóa cách phân loại defect để không đếm khác nhau giữa nhóm |
| Dữ liệu dùng chung | Số test phụ thuộc thứ tự, lỗi cleanup, lỗi va chạm namespace | Theo dõi cả suite tuần tự và song song |
| Flaky test | Tỷ lệ execution có kết quả khác nhau giữa các attempt; retry rate | Phân biệt test flaky với lỗi runner hoặc dependency ngoài |
| Artifact/deployment | Số deployment digest không khớp artifact đã phê duyệt | Có thể đặt mục tiêu bằng 0 và kiểm tra mọi release |
| Thiếu evidence | Tỷ lệ test failure có report/log/evidence cần thiết | Định nghĩa evidence tối thiểu theo loại test |
| Lỗi môi trường | Số lần job thất bại do preflight/health check và thời gian khôi phục | Tránh coi việc tăng cảnh báo là chất lượng kém nếu phát hiện sớm hơn |

Đánh giá theo một khoảng thời gian đủ để quan sát nhiều lần vận hành. “Không tái diễn trong một ngày” không đủ chứng minh rủi ro đã được loại bỏ nếu release chỉ diễn ra mỗi tuần. Với lỗi hiếm, dùng chỉ số dẫn dắt như tỷ lệ kiểm tra kiểm soát thành công và dữ liệu về điều kiện có thể gây lỗi, đồng thời ghi rõ chưa đủ quan sát để kết luận về tần suất defect.

Không đặt mục tiêu làm đẹp số liệu bằng cách đổi cách phân loại hoặc giảm phạm vi test. Nếu metric thay đổi do thay đổi instrumentation, ghi nhận điểm chuyển tiếp và tránh so sánh trực tiếp với baseline cũ khi hai cách đo không tương đương.

## 10. Xem xét rủi ro ngoài phạm vi defect ban đầu

Một nguyên nhân có thể tồn tại ở nhiều thành phần dùng chung. Khi tìm thấy lỗi ở một endpoint, kiểm tra các endpoint dùng chung validator/model. Khi phát hiện dữ liệu tồn dư ở một suite, kiểm tra fixture hoặc helper được tái sử dụng. Khi phát hiện pipeline triển khai theo tag, rà soát các pipeline dùng cùng template.

Việc mở rộng cần dựa trên quan hệ kỹ thuật thực tế:

- Tìm thành phần dùng chung như library, base class, template pipeline, schema hoặc fixture.
- Xác định phiên bản và môi trường có cùng điều kiện dễ lỗi.
- Chọn tập test đại diện theo rủi ro, ưu tiên đường đi có tác động lớn.
- Ghi phạm vi đã rà soát và những phần chưa được kiểm tra.
- Tạo action riêng cho từng chủ sở hữu khi không thể quản lý chung một thay đổi.

Không mở rộng vô hạn chỉ vì hai thành phần có tên giống nhau. Cần có bằng chứng về code path, dependency, cấu hình hoặc quy trình chung.

## 11. Quản lý hành động, ngoại lệ và rủi ro còn lại

Action item có thể bị chặn do phụ thuộc, thiếu năng lực hoặc thay đổi ưu tiên. Khi đó, ghi rõ lý do, tác động của việc trì hoãn, biện pháp tạm thời, người chấp nhận rủi ro và ngày xem xét lại.

Nếu tổ chức chấp nhận rủi ro thay vì triển khai hành động, hồ sơ cần nêu:

- Rủi ro cụ thể và phạm vi bị ảnh hưởng.
- Bằng chứng và mức độ chắc chắn của phân tích.
- Lý do không thực hiện hành động hoặc vì sao chi phí vượt lợi ích dự kiến.
- Biện pháp bù trừ đang áp dụng và cách theo dõi.
- Người có thẩm quyền chấp nhận và thời hạn xem xét lại.

Chấp nhận rủi ro không làm defect biến mất. Trạng thái cần được thể hiện rõ trong báo cáo và xem xét lại khi có thay đổi về mức độ tác động, tần suất hoặc bối cảnh triển khai.

Một action chỉ nên chuyển sang `done` khi đã có bằng chứng triển khai và kiểm tra chức năng kiểm soát. Có thể giữ trạng thái `effectiveness review` cho giai đoạn theo dõi sau phát hành. Nếu defect tương tự tái diễn, mở lại phân tích: có thể hành động không xử lý đúng nguyên nhân, phạm vi triển khai chưa đủ hoặc một nguyên nhân khác đang tạo cùng triệu chứng.

## 12. Quy trình thực hiện từ defect tới phòng ngừa

```mermaid
flowchart TD
    A[Phân tích defect và bằng chứng] --> B{Nguyên nhân đã đủ chắc chắn?}
    B -->|Chưa| C[Khoanh vùng và thiết kế phép thử phân biệt]
    C --> A
    B -->|Rồi| D[Liên kết nguyên nhân với cơ chế gây lỗi]
    D --> E[Chọn corrective/preventive/detective actions]
    E --> F[Ưu tiên, gán owner và thời hạn]
    F --> G[Triển khai thay đổi]
    G --> H[Xác minh kiểm soát bằng test/evidence]
    H --> I{Kiểm soát hoạt động?}
    I -->|Chưa| D
    I -->|Rồi| J[Theo dõi metric và defect tương tự]
    J --> K{Hiệu quả đạt mục tiêu?}
    K -->|Chưa| D
    K -->|Rồi| L[Đóng action và lưu bài học]
```

Quy trình này tạo vòng phản hồi: kết luận điều tra quyết định hành động; kết quả kiểm chứng quyết định hành động có được chấp nhận; dữ liệu sau triển khai cho biết rủi ro đã giảm hay chưa.

## 13. Tiêu chí hoàn thành

Một kế hoạch chuyển nguyên nhân gốc thành hành động ngăn tái diễn có thể bàn giao khi:

- Nguyên nhân và mức độ chắc chắn được liên kết với bằng chứng cụ thể.
- Hành động xử lý đúng cơ chế gây lỗi, không chỉ làm biến mất triệu chứng.
- Các biện pháp khoanh vùng, sửa sai, khắc phục, phòng ngừa và phát hiện được phân biệt.
- Phạm vi tác động và các thành phần dùng chung đã được xem xét theo bằng chứng.
- Mỗi action có owner, thời hạn, ưu tiên, tiêu chí nghiệm thu và liên kết nguyên nhân.
- Có kiểm tra xác nhận kiểm soát hoạt động, bao gồm test hồi quy hoặc kiểm tra quy trình phù hợp.
- Có chỉ số và khoảng thời gian để đánh giá hiệu quả sau triển khai.
- Rủi ro còn lại, ngoại lệ và hành động bị chặn được ghi nhận cùng người chấp nhận và ngày xem xét.

Trước khi đóng hồ sơ, hãy hỏi: nếu cùng điều kiện gây lỗi xuất hiện vào ngày mai, thay đổi nào sẽ ngăn nó, test hoặc kiểm soát nào sẽ phát hiện nếu nó vẫn lọt qua, và bằng chứng nào chứng minh các kiểm soát đó đang hoạt động? Nếu chưa trả lời được bằng hành động và kết quả kiểm tra cụ thể, kế hoạch vẫn cần được hoàn thiện. Một defect chỉ tạo ra cải tiến bền vững khi nguyên nhân được chuyển thành kiểm soát có thể xác minh và được theo dõi trong vận hành.
