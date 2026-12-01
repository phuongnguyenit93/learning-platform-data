# Chính sách pull, push, pull-push và tránh ghi tranh chấp

Cache giúp các job GitLab CI/CD tái sử dụng dữ liệu giữa những lần chạy, chẳng hạn gói phụ thuộc đã tải, dữ liệu biên dịch hoặc kết quả trung gian có thể tạo lại. Khi dùng cache đúng cách, pipeline giảm thời gian tải và xử lý lặp lại. Nhưng cache cũng là dữ liệu có thể được nhiều job đọc và ghi. Nếu nhiều job cùng dùng một cache key rồi cập nhật cache đồng thời, kết quả lưu có thể phụ thuộc vào job hoàn tất sau cùng.

GitLab cung cấp thuộc tính `cache:policy` để quyết định job tải cache, tải và cập nhật cache, hay chỉ tải cache. Ba giá trị thường dùng là `pull`, `push` và `pull-push`. Lựa chọn policy phù hợp giúp phân vai rõ ràng giữa job tạo cache và job sử dụng cache, giảm ghi tranh chấp và giữ pipeline dễ dự đoán.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Cache, người học sẽ hiểu cách GitLab tải và lưu cache, chọn policy theo vai trò job, thiết kế cache key và xử lý tình huống nhiều job hoặc pipeline cùng ghi một cache.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cache được tải và lưu ở những thời điểm nào trong vòng đời job.
- Phân biệt hành vi của `pull`, `push` và `pull-push`.
- Chọn policy phù hợp cho job tạo cache và job chỉ cần sử dụng cache.
- Thiết kế cache key dựa trên lockfile, runtime hoặc thành phần.
- Nhận diện ghi tranh chấp khi nhiều job cùng cập nhật cache key.
- Dùng một job ghi cache có kiểm soát, cache key riêng hoặc cơ chế tuần tự hóa để giảm xung đột.
- Phân biệt cache có thể tái tạo với artifact cần chuyển giao giữa các job.

## Cache hoạt động trong vòng đời job

Khi job bắt đầu, GitLab Runner có thể tải cache tương ứng với cache key và giải nén vào workspace. Sau khi script hoàn tất, Runner có thể đóng gói các đường dẫn được khai báo và tải cache mới lên kho lưu trữ cache. Việc tải và lưu phụ thuộc vào `policy`, trạng thái job, cấu hình cache và khả năng truy cập kho lưu trữ.

Một khai báo cache cơ bản:

~~~yaml
test:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
  script:
    - npm ci --cache .npm
    - npm test
~~~

Trong ví dụ, `.npm/` là thư mục cache nằm trong workspace của project. Nếu không chỉ định `policy`, GitLab sử dụng hành vi mặc định `pull-push`: tải cache trước khi chạy job và cập nhật cache sau job theo điều kiện lưu cache.

Cache là cơ chế tối ưu hiệu năng. Job phải vẫn có thể chạy đúng khi cache chưa tồn tại, bị xóa, hết hạn, không được tải xuống hoặc được tạo lại. Không đặt đầu ra bắt buộc duy nhất của pipeline trong cache.

## Ba chính sách cache

### pull — chỉ tải cache

`policy: pull` yêu cầu Runner tải cache trước khi chạy job nhưng không tải cache do job tạo ra lên kho lưu trữ khi job kết thúc.

~~~yaml
unit_test:
  stage: test
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Job có thể đọc và sử dụng dữ liệu cache, đồng thời tạo thêm dữ liệu trong thư mục cục bộ khi chạy. Tuy nhiên, các thay đổi đó không được job này đẩy trở lại cache dùng chung.

`pull` phù hợp với nhiều job kiểm thử hoặc build chạy song song khi chúng cần cùng một cache. Chỉ định một writer có trách nhiệm cập nhật cache giúp các job còn lại tránh ghi đè lẫn nhau.

### push — chỉ tải cache lên

`policy: push` bỏ qua bước tải cache hiện có, nhưng tải nội dung của các đường dẫn cache từ workspace lên sau khi job chạy theo điều kiện lưu cache.

~~~yaml
refresh_cache:
  stage: prepare
  cache:
    key: generated-tool-cache
    paths:
      - .tool-cache/
    policy: push
  script:
    - rm -rf .tool-cache/
    - ./scripts/rebuild-tool-cache.sh --output .tool-cache/
~~~

