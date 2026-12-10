# Cập nhật mô hình, dữ liệu và truy vết cùng test case

Yêu cầu thay đổi kéo theo nhiều thay đổi liên quan. Khi sức chứa khóa học tăng, quy tắc đăng ký, dữ liệu kiểm thử, giá trị biên, bảng quyết định, test case và báo cáo coverage đều có thể cần cập nhật. Nếu chỉ sửa expected result trong một test, nhóm có thể bỏ sót mô hình nghiệp vụ, fixture, dữ liệu lịch sử hoặc những test khác đang dựa trên quy tắc cũ.

Thiết kế test theo hướng change-driven bắt đầu từ việc hiểu chính xác điều gì đã thay đổi, lần theo các thành phần bị ảnh hưởng và cập nhật đồng bộ các mô hình, dữ liệu, test case cùng liên kết truy vết. Mục tiêu là giữ cho bộ test phản ánh đúng phiên bản yêu cầu hiện hành, đồng thời bảo toàn lịch sử để giải thích vì sao test được thêm, sửa hoặc ngừng sử dụng.

Bài học này hướng dẫn cách quản lý thay đổi trong thiết kế test: tiếp nhận và phân loại thay đổi, phân tích tác động, cập nhật requirement và mô hình, điều chỉnh dữ liệu kiểm thử, sửa test case, duy trì traceability, chọn regression theo rủi ro và đo coverage delta. Các ví dụ minh họa cách xử lý thay đổi sức chứa khóa học, thay đổi schema và thay đổi workflow thanh toán.

## 1. Thiết kế test theo thay đổi là gì?

Thiết kế test theo thay đổi (change-driven test design) là cách tổ chức hoạt động thiết kế và bảo trì test xoay quanh những thay đổi của yêu cầu, quy tắc, dữ liệu, giao diện, kiến trúc hoặc triển khai.

Mỗi thay đổi được xem như một tín hiệu để xem xét lại những thành phần có thể bị ảnh hưởng:

- Requirement và acceptance criteria.
- Quy tắc nghiệp vụ và decision table.
- Miền dữ liệu, phân lớp tương đương và giá trị biên.
- State model, event và transition.
- API contract và schema.
- Test data, fixture và dữ liệu seed.
- Test case, expected result và assertion.
- Test automation, mock và môi trường.
- Coverage item, traceability và regression suite.

Không phải thay đổi nào cũng yêu cầu sửa tất cả các thành phần. Cần có phân tích tác động để xác định phần nào thực sự liên quan, phần nào cần xác minh và phần nào không bị ảnh hưởng.

### 1.1. Vì sao phải cập nhật đồng bộ?

Giả sử sức chứa khóa học thay đổi từ 30 lên 40. Nếu chỉ sửa một test case đang kiểm tra giá trị 30, các phần sau có thể vẫn dùng quy tắc cũ:

- Boundary item vẫn coi 30 là giới hạn tối đa.
- Fixture chỉ tạo được tối đa 30 đăng ký.
- Decision table vẫn từ chối khi số đăng ký bằng 30.
- Test dữ liệu tải vẫn tạo 31 người học để kiểm tra oversell.
- Báo cáo coverage vẫn liên kết test với requirement phiên bản cũ.
- Tài liệu mô hình vẫn ghi capacity = 30.

Bộ test có thể tiếp tục Pass nhưng không còn chứng minh hệ thống đáp ứng yêu cầu mới. Cập nhật đồng bộ giúp tránh coverage ảo và ngăn các test cũ đưa ra kết luận sai.

### 1.2. Phân biệt thay đổi sản phẩm và thay đổi test

| Loại thay đổi | Ví dụ | Việc cần xem xét trong test |
|---|---|---|
| Thay đổi yêu cầu | Thêm điều kiện chỉ học viên đã xác minh mới được đăng ký | Cập nhật rule, decision table và test case |
| Thay đổi dữ liệu | Đổi kiểu trường amount từ integer sang decimal | Cập nhật schema, fixture, lớp dữ liệu và assertion |
| Thay đổi workflow | Thêm trạng thái Refund Pending | Cập nhật state model, transition và test dữ liệu trạng thái |
| Thay đổi API | Đổi tên trường response | Cập nhật contract, adapter test và fixture |
| Thay đổi kiến trúc | Tách service thanh toán | Đánh giá lại ranh giới integration và dependency |
| Refactor nội bộ | Đổi tên hàm nhưng hành vi giữ nguyên | Kiểm tra structural mapping; không tự thay đổi oracle nghiệp vụ |
| Thay đổi môi trường | Nâng phiên bản database | Xem xét compatibility, fixture, query và test tích hợp |

Một thay đổi triển khai không tự động đồng nghĩa với thay đổi yêu cầu. Cần phân biệt semantics bên ngoài với cấu trúc bên trong để tránh sửa expected result không cần thiết.

### 1.3. Mục tiêu của hoạt động cập nhật

Sau khi xử lý một thay đổi, nhóm cần trả lời được:

- Quy tắc hiện hành là gì?
- Mô hình nào đã thay đổi?
- Dữ liệu kiểm thử nào còn hợp lệ?
- Test case nào cần sửa, thêm, tách, gộp hoặc retire?
- Test nào phải chạy hồi quy?
- Coverage item và traceability đã phản ánh phiên bản mới chưa?
- Còn giả định hoặc rủi ro nào chưa được xác nhận?

## 2. Tiếp nhận và ghi nhận thay đổi

Không nên bắt đầu sửa test chỉ từ một thông báo ngắn như “tăng giới hạn đăng ký” hoặc “đổi trạng thái thanh toán”. Cần ghi nhận thay đổi đủ rõ để phân tích tác động.

### 2.1. Thông tin của change record

Một change record có thể gồm:

| Trường | Nội dung |
|---|---|
| Change ID | Mã thay đổi duy nhất |
| Title | Tên ngắn mô tả thay đổi |
| Source | Ticket, requirement, quyết định hoặc incident |
| Owner | Người chịu trách nhiệm làm rõ |
| Reason | Lý do thay đổi |
| Current behavior | Hành vi trước thay đổi |
| Target behavior | Hành vi sau thay đổi |
| Affected scope | Module, API, dữ liệu hoặc workflow |
| Effective version | Phiên bản hoặc release áp dụng |
| Compatibility | Yêu cầu tương thích ngược |
| Risk | Tác động và mức ưu tiên |
| Acceptance criteria | Điều kiện nghiệm thu |
| Status | Proposed, approved, implemented, verified hoặc rejected |

Không cần mọi dự án dùng cùng biểu mẫu, nhưng phải giữ được khác biệt trước/sau và nguồn quyết định.

### 2.2. So sánh trạng thái trước và sau

Viết thay đổi thành cặp mô tả rõ:

**Trước:** Khóa học cho phép tối đa 30 đăng ký active.

**Sau:** Khóa học cho phép tối đa 40 đăng ký active. Các đăng ký đã tồn tại không bị hủy khi giới hạn thay đổi. Request mới chỉ được chấp nhận nếu số đăng ký active còn dưới 40.

Cách mô tả này giúp xác định những điểm cần kiểm tra:

- Giá trị giới hạn mới.
- Điều kiện tại đúng ngưỡng.
- Hành vi khi dữ liệu cũ đã có 30, 31 hoặc 40 đăng ký.
- Cập nhật số chỗ còn lại.
- Tác động tới request đồng thời.
- Hành vi khi giảm sức chứa trong một thay đổi tương lai.

### 2.3. Làm rõ phần chưa xác định

