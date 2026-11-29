# STEP 5 NEW — CASE_STUDY / PHASE 4 — WORKER ONLY

## Scope và handoff

Prime đã **gắn đúng module root làm working directory** cho Worker trước khi giao. Nếu scope không được xác minh → BLOCKER, không tự tìm module. Nhận nguyên nội dung `SERVICE_NAME`, `SERVICE_NAME_DESCRIBE`, `SPECIAL_NOTE` (kể cả note rỗng/nhiều dòng) và file Worker này. **Không đọc `module-info.json`/`master.json`/Google Sheets**, không tự tìm Knowledge hay loại khác. Metadata là ngữ cảnh, không phải quyền mở rộng WRITE.

Trong `<MODULE_ROOT>/content/temp/step5/`, toàn bộ file `raw/`, `format/`, `status/` đã do Prime tạo. Quyền sở hữu chỉ thuộc **casestudy Phase 4**. Không sửa file khác, không commit/push/DB/import, không chạy STEP khác, không spawn Worker. Tôn trọng SPECIAL_NOTE nguyên văn, không bịa API, chạy code hay kết quả giả.

## Nhiệm vụ

Đọc `format/casestudy.yml` đã PASS Phase 3; **một Worker phụ trách TẤT CẢ group** và điền `cases[].answer` trực tiếp vào **cùng `format/casestudy.yml`**. **READ:** format, raw, status casestudy, metadata. **WRITE:** chỉ format casestudy và status casestudy.
- `answer` là **chuỗi Markdown thực hành hoàn chỉnh**, giải quyết tình huống dựa trên `resolve`/`knowledge`. **Cấm viết kiểu chỉ diễn giải mở rộng từ `resolve`** bằng văn xuôi gạch đầu dòng hay đoạn snippet rời rạc không chạy/không áp dụng được.
- Mỗi `answer` phải có bố cục tối thiểu **3 phần**:
  1. **Phân tích lỗi / Phản ví dụ:** chỉ rõ nguyên nhân và input/cấu hình gây ra sự cố trong `situation`.
  2. **Hiện vật thực hành hoàn chỉnh (Runnable / Actionable Artifact)** đúng với domain của module để người học có thể tự chạy thử hoặc áp dụng ngay:
     - **Java Core, Paradigms & Thuật toán / CTDL** (`language/java/**`, `paradigm/**`, `computer-science/**`): chương trình Java thuần tự chạy độc lập (`public class ...` + `public static void main(String[] args)` + hàm kiểm tra/`AssertionError`, không phụ thuộc thư viện ngoài JDK). Với Thuật toán/CTDL, `main` dựng input thực tế kèm edge case làm phản ví dụ sai và kiểm chứng kết quả đúng.
     - **Spring Boot / Framework Java & Support** (`framework/**`, `support/**`): bộ code đầy đủ để thả vào project (file cấu hình `application.yml`/properties khi liên quan + đầy đủ class `@Configuration`/`@Service`/`@RestController`/`@Repository`/`SecurityFilterChain`... + lớp test kiểm chứng `@SpringBootTest`/`@WebMvcTest`/JUnit 5/`StepVerifier` hoặc lệnh `curl`).
     - **Software Design, Architecture, Build & Code Quality** (`software-design/**`, `engineering/**`, `code-quality/**`): chương trình Java tự chạy minh họa Before -> After hoặc file cấu hình hoàn chỉnh (`build.gradle`, `pom.xml`, ArchUnit/rule config) kèm lệnh kiểm chứng.
     - **Database, Data, Integration & API** (`database/**`, `data/**`, `integration/**`): script SQL/NoSQL chạy trọn vẹn (`CREATE TABLE` + `INSERT` + query sai vs đúng + `EXPLAIN` hoặc kịch bản `T1`/`T2`, kèm Java/JDBC/JPA khi cần), hoặc contract/schema (`.proto`, GraphQL SDL, OpenAPI, `curl` đầy đủ, producer/consumer code).
     - **DevOps, Cloud, Network, OS, Runtime, Observability & Security** (`devops/**`, `cloud/**`, `network`, `observability`, `operating-system`, `runtime`, `security`): cấu hình/manifest/pipeline/lệnh CLI hoàn chỉnh chạy hoặc validate được (`Dockerfile`, K8s YAML, CI YAML, Terraform, PromQL, `nginx.conf`, `kubectl`/`jcmd`/`jfr`...); với Security phải có cặp mã/cấu hình Before (vulnerable) -> After (fixed) + test/payload kiểm chứng.
     - **Quy trình & Vận hành thuần tổ chức (số ít)** (`incident-management`, `sli-slo-sla`, `capacity-planning`, `software-process` ngoài TDD/BDD): hiện vật áp dụng ngay (bảng tính số liệu cụ thể từ `situation`, runbook theo mốc thời gian `T+0`/`T+5m`..., mẫu alert/decision matrix hoặc checklist lệnh triage).
  3. **Cách kiểm chứng & thực hành mở rộng:** lệnh chạy/biên dịch/test (`javac ... && java ...`, `./gradlew test`, `curl ...`, `docker build ...`) và 1–2 case biên để người học tự thử.