Policy này phù hợp khi job chủ động tạo lại toàn bộ nội dung cache từ đầu và không cần dữ liệu cũ. Cần bảo đảm script thực sự tạo ra đầy đủ nội dung cần lưu. Vì job không tải cache trước, một thư mục trống hoặc chỉ chứa một phần dữ liệu có thể thay thế cache trước đó bằng nội dung không đầy đủ.

Không chọn `push` cho job chỉ cần đọc cache rồi bổ sung một vài tệp, vì job không nhận dữ liệu cũ trước khi cập nhật. Trong trường hợp đó, cân nhắc `pull-push` cho một writer duy nhất hoặc thiết kế lại quy trình tạo cache.

### pull-push — tải và cập nhật cache

`policy: pull-push` tải cache trước khi chạy job, sau đó tải nội dung cache lên khi job kết thúc theo điều kiện lưu cache. Đây là policy mặc định nếu không khai báo `policy`.

~~~yaml
prepare_dependencies:
  stage: prepare
  cache:
    key: npm-dependencies
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

Job có thể tái sử dụng cache cũ và bổ sung dữ liệu mới. Điều này tiện lợi khi chỉ có một job ghi cache cho key đó. Nếu nhiều job cùng dùng `pull-push` với một key và chạy đồng thời, mỗi job có thể tải cùng một bản cache ban đầu, sửa workspace riêng rồi tải một bản cache lên. Bản tải lên sau có thể thay thế bản trước, làm mất phần cập nhật của job kia.

## So sánh nhanh các policy

| Policy | Tải cache khi job bắt đầu | Tải cache lên sau job | Vai trò thường dùng |
|---|---|---|---|
| `pull` | Có | Không | Job đọc cache, chạy song song |
| `push` | Không | Có | Job tạo lại cache từ đầu |
| `pull-push` | Có | Có | Một writer vừa tái sử dụng vừa cập nhật cache |

Có thể nhớ theo vai trò: `pull` dành cho reader, `push` dành cho job tạo mới toàn bộ cache, `pull-push` dành cho writer cần khôi phục cache cũ rồi cập nhật. Nếu nhiều job cùng ghi một key, policy tự nó không giải quyết được tranh chấp; cần tổ chức lại writer hoặc cache key.

## Cache key quyết định những job nào dùng chung dữ liệu

Cache key là tên định danh cache mà Runner dùng để tìm và lưu cache. Những job dùng cùng key có thể chia sẻ cùng một cache nếu chúng truy cập được cùng kho lưu trữ. Nếu key khác nhau, cache được tách riêng.

### Dùng key dựa trên lockfile

Với dự án Node.js, nội dung phụ thuộc được xác định bởi `package-lock.json`. Có thể dùng `cache:key:files` để thay đổi key khi lockfile thay đổi:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  paths:
    - .npm/
~~~

`prefix` giúp phân biệt cache theo runtime hoặc loại dữ liệu. Nếu nhóm nâng Node.js hoặc thay đổi định dạng cache, hãy đổi prefix để tránh dùng lại dữ liệu không tương thích.

### Tách cache theo thành phần hoặc job

Trong monorepo, frontend và backend có thể dùng dependency hoặc công cụ khác nhau. Dùng key riêng giúp chúng không ghi đè cache của nhau:

~~~yaml
frontend_test:
  cache:
    key:
      files:
        - frontend/package-lock.json
      prefix: "frontend-npm-node20"
    paths:
      - frontend/.npm/
    policy: pull

backend_test:
  cache:
    key:
      files:
        - backend/package-lock.json
      prefix: "backend-npm-node20"
    paths:
      - backend/.npm/
    policy: pull
~~~

Nếu nhiều job độc lập cần ghi dữ liệu khác nhau, hãy dùng key riêng cho từng loại cache hoặc từng writer. Đổi lại, mức độ chia sẻ cache giảm và dung lượng lưu trữ có thể tăng. Chọn key theo tính tương thích của dữ liệu, không chỉ theo tên job.

### Dùng branch trong key

Thêm `CI_COMMIT_REF_SLUG` vào key giúp tách cache theo branch:

~~~yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

Cách này hạn chế các branch ghi vào cùng cache key, nhưng tạo nhiều bản cache trùng lặp và giảm khả năng dùng lại cache giữa các branch. Nó cũng không ngăn hai pipeline của cùng một branch ghi đồng thời vào cùng key. Nếu mục tiêu là dùng cache dependency chung theo lockfile, có thể chọn key dựa trên lockfile và kiểm soát writer riêng.