Thay đổi có thể thiếu chi tiết. Ví dụ, nếu giảm sức chứa từ 40 xuống 25 trong khi đã có 32 người đăng ký, hệ thống phải làm gì?

Các phương án có thể gồm:

- Giữ nguyên đăng ký hiện có nhưng khóa đăng ký mới.
- Hủy một số đăng ký theo quy tắc ưu tiên.
- Chuyển khóa học sang trạng thái cần xử lý.
- Từ chối thay đổi cấu hình.

Đây là quyết định nghiệp vụ, không phải lựa chọn mà người thiết kế test nên tự suy đoán. Ghi thành câu hỏi mở và chưa chốt expected result cho đến khi có quyết định có thẩm quyền.

## 3. Phân loại thay đổi trước khi phân tích tác động

Phân loại giúp chọn mô hình và kỹ thuật thiết kế phù hợp. Một change request có thể thuộc nhiều loại.

### 3.1. Thay đổi quy tắc nghiệp vụ

Ví dụ:

- Thêm điều kiện eligibility.
- Thay đổi ngưỡng tính phí.
- Thay đổi thứ tự ưu tiên.
- Thay đổi chính sách hoàn tiền.
- Thay đổi quyền của một vai trò.

Cần xem xét equivalence partition, boundary, decision table, logical condition, scenario và risk item.

### 3.2. Thay đổi miền dữ liệu hoặc schema

Ví dụ:

- Integer đổi thành decimal.
- Trường optional trở thành required.
- Thêm enum value.
- Đổi tên hoặc tách trường.
- Thay đổi precision hoặc độ dài.
- Thay đổi unique key hoặc quan hệ dữ liệu.

Cần xem xét schema contract, lớp dữ liệu, boundary, fixture, migration, dữ liệu lịch sử và tương thích reader/writer.

### 3.3. Thay đổi trạng thái hoặc workflow

Ví dụ:

- Thêm trạng thái Payment Review.
- Cho phép hủy trong một khoảng thời gian mới.
- Thay đổi transition sau timeout.
- Thêm sự kiện retry hoặc reconciliation.

Cần cập nhật state model, transition table, transition pair, event order, invalid transition và dữ liệu mô phỏng trạng thái.

### 3.4. Thay đổi giao diện tích hợp

Ví dụ:

- API đổi field.
- Thay status code.
- Thêm header idempotency.
- Webhook đổi schema.
- Provider thay error code.

Cần cập nhật consumer/provider contract, adapter test, mock response, sandbox test và compatibility matrix.

### 3.5. Thay đổi phi chức năng

Ví dụ:

- Giảm latency mục tiêu.
- Thay RTO/RPO.
- Tăng tải đồng thời.
- Thêm yêu cầu audit.
- Thay chính sách retention hoặc bảo mật.

Cần cập nhật workload, threshold, fault scenario, dữ liệu test, metric và tiêu chí nghiệm thu.

### 3.6. Refactor hoặc thay đổi nội bộ

Nếu hành vi bên ngoài không đổi, test nghiệp vụ thường vẫn giữ nguyên. Tuy nhiên, cần xem xét:

- Test unit có phụ thuộc implementation detail không?
- Test hook hoặc mock có bị đổi interface không?
- Branch mapping có thay đổi không?
- Integration boundary có đổi không?
- Các test bị xóa cùng code có làm mất bằng chứng cần thiết không?

Không nên coi mọi test Fail sau refactor là test lỗi. Có thể đó là lỗi sản phẩm do thay đổi nội bộ đã làm sai hành vi.

## 4. Phân tích tác động bằng đồ thị truy vết

Một thay đổi thường lan qua nhiều loại artifact. Traceability graph giúp thể hiện mối quan hệ giữa change, requirement, model, data, test và evidence.

Ví dụ:

~~~text
Change CHG-042
    |
    v
Requirement REQ-ENR-07
    |
    +------> Decision table DT-ENR
    |             |
    |             v
    |         Coverage items
    |             |
    |             v
    |         Test cases
    |             |
    |             v
    |         Execution evidence
    |
    +------> Capacity model
    |             |
    |             v
    |         Boundary items
    |
    +------> Enrollment data schema
                  |
                  v
              Fixtures
                  |
                  v
              Integration tests
~~~

Đồ thị này có thể được quản lý bằng link trong test management tool, issue tracker, repository hoặc bảng truy vết.

### 4.1. Tìm quan hệ trực tiếp

Bắt đầu từ artifact thay đổi:

- Requirement ID.
- Rule ID.
- Field hoặc API endpoint.
- State hoặc event.
- Model component.
- Configuration key.
- Test data builder.
- Test case liên kết trực tiếp.

Các liên kết trực tiếp giúp tìm phần bị ảnh hưởng ngay lập tức.

### 4.2. Lần theo tác động gián tiếp

Tiếp tục lần theo quan hệ phụ thuộc:

- Requirement thay đổi ảnh hưởng decision table.
- Decision table thay đổi ảnh hưởng test case cho từng rule.
- Test case thay đổi yêu cầu fixture mới.
- Fixture mới ảnh hưởng setup và cleanup.
- API schema thay đổi ảnh hưởng mock và contract test.
- State mới ảnh hưởng event consumer và báo cáo trạng thái.
- Coverage item thay đổi ảnh hưởng mẫu số và báo cáo release.

Không dừng ở test case có cùng từ khóa với change request. Một fixture hoặc helper dùng chung có thể ảnh hưởng nhiều test không có liên kết trực tiếp.

### 4.3. Phân loại tác động

Có thể dùng các trạng thái:

- **Directly affected:** bị thay đổi trực tiếp.
- **Indirectly affected:** phụ thuộc vào thành phần thay đổi.
- **Needs verification:** chưa biết có ảnh hưởng hay không, cần chạy hoặc kiểm tra.
- **Unaffected with rationale:** đã phân tích và có căn cứ xác nhận không ảnh hưởng.
- **Out of scope:** nằm ngoài phạm vi thay đổi đã phê duyệt.

Không nên đánh dấu unaffected chỉ vì chưa tìm thấy test liên quan. Phải có lý do, ví dụ component độc lập, contract không đổi hoặc dữ liệu không đi qua đường xử lý mới.

## 5. Xác định blast radius và phạm vi regression

Blast radius là phạm vi thành phần, người dùng, dữ liệu hoặc chức năng có thể chịu tác động từ thay đổi.

### 5.1. Xác định phạm vi chức năng

Hỏi:

- Người dùng hoặc vai trò nào bị ảnh hưởng?
- API nào thay đổi?
- Workflow nào dùng quy tắc này?
- Dữ liệu nào được đọc hoặc ghi?
- Có job nền, report hoặc export nào dùng trường đó?
- Có hệ thống đối tác nào tiêu thụ dữ liệu?
- Có migration hoặc backfill nào cần chạy?

### 5.2. Xác định phạm vi kỹ thuật

Xem xét:

- Service và module phụ thuộc.
- Database table, view, index và constraint.
- Message schema và topic.
- Cache key và serialization.
- Search index hoặc data warehouse.
- Feature flag và configuration.
- Test harness, mock và test data builder.
- CI job và environment profile.

### 5.3. Xác định phạm vi người dùng và dữ liệu

Thay đổi có thể chỉ áp dụng cho:

- Người dùng mới.
- Người dùng hiện tại.
- Tenant cụ thể.
- Dữ liệu tạo từ phiên bản mới.
- Dữ liệu lịch sử.
- Một khu vực hoặc loại tài khoản.

Test phải dùng dữ liệu đại diện cho từng nhóm có hành vi khác nhau. Nếu chỉ dùng tài khoản mới tạo, có thể bỏ sót lỗi với dữ liệu legacy.

