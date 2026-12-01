# Truyền tham số hoặc biến môi trường với ranh giới tin cậy rõ ràng

Config Management Plugin (CMP) mở rộng cách Argo CD sinh manifest từ nguồn khai báo. Plugin có thể cần biết môi trường triển khai, nhóm tính năng hoặc lựa chọn cấu hình. Những giá trị này thường đi qua `spec.source.plugin.env` và `spec.source.plugin.parameters` của Application.

Điểm quan trọng là phân biệt **dữ liệu được phép lựa chọn** với **quyền điều khiển tiến trình render**. Người được đổi một tham số cấu hình không nên vì thế được chọn lệnh thực thi, đọc một file bất kỳ trong sidecar hoặc dùng credential của đội khác.

Bài học tập trung vào CMP chạy bằng sidecar của repo-server. Ví dụ sử dụng plugin minh họa sinh một ConfigMap không chứa bí mật. Đây là hợp đồng đầu vào do bài học thiết kế, không phải một plugin có sẵn trong Argo CD. Cần đối chiếu tài liệu đúng phiên bản đang dùng khi triển khai.

## 1. Mục tiêu

Sau bài này, bạn có thể:

- Chọn giữa biến môi trường và tham số có cấu trúc.
- Giải thích ý nghĩa của `ARGOCD_ENV_`, `ARGOCD_APP_PARAMETERS` và `PARAM_`.
- Xác định ai có thể sửa từng nguồn đầu vào và quyền mà plugin đang có.
- Thiết kế kiểu dữ liệu, giá trị mặc định, danh sách cho phép và hành vi khi có lỗi.
- Truyền đầu vào như dữ liệu, tránh chuyển thành mã shell hoặc cờ tùy ý.
- Kiểm chứng hợp đồng đầu vào mà không in thông tin xác thực.

Bạn nên biết Application, repo-server, quy trình sinh manifest, Kubernetes Secret và cách Argo CD so sánh trạng thái mong muốn với cluster.

## 2. Xác định đúng nơi biến có hiệu lực

Có ba thời điểm dễ bị trộn lẫn:

| Thời điểm | Ví dụ | Giá trị có tác dụng ở đâu? |
|---|---|---|
| Khởi chạy sidecar | Biến môi trường trong Pod của repo-server | Tiến trình plugin |
| Sinh manifest | `plugin.env` hoặc `plugin.parameters` của Application | Lần render nguồn của Application |
| Khởi chạy workload | `spec.template.spec.containers[].env` trong Deployment được sinh ra | Container ứng dụng tại cluster đích |

Đặt `LOG_LEVEL` trong `plugin.env` không tự tạo biến `LOG_LEVEL` trong Pod ứng dụng. Plugin phải chủ động sinh trường tương ứng trong manifest thì workload mới nhận được cấu hình đó. Ngược lại, `env` của Deployment ứng dụng không tự trở thành môi trường của CMP.

Với GitOps, thay đổi đầu vào render cũng là thay đổi trạng thái mong muốn. Nếu sửa trực tiếp Application đang do ApplicationSet hoặc một Application khác quản lý, thay đổi có thể bị ghi đè. Cần cập nhật đúng nguồn sở hữu cấu hình.

## 3. Vẽ ranh giới tin cậy trước khi thêm tham số

Một plugin có thể nhận dữ liệu từ nhiều người:

| Nguồn | Ai có thể kiểm soát? | Cách xem xét |
|---|---|---|
| Image plugin, chương trình render | Đội xây dựng và phát hành công cụ | Mã được cấp quyền chạy trong môi trường phân phối |
| `plugin.yaml` và volume của sidecar | Quản trị bản cài Argo CD | Chính sách vận hành plugin |
| Application và template ApplicationSet | Người có quyền sửa chúng hoặc repo quản lý | Đầu vào cần kiểm tra |
| File trong repo ứng dụng | Người có quyền ghi repo và dependency được tham chiếu | Đầu vào cần kiểm tra |
| Thông tin build | Argo CD và cấu hình Application liên quan | Ngữ cảnh render; không phải bằng chứng danh tính độc lập |
| Bí mật gắn vào sidecar | Hệ thống cấp phát credential | Quyền nhạy cảm mà plugin có thể sử dụng |

Ngay cả tên Application hay repo URL cũng có thể bắt nguồn từ cấu hình người dùng được sửa. Một biến có tên bắt đầu bằng `ARGOCD_APP_` không biến mọi nội dung của nó thành dữ liệu đã được phê duyệt về nghiệp vụ.

~~~mermaid
flowchart LR
    A[Người sửa Application] --> B[env và parameters]
    C[Người sửa Git] --> D[File nguồn]
    E[Quản trị nền tảng] --> F[Image và chính sách plugin]
    B --> G[Kiểm tra hợp đồng đầu vào]
    D --> G
    F --> G
    G --> H[Chương trình render cố định]
    H --> I[Manifest]
    I --> J[Đối chiếu và đồng bộ Kubernetes]
~~~

Quyền của plugin làm tăng tác động của việc diễn giải sai đầu vào. Nếu sidecar có khóa giải mã hoặc quyền gọi dịch vụ nội bộ, một tham số chọn URL, đường dẫn hay lệnh tùy ý có thể trở thành cách sử dụng những quyền đó ngoài dự kiến.

Do đó, câu hỏi thiết kế nên là: “Người này được lựa chọn những giá trị nào?” thay vì “Làm sao chuyển mọi biến của người dùng vào công cụ cho tiện?”.