## Ghi tranh chấp xảy ra như thế nào?

Giả sử job `lint` và `unit_test` cùng khai báo cache key `npm-dependencies`, cùng đường dẫn `.npm/` và đều dùng `pull-push`. Hai job bắt đầu gần như cùng lúc:

~~~mermaid
sequenceDiagram
    participant C as Cache store
    participant A as Job lint
    participant B as Job unit_test
    C-->>A: Bản cache ban đầu
    C-->>B: Bản cache ban đầu
    A->>A: Cập nhật .npm/
    B->>B: Cập nhật .npm/
    A->>C: Upload cache A
    B->>C: Upload cache B
    Note over C: Bản upload sau có thể thay thế bản trước
~~~

Mỗi job có workspace riêng. Việc hai job cùng tải một cache không tạo ra một thư mục dùng chung để cập nhật đồng thời; chúng sửa hai bản cục bộ độc lập. Khi cả hai upload vào cùng key, bản được lưu cuối cùng có thể không chứa đầy đủ phần cập nhật của bản còn lại.

Rủi ro tương tự có thể xuất hiện giữa các pipeline khác nhau. Ví dụ, hai pipeline của cùng branch hoặc hai pipeline dùng chung key theo lockfile cùng chạy writer. Vì vậy, chỉ phân chia job thành stage khác nhau trong một pipeline chưa đủ nếu nhiều pipeline vẫn có thể ghi cùng cache key.

Cache không phải nơi lưu trạng thái có tính giao dịch. Không dựa vào việc mọi cập nhật của mọi writer đều được hợp nhất.

## Mẫu an toàn: một writer, nhiều reader

Một cách tổ chức phổ biến là tạo một job chuẩn bị cache, sau đó các job kiểm thử chỉ tải cache. Dùng stage hoặc `needs` để bảo đảm job chuẩn bị hoàn tất trước khi các reader bắt đầu.

~~~yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

lint:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run lint

unit_test:
  stage: test
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Trong cấu hình này:

1. `prepare_npm_cache` là job duy nhất trong pipeline có policy `pull-push` cho key này.
2. `lint` và `unit_test` dùng cùng key nhưng chỉ `pull`, nên chúng không upload bản cache riêng.
3. Các job kiểm thử có thể chạy song song mà không tranh quyền ghi cache.
4. `.npm/` là cache tải gói của npm; `npm ci` vẫn cài dependency theo lockfile và pipeline vẫn có thể tải gói nếu cache trống.

Stage `prepare` chạy trước stage `test`. Điều đó bảo đảm thứ tự trong cùng pipeline, nhưng chưa tự ngăn writer của một pipeline khác chạy đồng thời. Nếu các pipeline khác nhau có thể ghi cùng key, cần thêm chính sách điều phối writer hoặc tách key.

## Kiểm soát writer giữa nhiều pipeline

Khi nhiều pipeline trong cùng project có thể ghi cùng một key, có thể dùng một trong các cách sau:

### Tuần tự hóa job ghi cache

Gắn cùng `resource_group` cho các job writer dùng chung cache key:

~~~yaml
prepare_npm_cache:
  stage: prepare
  resource_group: npm-cache-writer
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-node20"
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
~~~

`resource_group` tuần tự hóa các job có cùng resource group trong project, kể cả khi chúng thuộc những pipeline khác nhau. Cần gắn resource group cho tất cả writer có thể cập nhật key đó; reader `pull` không cần chiếm resource group. Nếu một project có nhiều cache key độc lập, có thể tổ chức resource group riêng theo từng nhóm writer để tránh tuần tự hóa không cần thiết.

### Chỉ định một pipeline làm nơi cập nhật cache dùng chung

Ví dụ, chỉ pipeline trên branch mặc định mới chạy job writer; các branch khác chỉ tải cache. Điều kiện `rules` phải khớp chính sách pipeline của dự án:

~~~yaml
prepare_shared_cache:
  stage: prepare
  cache:
    key: shared-dependencies
    paths:
      - .cache/dependencies/
    policy: pull-push
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  script:
    - ./scripts/prepare-dependencies.sh
~~~