## 6. Cập nhật requirement và acceptance criteria

Requirement là nguồn gốc của expected behavior. Nếu requirement chưa được cập nhật, test designer có thể sửa test theo ticket nhưng traceability vẫn trỏ tới quy tắc cũ.

### 6.1. Quản lý phiên bản requirement

Ghi lại:

- Requirement ID.
- Revision trước.
- Revision mới.
- Nội dung thay đổi.
- Ngày hiệu lực hoặc release.
- Người xác nhận.
- Các requirement liên quan.
- Acceptance criteria được thêm hoặc loại bỏ.

Không ghi đè lịch sử mà không giữ được phiên bản trước. Khi điều tra một lỗi cũ, nhóm cần biết release đó đã áp dụng quy tắc nào.

### 6.2. Acceptance criteria cần kiểm tra được

Một tiêu chí chấp nhận nên mô tả:

- Điều kiện ban đầu.
- Hành động hoặc sự kiện.
- Kết quả mong đợi.
- Tác động dữ liệu.
- Mã lỗi hoặc response nếu bị từ chối.
- Ràng buộc thời gian hoặc thứ tự nếu có.

Ví dụ:

**Given:** Khóa học đang mở, có 39 đăng ký active và sức chứa là 40.

**When:** Một học viên đủ điều kiện gửi request đăng ký.

**Then:** Request được chấp nhận, số đăng ký active thành 40 và số chỗ còn lại bằng 0.

**And:** Request tiếp theo bị từ chối do hết chỗ; không tạo đăng ký bổ sung.

### 6.3. Ghi nhận quyết định và giả định

Khi có nhiều cách hiểu, lưu decision record:

- Câu hỏi cần giải quyết.
- Các phương án.
- Quyết định cuối.
- Lý do.
- Người phê duyệt.
- Ngày hiệu lực.
- Requirement và test item bị ảnh hưởng.

Điều này giúp tránh việc test case trở thành nơi duy nhất lưu một giả định chưa được xác nhận.

## 7. Cập nhật mô hình dữ liệu và miền đầu vào

Thay đổi dữ liệu thường lan rộng hơn một field. Một trường được đổi kiểu có thể ảnh hưởng serialization, validation, database, API, fixture, report và phép tính.

### 7.1. So sánh schema trước và sau

Ví dụ:

| Thuộc tính | Trước | Sau | Ảnh hưởng cần kiểm tra |
|---|---|---|---|
| amount | Integer | Decimal(12,2) | Precision, scale, rounding |
| currency | Optional | Required | Null, absent và default |
| status | Enum gồm 3 giá trị | Enum gồm 4 giá trị | Reader cũ và mapping mới |
| learner_id | Nullable | Not null | Dữ liệu lịch sử và migration |
| created_at | Local datetime | UTC instant | Timezone và conversion |

### 7.2. Cập nhật equivalence partition

Khi miền dữ liệu thay đổi, cần xem lại các lớp tương đương:

- Lớp hợp lệ cũ có còn hợp lệ?
- Có lớp mới không?
- Lớp invalid có thay đổi?
- Null và absent có semantics mới không?
- Kiểu dữ liệu cũ còn được chấp nhận trong giai đoạn chuyển tiếp không?
- Có cần phân biệt dữ liệu legacy và dữ liệu mới?

Ví dụ, amount từ integer đổi sang decimal có thể tạo thêm lớp:

- Decimal có scale 0.
- Decimal có scale 1 hoặc 2.
- Decimal có scale vượt 2.
- Số âm.
- Null.
- Chuỗi không hợp lệ.
- Giá trị vượt precision.

### 7.3. Cập nhật boundary item

Nếu giới hạn amount đổi từ 999.999 sang 999.999,99 hoặc precision thay đổi, boundary item phải được tính lại theo kiểu và đơn vị mới.

Kiểm tra:

- Giá trị nhỏ nhất.
- Giá trị lớn nhất.
- Ngay dưới và trên giới hạn.
- Scale hợp lệ và không hợp lệ.
- Làm tròn ở nửa đơn vị.
- Overflow khi chuyển kiểu.
- Giá trị âm hoặc zero nếu có ý nghĩa nghiệp vụ.

Không chỉ thay con số trong test. Xem lại cách dữ liệu được tạo, serialize, lưu và đọc.

### 7.4. Ràng buộc và quan hệ dữ liệu

Thay đổi có thể thêm hoặc bỏ:

- Unique constraint.
- Foreign key.
- Check constraint.
- Default value.
- Nullable.
- Cascade behavior.
- Partition key.
- Tenant key.

Test cần xác minh cả hành vi chấp nhận lẫn từ chối và trạng thái dữ liệu sau lỗi. Một request bị từ chối không được để lại bản ghi một phần.

## 8. Cập nhật state model và decision model

Thay đổi workflow cần được phản ánh vào mô hình trước khi sửa test case. Nếu không, test có thể dùng tên trạng thái mới nhưng vẫn thiếu transition hoặc guard.

### 8.1. Thay đổi trạng thái

Giả sử payment workflow trước đây:

~~~text
Pending -> Succeeded
Pending -> Failed
Succeeded -> Refunded
~~~

Sau thay đổi, provider có thể trả trạng thái cần review:

~~~text
Pending -> Review
Review -> Succeeded
Review -> Failed
Succeeded -> Refund Pending
Refund Pending -> Refunded
~~~

Các item cần xem xét:

- State coverage cho Review và Refund Pending.
- Transition coverage cho các đường vào/ra.
- Transition pair có event đến trễ.
- Invalid transition từ Failed sang Succeeded nếu không được phép.
- Timeout khi trạng thái Review kéo dài.
- Duplicate event.
- Reconciliation khi provider và hệ thống nội bộ không đồng bộ.

### 8.2. Guard và điều kiện mới

Một transition có thể giữ tên nhưng thay đổi guard. Ví dụ, trước đây hủy đăng ký được phép bất kỳ lúc nào; sau thay đổi chỉ được hủy trước ngày khai giảng 24 giờ.

Cần cập nhật:

- Boundary thời gian.
- Điều kiện quyền.
- Decision table.
- State transition.
- Test dữ liệu ở sát deadline.
- Expected response và side effect.

### 8.3. Decision table sau thay đổi

Khi thêm điều kiện, không chỉ thêm một cột test. Hãy rà soát các rule bị ảnh hưởng và xem có tổ hợp nào cần thêm hoặc không còn hợp lệ.

Ví dụ, thêm điều kiện learnerVerified:

| Learner active | Learner verified | Course open | Has capacity | Kết quả |
|---|---|---|---|---|
| Y | Y | Y | Y | Cho phép |
| Y | N | Y | Y | Từ chối xác minh |
| N | Y | Y | Y | Từ chối tài khoản |
| Y | Y | N | Y | Từ chối khóa đóng |
| Y | Y | Y | N | Từ chối hết chỗ |

Nếu có nhiều điều kiện, dùng rule reduction hoặc combinatorial testing có ràng buộc, nhưng vẫn giữ các rule có hành vi hoặc rủi ro khác nhau.

## 9. Cập nhật test data và fixture

Test data phải phản ánh schema, rule và trạng thái hiện hành. Fixture cũ có thể không còn hợp lệ sau thay đổi.

### 9.1. Phân loại dữ liệu cần rà soát

- Static fixture được lưu trong repository.
- Factory hoặc builder tạo dữ liệu.
- Seed data cho integration test.
- Snapshot và golden file.
- Mock response.
- Contract example.
- Dữ liệu sinh ngẫu nhiên.
- Dataset dùng cho performance hoặc load test.
- Dữ liệu legacy và migration.
- Tài khoản sandbox hoặc resource bên ngoài.