## 4. Các kênh đầu vào CMP

### 4.1. Biến môi trường của sidecar

Đây là môi trường do cấu hình Pod cung cấp. Nó có thể chứa đường dẫn công cụ, cấu hình vận hành hoặc tham chiếu Secret. Chỉ quản trị viên được giao trách nhiệm nên thay đổi lớp này.

Không đặt chính sách nhạy cảm trong một biến mà plugin lại cho người sửa Application ghi đè qua cơ chế ánh xạ riêng. Ví dụ, nếu `CMP_ALLOWED_TARGETS` là chính sách quản trị, đừng tự thêm logic “nếu có `ARGOCD_ENV_CMP_ALLOWED_TARGETS` thì dùng nó thay thế”.

Tách tên biến vận hành với tên kênh đầu vào của Application. Các tiền tố dành cho đầu vào plugin không nên được dùng để chứa credential chung của sidecar.

### 4.2. Biến build

Argo CD cung cấp các biến ngữ cảnh như `ARGOCD_APP_NAME`, `ARGOCD_APP_REVISION`, `ARGOCD_APP_SOURCE_PATH` và `KUBE_VERSION`. `ARGOCD_APP_REVISION` là revision được giải quyết, khác với một giá trị yêu cầu như tên nhánh trong cấu hình. Xem [Build Environment](https://argo-cd.readthedocs.io/en/stable/user-guide/build-environment/).

Dùng các biến này cho dữ liệu quan sát hoặc lựa chọn tương thích đã được kiểm tra. Không dùng tên Application hay namespace trong biến build làm cơ sở duy nhất để cấp quyền đọc bí mật của một tenant.

### 4.3. Biến từ Application và tiền tố ARGOCD_ENV_

Ví dụ đầu vào:

~~~yaml
spec:
  source:
    plugin:
      env:
        - name: RENDER_PROFILE
          value: standard
        - name: RELEASE_NOTE
          value: "revision-$ARGOCD_APP_REVISION"
~~~

CMP nhận các tên như `ARGOCD_ENV_RENDER_PROFILE` và `ARGOCD_ENV_RELEASE_NOTE`. Argo CD thêm tiền tố cho biến do Application cung cấp để chúng không trực tiếp thay thế những biến nhạy cảm như `PATH`. Tài liệu cũng mô tả nội suy ngữ cảnh vào giá trị; ví dụ trên dùng revision build. Xem [Using environment variables in your plugin](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#using-environment-variables-in-your-plugin).

Tiền tố này không làm sạch nội dung giá trị, không mã hóa bí mật và không cấp quyền cho người dùng. Nếu plugin bỏ tiền tố rồi `export` lại tất cả biến, lớp phân biệt nguồn dữ liệu bị chính plugin phá vỡ.

Kiểu `env` trong Application dùng cặp `name`/`value`, không phải toàn bộ cấu trúc `EnvVar` của container Kubernetes. Đừng đặt `valueFrom.secretKeyRef` vào `spec.source.plugin.env` và kỳ vọng nó hoạt động như env của Pod. Cấu trúc API được định nghĩa trong [Application types](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

### 4.4. Tham số có cấu trúc

Tham số hỗ trợ ba hình thức giá trị:

~~~yaml
spec:
  source:
    plugin:
      parameters:
        - name: environment
          string: dev
        - name: features
          array:
            - metrics
        - name: settings
          map:
            log-level: info
            cache-enabled: "true"
~~~

Plugin nhận danh sách JSON trong `ARGOCD_APP_PARAMETERS` và các biến dạng `PARAM_...`. Ví dụ ánh xạ:

| Đầu vào | Biến tiện dụng tương ứng |
|---|---|
| `environment: dev` | `PARAM_ENVIRONMENT=dev` |
| Phần tử đầu của `features` | `PARAM_FEATURES_0=metrics` |
| `settings.log-level` | `PARAM_SETTINGS_LOG_LEVEL=info` |

Tên được viết hoa và ký tự không thuộc chữ/số/gạch dưới được thay thành gạch dưới. Vì vậy, tên khác nhau như `log-level` và `log_level` có thể ánh xạ về cùng một tên biến. Không thiết kế hợp đồng dựa vào việc đoán giá trị nào sẽ thắng khi có va chạm. Nên đọc JSON để giữ tên gốc và kiểm tra cấu trúc, tên trùng, kiểu giá trị. Xem hàm chuyển đổi trong [ApplicationSourcePluginParameters](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

### 4.5. Tham số công bố trên UI và tham số thực sự được gửi

Plugin có thể công bố danh sách tham số tĩnh hoặc động cho giao diện. Danh sách đó giúp người dùng biết cách nhập; nó không thay việc kiểm tra trong chương trình render. Giá trị mặc định được công bố không tự xuất hiện trong `ARGOCD_APP_PARAMETERS` khi Application chưa đặt tham số đó. Plugin phải tự áp dụng mặc định tương ứng. [Tài liệu CMP](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#write-the-plugin-configuration-file) mô tả sự khác biệt này.

Quy ước `required` hoặc kiểu hiển thị trên UI không phải một ranh giới phân quyền. Người dùng có thể tạo Application qua Git hoặc API, không đi qua form đó. Lệnh công bố tham số động cũng xử lý dữ liệu repo trong môi trường plugin nên cần được thiết kế như mã render: không thực thi script lấy từ repo chỉ để tìm danh sách giá trị.

## 5. Chọn kênh và định nghĩa hợp đồng

Một hợp đồng tốt nêu rõ nguồn, kiểu, miền giá trị, mặc định, quyền ảnh hưởng và cách báo lỗi.

| Nhu cầu | Kênh đề xuất | Ví dụ quy tắc |
|---|---|---|
| Lựa chọn cấu hình nghiệp vụ | `plugin.parameters` | `environment` chỉ nhận `dev` hoặc `staging` |
| Danh sách lựa chọn | Tham số array | Giới hạn số phần tử, từ chối giá trị trùng |
| Một nhóm cấu hình nhỏ | Tham số map | Chỉ chấp nhận khóa đã định nghĩa |
| Tương thích công cụ dùng env | `plugin.env` | Chỉ đọc tên được công bố |
| Giới hạn vận hành của plugin | Image hoặc cấu hình sidecar | Người dùng Application không được nới rộng |
| Credential | Cơ chế cấp phát bí mật riêng | Không đưa giá trị bí mật vào Application |
| Lệnh, URL tùy ý hoặc chuỗi cờ tự do | Thiết kế lại thành lựa chọn hữu hạn | Ánh xạ một lựa chọn sang hành vi cố định |

Đề xuất các quy tắc chung:

1. Mỗi tham số có đúng một loại giá trị.
2. Từ chối tên không biết và tên trùng thay vì âm thầm bỏ qua.
3. Phân biệt không khai báo với giá trị rỗng.
4. Từ chối giá trị vượt giới hạn độ dài, số phần tử hoặc miền cho phép.
5. Không cho hai kênh cùng điều khiển một thiết lập nếu chưa có quy tắc ưu tiên rõ ràng.
6. Lỗi đầu vào làm render thất bại; không xuất manifest rỗng với mã thoát thành công.
7. Thông báo lỗi nêu mã quy tắc vi phạm, không in toàn bộ đầu vào.
8. Đầu vào hợp lệ giống nhau với cùng công cụ và nguồn phải cho đầu ra ổn định.

Ví dụ `features` không được khai báo có thể mặc định là `["metrics"]`, còn `features: []` có thể chủ động tắt mọi tính năng tùy chọn. Nếu dùng phép kiểm tra “rỗng thì lấy mặc định” cho cả hai, plugin sẽ làm sai ý định của Application.

## 6. Ví dụ hoàn chỉnh về hợp đồng đầu vào

Giả sử đội nền tảng đã cài CMP sidecar và muốn cho nhóm ứng dụng tạo một ConfigMap thử nghiệm trong namespace `cmp-demo`. Plugin không cần mạng, không đọc Secret và không chạy script từ repo.

Hợp đồng của ví dụ:

| Đầu vào | Kiểu | Giá trị hợp lệ | Khi không khai báo |
|---|---|---|---|
| Parameter `environment` | string | `dev`, `staging` | `dev` |
| Parameter `features` | array | Tập con không trùng của `metrics`, `debug-page` | `["metrics"]` |
| Parameter `settings` | map | `log-level`: `debug/info/warn`; `cache-enabled`: `true/false` dạng chuỗi | Điền mặc định từng khóa |
| Env `RENDER_PROFILE` | string | `standard`, `preview` | `standard` |

`preview` ở đây chỉ là một nhãn cấu hình của ví dụ, **không phải chế độ dry-run của Argo CD**. Nếu manifest được sync, ConfigMap vẫn được tạo bình thường.

Giới hạn kích thước JSON và đích namespace là chính sách cố định trong chương trình do đội nền tảng phát hành. Người sửa Application không được thay các giới hạn đó bằng tham số. Ví dụ chỉ chấp nhận env `RENDER_PROFILE`; `RELEASE_NOTE` ở phần minh họa ánh xạ không thuộc hợp đồng này.

### 6.1. Cấu hình plugin

File sau nằm tại `/home/argocd/cmp-server/config/plugin.yaml` trong sidecar. `ConfigManagementPlugin` ở đây là file cấu hình theo quy ước của CMP, không phải Custom Resource để apply vào Kubernetes.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: guarded-config
spec:
  version: v1

  generate:
    command:
      - /usr/local/bin/node
    args:
      - /opt/cmp/render.mjs

  discover:
    fileName: "./cmp-demo.marker"

  parameters:
    static:
      - name: environment
        title: Môi trường cấu hình
        string: dev
        collectionType: string

      - name: features
        title: Tính năng tùy chọn
        array:
          - metrics
        collectionType: array

      - name: settings
        title: Thiết lập được hỗ trợ
        map:
          log-level: info
          cache-enabled: "true"
        collectionType: map

  preserveFileMode: false
  provideGitCreds: false
~~~

Image phải thực sự có binary Node tại đường dẫn đã ghi và có `render.mjs` do đội nền tảng đóng gói. Người viết repo ứng dụng không được thay file đó. Chạy từ đường dẫn tuyệt đối giúp không vô tình lấy một chương trình cùng tên trong thư mục repo.

File marker dùng cho discovery, không phải bằng chứng repo đáng tin cậy. Người có quyền ghi repo có thể tạo marker. Phân quyền chọn repo, Application, plugin và đích triển khai cần được kiểm soát ở lớp quản trị tương ứng.

Tên plugin trong Application bên dưới là `guarded-config-v1`, ghép từ tên và version của cấu hình này. Khi thay version plugin, cập nhật cấu hình chọn plugin theo kế hoạch phát hành.

### 6.2. Chương trình render

Lưu chương trình vào image tại `/opt/cmp/render.mjs`. Chương trình này không có dependency ngoài runtime Node và không thực thi lệnh con.

~~~javascript
class InputError extends Error {}

function reject(code) {
  throw new InputError(code);
}

function isObject(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validateAndRender() {
  const raw = process.env.ARGOCD_APP_PARAMETERS ?? "[]";

  // Chính sách của plugin, không lấy giới hạn từ Application.
  if (Buffer.byteLength(raw, "utf8") > 8192) {
    reject("CMP_PARAMETERS_TOO_LARGE");
  }

  let params;
  try {
    params = JSON.parse(raw);
  } catch {
    reject("CMP_PARAMETERS_INVALID_JSON");
  }

  // Không có parameter có thể được biểu diễn bằng null hoặc [].
  if (params === null) {
    params = [];
  }
  if (!Array.isArray(params) || params.length > 3) {
    reject("CMP_PARAMETERS_INVALID_LIST");
  }

  const expectedKinds = new Map([
    ["environment", "string"],
    ["features", "array"],
    ["settings", "map"]
  ]);
  const byName = new Map();

  for (const param of params) {
    if (!isObject(param)) {
      reject("CMP_PARAMETER_INVALID_OBJECT");
    }

    const fields = Object.keys(param);
    if (fields.some(
      (key) => !["name", "string", "array", "map"].includes(key)
    )) {
      reject("CMP_PARAMETER_UNKNOWN_FIELD");
    }

    if (typeof param.name !== "string" ||
        !expectedKinds.has(param.name)) {
      reject("CMP_PARAMETER_UNKNOWN_NAME");
    }
    if (byName.has(param.name)) {
      reject("CMP_PARAMETER_DUPLICATE_NAME");
    }

    const kinds = ["string", "array", "map"].filter(
      (key) => Object.hasOwn(param, key)
    );
    if (kinds.length !== 1 ||
        kinds[0] !== expectedKinds.get(param.name)) {
      reject("CMP_PARAMETER_WRONG_KIND");
    }

    byName.set(param.name, param);
  }

  const environment = byName.has("environment")
    ? byName.get("environment").string
    : "dev";

  if (!["dev", "staging"].includes(environment)) {
    reject("CMP_ENVIRONMENT_NOT_ALLOWED");
  }

  const features = byName.has("features")
    ? byName.get("features").array
    : ["metrics"];

  if (!Array.isArray(features) ||
      features.length > 2 ||
      features.some(
        (value) => !["metrics", "debug-page"].includes(value)
      ) ||
      new Set(features).size !== features.length) {
    reject("CMP_FEATURES_NOT_ALLOWED");
  }

  const settingsInput = byName.has("settings")
    ? byName.get("settings").map
    : {};

  if (!isObject(settingsInput)) {
    reject("CMP_SETTINGS_INVALID_MAP");
  }

  const settings = {
    "log-level": "info",
    "cache-enabled": "true"
  };
  const allowedSettings = new Map([
    ["log-level", ["debug", "info", "warn"]],
    ["cache-enabled", ["true", "false"]]
  ]);

  for (const [key, value] of Object.entries(settingsInput)) {
    if (!allowedSettings.has(key) ||
        !allowedSettings.get(key).includes(value)) {
      reject("CMP_SETTING_NOT_ALLOWED");
    }
    settings[key] = value;
  }

  const appEnvNames = Object.keys(process.env).filter(
    (name) => name.startsWith("ARGOCD_ENV_")
  );
  if (appEnvNames.some(
    (name) => name !== "ARGOCD_ENV_RENDER_PROFILE"
  )) {
    reject("CMP_APPLICATION_ENV_UNKNOWN");
  }

  const profile =
    process.env.ARGOCD_ENV_RENDER_PROFILE ?? "standard";

  if (!["standard", "preview"].includes(profile)) {
    reject("CMP_RENDER_PROFILE_NOT_ALLOWED");
  }

  const appName = process.env.ARGOCD_APP_NAME ?? "local-test";
  if (appName.length > 253) {
    reject("CMP_APP_NAME_TOO_LONG");
  }

  // Chỉ dùng appName làm thông tin quan sát, không làm căn cứ cấp quyền.
  // features được định nghĩa là một tập lựa chọn nên chuẩn hóa thứ tự.
  return {
    apiVersion: "v1",
    kind: "ConfigMap",
    metadata: {
      name: "guarded-settings",
      namespace: "cmp-demo",
      labels: {
        "app.kubernetes.io/name": "guarded-config",
        "example.com/render-profile": profile
      },
      annotations: {
        "example.com/source-application": appName
      }
    },
    data: {
      environment,
      features: JSON.stringify([...features].sort()),
      "log-level": settings["log-level"],
      "cache-enabled": settings["cache-enabled"]
    }
  };
}

try {
  const manifest = validateAndRender();

  // Chỉ xuất sau khi mọi bước kiểm tra đã thành công.
  process.stdout.write(JSON.stringify(manifest) + "\n");
} catch (error) {
  const code = error instanceof InputError
    ? error.message
    : "CMP_RENDER_FAILED";

  // Không xuất raw input, environment hoặc stack trace.
  process.stderr.write(code + "\n");
  process.exitCode = 1;
}
~~~

Những lựa chọn thiết kế cần chú ý:

- `Map` giữ tên tham số gốc và phát hiện tên trùng; chương trình không phụ thuộc vào tên `PARAM_` đã chuẩn hóa.
- Dùng kiểm tra có khai báo để phân biệt array rỗng với trường bị thiếu.
- Giá trị boolean được nhận dưới dạng chuỗi theo hợp đồng, không dựa vào ép kiểu “truthy”.
- Giới hạn đích namespace và tập loại tài nguyên là lựa chọn cố định của ví dụ.
- JSON được tạo bằng serializer, không ghép chuỗi YAML từ giá trị người dùng.
- Không có kết quả manifest nào được ghi trước khi kiểm tra xong.
- Lỗi JSON không được in nguyên văn vì thông báo của parser có thể chứa một phần dữ liệu đầu vào.

Chương trình này minh họa việc thu hẹp quyền lựa chọn đầu vào. Nó không thay Kubernetes RBAC, AppProject hay chính sách admission. Nếu người dùng được đổi sang plugin khác có quyền rộng hơn, hoặc được sửa image của sidecar, họ đã đi qua một ranh giới khác cần được quản lý.

### 6.3. Application sử dụng plugin

Giả định trước khi thực hành:

- Repo ví dụ đã được tạo và được Argo CD cho phép đọc.
- Thư mục `examples/guarded-config` có file `cmp-demo.marker`.
- Plugin `guarded-config-v1` đã chạy trong sidecar.
- AppProject `cmp-demo` đã cho phép đúng repo, cluster, namespace và ConfigMap cần thiết.
- Namespace `cmp-demo` đã tồn tại.
- Đây là môi trường thử nghiệm, đồng bộ được thực hiện thủ công.

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guarded-config-demo
  namespace: argocd
spec:
  project: cmp-demo
  source:
    repoURL: https://git.example.com/platform/cmp-demo.git
    targetRevision: main
    path: examples/guarded-config
    plugin:
      name: guarded-config-v1
      env:
        - name: RENDER_PROFILE
          value: standard
      parameters:
        - name: environment
          string: staging
        - name: features
          array:
            - metrics
        - name: settings
          map:
            log-level: warn
            cache-enabled: "false"
  destination:
    server: https://kubernetes.default.svc
    namespace: cmp-demo
~~~

Repo URL là địa chỉ minh họa cần thay bằng nguồn thử nghiệm thật. Trong thiết kế phát hành, lựa chọn revision và image plugin cần được quản lý để tái tạo kết quả; đừng coi việc cùng theo dõi tên nhánh là bảo đảm nội dung không thay đổi.

Đầu ra mong đợi là một ConfigMap có `environment: staging`, tính năng `metrics`, `log-level: warn` và `cache-enabled: "false"`. Không có Deployment nào được sinh trong ví dụ, nên cũng không có biến môi trường workload được tạo tự động.

## 7. Khi plugin cần gọi công cụ khác

Ví dụ trên tránh hoàn toàn việc tạo lệnh. Với plugin thực tế dùng Helm, Kustomize hoặc một renderer khác, hãy giữ binary và cấu trúc lời gọi do đội nền tảng định nghĩa.

| Cách chuyển đầu vào | Rủi ro cần hiểu |
|---|---|
| `eval` trên chuỗi chứa giá trị Application | Chuyển dữ liệu thành mã được shell phân tích lại |
| `sh -c "$ARGOCD_ENV_COMMAND"` | Cho đầu vào quyết định chương trình thực thi |
| Chuỗi `EXTRA_ARGS` mở rộng không có hợp đồng | Có thể thêm tùy chọn đổi file, plugin, endpoint hoặc hành vi công cụ |
| Mảng argv với giá trị đã kiểm tra | Giữ ranh giới đối số; vẫn phải kiểm tra ý nghĩa của từng cờ |
| File JSON/YAML được serializer tạo ra theo schema hẹp | Tránh ghép cú pháp từ chuỗi tùy ý; vẫn cần giới hạn trường và giá trị |

Trong Node, `execFile` hoặc `spawn` có thể chạy binary với mảng đối số mà không cần shell; xem [Child process](https://nodejs.org/api/child_process.html). Khi sử dụng, giữ `shell: false`, cố định executable, giới hạn thời gian và kiểm tra mã thoát. Nếu lại bật shell hoặc dùng một interpreter để đọc chuỗi lệnh, ranh giới đó thay đổi.

Cần phân biệt hai lỗi:

**Phân tích lại như mã shell.** Ví dụ `eval` hoặc đưa dữ liệu vào nội dung của một lệnh `sh -c` mới có thể làm dữ liệu trở thành mã.

**Diễn giải đối số ngoài dự kiến.** Một biến mở rộng không đặt trong dấu nháy có thể bị tách từ hoặc mở rộng glob; công cụ nhận thêm cờ hoặc nhận sai đường dẫn. Không phải mọi dấu chấm phẩy nằm trong giá trị biến đều tự được shell thực thi sau một lần mở rộng thông thường. Vì vậy, giải pháp cần dựa trên cơ chế thực tế, không chỉ thay vài ký tự “nguy hiểm”.

Ngay cả khi không dùng shell, một đối số hợp lệ về cú pháp vẫn có thể nguy hiểm về chức năng. Ví dụ, cho người dùng tự chọn file values ngoài vùng được phép, cấu hình tải plugin hoặc URL đích vẫn có thể dùng quyền của renderer ngoài mục tiêu. Mảng argv bảo vệ cách chia đối số; danh sách cho phép bảo vệ hành vi được lựa chọn.

## 8. Đường dẫn, endpoint và tài nguyên là dữ liệu có quyền lực

Một tham số không cần chứa cú pháp shell vẫn có thể vượt ranh giới tin cậy.

### 8.1. Đường dẫn file

Thay vì nhận `values-file` tùy ý, có thể nhận `environment: staging` rồi ánh xạ trong mã tin cậy tới một file đã định. Nếu cần hỗ trợ file do repo cung cấp:

- Xác định thư mục gốc được phép.
- Từ chối đường dẫn tuyệt đối hoặc dạng đường dẫn không thuộc hợp đồng.
- Giải quyết đường dẫn thực, xét symlink và kiểm tra nó vẫn nằm trong vùng được phép.
- Chỉ đọc loại file và kích thước được hỗ trợ.
- Xem xét thay đổi file giữa bước kiểm tra và mở file nếu môi trường cho phép ghi đồng thời.

Không chỉ kiểm tra chuỗi bắt đầu bằng một tiền tố thư mục. Đường dẫn có thể đổi nghĩa sau chuẩn hóa hoặc qua symlink. Cũng không xem phần mở rộng `.yaml` là bảo đảm file an toàn.

### 8.2. URL và truy cập mạng

Một trường `endpoint` tùy ý có thể cho phép plugin gọi địa chỉ ngoài phạm vi dự kiến bằng quyền mạng hoặc credential của sidecar. Tốt hơn là nhận một tên dịch vụ hữu hạn và ánh xạ sang endpoint do đội quản trị kiểm soát.

Nếu nghiệp vụ thực sự cần URL, hợp đồng phải xét scheme, host, port, redirect, DNS và cách gắn credential. Chỉ kiểm tra “bắt đầu bằng https” chưa xác định ai kiểm soát đích đến. Cơ chế giới hạn mạng hỗ trợ giảm tác động nhưng không thay logic kiểm tra đích trong ứng dụng.

### 8.3. Tên namespace, project và tài nguyên

Những trường này có thể điều khiển nơi triển khai hoặc chính sách được áp dụng. Đừng cho người dùng đổi chúng như các tham số trình bày nếu quyền lựa chọn đó chưa được giao.

Nếu ApplicationSet lấy tham số từ repo hoặc pull request, đầu ra generator vẫn cần được xem là dữ liệu từ nguồn đó. Nguồn sinh tự động không biến một giá trị thành chính sách quản trị. Cần giữ những trường quyết định quyền dưới sự kiểm soát phù hợp và xem xét quyền sửa nguồn của ApplicationSet.

## 9. Credential và mức cô lập của plugin

Không đặt token, mật khẩu hoặc khóa riêng vào `plugin.env` hoặc `plugin.parameters`. Chúng nằm trong cấu hình Application và có thể xuất hiện trong Git, API, công cụ quan sát hoặc lịch sử thay đổi. Tiền tố `ARGOCD_ENV_` không bảo vệ tính bí mật.

Nếu CMP thực sự cần credential, cấp qua cơ chế được đội nền tảng quản lý, theo danh tính và phạm vi tối thiểu. Phải chỉ rõ plugin nào, repo nào và tenant nào có thể dùng quyền đó. Không lấy một trường `tenant` do người dùng tự nhập để chọn Secret của tenant tương ứng.

[Tài liệu quản lý bí mật của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/) khuyến nghị tạo bí mật ở cluster đích khi phù hợp, đồng thời cảnh báo rằng bí mật chèn vào manifest lúc render có thể nằm trong cache plaintext. Chỉ chuyển credential sang env của sidecar không tự giải quyết các đường lộ qua đầu ra, log hoặc quyền của tiến trình.

Lưu ý các giới hạn:

| Cơ chế | Tác dụng cần hiểu | Giới hạn |
|---|---|---|
| Env riêng của container sidecar | Phân biệt cấu hình tiến trình đó | Không tự sao chép toàn bộ env của container repo-server |
| Volume mount riêng | Giới hạn file được mount vào container | Cần kiểm tra mọi mount và quyền thực tế |
| `provideGitCreds: false` | Không chủ động bật cơ chế chia sẻ Git credential đó | Không thu hồi credential được cấp bằng đường khác |
| `preserveFileMode: false` | Không giữ nguyên quyền thực thi từ repo theo cơ chế đó | Interpreter vẫn có thể đọc script nếu plugin tự gọi nó |
| Chạy không có quyền root | Giảm quyền hệ điều hành | Không loại bỏ quyền mạng hoặc credential đã được cấp |
| Một sidecar dùng cho nhiều Application | Có một môi trường chạy công cụ chung | Không tự tạo một miền bảo mật riêng cho từng tenant |

Bố trí sidecar cần theo hướng dẫn của phiên bản đang dùng. Trong mô hình CMP hiện đại, tài liệu yêu cầu tách volume `/tmp` của plugin khỏi repo-server; xem [Register the plugin sidecar](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#register-the-plugin-sidecar). Đây là một lớp giảm tác động, không phải cam kết cô lập hoàn toàn mọi ứng dụng.

Mặc định giữ việc chia sẻ quyền ở mức thấp. Khi phải bật thêm quyền, ghi rõ nhu cầu, những người có thể đưa dữ liệu vào plugin và phép kiểm chứng giới hạn đó. Nếu các tenant có mức tin cậy khác nhau mà cần credential mạnh, cân nhắc phân tách môi trường thực thi thay vì cố dựa hoàn toàn vào tiền tố biến môi trường.

## 10. Đầu ra, lỗi và tính lặp lại

Plugin có hai kênh đầu ra với mục đích khác nhau:

- **stdout**: manifest đúng định dạng của lần render.
- **stderr**: thông tin chẩn đoán đã loại dữ liệu nhạy cảm.

Không dùng `printenv`, `env`, `set -x` hoặc in toàn bộ `ARGOCD_APP_PARAMETERS` để chẩn đoán trên môi trường có dữ liệu thật. Thông báo lỗi cũng có thể được đưa tới UI hoặc log. Ví dụ trong bài chỉ xuất mã như `CMP_PARAMETER_UNKNOWN_NAME`.

Một lỗi phải trả mã thoát khác không. Không biến lỗi thành kết quả thành công rỗng bằng `|| true` hoặc pipeline làm mất mã lỗi của công cụ chính. Manifest rỗng có thể tương tác với chính sách prune và vòng đời tài nguyên; cần làm thất bại ở bước sinh nguồn khi đó là lỗi.

Giữ đầu ra ổn định:

- Không thêm thời gian hiện tại hoặc số ngẫu nhiên vào manifest nếu không có nhu cầu đã thiết kế.
- Không lấy cấu hình thay đổi bên ngoài Git mà không có cách định danh phiên bản và kiểm soát cache.
- Cố định phiên bản image, công cụ và chính sách render theo quy trình phát hành.
- Công bố mặc định trên UI cùng với mặc định thực thi.
- Khi thay schema, có kế hoạch tương thích hoặc chuyển sang version plugin mới.

Một thay đổi trong plugin có thể đổi đầu ra của nhiều Application dù repo ứng dụng không thay. Vì vậy, image và cấu hình CMP cũng là đầu vào của quy trình phân phối cần được kiểm soát.

## 11. Bài thực hành trong môi trường thử nghiệm

### 11.1. Kiểm tra renderer ngoài cluster

Các lệnh Bash dưới đây dành cho môi trường Linux thử nghiệm có `env` và runtime Node tại đúng đường dẫn. Chương trình `render.mjs` phải là bản bạn vừa đóng gói, không lấy từ repo không tin cậy. Không dùng credential thật trong các phép thử.

Một đầu vào hợp lệ:

~~~bash
env -i \
  PATH=/usr/local/bin:/usr/bin:/bin \
  ARGOCD_APP_NAME=guarded-config-demo \
  ARGOCD_ENV_RENDER_PROFILE=standard \
  ARGOCD_APP_PARAMETERS='[{"name":"environment","string":"staging"},{"name":"features","array":["metrics"]},{"name":"settings","map":{"log-level":"warn","cache-enabled":"false"}}]' \
  /usr/local/bin/node /opt/cmp/render.mjs
~~~

Đầu ra phải là đúng một JSON object ConfigMap, không có dòng log chen trước hoặc sau. Kiểm tra namespace và các giá trị dữ liệu theo hợp đồng.

Kiểm tra một giá trị môi trường không được cho phép:

~~~bash
env -i \
  PATH=/usr/local/bin:/usr/bin:/bin \
  ARGOCD_APP_NAME=guarded-config-demo \
  ARGOCD_APP_PARAMETERS='[{"name":"environment","string":"production"}]' \
  /usr/local/bin/node /opt/cmp/render.mjs
~~~

Kết quả mong đợi: mã thoát khác không, stderr có `CMP_ENVIRONMENT_NOT_ALLOWED` và stdout không có manifest. Không sửa validator để chấp nhận giá trị này chỉ vì muốn phép thử thành công; muốn mở rộng miền giá trị phải là thay đổi chính sách được xem xét.

Ma trận thử thêm:

| Ca thử | Kỳ vọng |
|---|---|
| Không có parameters, không có profile | Dùng các mặc định đã công bố |
| `features` là array rỗng | Giữ array rỗng, không tự thêm `metrics` |
| `features` là chuỗi | Bị từ chối vì sai loại |
| `features` có phần tử trùng | Bị từ chối |
| Hai phần tử cùng tên `environment` | Bị từ chối |
| Parameter lạ như `command` | Bị từ chối |
| `settings` có khóa không được công bố | Bị từ chối |
| `cache-enabled` là chuỗi `"false"` | Được giữ đúng là giá trị tắt |
| `RENDER_PROFILE` được khai báo rỗng | Bị từ chối, không âm thầm dùng mặc định |
| Có `ARGOCD_ENV_PATH` | Bị từ chối theo hợp đồng env của ví dụ |
| JSON không hợp lệ hoặc quá giới hạn | Bị từ chối, không in dữ liệu đầu vào |
| Chạy lại cùng đầu vào hợp lệ | Đầu ra giống nhau |

Các phép thử này xác nhận hợp đồng của renderer minh họa. Chúng chưa kiểm tra việc cài sidecar, discovery, quyền Application hay đồng bộ tới cluster.

### 11.2. Kiểm tra tích hợp CMP

Trong bản cài thử nghiệm, xác nhận theo từng lớp:

1. Sidecar khởi chạy được và đọc đúng file cấu hình.
2. Binary và chương trình tồn tại tại đường dẫn cố định.
3. Application chọn đúng tên plugin và marker discovery khớp.
4. Giá trị xuất hiện qua đúng kênh: `ARGOCD_ENV_RENDER_PROFILE` và JSON parameters.
5. Manifest sinh ra đúng loại, tên và namespace.
6. Đầu vào không hợp lệ làm generation thất bại.
7. Chỉ sau khi xem đầu ra, sync thủ công trong phạm vi canary.
8. Quan sát ConfigMap thực tế và trạng thái Application.

Ví dụ quan sát đúng vài trường không chứa bí mật của ConfigMap minh họa:

~~~bash
kubectl --context cmp-lab -n cmp-demo get configmap guarded-settings \
  -o 'custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,ENVIRONMENT:.data.environment,LOG_LEVEL:.data.log-level'
~~~

Đổi context theo môi trường thử nghiệm đã xác nhận. Câu lệnh chỉ đọc trường được chọn, nhưng quyền của người gọi vẫn là quyền đọc đối tượng theo API; nó không tạo ra một quyền chỉ xem các cột đó.

Trong quá trình phát triển, thay file cấu hình plugin đang mount có thể cần khởi động lại Pod theo cách cài đặt. Sau đó kiểm tra đúng version và yêu cầu render mới, xử lý cache theo hướng dẫn CMP. Không chỉ sync lặp lại khi kết quả render cũ vẫn được dùng.

Nếu dùng Hard Refresh để yêu cầu đánh giá lại, nhớ rằng việc phát hiện thay đổi có thể dẫn tới sync ở Application bật tự động. Bài thực hành này giữ sync thủ công để người học xem kết quả trước khi áp dụng.

## 12. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý có giới hạn |
|---|---|---|
| Biến `FOO` không tồn tại trong plugin | Biến Application đã được thêm tiền tố | Đọc đúng `ARGOCD_ENV_FOO` |
| UI hiển thị mặc định nhưng renderer không nhận trong JSON | Chỉ tham số Application đặt rõ mới được gửi | Áp dụng mặc định trong mã render |
| Hai tham số dường như ghi đè nhau | Va chạm sau chuẩn hóa `PARAM_` hoặc đầu vào trùng | Đọc JSON và từ chối tên trùng |
| Giá trị `"false"` lại bật tính năng | Ép kiểu chuỗi theo truthiness | Chuyển đổi theo tập giá trị được phép |
| Lỗi chỉ xảy ra khi có khoảng trắng | Dữ liệu bị tách thành nhiều đối số | Dùng mảng argv và kiểm tra kiểu |
| Cấu hình mới chưa có tác dụng | Sai nguồn sở hữu, plugin chưa nạp lại hoặc cache | Xác minh version, cấu hình hiệu lực và lần render mới |
| Render trả thành công nhưng thiếu tài nguyên | Lỗi bị pipeline hoặc wrapper che mất | Bảo toàn mã thoát, từ chối kết quả rỗng ngoài thiết kế |
| Token xuất hiện trong log | Dump môi trường hoặc lỗi chứa raw input | Thu hồi token theo quy trình sự cố và sửa đường ghi log |
| Application hợp lệ nhưng dùng sai phạm vi quyền | Đầu vào được dùng để chọn credential hoặc đích tùy ý | Thu hẹp hợp đồng và kiểm tra lớp phân quyền |

Khi sửa lỗi, giữ nguyên ranh giới đã thiết kế. Đừng bật quyền root, chia sẻ mọi credential hoặc bỏ validator chỉ để biến lỗi rõ ràng thành một lần render thành công.

## 13. Câu hỏi tự kiểm tra

**1. Có thể coi giá trị `ARGOCD_ENV_TARGET` là đáng tin chỉ vì Argo CD đã thêm tiền tố không?**

Không. Tiền tố phân biệt biến từ Application; nội dung vẫn do bên có quyền sửa Application kiểm soát. Plugin phải kiểm tra giá trị và không dùng nó để tự cấp quyền.

**2. Vì sao nên đọc `ARGOCD_APP_PARAMETERS` thay vì chỉ đọc mọi biến `PARAM_`?**

JSON giữ tên và cấu trúc gốc. Các tên khác nhau có thể chuẩn hóa thành cùng tên env; đọc JSON còn giúp kiểm tra tên trùng trong danh sách và loại giá trị.

**3. Đặt mặc định trong parameter announcement đã đủ chưa?**

Chưa. Announcement mô tả giao diện. Renderer cần tự thực thi cùng mặc định khi Application không khai báo tham số.

**4. Dùng argv và tắt shell đã đủ để cho phép mọi giá trị đường dẫn chưa?**

Chưa. Ranh giới đối số được giữ, nhưng công cụ vẫn có thể đọc file, gọi endpoint hoặc thực hiện tùy chọn ngoài phạm vi. Cần kiểm tra ý nghĩa và vùng được phép.

**5. Vì sao không nên gọi `./render.sh` lấy từ repo nếu plugin đang giữ credential dùng chung?**

Việc đó cho người sửa repo khả năng thay mã thực thi trong môi trường có credential. Đây là quyền mạnh hơn việc chọn một số tham số cấu hình.

**6. Giá trị env của CMP có tự xuất hiện trong Pod ứng dụng không?**

Không. Nó phục vụ bước render. Workload chỉ nhận cấu hình môi trường được ghi rõ trong manifest hoặc cơ chế cấp phát của workload.

**7. Khi thêm tham số mới, cần thay những gì?**

Cập nhật hợp đồng, validator, mặc định, công bố UI, ánh xạ đầu ra, ma trận kiểm tra và kế hoạch version/tương thích. Đồng thời đánh giá liệu lựa chọn mới có mở thêm quyền đọc, ghi hoặc thực thi nào không.