Các pipeline khác dùng cùng key với `policy: pull`. Nếu pipeline mặc định có thể chạy nhiều lần đồng thời, vẫn cần tuần tự hóa writer hoặc chọn key riêng. Chỉ giới hạn theo branch không loại bỏ mọi trường hợp ghi đồng thời.

### Tách cache key cho các writer độc lập

Nếu hai job cần cập nhật hai loại dữ liệu khác nhau, không dùng chung một key. Ví dụ, cache npm và cache công cụ lint nên có key và đường dẫn riêng. Nếu hai job phải cập nhật cùng loại dữ liệu nhưng không thể tuần tự hóa, hãy cân nhắc thiết kế lại để mỗi job có cache riêng, hoặc để một job tổng hợp tạo cache dùng chung sau khi các job con hoàn tất.

## Chọn policy theo tình huống

| Tình huống | Policy phù hợp | Lý do |
|---|---|---|
| Nhiều job kiểm thử đọc cùng dependency cache | `pull` | Tránh các job đọc đồng thời rồi ghi đè cache |
| Một job làm mới toàn bộ cache từ đầu | `push` | Không cần tải bản cũ trước khi tạo lại đầy đủ |
| Một writer duy nhất cần khôi phục cache rồi bổ sung dữ liệu | `pull-push` | Tái sử dụng dữ liệu cũ và cập nhật cache |
| Nhiều job cùng key, chạy song song và đều dùng `pull-push` | Tránh cấu hình này | Có nguy cơ bản upload cuối thay thế cập nhật của job khác |
| Hai thành phần có dependency cache khác nhau | Key riêng cho từng thành phần | Giảm xung đột và tránh dữ liệu không tương thích |
| Pipeline khác nhau cùng ghi một cache dùng chung | Một writer được điều phối hoặc key riêng | Stage chỉ kiểm soát thứ tự trong một pipeline |

## Cache key, fallback và khả năng tương thích

Cache key cần đại diện cho dữ liệu có thể dùng chung an toàn. Với dependency cache, lockfile là cơ sở tốt vì nó thay đổi khi tập dependency thay đổi. Prefix có thể đại diện cho runtime, hệ điều hành hoặc định dạng cache.

GitLab hỗ trợ `fallback_keys` để job thử các key dự phòng khi key chính không có cache. Ví dụ:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
    prefix: "npm-node20"
  fallback_keys:
    - npm-node20-default
  paths:
    - .npm/
  policy: pull
~~~

Fallback có thể giúp tái sử dụng cache chung khi chưa có cache tương ứng với lockfile hiện tại. Nhưng dữ liệu fallback có thể cũ hoặc không hoàn toàn tương thích. Công cụ quản lý dependency phải kiểm tra lockfile và tải phần còn thiếu; không dùng fallback để thay thế tính đúng đắn của quá trình cài đặt.

Không nên đưa secrets, token, private key hoặc file cấu hình chứa credentials vào cache. Cache có thể được chia sẻ giữa job hoặc pipeline theo key và cấu hình Runner; người có quyền tải cache có thể đọc dữ liệu bên trong.

## Cache và artifact có vai trò khác nhau

Cache phục vụ tái sử dụng dữ liệu để giảm công việc lặp lại. Artifact lưu đầu ra của job để chuyển sang job khác hoặc cung cấp cho người dùng theo pipeline. Hai cơ chế không thay thế nhau.

| Nhu cầu | Nên dùng |
|---|---|
| Tái sử dụng dependency đã tải giữa các lần chạy | Cache |
| Chuyển gói build từ job build sang job deploy | Artifact |
| Lưu báo cáo kiểm thử để xem lại | Artifact |
| Tái sử dụng cache compiler có thể tạo lại | Cache |
| Lưu file đầu ra bắt buộc, cần đúng phiên bản của pipeline | Artifact |

Nếu pipeline cần một file để job sau hoạt động đúng, hãy tạo artifact và khai báo quan hệ tải artifact phù hợp. Nếu cache bị thiếu mà pipeline thất bại vì không tìm thấy đầu ra bắt buộc, dữ liệu đó có thể đã được đặt sai cơ chế lưu trữ.

## Lỗi thường gặp và cách khắc phục

### Mọi job đều dùng pull-push

Các job chạy song song có thể cùng tải một cache cũ và upload các bản cục bộ khác nhau. Chọn một writer, chuyển job còn lại sang `pull`, hoặc tách key theo loại dữ liệu.

### Dùng push để cập nhật một phần cache