### 9.2. Dữ liệu phải có version hoặc nguồn

Với fixture quan trọng, lưu:

- Fixture ID.
- Schema version.
- Requirement/model version nếu liên quan.
- Builder version.
- Owner.
- Mục đích sử dụng.
- Điều kiện cleanup.
- Quan hệ với test case.

Không nhất thiết mọi JSON fixture đều cần metadata dài, nhưng nhóm phải xác định được fixture nào bị ảnh hưởng khi schema thay đổi.

### 9.3. Dùng builder thay vì lặp fixture không kiểm soát

Builder giúp tạo dữ liệu với giá trị mặc định hợp lệ và cho phép thay đổi một thuộc tính cụ thể.

Ví dụ:

~~~text
course = courseBuilder()
    .withStatus(OPEN)
    .withCapacity(40)
    .withActiveEnrollmentCount(39)
    .build()
~~~

Khi schema hoặc default thay đổi, có thể cập nhật builder tại một nơi. Tuy nhiên, builder không nên che giấu các giá trị quan trọng của test. Những điều kiện quyết định kết quả phải được thể hiện rõ trong test case.

### 9.4. Không để fixture tự làm test mất ý nghĩa

Một fixture dùng chung có thể chứa nhiều thuộc tính mặc định. Nếu test chỉ thay một trường mà không biết các trường khác, có thể vô tình kiểm tra thêm nhiều rule hoặc tạo dữ liệu không nhất quán.

Cần:

- Đặt tên builder theo trạng thái có ý nghĩa.
- Cho phép override rõ ràng.
- Validate fixture sau khi tạo.
- Không chia sẻ mutable fixture giữa test chạy song song.
- Dọn dữ liệu sau khi chạy.
- Giữ một số fixture tối thiểu, dễ đọc cho boundary quan trọng.

## 10. Dữ liệu lịch sử và tương thích ngược

Một thay đổi schema hoặc rule thường phải xử lý dữ liệu đã tồn tại. Test chỉ dùng dữ liệu mới có thể bỏ sót lỗi migration và compatibility.

### 10.1. Phân nhóm dữ liệu theo nguồn phiên bản

Ví dụ:

- Dữ liệu tạo trước migration.
- Dữ liệu đã được backfill.
- Dữ liệu tạo trong giai đoạn dual-write.
- Dữ liệu tạo bởi phiên bản mới.
- Dữ liệu thiếu field mới.
- Dữ liệu có giá trị legacy không còn được tạo.

Mỗi nhóm có thể cần item và fixture riêng.

### 10.2. Reader/writer compatibility

Trong rolling deployment, phiên bản ứng dụng cũ và mới có thể cùng tồn tại.

Cần kiểm tra:

- Reader mới đọc được dữ liệu cũ.
- Reader cũ không bị phá bởi dữ liệu mới trong giai đoạn tương thích.
- Writer mới không phát dữ liệu mà consumer cũ không thể xử lý trước khi cutover.
- Field mới có default hoặc nullable phù hợp.
- Enum mới có cách xử lý cho consumer chưa biết giá trị.
- Migration có thể chạy lại an toàn nếu hợp đồng yêu cầu.

### 10.3. Dữ liệu không hợp lệ từ lịch sử

Không tự giả định mọi dữ liệu cũ đều sạch. Có thể có:

- Null ở trường trước đây được coi là required.
- Duplicate do lỗi cũ.
- Timestamp sai timezone.
- Enum value không còn được hỗ trợ.
- Foreign key mồ côi.
- Decimal bị làm tròn hoặc overflow.

Test migration cần quyết định dữ liệu nào được sửa, quarantine, bỏ qua hoặc báo lỗi. Expected result phải theo chính sách được phê duyệt.

## 11. Cập nhật test case một cách có kiểm soát

Khi đã hiểu tác động, phân loại từng test case để quyết định hành động.

### 11.1. Các hành động với test case

| Hành động | Khi nào dùng | Ví dụ |
|---|---|---|
| Keep | Không bị ảnh hưởng và đã xác minh | Test đăng nhập không dùng trường capacity |
| Update | Cùng mục tiêu nhưng rule hoặc data thay đổi | Sửa expected capacity từ 30 sang 40 |
| Add | Có hành vi mới chưa được kiểm tra | Thêm test learnerVerified = false |
| Split | Một test đang kiểm tra nhiều rule khác nhau | Tách test thanh toán thành công và timeout |
| Merge | Nhiều test trùng lặp cùng item và oracle | Gộp test đại diện cùng equivalence class |
| Retire | Item hoặc behavior không còn áp dụng | Xóa test cho trạng thái đã loại bỏ sau khi lưu lịch sử |
| Replace | Test cũ không còn phù hợp về mô hình hoặc tầng | Thay mock-only test bằng contract test |

### 11.2. Cập nhật test case không chỉ là sửa expected

Khi sửa một test, rà soát:

- Test ID và mục tiêu.
- Requirement link.
- Tiền điều kiện.
- Actor và quyền.
- Input data.
- Fixture và builder.
- Các bước thực hiện.
- Expected result.
- Assertion về side effect.
- Timeout và retry.
- Cleanup.
- Automation hook.
- Evidence và trạng thái.

Một test có expected result mới nhưng setup vẫn tạo trạng thái cũ có thể thất bại sai hoặc bỏ lọt hành vi.

### 11.3. Giữ lịch sử test case

Không nên xóa hoàn toàn test cũ nếu nó đã được dùng làm bằng chứng cho release trước. Có thể:

- Đánh dấu retired.
- Ghi version hiệu lực cuối.
- Liên kết tới test case thay thế.
- Giữ execution history.
- Ghi lý do và change ID.

Nếu công cụ quản lý test không hỗ trợ versioning, lưu revision hoặc snapshot phù hợp để bảo toàn khả năng truy vết.

### 11.4. Không thay đổi test ID tùy tiện

Giữ ID khi mục tiêu kiểm tra vẫn là cùng một item và chỉ cập nhật dữ liệu hoặc bước. Tạo ID mới khi semantics hoặc mục tiêu thay đổi đáng kể.

Nếu test được tách, ghi quan hệ parent/derived. Nếu test được gộp, ghi các ID nguồn và lý do. Điều này giúp report lịch sử không bị đứt đoạn.

## 12. Cập nhật expected result và test oracle

Expected result là cách diễn đạt hành vi đúng. Khi requirement đổi, oracle cần được xem xét lại độc lập với test data.

### 12.1. Xác minh nguồn của oracle

Oracle có thể dựa trên:

- Requirement đã phê duyệt.
- Bảng quyết định.
- State model.
- API contract.
- Invariant dữ liệu.
- Quy tắc tính toán.
- Mô hình tham chiếu.
- Kết quả từ một hệ thống độc lập.

Không sao chép output hiện tại của sản phẩm làm expected result nếu chính sản phẩm có thể đang sai.

### 12.2. Cập nhật assertion theo hành vi mới

Ví dụ, trước thay đổi hệ thống trả lỗi khi capacity = 30. Sau thay đổi, capacity = 40 mới là giới hạn.

Cần cập nhật cả:

- Response code và error body.
- Số đăng ký cuối.
- Số chỗ còn lại.
- Event phát ra.
- Audit record.
- Cache hoặc counter.
- Hành vi của request tiếp theo.

Nếu chỉ sửa assertion response thành success, test chưa chứng minh hệ thống đã cập nhật dữ liệu và giữ invariant.

### 12.3. Expected result có điều kiện