- Với file có nhiều group/item, xử lý và ghi lần lượt từng cụm **1–2 group** vào cùng `format/casestudy.yml` (không tách file per group) để giữ nguyên chiều sâu và tính chạy được từ group đầu đến group cuối; không rút gọn thành văn xuôi ở các group sau.
- **Tối ưu bước tự kiểm chứng (tránh chậm/quá tải ở file nặng):**
  - Với **Java thuần / Thuật toán / CTDL**, nếu tự kiểm tra, khuyến nghị **chỉ chạy `javac` kiểm chứng biên dịch nhanh ở phần cuối** sau khi hoàn thành các group, thay vì chạy vòng lặp thực thi `java` runtime quá nhiều lần trên toàn bộ hàng trăm case (trừ case biên đặc biệt thực sự cần kiểm tra logic).
  - Tương tự với **Spring Boot / Framework Java**, chỉ kiểm tra **tính hợp lệ tĩnh** (YAML parse, đúng package/import/annotation/chữ ký API, đủ class chính + class test/cấu hình), **không tự dựng project Gradle/Maven hay boot Spring context/runtime test** cho từng case.
- Mọi mã nguồn/cấu hình nằm ngay trong `answer` bằng code fence Markdown; không sinh `code`/`codes`, không tạo file riêng per group, không bịa kết quả biên dịch/thực thi nếu chưa chạy thật. Giữ nguyên `index`, `situation`, `resolve`, `knowledge`, group, `readmeRelated.anchorList`, thứ tự/số lượng.
- Semantic diff chỉ `answer`; QA toàn bộ case đều nonblank, có hiện vật thực hành đầy đủ đúng domain (không rơi về văn mở rộng `resolve`; với Java thuần/Thuật toán phải có chương trình đầy đủ `class` + `main`/test) và exact readback YAML. Sau PASS đổi `status/casestudy.yml` từ `Phase 3` sang `Phase 4`.
## Gate, phục hồi, status

- Preflight `status/casestudy.yml` phải đúng `status: Phase 3`; xác minh file nguồn của Phase trước và không có writer khác. Nếu đã ở `Phase 4`, kiểm lại output và báo `UNCHANGED_ALREADY_COMPLETE` nếu hoàn toàn hợp lệ; không rewrite/reset. Nếu trạng thái khác → BLOCKER.
- Nếu output đã được viết nhưng status vẫn ở Phase 3, **readback/đối chiếu trước** và tái sử dụng nếu đúng; không overwrite nội dung do tác giả/Worker khác. Nếu không chắc provenance → BLOCKER cho Prime.
- Trước WRITE snapshot input và status; khi ghi chỉ thay file thuộc quyền. Kiểm lại nội dung bằng readback UTF-8, parse YAML (nếu là YAML), tính đầy đủ và field-level semantic diff; không xóa hay đổi thông tin ngoài Phase. Nếu lỗi, giữ status cũ và báo BLOCKER.
- **Chỉ sau khi output hoàn chỉnh và QA/readback PASS** Worker sửa **duy nhất field `status`** trong `status/casestudy.yml` từ `Phase 3` thành `Phase 4` rồi readback status. Prime chỉ QA và điều phối; Worker chính là người cập nhật status.
- Báo Prime `TYPE=CASE_STUDY`, `PHASE=4`, `ITEM_COUNT`, `GROUP_COUNT` (nếu có), `OUTPUT_READBACK`, `STATUS_READBACK`, `SEMANTIC_DIFF_QA`, `SPECIAL_NOTE`, `BLOCKERS`; release ownership, về SLEEPING/Idle. Không tự sang Phase kế.