`push` không tải bản cache trước khi chạy. Nếu job chỉ tạo một phần dữ liệu, lần upload có thể thay thế cache cũ bằng nội dung thiếu. Dùng `pull-push` cho một writer duy nhất hoặc tạo lại toàn bộ cache.

### Cho rằng stage ngăn writer ở pipeline khác

Stage chỉ quy định thứ tự job trong cùng pipeline. Hai pipeline khác nhau vẫn có thể chạy writer đồng thời. Dùng `resource_group` cho writer cùng project hoặc tách cache key.

### Dùng chung key cho dữ liệu không tương thích

Cache của hai phiên bản Node.js, hai hệ điều hành hoặc hai thành phần có thể không tương thích. Dùng prefix hoặc key riêng để biểu diễn runtime và thành phần.

### Xem cache là dữ liệu chắc chắn tồn tại

Cache có thể bị xóa, hết hạn, không được chia sẻ giữa các Runner hoặc không tải được do lỗi storage. Job cần có khả năng tạo lại dữ liệu khi cache miss.

### Dùng cache để chuyển gói build

Cache không bảo đảm job sau nhận đúng đầu ra của job trước. Dùng artifact cho gói build, báo cáo hoặc file bắt buộc gắn với pipeline cụ thể.

### Lưu dữ liệu nhạy cảm trong cache

Không cache thư mục chứa secrets, file `.env`, credentials hoặc token. Nếu đã lưu nhầm, thu hồi hoặc xoay vòng credentials và rà soát quyền truy cập, thời hạn lưu cache cùng các bản sao liên quan.

## Quy trình thiết kế chính sách cache

Khi cấu hình cache cho một nhóm job, hãy thực hiện theo trình tự:

1. Xác định dữ liệu nào có thể tạo lại và có lợi khi tái sử dụng.
2. Chọn chính xác `paths` cần lưu; không đưa workspace hoặc file nhạy cảm vào cache.
3. Thiết kế key theo lockfile, runtime và thành phần để chỉ chia sẻ dữ liệu tương thích.
4. Xác định job nào là writer và job nào chỉ là reader.
5. Dùng `pull-push` cho một writer cần đọc rồi cập nhật; dùng `push` khi tạo lại toàn bộ cache; dùng `pull` cho các reader.
6. Bảo đảm writer hoàn tất trước reader trong cùng pipeline bằng stage hoặc `needs`.
7. Nếu nhiều pipeline có thể ghi cùng key, tuần tự hóa writer bằng `resource_group` hoặc tách key.
8. Thử cả trường hợp cache hit và cache miss để xác nhận job vẫn chạy đúng.
9. Dùng artifact cho đầu ra bắt buộc và theo dõi dung lượng, thời gian tải, tỷ lệ cache hit.

## Ghi nhớ

- `pull` chỉ tải cache; `push` chỉ tải cache lên; `pull-push` tải cache trước rồi cập nhật sau job.
- `pull-push` là policy mặc định nếu không chỉ định.
- Nhiều job cùng key và cùng ghi có thể tạo ra các bản cache cạnh tranh; bản upload sau có thể thay thế bản trước.
- Mẫu một writer `pull-push`, nhiều reader `pull` giúp giảm tranh chấp trong cùng pipeline.
- Stage không tuần tự hóa writer giữa các pipeline; dùng `resource_group` hoặc key riêng khi cần.
- Cache key nên thể hiện lockfile, runtime và thành phần để tránh dùng dữ liệu không tương thích.
- Cache là tối ưu có thể tái tạo; artifact dùng để chuyển đầu ra bắt buộc của pipeline.
- Không lưu secrets trong cache và luôn kiểm tra hành vi khi cache không tồn tại.

## Câu hỏi tự kiểm tra

1. `pull`, `push` và `pull-push` khác nhau ở bước tải cache và upload cache như thế nào?
2. Vì sao nhiều job cùng dùng `pull-push` với một cache key có thể làm mất cập nhật của nhau?
3. Trong mẫu một writer và nhiều reader, job chuẩn bị cache nên dùng policy nào và các job kiểm thử nên dùng policy nào?
4. Vì sao stage không đủ để ngăn hai pipeline khác nhau cùng ghi cache? `resource_group` giúp gì?
5. Khi nào nên dùng cache key dựa trên lockfile và khi nào nên tách key theo runtime hoặc thành phần?