Một số test cần chấp nhận nhiều kết quả hợp lệ, ví dụ hai request đồng thời tranh chỗ cuối. Khi rule thay đổi, cập nhật predicate hoặc tập kết quả được phép thay vì cố định một actor thắng.

Oracle cần kiểm tra:

- Số request thành công.
- Số bản ghi được tạo.
- Invariant capacity.
- Không duplicate.
- Request thất bại không để lại tác động một phần.

## 13. Duy trì traceability hai chiều

Traceability là mối liên kết giữa nguồn yêu cầu và bằng chứng kiểm thử. Khi thay đổi, cần cập nhật liên kết để không còn test trỏ tới requirement cũ hoặc requirement mới không có test.

### 13.1. Các chiều truy vết

Có thể duy trì chuỗi:

~~~text
Change ID
   |
   v
Requirement / Rule ID
   |
   +------> Model / Decision / Data schema
   |                 |
   |                 v
   |            Coverage item
   |                 |
   |                 v
   |             Test case
   |                 |
   |                 v
   |             Test run
   |                 |
   |                 v
   +------------> Evidence / Defect
~~~

Từ change request cần truy tới test và kết quả. Từ một test Fail cũng cần truy ngược tới requirement và change đã tạo ra hoặc ảnh hưởng tới test đó.

### 13.2. Link cần có ngữ nghĩa

Không chỉ lưu một URL. Ghi rõ loại quan hệ:

- verifies.
- derived-from.
- depends-on.
- covers.
- supersedes.
- invalidated-by.
- regression-for.
- implemented-by.
- blocked-by.

Ví dụ, một test case có thể verifies REQ-ENR-07 revision 3 và regression-for CHG-042. Khi requirement lên revision 4, cần xác định link cũ vẫn hợp lệ hay cần thay đổi.

### 13.3. Kiểm tra link mồ côi

Sau mỗi thay đổi, tìm:

- Requirement không có test.
- Test không có requirement hoặc risk source.
- Coverage item không có test case.
- Test case liên kết tới requirement đã retire.
- Test data không có owner hoặc test consumer.
- Evidence không gắn với build/release.
- Defect không liên kết tới test tái hiện.

Link mồ côi có thể là gap thực sự hoặc artifact cần retire. Không xóa tự động nếu chưa phân tích.

## 14. Cập nhật coverage item và coverage baseline

Coverage item được sinh từ rule, data domain, model hoặc structural criteria. Khi các nguồn này thay đổi, item register cũng cần cập nhật.

### 14.1. Phân loại item sau thay đổi

- Unchanged: semantics không đổi.
- Updated: mô tả hoặc điều kiện thay đổi.
- Added: item mới.
- Split: một item cũ được tách thành nhiều item.
- Merged: nhiều item được hợp nhất.
- Retired: không còn áp dụng.
- Pending clarification: chưa đủ thông tin để xác định.
- Invalidated: bằng chứng cũ không còn chứng minh được yêu cầu mới.

### 14.2. Bảo toàn baseline

Một baseline coverage là ảnh chụp item, test và trạng thái tại một phiên bản hoặc release.

Khi requirement thay đổi:

1. Giữ baseline trước change.
2. Tạo revision item register mới.
3. Ghi quan hệ giữa item cũ và mới.
4. Xác định test/evidence còn hợp lệ.
5. Tính lại mẫu số cho phiên bản mới.
6. Báo cáo delta thay vì ghi đè kết quả cũ.

### 14.3. Coverage delta

Coverage delta cho biết thay đổi làm thêm, bỏ hoặc invalidated những item nào.

Ví dụ:

| Loại delta | Số item | Ý nghĩa |
|---|---:|---|
| Added | 4 | Quy tắc hoặc boundary mới |
| Updated | 3 | Item giữ mục tiêu nhưng điều kiện thay đổi |
| Retired | 1 | Quy tắc cũ không còn áp dụng |
| Invalidated | 2 | Bằng chứng cũ không còn đủ |
| Unchanged | 18 | Không bị ảnh hưởng theo phân tích |

Không dùng delta để che giấu item Fail hoặc Blocked. Báo cáo cần tách thay đổi phạm vi với kết quả thực thi.

## 15. Chọn regression test theo tác động và rủi ro

Không phải lúc nào cũng cần chạy toàn bộ suite. Nhưng chọn test chỉ theo tên file hoặc test vừa sửa có thể bỏ sót tác động gián tiếp.

### 15.1. Các nhóm regression

- **Change-focused:** test trực tiếp xác minh thay đổi.
- **Impact-based:** test liên quan qua dependency graph.
- **Risk-based:** test cho chức năng có tác động cao.
- **Contract regression:** test các ranh giới tích hợp.
- **Data regression:** test schema, migration và dữ liệu lịch sử.
- **Workflow regression:** test state, event và sequence.
- **Full regression:** suite rộng hơn theo yêu cầu release.

### 15.2. Tín hiệu để chọn test

- Traceability link từ change.
- Shared code hoặc shared data builder.
- Database schema dependency.
- API consumer/provider relationship.
- State/event dependency.
- Lịch sử defect.
- Mức severity và exposure.
- Test flakiness và độ tin cậy môi trường.
- Thay đổi ở feature flag hoặc configuration.

### 15.3. Phân tầng regression

Có thể chạy theo thứ tự:

1. Unit test và model test cho rule thay đổi.
2. Test dữ liệu và fixture.
3. Component test.
4. Contract và integration test.
5. Workflow hoặc end-to-end test.
6. Resilience/performance/security test nếu thay đổi ảnh hưởng các thuộc tính đó.
7. Full regression theo tiêu chí release.

Nếu một tầng Fail, điều tra trước khi tiếp tục diễn giải kết quả ở tầng cao hơn. Không dùng Pass của một end-to-end test để thay thế toàn bộ bằng chứng schema hoặc invariant.

### 15.4. Regression selection không phải phép cắt tùy tiện

Mỗi test bị loại khỏi regression cần có căn cứ rằng không bị ảnh hưởng trong phạm vi thay đổi. Với khu vực có rủi ro cao hoặc dependency không rõ, nên mở rộng kiểm tra.

Ghi lại:

- Test được chọn.
- Test bị loại.
- Lý do chọn hoặc loại.
- Rủi ro còn lại.
- Người chấp nhận nếu có ngoại lệ.

## 16. Cập nhật automation và test infrastructure

Thay đổi có thể làm test automation lỗi dù quy tắc nghiệp vụ không đổi.

### 16.1. API và UI contract

Rà soát:

- Endpoint và method.
- Request/response field.
- Selector và accessible name.
- Status code.
- Error message nếu test phụ thuộc hợp đồng hiển thị.
- Authentication flow.
- Webhook schema.
- Test helper và client library.

Không sửa selector bằng cách làm locator quá rộng chỉ để test chạy lại. Cần xác minh UI mới vẫn biểu diễn đúng hành vi.

### 16.2. Mock và recorded response

Khi provider hoặc API thay đổi:

- Cập nhật mock schema.
- Kiểm tra mock còn phản ánh provider.
- Cập nhật recorded response nếu có căn cứ.
- Giữ các lỗi và response cũ nếu cần test backward compatibility.
- Không tự thay mọi fixture bằng response mới nhất mà không kiểm tra version.

### 16.3. Test environment và configuration

Xem xét:

- Feature flag.
- Environment variable.
- Timeout.
- Retry policy.
- Database version.
- Broker topic/schema.
- Service endpoint.
- Credentials và sandbox account.
- Resource quota.
- Cleanup job.

Một test chạy ở môi trường cũ có thể Pass nhưng không đại diện cho release mới.

## 17. Thay đổi có migration hoặc rollout nhiều giai đoạn

Một thay đổi có thể được triển khai qua nhiều release. Test cần bao phủ cả trạng thái trung gian, không chỉ trạng thái cuối.

### 17.1. Expand-contract

Ví dụ đổi tên trường trong API hoặc database:

1. Expand: thêm field mới, vẫn đọc field cũ.
2. Dual-write: ghi cả hai trong giai đoạn chuyển tiếp nếu thiết kế yêu cầu.
3. Migrate: backfill dữ liệu.
4. Switch: consumer chuyển sang field mới.
5. Observe: kiểm tra không còn consumer dùng field cũ.
6. Contract: loại bỏ field cũ.

### 17.2. Test từng giai đoạn

| Giai đoạn | Item cần kiểm tra |
|---|---|
| Expand | Schema mới tương thích với reader cũ |
| Dual-write | Hai field phản ánh cùng semantics |
| Backfill | Dữ liệu lịch sử được chuyển đổi đúng |
| Switch | Consumer mới đọc field mới |
| Observe | Không còn traffic hoặc consumer phụ thuộc field cũ |
| Contract | Loại field cũ không phá hệ thống |

Không bỏ qua giai đoạn rollout chỉ vì migration cuối cùng chạy thành công trên môi trường test.

### 17.3. Rollback và forward compatibility

Cần xác định rollback có được hỗ trợ sau khi dữ liệu mới đã được ghi hay không.

Test có thể cần:

- Phiên bản cũ đọc dữ liệu mới.
- Phiên bản mới đọc dữ liệu cũ.
- Rollback code sau khi migration chạy.
- Forward migration sau rollback.
- Không mất field hoặc giá trị không thể biểu diễn trong schema cũ.

Nếu rollback không được hỗ trợ, ghi rõ điều kiện và kế hoạch forward-fix theo quyết định triển khai.

## 18. Quản lý test data migration khi schema thay đổi

Khi schema thay đổi, fixture và dữ liệu test có thể cần chuyển đổi.

### 18.1. Phân loại fixture

- Fixture mới theo schema hiện hành.
- Fixture legacy để kiểm tra compatibility.
- Fixture chứa dữ liệu biên.
- Fixture lỗi để kiểm tra validation/quarantine.
- Fixture có quan hệ nhiều bảng.
- Fixture snapshot để kiểm tra migration.
- Fixture dùng cho rollback.

Không xóa fixture legacy nếu chúng còn cần để kiểm tra migration hoặc reader tương thích.

### 18.2. Kiểm tra dữ liệu sau chuyển đổi

Có thể kiểm tra:

- Số lượng bản ghi.
- Mapping key.
- Giá trị trước/sau theo quy tắc.
- Null/default.
- Precision và rounding.
- Enum mapping.
- Referential integrity.
- Unique constraint.
- Timestamp/timezone.
- Checksum hoặc tổng nghiệp vụ.
- Bản ghi bị quarantine và lý do.

### 18.3. Tái sử dụng fixture theo version

Một fixture nên chỉ rõ schema version hoặc builder tạo ra nó. Nếu không, test có thể vô tình nạp fixture cũ vào code mới rồi thất bại do dữ liệu không còn hợp lệ, hoặc tự động sửa fixture khiến mất tình huống legacy cần kiểm tra.

## 19. Kiểm tra tác động của thay đổi bằng test

Ngoài việc cập nhật test đã biết, có thể thiết kế test để kiểm tra chính tính nhất quán của thay đổi.

### 19.1. Test impact completeness

Có thể kiểm tra quy trình thay đổi đã xác định đủ artifact:

- Mọi requirement bị thay đổi có item liên quan.
- Mọi item mới có test hoặc quyết định pending.
- Mọi test được sửa có change reference.
- Mọi fixture bị ảnh hưởng được cập nhật hoặc giữ lại có lý do.
- Mọi link cũ được xác minh.
- Mọi gap có owner và trạng thái.

Đây là kiểm tra quy trình và traceability, không thay thế test chức năng.

### 19.2. Kiểm tra không làm hỏng hành vi ngoài phạm vi

Khi thêm điều kiện eligibility, các luồng không liên quan như truy vấn danh sách khóa học có thể cần regression để bảo đảm không bị thay đổi ngoài ý muốn.

Chọn một nhóm unaffected control tests có căn cứ từ dependency graph. Nếu chúng Fail, có thể thay đổi đã lan rộng hơn dự kiến.

### 19.3. Differential testing

Khi thay đổi implementation nhưng semantics phải giữ nguyên, có thể chạy cùng input trên phiên bản cũ và mới rồi so sánh kết quả theo contract.

Cần xác định:

- Output nào phải giống.
- Field nào được phép khác.
- Thứ tự nào không có cam kết.
- Timestamp hoặc ID nào cần chuẩn hóa.
- State và side effect nào phải tương đương.

Differential testing không phù hợp nếu yêu cầu nghiệp vụ đã thay đổi và output mới được phép khác. Khi đó cần oracle mới, không lấy phiên bản cũ làm chuẩn.

## 20. Ví dụ thực hành: tăng sức chứa khóa học từ 30 lên 40

Giả sử change request CHG-CAP-042 thay đổi sức chứa tối đa của khóa học từ 30 lên 40. Các đăng ký hiện tại được giữ nguyên; request mới chỉ được chấp nhận khi số đăng ký active nhỏ hơn 40.

### 20.1. Requirement trước và sau

**Trước:** Capacity tối đa là 30.

**Sau:** Capacity tối đa là 40; không hủy đăng ký hiện tại; không cho phép số đăng ký active vượt 40.

### 20.2. Coverage item cần cập nhật

| Item ID | Trước | Sau | Hành động |
|---|---|---|---|
| BVA-CAP-29 | 29 còn chỗ | 29 còn chỗ | Giữ nếu còn phù hợp |
| BVA-CAP-30 | 30 là giới hạn | 30 vẫn còn chỗ | Update |
| BVA-CAP-31 | 31 vượt giới hạn | 31 vẫn còn chỗ | Update |
| BVA-CAP-39 | Chưa có item | Một chỗ còn lại | Add |
| BVA-CAP-40 | Chưa có item | Đạt giới hạn | Add |
| BVA-CAP-41 | Vượt giới hạn | Vượt giới hạn | Add |
| INV-CAP-01 | Active enrollment không vượt 30 | Không vượt 40 | Update |

### 20.3. Test case cần sửa hoặc thêm

- Sửa test từ chối tại 30 thành chấp nhận khi số lượng hiện tại là 30.
- Thêm test một chỗ còn lại tại 39.
- Thêm test đạt đúng 40.
- Thêm test từ chối tại 40 khi có request mới.
- Cập nhật concurrency test tranh chỗ cuối.
- Cập nhật fixture tạo khóa học và số đăng ký.
- Cập nhật performance dataset nếu workload phụ thuộc capacity.
- Kiểm tra dữ liệu hiện có không bị hủy khi cấu hình đổi.

### 20.4. Test case chi tiết

**TC-CAP-042-01 — Chấp nhận đăng ký thứ 40**

- **Change ID:** CHG-CAP-042.
- **Requirement:** REQ-ENR-CAPACITY revision mới.
- **Tiền điều kiện:** Khóa học open, capacity = 40, có 39 đăng ký active; người học mới đủ điều kiện.
- **Hành động:** Gửi request đăng ký.
- **Expected:** Request thành công; tổng đăng ký active = 40; available slots = 0.
- **Assertion bổ sung:** Một bản ghi đăng ký được tạo; không duplicate; số đăng ký trước đó không thay đổi.
- **Bằng chứng:** Request ID, response, enrollment records, capacity và audit event.

**TC-CAP-042-02 — Từ chối đăng ký thứ 41**

- **Tiền điều kiện:** Khóa học open, capacity = 40, có 40 đăng ký active.
- **Hành động:** Gửi request đăng ký hợp lệ.
- **Expected:** Request bị từ chối do hết chỗ theo API contract.
- **Assertion:** Tổng đăng ký vẫn bằng 40; không tạo bản ghi; không phát event enrollment thành công.

**TC-CAP-042-03 — Hai request tranh chỗ cuối**

- **Tiền điều kiện:** Có 39 đăng ký active và hai người học đủ điều kiện.
- **Hành động:** Phát hai request đồng thời.
- **Expected:** Chỉ một request thành công; request còn lại bị từ chối.
- **Assertion:** Tổng đăng ký active bằng 40; không oversell; không duplicate.
- **Không yêu cầu:** Một người học cụ thể phải thắng.

### 20.5. Regression và traceability

Liên kết:

~~~text
CHG-CAP-042
  -> REQ-ENR-CAPACITY rev 4
      -> BVA-CAP-39
      -> BVA-CAP-40
      -> BVA-CAP-41
      -> INV-CAP-01
      -> TC-CAP-042-01
      -> TC-CAP-042-02
      -> TC-CAP-042-03
      -> RUN-<release>-<build>
~~~

Các test kiểm tra trạng thái khóa học, eligibility và thanh toán vẫn cần được chọn trong regression nếu cùng luồng đăng ký. Test không liên quan chỉ được loại sau khi xem dependency và có lý do.

## 21. Ví dụ thực hành: đổi schema amount từ integer sang decimal

Giả sử API trước đây nhận amount là số nguyên theo đơn vị nhỏ nhất. Phiên bản mới nhận decimal theo đơn vị tiền tệ chính, tối đa hai chữ số thập phân.

### 21.1. Tác động

- API request schema.
- Database column.
- Serialization và deserialization.
- Currency rounding.
- Fixture và test data builder.
- Payment adapter.
- Report và export.
- Dữ liệu lịch sử.
- Consumer cũ.

### 21.2. Coverage item mới

- Decimal không có phần thập phân.
- Decimal có một chữ số thập phân.
- Decimal có hai chữ số thập phân.
- Decimal vượt scale.
- Giá trị âm.
- Giá trị zero.
- Giá trị vượt precision.
- Null hoặc absent.
- Currency không hỗ trợ.
- Giá trị legacy integer.
- Chuyển đổi round-trip.

### 21.3. Test case đại diện

**TC-AMOUNT-01 — Lưu và đọc lại decimal có hai chữ số thập phân**

- **Tiền điều kiện:** API và database đã dùng schema mới.
- **Input:** amount = 1250.75, currency theo test fixture.
- **Hành động:** Tạo giao dịch, đọc lại qua API và truy vấn ledger.
- **Expected:** Giá trị được giữ chính xác theo currency policy; không bị mất scale hoặc làm tròn sai.
- **Assertion:** Request, response và persisted amount tương đương theo precision; tổng ledger khớp.
- **Bằng chứng:** Payload, record ID, database value và response.

**TC-AMOUNT-02 — Từ chối scale vượt giới hạn**

- **Input:** amount có ba chữ số thập phân.
- **Expected:** Từ chối hoặc chuẩn hóa theo quy tắc đã phê duyệt.
- **Assertion:** Không tạo giao dịch một phần; error contract rõ.

Nếu hệ thống dùng minor unit integer ở tầng lưu trữ, cần test mapping giữa API decimal và representation nội bộ. Không giả định kiểu lưu trữ phải giống kiểu API.

## 22. Ví dụ thực hành: thêm trạng thái Refund Pending

Một workflow thanh toán thêm trạng thái Refund Pending khi yêu cầu hoàn tiền đã được gửi nhưng provider chưa xác nhận hoàn tất.

### 22.1. Mô hình trước và sau

Trước:

~~~text
Succeeded -> Refunded
~~~

Sau:

~~~text
Succeeded -> Refund Pending
Refund Pending -> Refunded
Refund Pending -> Refund Failed
~~~

### 22.2. Item cần bổ sung

- State coverage cho Refund Pending.
- Transition Succeeded -> Refund Pending.
- Transition Refund Pending -> Refunded.
- Transition Refund Pending -> Refund Failed.
- Duplicate provider event.
- Timeout khi chờ provider.
- Event đến trễ.
- Retry hoặc reconciliation.
- Invalid transition khi payment chưa succeeded.
- Ledger chỉ ghi hoàn tiền khi trạng thái được xác nhận theo hợp đồng.

### 22.3. Test case

**TC-REFUND-01 — Tạo yêu cầu hoàn tiền**

- Payment đang Succeeded.
- Người dùng có quyền yêu cầu refund.
- Gửi request hoàn tiền.
- Hệ thống chuyển sang Refund Pending.
- Chưa ghi nhận trạng thái Refunded hoặc hoàn tất ledger nếu provider chưa xác nhận.

**TC-REFUND-02 — Provider xác nhận hoàn tiền**

- Payment đang Refund Pending.
- Nhận event provider hợp lệ.
- Hệ thống chuyển sang Refunded.
- Ledger ghi nhận đúng một khoản hoàn.

**TC-REFUND-03 — Provider từ chối hoàn tiền**

- Payment đang Refund Pending.
- Nhận event thất bại.
- Hệ thống chuyển sang Refund Failed theo model.
- Không ghi khoản hoàn thành công.
- Có thể thử lại nếu policy cho phép.

### 22.4. Dữ liệu và automation

Cần cập nhật:

- Enum fixture.
- State builder.
- Mock provider response.
- Webhook event fixture.
- API response snapshot.
- Report filter.
- Test helper kiểm tra terminal state.

Nếu có consumer chưa biết enum mới, cần contract/compatibility test để xác minh cách xử lý unknown value.

## 23. Quản lý thay đổi bị hủy hoặc quay lại

Không phải mọi change request đều được triển khai. Có thể thay đổi bị từ chối, hoãn hoặc revert sau khi đã phát triển.

### 23.1. Change bị hủy trước khi triển khai

- Giữ change record với trạng thái rejected hoặc cancelled.
- Không thêm requirement vào baseline hiệu lực.
- Không tính item chưa được phê duyệt vào coverage release.
- Nếu test nháp đã được tạo, đánh dấu draft hoặc retire có liên kết.
- Không xóa evidence của các test đã chạy nếu cần lịch sử.

### 23.2. Change bị revert sau triển khai

Revert có thể khôi phục một phần hoặc không hoàn toàn trạng thái cũ. Cần:

- Ghi change ID của revert.
- Xác định requirement revision hiện hành.
- Kiểm tra dữ liệu đã tạo bởi phiên bản mới.
- Kiểm tra migration ngược hoặc forward-fix.
- Cập nhật fixture và test case.
- Chạy regression cho cả luồng trước và sau.
- Giữ lịch sử release đã áp dụng change.

Không giả định revert code tự động hoàn tác dữ liệu hoặc side effect bên ngoài.

## 24. Quản lý test debt phát sinh từ thay đổi

Test debt xuất hiện khi thay đổi đã được triển khai nhưng test, dữ liệu hoặc traceability chưa được cập nhật đầy đủ.

Ví dụ:

- Requirement mới chưa có test.
- Test cũ vẫn dùng fixture legacy không còn hợp lệ.
- Test bị quarantine sau thay đổi.
- Mock chưa cập nhật contract.
- Coverage item mới chưa được liên kết.
- Test case retired nhưng chưa ghi lý do.
- Regression chỉ chạy một phần mà không có quyết định rủi ro.

### 24.1. Ghi test debt

Một debt record có thể gồm:

- Debt ID.
- Change ID nguồn.
- Artifact bị ảnh hưởng.
- Khoảng trống.
- Rủi ro.
- Cách xử lý dự kiến.
- Owner.
- Deadline.
- Trạng thái.
- Quyết định chấp nhận tạm thời nếu có.

### 24.2. Không che test debt bằng cách sửa báo cáo

Không được:

- Xóa item khỏi mẫu số để tăng coverage.
- Đánh dấu N/A khi chỉ chưa có test.
- Gắn test cũ vào requirement mới mà không kiểm tra semantics.
- Đổi test Fail thành Pass bằng cách nới assertion không có căn cứ.
- Xóa test cũ mà không giữ lịch sử.

Báo cáo cần cho thấy phần đã xác minh và phần còn nợ.

## 25. Quy trình change-driven test design

Có thể áp dụng quy trình sau cho mỗi change request:

1. **Tiếp nhận:** ghi Change ID, nguồn, owner và lý do.
2. **So sánh:** mô tả hành vi trước và sau.
3. **Làm rõ:** xác nhận acceptance criteria và các câu hỏi mở.
4. **Phân loại:** xác định thay đổi rule, data, state, API, architecture hay NFR.
5. **Phân tích tác động:** lần theo requirement, model, fixture, test và dependency.
6. **Đánh giá rủi ro:** xác định blast radius và mức ưu tiên.
7. **Cập nhật baseline:** tạo revision requirement/model phù hợp.
8. **Cập nhật coverage item:** add, update, split, merge hoặc retire.
9. **Cập nhật dữ liệu:** fixture, builder, migration sample và legacy data.
10. **Cập nhật test case:** sửa expected, thêm test hoặc retire test cũ.
11. **Cập nhật automation:** mock, contract, selector và environment.
12. **Duy trì traceability:** liên kết change tới requirement, item, test và evidence.
13. **Chọn regression:** change-focused, impact-based và risk-based.
14. **Thực thi:** chạy test ở các tầng phù hợp.
15. **Đánh giá gap:** xử lý Fail, Blocked và test debt.
16. **Đóng change:** lưu baseline, coverage delta, kết quả và rủi ro còn lại.

### 25.1. Điều kiện để đóng hoạt động cập nhật test

Có thể coi phần thiết kế test đã sẵn sàng khi:

- Requirement mới được xác nhận.
- Mô hình liên quan đã cập nhật.
- Coverage item đã được rà soát.
- Dữ liệu test phản ánh schema và rule mới.
- Test case có expected result theo requirement hiện hành.
- Traceability hai chiều được cập nhật.
- Regression scope có căn cứ.
- Gap còn lại có owner và trạng thái.
- Baseline và lịch sử được lưu.

Đây là điều kiện hoàn tất hoạt động thiết kế và bảo trì test; kết quả Pass của toàn bộ sản phẩm còn phụ thuộc vào thực thi và nghiệm thu.

## 26. Những sai sót thường gặp

**Chỉ sửa test case vừa Fail:** Thay đổi có thể ảnh hưởng mô hình, fixture và test khác. Hãy lần theo dependency graph.

**Sửa expected theo hành vi hiện tại của sản phẩm:** Sản phẩm có thể đang sai. Oracle phải dựa trên requirement đã phê duyệt.

**Không giữ baseline cũ:** Mất khả năng giải thích test của release trước. Hãy lưu revision và execution history.

**Không kiểm tra dữ liệu legacy:** Test chỉ dùng dữ liệu mới sẽ bỏ sót migration và compatibility.

**Chỉ thêm enum value vào fixture:** Cần cập nhật state model, consumer, unknown-value handling và invalid transition.

**Không cập nhật test data builder:** Test mới có thể dùng default cũ hoặc tạo dữ liệu không nhất quán.

**Đổi ID test tùy tiện:** Lịch sử và liên kết traceability bị đứt. Giữ ID khi mục tiêu không đổi; tạo quan hệ derived khi tách hoặc gộp.

**Retire test mà không ghi lý do:** Không thể biết test bị bỏ vì rule hết hiệu lực hay vì khó chạy.

**Chỉ chạy test mới:** Thay đổi có thể phá hành vi cũ. Chọn regression theo impact và risk.

**Coi refactor là thay đổi nghiệp vụ:** Có thể tạo expected result mới không cần thiết. Phân biệt semantics và implementation.

**Bỏ qua giai đoạn rollout:** Migration và dual-write có thể lỗi dù trạng thái cuối hoạt động. Test từng giai đoạn tương thích.

**Đánh dấu unaffected khi chưa phân tích:** Không tìm thấy link không chứng minh không có dependency. Ghi căn cứ.

**Tính coverage trên mẫu số mới nhưng không lưu baseline:** Không thể so sánh giữa các release. Báo cáo coverage delta và giữ snapshot.

**Bỏ qua test debt:** Gap tồn tại nhưng không có owner sẽ dễ bị quên. Ghi debt và theo dõi.

## 27. Checklist cập nhật mô hình, dữ liệu và truy vết

- Change ID và nguồn thay đổi đã được ghi chưa?
- Hành vi trước và sau đã được mô tả rõ chưa?
- Acceptance criteria có thể kiểm thử chưa?
- Câu hỏi chưa rõ đã có owner xác nhận chưa?
- Thay đổi đã được phân loại theo rule, data, state, API hoặc NFR chưa?
- Requirement và model version đã được cập nhật chưa?
- Impact graph đã bao gồm phụ thuộc trực tiếp và gián tiếp chưa?
- Blast radius và nhóm dữ liệu bị ảnh hưởng đã rõ chưa?
- Equivalence partition và boundary item đã được rà soát chưa?
- Decision table và logical condition đã được cập nhật chưa?
- State, event, guard và invalid transition đã được rà soát chưa?
- Schema, constraint và API contract đã được cập nhật chưa?
- Fixture, builder, mock và legacy data đã được rà soát chưa?
- Expected result dựa trên oracle được phê duyệt chưa?
- Test case đã được phân loại keep, update, add, split, merge, retire hoặc replace chưa?
- Test ID và lịch sử phiên bản được bảo toàn chưa?
- Traceability hai chiều có liên kết change, requirement, item, test và evidence chưa?
- Coverage baseline và coverage delta đã được lưu chưa?
- Regression scope có căn cứ impact và risk chưa?
- Test automation và môi trường đã cập nhật chưa?
- Compatibility, migration và rollout từng giai đoạn đã được kiểm tra chưa?
- Test debt và gap có owner, trạng thái và thời hạn chưa?
- Rủi ro còn lại có được ghi rõ trước khi đóng change không?

## Kết luận

Cập nhật test theo thay đổi là quá trình giữ cho requirement, mô hình, dữ liệu, test case và traceability cùng phản ánh một phiên bản hành vi. Người thiết kế bắt đầu từ change record, so sánh trước/sau, lần theo dependency và đánh giá rủi ro; sau đó cập nhật miền dữ liệu, boundary, decision table, state model, fixture, expected result và liên kết kiểm thử. Baseline cùng coverage delta bảo toàn lịch sử, còn regression được chọn theo tác động và mức rủi ro. Khi mọi thay đổi đều có nguồn, owner, bằng chứng và gap được theo dõi, bộ test tiếp tục cung cấp bằng chứng đáng tin cậy qua từng release thay vì chỉ giữ lại những test cũ đã từng Pass.
